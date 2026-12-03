"""Measured Figure 6 attempt and explicitly approximate paper reference points."""
import csv
import json
from pathlib import Path
import sys
import numpy as np

# Manual reading of Figure 6a, not the authors' raw measurements or an acceptance test.
REFERENCE_SNR=np.array([5,10,15,20,25])
REFERENCE_FP=np.array([.12,.049,.021,.010,.0072])


def compare(bundles,configs,plot=None):
    keys=('fft_size','cp_length','pilot_bits','testing_channel_realizations','seed','snr_db','noise_power')
    for c,b in zip(configs[1:],bundles[1:]):
        for key in keys:
            if c[key]!=configs[0][key]:
                raise ValueError(f'Test interface mismatch: {key}')
        first=json.loads(str(bundles[0]['metadata_json']))
        other=json.loads(str(b['metadata_json']))
        if first['channel_archive_sha256']!=other['channel_archive_sha256']:
            raise ValueError('Channel source mismatch')
        a=bundles[0]['ber'][bundles[0]['ber']['detector']=='LS']
        z=b['ber'][b['ber']['detector']=='LS']
        np.testing.assert_array_equal(a,z)
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['snr_db']+[c['name'] for c in configs]+['LS'])
    for snr in configs[0]['snr_db']:
        values=[float(b['ber'][(b['ber']['detector']=='DNN')&(b['ber']['snr_db']==snr)]['ber'][0]) for b in bundles]
        ls=float(bundles[0]['ber'][(bundles[0]['ber']['detector']=='LS')&(bundles[0]['ber']['snr_db']==snr)]['ber'][0])
        writer.writerow([snr]+values+[ls])
    if plot:
        plot_attempt(bundles,configs,plot)


def plot_attempt(bundles,configs,path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(13,5))
    lookup={c['name']:(c,b) for c,b in zip(configs,bundles)}
    for key,label in (('paper_float','FP: 4.096M train frames'),
                      ('paper_float_updates','FP: 16.384M train frames'),
                      ('paper_bw6','QAT BW6/AW16')):
        if key in lookup:
            c,b=lookup[key]
            r=b['ber'][b['ber']['detector']=='DNN']
            axes[0].semilogy(r['snr_db'],r['ber'],'o-',label=label)
    if 'paper_float' in lookup:
        c,b=lookup['paper_float']
        r=b['ber'][b['ber']['detector']=='LS']
        axes[0].semilogy(r['snr_db'],r['ber'],'s-',label='Measured LS (8 pilots)')
        r=b['ber_all'][b['ber_all']['detector']=='DNN']
        axes[0].semilogy(r['snr_db'],r['ber'],'o:',label='FP 4.096M incl. known pilot bits')
    if 'paper_float_updates' in lookup:
        c,b=lookup['paper_float_updates']
        r=b['ber_all'][b['ber_all']['detector']=='DNN']
        axes[0].semilogy(r['snr_db'],r['ber'],'o:',label='FP 16.384M incl. known pilot bits')
    axes[0].semilogy(REFERENCE_SNR,REFERENCE_FP,'k--',label='Paper Proposed NN (approx. read)')
    for c,b in zip(configs,bundles):
        if c['name']=='paper_float_updates':
            continue
        r=b['ber'][b['ber']['detector']=='DNN']
        label=('FP' if not c['weight_bits'] else
               f"BW{c['weight_bits']} AW16 prune {100*c['pruning_fraction']:g}%")
        axes[1].semilogy(r['snr_db'],r['ber'],'o-',label=label)
    for ax,title in zip(axes,('Figure 6a: reproduction attempt','Figure 6b: measured QAT/pruning attempt')):
        ax.set(title=title,xlabel='SNR (dB)',ylabel='Bit error rate (BER)',ylim=(1e-3,1))
        ax.grid(True,which='both',alpha=.3)
        ax.set_xticks(REFERENCE_SNR)
        ax.legend(fontsize=7)
    fig.tight_layout()
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(path,dpi=180)
    plt.close(fig)


def main():
    parser=__import__('argparse').ArgumentParser()
    parser.add_argument('--plot',required=True)
    args=parser.parse_args()
    configs=[];bundles=[]
    for p in sorted(Path('results').glob('paper_*.npz')):
        with np.load(p,allow_pickle=False) as z:
            b={k:z[k].copy() for k in z.files}
        configs.append(json.loads(str(b['config_json'])));bundles.append(b)
    compare(bundles,configs,args.plot)


if __name__=='__main__':
    main()
