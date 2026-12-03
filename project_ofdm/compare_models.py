"""Compare the two trained architectures on exactly identical held-out frames."""

import argparse
import csv
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from .config import SNR_DB


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--grouped', default='artifacts')
    parser.add_argument('--single', '--candidate', dest='single', default='artifacts_single')
    parser.add_argument('--candidate-label', default='DNN_1x112')
    parser.add_argument('--out', default='comparison')
    args = parser.parse_args()
    candidates = ((Path(args.grouped),'DNN_7x16'),(Path(args.single),args.candidate_label))
    grouped, single, out = Path(args.grouped), Path(args.single), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with np.load(grouped/'test_set.npz') as a, np.load(single/'test_set.npz') as b:
        for key in a.files:
            np.testing.assert_array_equal(a[key], b[key], err_msg=f'Test mismatch: {key}')
    configs = [json.loads((p/'run_config.json').read_text()) for p in (grouped,single)]
    for key in ('epochs','symbols_per_snr','seed','validation_seed','test_seed',
                'batch_size','lr','loss','optimizer','alpha','eps','snr_db',
                'channel_rows_per_file','channel_file_splits','train_seed_rule',
                'pilot_block_real','pilot_block_imag'):
        if configs[0][key] != configs[1][key]:
            raise ValueError(f'Training configuration mismatch: {key}')
    all_rows = []
    baselines = []
    for folder, label in candidates:
        with (folder/'ber.csv').open() as f:
            rows = list(csv.DictReader(f))
        baselines.append([r for r in rows if r['detector']=='LS'])
        for row in rows:
            if row['detector']=='DNN':
                row['detector'] = label
                all_rows.append(row)
    if baselines[0] != baselines[1]:
        raise ValueError('LS must match on identical test frames')
    all_rows.extend(baselines[0])
    with (out/'ber.csv').open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=['snr_db','detector','symbols','bits','errors','ber'])
        writer.writeheader()
        writer.writerows(all_rows)
    plt.figure(figsize=(8,5))
    for label, marker in (('DNN_7x16','o'),(args.candidate_label,'s'),('LS','^')):
        rows = sorted((r for r in all_rows if r['detector']==label),key=lambda r:int(r['snr_db']))
        plt.semilogy([int(r['snr_db']) for r in rows],
                     [max(float(r['ber']),1/int(r['bits'])) for r in rows],
                     marker=marker,label=label)
    plt.xticks(SNR_DB)
    plt.xlabel('SNR (dB)')
    plt.ylabel('Bit error rate')
    plt.grid(True,which='both',alpha=.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(out/'ber.png',dpi=160)
    plt.close()
    summaries=[]
    for folder,label in candidates:
        with np.load(folder/'weights_float.npz') as w:
            parameters=sum(w[k].size for k in w.files)
            macs=sum(w[k].size for k in w.files if k.startswith('W'))
        rows=[r for r in all_rows if r['detector']==label]
        summaries.append(dict(model=label,parameters=parameters,float32_bytes=4*parameters,
                              dense_macs_per_frame=macs,
                              errors=sum(int(r['errors']) for r in rows),
                              bits=sum(int(r['bits']) for r in rows)))
    (out/'summary.json').write_text(json.dumps(dict(
        test_identical=True,training_config_matched=True,runs_per_architecture=1,
        models=summaries),indent=2))
    print(json.dumps(summaries,indent=2))
    for snr in SNR_DB:
        print(snr,[(r['detector'],round(float(r['ber']),6))
                    for r in all_rows if int(r['snr_db'])==snr])


if __name__=='__main__':
    main()
