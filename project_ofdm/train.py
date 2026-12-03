"""Train the selected JSON config; write exactly one NPZ result file."""
import argparse
import json
from pathlib import Path
import numpy as np
import torch
from .config import load_config
from .dataset import load_channels, make_symbols
from .model import build_model, model_weights
from .ofdm import receive, pilot_receive, frame_input
from .results import save_result, compute_ber, verify_result, TRAIN_DTYPE


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config',default='configs/paper_float.json')
    parser.add_argument('--archive',default='data/H_dataset.zip')
    parser.add_argument('--out',help='Optional NPZ destination; default results/<name>.npz')
    args = parser.parse_args()
    c = load_config(args.config)
    if c.get('family') == 'paper':
        from .paper import run
        run(c,args.archive,args.out)
        return
    torch.manual_seed(c['seed'])
    torch.set_num_threads(c['threads'])
    banks = {split:load_channels(args.archive,split,c['channel_rows_per_file'],c)[:2]
             for split in ('train','validation','test')}
    def symbols(split,count,seed):
        return make_symbols(*banks[split],count,seed,snrs=c['snr_db'],paired=True,
                            pilot_noise_seed_offset=c['pilot_noise_seed_offset'])
    vx,vy,_,_ = symbols('validation',c['validation_symbols_per_snr'],c['validation_seed'])
    tx,tbits,tsnr,tfile = symbols('test',c['test_symbols_per_snr'],c['test_seed'])
    vx,vy = torch.from_numpy(vx),torch.from_numpy(vy.astype(np.float32))
    model = build_model(c)
    optimizer = torch.optim.RMSprop(model.parameters(),lr=c['lr'],alpha=c['alpha'],eps=c['eps'])
    groups = c['groups']
    best = np.full(groups,np.inf)
    epochs = np.zeros(groups,dtype=int)
    state = {k:v.detach().clone() for k,v in model.state_dict().items()}
    history=[]
    for epoch in range(1,c['epochs']+1):
        x,bits,_,_ = symbols('train',c['symbols_per_snr'],c['seed']+c['train_seed_offset']+epoch)
        order = np.random.default_rng(c['seed']+c['shuffle_seed_offset']+epoch).permutation(len(x))
        x,y = torch.from_numpy(x),torch.from_numpy(bits.astype(np.float32))
        running=0.
        model.train()
        for start in range(0,len(order),c['batch_size']):
            idx=order[start:start+c['batch_size']]
            optimizer.zero_grad()
            loss=((model(x[idx])-y[idx])**2).mean()
            (loss*groups).backward()
            optimizer.step()
            running+=loss.item()*len(idx)
        model.eval()
        with torch.no_grad():
            prediction=model(vx)
            group_loss=((prediction-vy)**2).reshape(-1,groups,112//groups).mean((0,2)).numpy()
            val_ber=float(((prediction>=.5)!=(vy>=.5)).float().mean())
        current=model.state_dict()
        for group in range(groups):
            if group_loss[group]<best[group]:
                best[group],epochs[group]=group_loss[group],epoch
                for k in state:
                    if groups==1:
                        state[k].copy_(current[k])
                    else:
                        state[k][group].copy_(current[k][group])
        history.append((epoch,running/len(x),float(group_loss.mean()),val_ber))
        print(f'epoch {epoch:03d} mse={running/len(x):.5f} val={group_loss.mean():.5f} val_BER={val_ber:.5f}',flush=True)
    model.load_state_dict(state)
    weights=model_weights(model)
    rng=np.random.default_rng(c['seed']+c['demo_seed_offset'])
    bits=rng.integers(0,2,(1,112),dtype=np.uint8)
    h=np.ones((1,1),dtype=complex)
    dx=frame_input(receive(bits,h,30,rng,noise=False),pilot_receive(h,30,rng,noise=False))
    with torch.no_grad():
        logits=model.logits(torch.from_numpy(dx)).numpy()[0]
    metadata=dict(best_epochs=epochs.tolist(),best_validation_mse=best.tolist(),
                  torch_version=str(torch.__version__))
    data=dict(weights,config_json=np.array(json.dumps(c)),metadata_json=np.array(json.dumps(metadata)),
              test_x=tx,test_bits=tbits,test_snr_db=tsnr,test_channel_file=tfile,test_seed=np.int64(c['test_seed']),
              demo_x=dx[0],demo_bits=bits[0],demo_channel=h[0],demo_noise=np.array(False),
              demo_logits=logits,demo_mlp_bits=(logits>=0).astype(np.uint8),
              training=np.array(history,dtype=TRAIN_DTYPE))
    data['ber']=compute_ber(tx,tbits,tsnr,weights,c)
    verify_result(data)
    out=Path(args.out or f"results/{c['name']}.npz")
    save_result(out,data)
    print(f'Saved {out}',flush=True)


if __name__=='__main__':
    main()
