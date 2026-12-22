#!/usr/bin/env bash
# Free names for the columns of the held-out studies (README.md). Run it from the repository root after
# analyses/decision_mapping/run.sh heldout, with a running Ollama server.
set -euo pipefail
PYTHON=${PYTHON:-python}
WORK=${WORK:-data/processed/decision}
HERE=analyses/free_naming
EVIDENCE=("$WORK/evidence_heldout_0.jsonl" "$WORK/evidence_heldout_1.jsonl")

"$PYTHON" -m analyses.free_naming.free_naming ask --evidence "${EVIDENCE[@]}" --output $HERE/answers.jsonl
"$PYTHON" -m analyses.free_naming.free_naming evaluate --evidence "${EVIDENCE[@]}" --answers $HERE/answers.jsonl \
  --decisions analyses/decision_mapping/heldout/predictions.csv --output-dir $HERE
