#!/usr/bin/env bash
set -euo pipefail

mission=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
cd "$mission"
python3 engine.py
python3 talent_study.py baseline
python3 talent_study.py ranks
for stage in synergies builders encounters encounter-talents scaling builder-confirm synergy-confirm utility-confirm; do
    python3 experiments.py "$stage"
done
python3 optimizer.py
python3 reporting.py
python3 -m unittest discover -s . -v
