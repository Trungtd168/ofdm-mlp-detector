"""Print or verify the results stored in one experiment file."""
import argparse
import csv
import json
import sys
from .results import load_result, verify_result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('result',nargs='?',default='results/baseline.npz')
    parser.add_argument('--verify',action='store_true',help='Recompute BER and compare NumPy/PyTorch')
    args = parser.parse_args()
    data = load_result(args.result)
    if args.verify:
        error,_ = verify_result(data)
        print(f'PASS: NumPy/PyTorch and stored BER; max logit error {error:.3g}',file=sys.stderr)
    config = json.loads(str(data['config_json']))
    print(f"Config: {config['name']}; architecture: {config['architecture']}; groups: {config['groups']}",file=sys.stderr)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(data['ber'].dtype.names)
    writer.writerows(data['ber'].tolist())


if __name__ == '__main__':
    main()
