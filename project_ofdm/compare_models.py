"""Print a comparison directly from bundled results; optionally export a plot."""
import argparse
import csv
import json
from pathlib import Path
import sys
import numpy as np
from .results import load_result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('results',nargs='*',help='NPZ files; default all results/*.npz')
    parser.add_argument('--plot',help='Optional plot destination')
    parser.add_argument('--family',choices=('legacy','paper'),default='paper')
    args=parser.parse_args()
    paths=args.results or sorted(Path('results').glob('*.npz'))
    if not paths:
        parser.error('No results found')
    bundles=[load_result(p) for p in paths]
    if not args.results:
        bundles=[b for b in bundles if json.loads(str(b['config_json'])).get('family','legacy')==args.family]
    if not bundles:
        parser.error('No completed results for the selected family')
    configs=[json.loads(str(b['config_json'])) for b in bundles]
    families={c.get('family','legacy') for c in configs}
    if len(families)!=1:
        parser.error('Cannot compare different physical frame interfaces; select one family')
    if families=={'paper'}:
        from .paper_report import compare
        compare(bundles,configs,args.plot)
        return
    keys=('epochs','symbols_per_snr','seed','validation_seed','test_seed','batch_size','lr',
          'loss','optimizer','alpha','eps','snr_db','channel_rows_per_file','channel_file_splits',
          'channel_sampling_seeds','train_seed_offset','shuffle_seed_offset','pilot_noise_seed_offset',
          'validation_symbols_per_snr','test_symbols_per_snr','pilot_block_real','pilot_block_imag')
    for config,data in zip(configs[1:],bundles[1:]):
        for key in keys:
            if configs[0][key]!=config[key]:
                raise ValueError(f'Training config mismatch: {key}')
        for key in bundles[0]:
            if key.startswith('test_'):
                np.testing.assert_array_equal(bundles[0][key],data[key],err_msg=key)
        np.testing.assert_array_equal(bundles[0]['ber'][bundles[0]['ber']['detector']=='LS'],
                                      data['ber'][data['ber']['detector']=='LS'])
    writer=csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(['snr_db']+[c['name'] for c in configs]+['LS'])
    curves=[]
    for c,b in zip(configs,bundles):
        curves.append([float(b['ber'][(b['ber']['detector']=='DNN')&(b['ber']['snr_db']==s)]['ber'][0])
                       for s in configs[0]['snr_db']])
    ls=[float(bundles[0]['ber'][(bundles[0]['ber']['detector']=='LS')&(bundles[0]['ber']['snr_db']==s)]['ber'][0])
        for s in configs[0]['snr_db']]
    for i,snr in enumerate(configs[0]['snr_db']):
        writer.writerow([snr]+[f'{curve[i]:.6f}' for curve in curves]+[f'{ls[i]:.6f}'])
    for c,b in zip(configs,bundles):
        params=sum(v.size for k,v in b.items() if k.startswith(('W','b')) and k[1:].isdigit())
        print(f"{c['name']}: {params:,} parameters",file=sys.stderr)
    if args.plot:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        plt.figure(figsize=(8,5))
        for c,curve in zip(configs,curves):
            plt.semilogy(configs[0]['snr_db'],np.maximum(curve,1e-8),marker='o',label=c['name'])
        plt.semilogy(configs[0]['snr_db'],np.maximum(ls,1e-8),marker='s',label='LS')
        plt.xlabel('SNR (dB)');plt.ylabel('Bit error rate')
        plt.grid(True,which='both',alpha=.3);plt.legend();plt.tight_layout()
        path=Path(args.plot);path.parent.mkdir(parents=True,exist_ok=True)
        plt.savefig(path,dpi=160);plt.close()


if __name__=='__main__':
    main()
