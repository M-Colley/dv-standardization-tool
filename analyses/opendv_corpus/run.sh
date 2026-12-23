#!/usr/bin/env bash
# Every result of the 88-study corpus. Run it from the repository root, in the Python environment.
#   RUN      folder of the standardized tables (about 1 GB, not committed)
#   WORKERS  worker processes of the batch
set -euo pipefail
# SOURCE_DATE_EPOCH (2000-01-01) fixes the date in PDF and Excel files, so a repeated run gives the same files.
export MPLBACKEND=Agg PYTHONUTF8=1 SOURCE_DATE_EPOCH=946684800
RUN=${RUN:-data/processed/corpus88}
WORKERS=${WORKERS:-5}
PYTHON=${PYTHON:-python}
OUT=analyses/opendv_corpus

for step in corrections build_manifest studies; do "$PYTHON" -m analyses.opendv_corpus.$step; done
"$PYTHON" -m opendv.cli batch --manifest $OUT/sources_manifest.yaml --output-dir "$RUN" --disable-llm-deduction \
  --workers "$WORKERS" --cache-dir data/processed/cache --no-fair-export

# These three only read the standardized tables.
"$PYTHON" -m opendv.cli analyze --input-dir "$RUN/standardized" --output-dir $OUT/analysis \
  --exclude-llm-deduced --no-plots > "$RUN/analysis.log" 2>&1 & analysis=$!
"$PYTHON" -m opendv.analysis.construct_relations --input-dir "$RUN/standardized" --output-dir $OUT/relations \
  > "$RUN/relations.log" 2>&1 & relations=$!
"$PYTHON" -m opendv.analysis.multiverse_analysis --input-dir "$RUN/standardized" --output-dir $OUT/multiverse \
  --no-plots > "$RUN/multiverse.log" 2>&1 & multiverse=$!
wait $analysis; wait $relations; wait $multiverse

"$PYTHON" -m analyses.opendv_corpus.value --batch-dir "$RUN"
"$PYTHON" -m opendv.human_reference build --input-dir "$RUN/standardized" --relations $OUT/relations/relations_by_study.csv
"$PYTHON" -m opendv.cli check-data "$RUN" > $OUT/data_checks.txt || test -s $OUT/data_checks.txt  # 1 means findings
"$PYTHON" -m analyses.opendv_corpus.planted_errors --batch "$RUN" --workers "$WORKERS"
"$PYTHON" -m analyses.opendv_corpus.heldout_sensitivity --batch-dir "$RUN"
"$PYTHON" -m analyses.human_reference.validate
"$PYTHON" -m analyses.simulated_participants.simulate evaluate \
  --answers analyses/simulated_participants/answers.jsonl --output-dir analyses/simulated_participants
"$PYTHON" -m opendv.analysis.make_chi_figures
"$PYTHON" -m analyses.opendv_corpus.report
