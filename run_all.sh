#!/usr/bin/env bash
# Paper 6 one-command verification.
#   bash run_all.sh          fast default verification (live re-runs of every phase plus the layout engine)
#   bash run_all.sh --full   full rebuild of all Phase 1-5 experiments, Programs C and D,
#                            and all three layout benchmarks (multi-minute)
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONHASHSEED=0
export MPLBACKEND=Agg

MODE="default"
if [[ "$#" -gt 0 ]]; then
  if [[ "$1" == "--full" && "$#" -eq 1 ]]; then
    MODE="full"
  else
    echo "usage: bash run_all.sh [--full]" >&2
    exit 2
  fi
fi

echo "[1/3] Verifying SHA256SUMS.txt ..."
sha256sum -c SHA256SUMS.txt --quiet
echo "SHA256SUMS.txt VERIFIED (100% match)."

echo "[2/3] Running hygiene self-check ..."
python3 -B verify/hygiene_scan.py

echo "[3/3] Running live verification checks ($MODE mode) ..."
if [[ "$MODE" == "full" ]]; then
  python3 -B verify/verify_all.py --full
else
  python3 -B verify/verify_all.py
fi

echo "ALL PAPER 6 CHECKS PASSED ($MODE mode)."
