"""Measured reproduction attempt for Brennsteiner Figure 6; no fitted BER values."""
import argparse
import json
import time
from pathlib import Path
import numpy as np
import torch
from .paper_data import channel_bank, generator, simulate, ls_detect, archive_hash
from .paper_model import PaperDetector, state_arrays, restore, numpy_logits

DTYPE=[('snr_db','i4'),('detector','U8'),('symbols','i8'),('bits','i8'),('errors','i8'),('ber','f8')]


def take_channels(bank, indices,device):
    return torch.from_numpy(np.array(bank[indices],copy=True)).to(device)


def batch(bank,count,seed,c,device,validation=False,offset=None):
    rng=np.random.default_rng(seed)
    idx=(rng.integers(0,c['training_channel_realizations'],count) if offset is None else
         (104729*(np.arange(count,dtype=np.int64)+offset)+c['seed'])%c['training_channel_realizations'])
    h=take_channels(bank,idx,device)
    gen=generator(seed,device)
    levels=torch.tensor(c['train_snr_db'],device=device)
    snr=levels[torch.randint(0,len(levels),(count,1),generator=gen,device=device)]
    return simulate(h,snr,gen,c)


def loss_value(pred,bits):
    return (pred-bits).square().reshape(-1,8,16).mean((0,2)).sum()


def optimizer_arrays(optimizer,model):
    result={}
    for i,p in enumerate(model.parameters()):
        for key,value in optimizer.state[p].items():
            result[f'warm_opt__{i}__{key}']=value.detach().cpu().numpy().copy()
    return result


def restore_optimizer(optimizer,model,data,device):
    for i,p in enumerate(model.parameters()):
        state={}
        prefix=f'warm_opt__{i}__'
        for key,value in data.items():
            if key.startswith(prefix):
                label=key[len(prefix):]
                state[label]=torch.from_numpy(value.copy()).to('cpu' if label=='step' else device)
        optimizer.state[p]=state


def evaluate(model,bank,c,device):
    rows=[]
    all_rows=[]
    data_columns=np.repeat(np.arange(64)%8!=0,2)
    columns=torch.tensor(data_columns,device=device)
    model.eval()
    start=(c['testing_channel_files'][0]-1)*10000
    count=c['testing_channel_realizations']
    with torch.no_grad():
        for snr in c['snr_db']:
            rng=generator(c['seed']+100000+snr,device)
            errors=np.zeros((2,2),dtype=np.int64)
            for begin in range(0,count,c['test_batch_size']):
                stop=min(count,begin+c['test_batch_size'])
                h=take_channels(bank,slice(start+begin,start+stop),device)
                x,bits=simulate(h,snr,rng,c)
                for i,pred in enumerate((model.logits(x)>=0,ls_detect(x,c))):
                    wrong=pred!=(bits>=.5)
                    errors[i,0]+=int(wrong[:,columns].sum().item())
                    errors[i,1]+=int(wrong.sum().item())
            for i,name in enumerate(('DNN','LS')):
                rows.append((snr,name,count,count*112,errors[i,0],errors[i,0]/(count*112)))
                all_rows.append((snr,name,count,count*128,errors[i,1],errors[i,1]/(count*128)))
            print(f"test {c['name']} {snr}dB DNN(data)={rows[-2][-1]:.6g} LS={rows[-1][-1]:.6g}",flush=True)
    return np.array(rows,dtype=DTYPE),np.array(all_rows,dtype=DTYPE)


