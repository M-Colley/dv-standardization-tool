# System Architecture

## Overview
The tool is a layered pipeline. Each layer has one entry script and can be used on its own:

1. **Schema layer** (`schemas/`). YAML files describe canonical DV names, sensor streams, object-detection fields, and metadata/process columns. `opendv/schema_utils.py` flattens and validates them; `opendv/validate_schema.py` is a standalone sanity check.
2. **Single-file conversion** (`opendv/convert_dv.py`). Reads a `.csv`/`.xlsx`, classifies the dataset type, applies the relevant schema family, and writes a standardized file (+ optional sidecars: `_metadata.json`, `_schema_suggestions.yaml`, `*-quality.json`).
3. **Batch standardization** (`opendv/run_batch_standardization.py`). Iterates a manifest of sources (`local_path`, `github_repo`, `osf_project`, `web_dataset`), downloads/extracts archives, runs conversion per dataset, and writes cross-source artifacts: `meta_view.csv/json`, `run_summary.json`, `unknown_alias_summary.json`, `mapping_debug_summary.json`. Survey answer codes (LimeSurvey `negN`/`Nneg`, `A1`..`An` in array sub-questions, yes/no) are recoded to numbers first (`opendv/value_labels.py`). With assisted mapping on, question-text headers are then matched to DVs by a cleaned alias or a registered item's wording (`opendv/header_matching.py`), and the suggestion step (`--llm-backend`) is the last fallback for the remaining columns. Every table is also checked for registered instrument items that run against their keying (`opendv.instruments.keying_check`); findings go to the quality JSON and `run_summary.json` (`instrument_keying_warnings`).
4. **Catalog orchestrator** (`opendv/run_catalog_meta_analysis.py`). Reads a CSV/Excel catalog of dataset URLs, deduplicates, generates a manifest, invokes batch standardization, then runs the cross-study meta-analysis.
5. **Multi-study analysis** (`opendv/analysis/multi_study_analysis.py`). Consumes the `standardized/` tree produced above. Computes DV overlap, harmonized per-(study, DV) summaries, random-effects pooled estimates and standardized study-vs-pool deviations. Uses `meta_view.csv` for mapping-provenance categories (`schema` / `repo_mapping` / `header_match` / `llm_deduced` / `blocked` / `unknown`) and supports sensitivity passes via `--exclude-llm-deduced`.
6. **Interfaces.** `opendv/mcp_server.py` serves the vocabulary, the mapping check and the human reference values to LLM agents. `opendv/ui/app.py` is a Streamlit app for single files and for a catalog of links.

Four modules support a person who maps or checks data. They run without the batch:

- `opendv/decision_mapping.py` (`opendv suggest`) drafts a mapping for one table.
- `opendv/mapping_check.py` (`opendv check-mapping`) checks a mapping against the schema.
- `opendv/data_checks.py` (`opendv check-data`) looks for summary rows, undeclared scales, wrong units, contradictory totals and unusual values in a batch.
- `opendv/human_reference.py` (`opendv reference`) describes a measure, plans a sample and compares a table with the human studies.

## Package layout and extension points

