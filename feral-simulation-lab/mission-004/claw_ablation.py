"""Run the three shared requests on a temporary fork build with Claw at 140%."""
import argparse
from pathlib import Path

from benchmark import FORK_COMMIT, HERE, run_cli, shared_requests, write


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('claw140_binary', type=Path)
    binary = p.parse_args().claw140_binary
    requests = shared_requests()
    results = {}
    for label in ('shared-control', 'shared-feralheart-three', 'shared-devilsaur-pair'):
        row = run_cli(binary, requests[label])
        if row['status'] != 'ok':
            raise RuntimeError(row)
        row.pop('samples')
        results[label] = row
        print(label, row['mean'], flush=True)
    write(HERE/'sharpie-claw-ablation.json', dict(single_change='Claw Rank 5 effect 687219 base points 110 → 140',
                                                fork_commit=FORK_COMMIT, results=results))


if __name__ == '__main__':
    main()