def run(c,archive='data/H_dataset.zip',out=None,device=None):
    from .config import validate_config
    validate_config(c)
    device=device or ('cuda' if torch.cuda.is_available() else 'cpu')
    torch.set_num_threads(2)
    torch.manual_seed(c['seed'])
    if device=='cuda':
        torch.cuda.manual_seed_all(c['seed'])
    bank=channel_bank(archive,'data/paper_channels.npy')
    model=PaperDetector(c).to(device)
    optimizer=torch.optim.RMSprop(model.parameters(),lr=c['lr'],alpha=c['alpha'],eps=c['eps'])
    first=1
    extra={}
    if c['weight_bits']:
        with np.load('results/paper_float.npz',allow_pickle=False) as source:
            data={k:source[k].copy() for k in source.files}
        source_config=json.loads(str(data['config_json']))
        for key in ('architecture','seed','batch_size','steps_per_epoch','quantization_start_epoch',
                    'pilot_bits','training_channel_realizations','noise_power','train_snr_db'):
            if c[key]!=source_config[key]:
                raise ValueError(f'Warm-start configuration mismatch: {key}')
        state={k[len('warmup__'):]:torch.from_numpy(v.copy()).to(device)
               for k,v in data.items() if k.startswith('warmup__')}
        model.load_state_dict(state)
        restore_optimizer(optimizer,model,data,device)
        first=c['quantization_start_epoch']+1
    vx,vy=batch(bank,c['validation_frames'],c['validation_seed'],c,device,True)
    if c['weight_bits']:
        model.calibrate(vx[:2048])
        model.quantized=True
    best=float('inf')
    best_epoch=0
    selected=None
    history=[]
    elapsed=time.perf_counter()
    for epoch in range(first,c['epochs']+1):
        lr=c['lr']*c['lr_gamma']**sum(epoch>m for m in c['lr_milestones'])
        for group in optimizer.param_groups:
            group['lr']=lr
        if c['pruning_fraction'] and epoch>=c['pruning_start_epoch']:
            if epoch % c['pruning_update_epochs']==0:
                t=min(1.,(epoch-c['pruning_start_epoch'])/(c['pruning_end_epoch']-c['pruning_start_epoch']))
                model.prune(c['pruning_fraction']*(1-(1-t)**3))
        model.train()
        mean_loss=0.
        for step in range(c['steps_per_epoch']):
            offset=((epoch-1)*c['steps_per_epoch']+step)*c['batch_size']
            x,bits=batch(bank,c['batch_size'],c['seed']+epoch*100+step,c,device,offset=offset)
            optimizer.zero_grad(set_to_none=True)
            loss=loss_value(model(x),bits)
            loss.backward()
            optimizer.step()
            mean_loss+=float(loss.item())/c['steps_per_epoch']
        if epoch==c['quantization_start_epoch'] and not c['weight_bits']:
            extra.update(state_arrays(model,'warmup__'))
            extra.update(optimizer_arrays(optimizer,model))
        if epoch % c['validation_interval'] != 0 and epoch != c['epochs']:
            history.append((epoch,mean_loss,float('nan'),float('nan'),lr))
            continue
        model.eval()
        with torch.no_grad():
            # Chunk validation to keep the 4GB GPU comfortably below its memory limit.
            predictions=torch.cat([model(chunk) for chunk in vx.split(1024)])
            val=float(loss_value(predictions,vy).item())
            val_ber=float(((predictions>=.5)!=(vy>=.5)).float().mean().item())
        eligible=(not c['pruning_fraction'] or epoch>=c['pruning_end_epoch'])
        if eligible and val<best:
            best,best_epoch=val,epoch
            selected=state_arrays(model)
        history.append((epoch,mean_loss,val,val_ber,lr))
        if epoch % 50==0 or epoch==first:
            print(f"{c['name']} epoch {epoch}/{c['epochs']} valMSE={val:.6f} valBER={val_ber:.6f} elapsed={time.perf_counter()-elapsed:.1f}s",flush=True)
    if selected is None:
        raise ValueError('No eligible checkpoint: epochs must reach pruning_end_epoch')
    model=restore(c,selected,device)
    ber,ber_all=evaluate(model,bank,c,device)
    h=torch.ones((1,1),dtype=torch.complex64,device=device)
    demo_x,demo_bits=simulate(h,25,generator(c['seed']+5,device),c,False)
    with torch.no_grad():
        demo_logits=model.logits(demo_x).cpu().numpy()
    metadata=dict(best_epoch=best_epoch,best_validation_branch_mse=best,device=device,
                  torch_version=str(torch.__version__),training_seconds=time.perf_counter()-elapsed,
                  train_epochs_executed=c['epochs']-first+1,first_epoch=first,
                  train_frames_executed=(c['epochs']-first+1)*c['steps_per_epoch']*c['batch_size'],
                  channel_archive_sha256=archive_hash(archive),
                  weights=sum(p.numel() for n,p in model.named_parameters() if n.endswith('weight')),
                  parameters=sum(p.numel() for p in model.parameters()),
                  actual_sparsity=[float((layer.mask==0).float().mean().item()) for layer in model.layers])
    result=dict(selected,**extra,config_json=np.array(json.dumps(c)),metadata_json=np.array(json.dumps(metadata)),
                ber=ber,ber_all=ber_all,training=np.array(history,dtype=[('epoch','i4'),('train_mse','f8'),
                ('validation_mse','f8'),('validation_ber','f8'),('lr','f8')]),
                demo_x=demo_x.cpu().numpy(),demo_bits=demo_bits.cpu().numpy(),demo_logits=demo_logits)
    path=Path(out or f"results/{c['name']}.npz")
    path.parent.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(path,**result)
    print(f'Saved {path}; best epoch {best_epoch}',flush=True)
    return result