All code lives in the `opendv` package: the batch pipeline and its helpers at the top level, repository sources in `opendv.sources`, the cross-study analyses in `opendv.analysis`, and the Streamlit app in `opendv.ui`. `opendv/__init__.py` defines the public API (`standardize`, `run_batch`, `analyze`, `review_queue`, `score`, `load_plugins`); other modules are internal. Schemas are package data (`opendv.schemas`, built from the repository's `schemas/` folder); `opendv._paths.SCHEMAS_DIR` finds them in an installed package and in a source checkout.

The pre-3.1 locations `scripts/<module>.py`, `scripts/sources/<module>.py` and `analyses/<module>.py` are aliases created by `opendv._compat.alias`: each old module name refers to the same module object as its new location, so imports, `unittest.mock.patch("scripts.x.y")`, `python -m scripts.x` and `python analyses/x.py` all still work in a checkout. The aliases are not installed with the package.

Extension without forking happens through entry points (`opendv/plugins.py`): `opendv.sources` registers a manifest `source_type`, `opendv.loaders` a file format, `opendv.instruments` an additional instrument registry. They are loaded once, on first use, by the batch runner, the file loader and the instrument registry; a broken plugin is logged and skipped.

## Provenance and fallbacks
At every boundary the pipeline records *why* each value exists:

- **Alias resolution**: `mapping_source` per (source_id, canonical_dv) in `meta_view.csv` — `schema`, `repo_mapping`, `header_match`, `llm_deduced` (the suggestion step), or `blocked`.
- **Source availability**: `run_summary.json` statuses include `ok`, `not_available`, `access_restricted` (e.g. Cloudflare-blocked ACM downloads), and `failed`.
- **Meta-analysis pool membership**: `meta_analysis_summary.csv` columns `mapping_source_categories`, `k_llm_deduced`, `includes_llm_deduced` flag pooled estimates that lean on LLM inference.

## Batch execution model
`run_batch` materializes one source at a time; within a source, every dataset file becomes a `_DatasetTask` handled by `_process_dataset` (load → classify → map → standardize → compose → summarize).

- `--workers N` fans the tasks out to a process pool. The built-in schema families (`SchemaFamilies`) are sent to each worker once, and alias mappings are memoized per (schema family, repository mapping YAML).
- A dataset that needs LLM deduction comes back from its worker as `needs_llm`. The main process, which owns the local model and its caches, deduces the aliases in file order and resubmits the task with the deduced aliases. LLM calls therefore happen in the same order as in a sequential run.
- Outcomes are aggregated in file order, so `meta_view.csv`, `run_summary.json` and all sidecars match `--workers 1`.

Extension points: dataset types (and their schema family, `llm_deduction`, `item_composition`) live in `schemas/dataset_type_profiles.yaml`; source types are registered with `@register_source_type("<name>")` in `opendv/run_batch_standardization.py`.

## Suggestion step
`--llm-backend` selects the mapper for the columns that nothing else maps. `names` (default) and `decision` use `opendv/decision_mapping.py`: a conditional logit combines the similarity of the names with the probabilities of a decision model, and a DV is accepted from a probability of .5. `generative` uses `opendv/llm_utils.py`, which asks a generative model to choose among eight DVs. It is kept for the published benchmark. All three record `mapping_method: llm`.

## Plausibility layer
`opendv/llm_plausibility.py` screens which columns a mapper sees and which answers it may return, using the rules in `schemas/llm_plausibility_rules.yaml`.

- **Before the call:** name rules (demographics, identifiers, seeds, timestamps, survey timings, coordinates, conditions, rankings) and a numeric-data rule.
- **After the call:** a range rule that compares observed values with the canonical DV's range and standard response scales, and an indicator rule: a column holding only 0 and 1 (for example a recoded yes/no answer) is never accepted for a rating-scale DV (measurement category Likert or Score).

Column profiles are computed in the worker that loaded the data. The parent process only sees the surviving candidate columns. Rejections are aggregated into `llm_rejected_suggestions.json`, and the rules version is recorded in `run_summary.json`. `opendv/analysis/evaluate_llm_mapping.py` measures the layer against curated mappings (leave-alias-out), and `opendv/analysis/decision_benchmark.py` compares the mappers.

## Question-text headers
`opendv/header_matching.py` runs before the suggestion step on the columns no alias maps (only when that step is on; `--no-header-matching` turns it off). A header is first cleaned of HTML, a leading item number and parenthesized anchors and looked up among the aliases again ("Mental Demand (0 = Low, 100 = High)" → `mental_demand`). Then, for every registered instrument whose items carry a `wording` in `schemas/instruments.yaml` (SUS, NASA-TLX), the table's question-like headers are embedded with `intfloat/multilingual-e5-small` and assigned one to one to the items (Hungarian assignment). A block is accepted only when at least four headers are each the best header for their item and lie in a compact run of columns, because questionnaire items are adjacent and stray questions that resemble an item are not. Matches are recorded as `mapping_method: header_match`, neither curated mappings (gold labels) nor LLM deductions.

## Candidate retrieval
`opendv/dv_retrieval.py` ranks canonical DVs for an unmapped column by TF-IDF similarity to their definitions in `standard_dv_mapping.yaml`. The mappers of `decision_mapping.py` consider the top 15, and the generative model chooses among the top 8. For the generative model, the fuzzy alias score decides whether to ask it at all, and `--llm-shortlist fuzzy` switches back to alias-string candidates.

## Response recoding before standardization
Before any numeric step, `_process_dataset` applies two recodings (`opendv/value_labels.py`), and every recoded cell is counted in the dataset's `-quality.json`:

1. text labels declared under `value_labels` in the repository mapping;
2. for survey-like tables, LimeSurvey `negN` answer codes.

## Self-describing outputs

After the run summary is written, `opendv/fair_export.py` adds a Frictionless Data Package (`datapackage.json`) to every source directory and an RO-Crate (`ro-crate-metadata.json`) to the run directory, using the `frictionless` and `rocrate` libraries. Column types and row counts are recorded in each file's quality JSON when the table is written, so the export does not read the tables again (about 8 s for the 11-study run). Field metadata comes from `meta_view.csv` (raw names, mapping source), the DV schema (label, range, direction, unit) and the quality JSON (value-label and negative-code recoding). Mapping files appear by file name only, so no local paths are published. The exporter also runs on older runs, which lack the recorded types: it then reads each table.

## Validation of the statistics
`tests/test_meta_analysis_reference.py` checks DerSimonian-Laird pooling, REML, Egger's regression test, trim-and-fill (L0/R0, FE/DL) and Hartung-Knapp-Sidik-Jonkman intervals (with and without a factor of at least 1) against R's `metafor` 5.2.1. It uses two published datasets (Hackshaw 1998; Colditz et al. 1994), stored with metafor's results in `tests/fixtures/metafor_reference.json`. `opendv/analysis/multiverse_analysis.py` quantifies how much pooled estimates depend on harmonization choices.

## Configuration files and their validation

`opendv/validate_schema.py` validates every configuration file, and CI runs it on all of them: the four standard schemas, each dataset mapping (`schemas/*_mapping.yaml`: targets, `scales`, `value_labels`; unknown targets are warnings), the instrument registry (`schemas/instruments.yaml`) and the study designs (`schemas/study_designs.yaml`).

## Technologies Used
- YAML for schema and manifest representation
- Python (pandas, numpy, matplotlib, seaborn, pydantic) for transformation and analysis
- Optional [Ollama](https://ollama.com) for `opendv suggest` (extra `llm`), and `transformers` with `torch` for the generative model of the published benchmark (extra `transformers`)
- Optional `mcp` for the agent interface (extra `mcp`)
- Optional `streamlit` for the UI (extra `ui`)
- Unittest / pytest suite under `tests/`

## Example end-to-end flow
**Input**: `data/raw/study_catalog_example.csv`
```
python -m opendv.run_catalog_meta_analysis \
  --catalog data/raw/study_catalog_example.csv \
  --url-column dataset_url \
  --source-id-column study_name \
  --source-type-column source_type \
  --output-dir data/processed/catalog_meta_analysis
```
**Output**:
- `generated_sources_manifest.yaml` + `catalog_source_summary.csv`
- `standardized/<source_id>/*-standardized.csv` per ingested study
- `meta_view.csv` (mapping provenance)
- `analysis/meta_analysis_summary.csv`, `dv_overlap_matrix.csv`, `dv_presence_matrix.csv`, `dv_overlap_details.csv`, `study_vs_pool_standardized_deviation.csv`
- `analysis/*_llm_excluded.csv` sensitivity siblings when any LLM-deduced rows are present
