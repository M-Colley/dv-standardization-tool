#!/usr/bin/env bash
# The benchmark of the decision models. Run it from the repository root, in the Python environment, with a
# running Ollama server. It needs the downloaded studies (docs/reproducibility.md).
#   bash analyses/decision_mapping/run.sh development   # answers, cross-validated results and new weights
#   bash analyses/decision_mapping/run.sh heldout       # answers and results with the committed weights
# Another model:  MODEL=<tag> OUT=<folder> bash analyses/decision_mapping/run.sh development
set -euo pipefail
PYTHON=${PYTHON:-python}
MODEL=${MODEL:-tev1:0.8b}
WORK=${WORK:-data/processed/decision}
CACHE=${CACHE:-data/processed/cache}
OUT=${OUT:-analyses/decision_mapping}
bench() { "$PYTHON" -m opendv.analysis.decision_benchmark "$@"; }

BASE=analyses/output_llm_evaluation/model_comparison/e2b_definition
case "$1" in
  development)
    ITEMS=("$BASE/first_23/llm_mapping_evaluation_items.csv" "$BASE/added_16/llm_mapping_evaluation_items.csv")
    MANIFESTS=(sources_manifest_no4tu.yaml sources_manifest_no4tu.yaml) ;;
  heldout)
    ITEMS=(analyses/heldout/runs/definition/llm_mapping_evaluation_items.csv
           analyses/heldout_2/runs/definition/llm_mapping_evaluation_items.csv)
    MANIFESTS=(analyses/heldout/sources_manifest.yaml analyses/heldout_2/sources_manifest.yaml) ;;
  *) echo "usage: run.sh development|heldout" >&2; exit 2 ;;
esac

EVIDENCE=()
ANSWERS="$OUT/$1/answers.jsonl"
mkdir -p "$OUT/$1"
for i in 0 1; do
  EVIDENCE+=("$WORK/evidence_$1_$i.jsonl")
  [ -s "${EVIDENCE[$i]}" ] || bench prepare --items "${ITEMS[$i]}" --manifest "${MANIFESTS[$i]}" --cache-dir "$CACHE" \
    --output "${EVIDENCE[$i]}"
  bench ask --evidence "${EVIDENCE[$i]}" --model "$MODEL" --output "$ANSWERS"  # continues an interrupted run
done
if [ "$1" = development ]; then
  bench evaluate --evidence "${EVIDENCE[@]}" --answers "$ANSWERS" --model "$MODEL" --baseline "${ITEMS[@]}" \
    --cross-validate --output "$OUT/$1"
  bench fit --answers "$ANSWERS" --model "$MODEL"
else
  EXCLUDE=(--exclude analyses/decision_mapping/excluded_items.csv)
  result() { # name, arguments of evaluate: keeps the measures and tests of a secondary result
    local name=$1; shift
    bench evaluate "$@" --answers "$ANSWERS" --model "$MODEL" --baseline "${ITEMS[@]}" --output "$WORK/$name" > /dev/null
    cp "$WORK/$name/results.json" "$OUT/heldout/results_$name.json"
  }
  bench evaluate --evidence "${EVIDENCE[@]}" --answers "$ANSWERS" --model "$MODEL" --baseline "${ITEMS[@]}" \
    "${EXCLUDE[@]}" --output "$OUT/$1"
  result set_1 --evidence "${EVIDENCE[0]}" "${EXCLUDE[@]}"
  result set_2 --evidence "${EVIDENCE[1]}" "${EXCLUDE[@]}"
  result all_columns --evidence "${EVIDENCE[@]}"
fi