def verify(data):
    c=json.loads(str(data['config_json']))
    model=restore(c,data)
    torch.set_num_threads(2)
    x=data['demo_x']
    with torch.no_grad():
        actual=model.logits(torch.from_numpy(x)).numpy()
    tolerance=1e-4
    if c['weight_bits']:
        # CPU/GPU arithmetic can straddle a fake-quantization rounding threshold.
        # Propagate two final hidden-activation LSBs through the last Dense layer.
        last=data['state__layers.3.weight']*data['state__layers.3.mask']
        lsb=float(data['state__activation_max'][3])/(2**c['activation_bits']-1)
        tolerance+=2*lsb*float(np.max(abs(last).sum(-1)))
    np.testing.assert_allclose(actual,data['demo_logits'],atol=tolerance,rtol=2e-4)
    np.testing.assert_array_equal(actual>=0,data['demo_logits']>=0)
    np_out=numpy_logits(x,data,c)
    np.testing.assert_allclose(np_out,actual,atol=tolerance,rtol=2e-4)
    np.testing.assert_array_equal(np_out>=0,actual>=0)
    return float(np.max(abs(actual-data['demo_logits']))),data['ber']


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--config',default='configs/paper_float.json')
    parser.add_argument('--device',choices=('cpu','cuda'))
    parser.add_argument('--archive',default='data/H_dataset.zip')
    parser.add_argument('--suite',action='store_true',help='Train FP then all QAT/pruning configurations')
    parser.add_argument('--evaluate',help='Regenerate the full test set and verify stored BER for an NPZ')
    args=parser.parse_args()
    if args.evaluate:
        with np.load(args.evaluate,allow_pickle=False) as z:
            data={k:z[k].copy() for k in z.files}
        c=json.loads(str(data['config_json']))
        metadata=json.loads(str(data['metadata_json']))
        if archive_hash(args.archive)!=metadata['channel_archive_sha256']:
            raise ValueError('Channel archive does not match the original experiment')
        device=args.device or metadata['device']
        if device!=metadata['device'] or str(torch.__version__)!=metadata['torch_version']:
            raise ValueError('Exact BER verification requires the original RNG device and PyTorch version')
        torch.set_num_threads(2)
        bank=channel_bank(args.archive,'data/paper_channels.npy')
        ber,all_bits=evaluate(restore(c,data,device),bank,c,device)
        np.testing.assert_array_equal(ber,data['ber'])
        np.testing.assert_array_equal(all_bits,data['ber_all'])
        print('PASS: full million-channel BER regenerated exactly',flush=True)
        return
    paths=([Path('configs/paper_float.json')]+sorted(p for p in Path('configs').glob('paper_*.json')
            if p.stem!='paper_float')) if args.suite else [Path(args.config)]
    for path in paths:
        c=json.loads(path.read_text())
        destination=Path(f"results/{c['name']}.npz")
        if args.suite and destination.exists():
            print(f'Already completed {destination}',flush=True)
            continue
        run(c,args.archive,device=args.device)


if __name__=='__main__':
    main()
