## OpenDV-HCI: A Toolkit for Reproducible Mapping and Reporting of Dependent Variables
**`Standardizing Outcome Measures in Empirical HCI Research Through Schema-Driven Conversion and Open Data Harmonization`**

<img src="standardization_flowchart.png" alt="Column standardization pipeline" width="750"/>

> This diagram outlines the full standardization and naming pipeline — from raw dataset upload and inference to column matching, canonicalization, and final export. It represents the conceptual framework guiding the core logic and schema design of the research inquiry.
---

## Overview
This repository accompanies the MSc research project titled *"Standardizing Reporting of Dependent Variables in HCI Research: A Naming Scheme and Conversion Tool for Open Data"* (Project Code: P09). The project addresses the pressing challenge of methodological fragmentation and inconsistent naming conventions of dependent variables (DVs) across empirical Human-Computer Interaction (HCI) research.  

Drawing on systematic evidence from [CHI](https://chi2025.acm.org/), [CHI PLAY](https://chiplay.acm.org/2025/), [AutoUI](https://www.auto-ui.org/25/), and other top-tier venues, the project proposes both a **flexible naming scheme** and a **conversion tool** to improve transparency, interoperability, and comparability across open HCI datasets.  

---

## Motivation & Problem Statement
While the HCI community has increasingly embraced open science practices, critical gaps remain in the standardization of outcome variable reporting. Studies frequently use inconsistent labels for conceptually similar constructs (e.g., `taskTime`, `completion_time`, `time_to_complete_task`), hindering:

- Cross-study synthesis and meta-analysis  
- Dataset reuse and integration  
- Empirical reproducibility  
- Compliance with [FAIR data principles](https://www.go-fair.org/fair-principles/)

Despite ongoing advocacy for open methods (Koelle et al., 2024; Goodman et al., 2022), raw data sharing and construct standardization remain underdeveloped in practice. This tool directly addresses those limitations by offering a practical, evidence-driven solution.

---

## Research Objectives
1. Conduct a structured literature review to assess DV reporting inconsistencies and transparency practices in empirical HCI.
2. Develop a DV naming scheme grounded in open science principles and informed by best practices across HCI, psychology, and reproducibility science.
3. Implement a Python-based conversion tool to map inconsistent DV labels to standardized terms.
4. Validate the tool using open datasets from leading conferences and repositories (e.g., [ROADS-CHI25](https://doi.org/10.1145/3640792.3675730)).
5. Advance interoperability and responsible research practices in line with SDG 12 (Responsible Consumption and Production).





## Capabilities

- Schema-driven conversion of raw DV columns into standardized formats
- Built-in sensor-stream canonicalization for common telemetry channels (eye-tracking, Arduino/device feeds)
- Built-in object-detection canonicalization for YOLO-style bounding-box exports
- Built-in metadata/process canonicalization for fields such as `Timestamp`, `Phase`, `Run`, and OSF/VR telemetry indices
- Per-dataset type classification (`results_table`, `questionnaire`, `sensor_stream`, `object_detection`, `process_log`) so the runner applies the right schema family instead of one global alias table
- YAML-based mapping logic for extensibility and transparency
- Run-level reporting for unknown aliases, blocked aliases, and mapping provenance
- Optional LLM-based inference for unresolved DV aliases after explicit mappings have already been checked
- Reproducible prototyping via Jupyter notebooks
- Optional lightweight UI layer for upload-to-export interaction
- Interactive Streamlit UI for single-file standardization and catalog-driven overlap/meta-analysis exploration
- Cross-study synthesis examples in Python and R for standardized multi-dataset analysis (`docs/multi_study_analysis_guide.md`)
- Cross-study relations between harmonized constructs, attributed to the harmonization step that made them estimable (`docs/cross_study_insights.md`)

## Using OpenDV for CHI and other SIGCHI papers

- **Vocabulary:** 206 DVs (schema 3.4) with unit, range, direction and instrument, covering the standard questionnaires and measures of SIGCHI venues: SUS, UMUX, NASA-TLX, UEQ, AttrakDiff, IPQ, SSQ, PXI, GEQ, IMI, UES, CSI, text entry, Fitts throughput and more ([schema reference](docs/schema_reference.md); `schemas/export/opendv_dvs.csv`).
- **Mapping a study:** [docs/sigchi_mapping_guide.md](docs/sigchi_mapping_guide.md) (template: `schemas/templates/study_mapping_template.yaml`). `opendv check-mapping <mapping.yaml>` checks a mapping before the batch runs.
- **Evidence:** one analysis of all 88 studies with open data that the repository maps (21 from SIGCHI conferences and journals), with curated mappings only ([docs/opendv_corpus.md](docs/opendv_corpus.md)). The 49 held-out studies were mapped without adding a DV to the schema.


---

## Easy Start (for total beginners)

If this is your first time using the project, follow these exact steps.

### 1) Install dependencies

The simplest path uses the requirements files:

```bash
python -m venv .venv
source .venv/bin/activate                  # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements-core.txt
```

Optional extras (still via the requirements files):
- `pip install -r requirements-core.txt -r requirements-llm.txt` for local LLM deduction
- `pip install -r requirements-core.txt -r requirements-ui.txt` for the Streamlit UI
- `pip install -r requirements.txt` for the full environment

**Or** install as a package from the project's `pyproject.toml`. This is
the preferred path on a fresh machine because it also wires the console
scripts (`opendv`, `opendv-standardize`, `opendv-batch`, `opendv-analyze`,
`opendv-review`) and ships the schemas inside the package:

```bash
pip install -e .                  # core only
pip install -e .[llm]             # + local-LLM alias deduction (transformers, pypdf, ...)
pip install -e .[ui]              # + Streamlit UI
pip install -e .[llm,ui,dev]      # everything, including pytest + ruff
```

**Exact versions.** `uv.lock` (with its pip export `requirements-lock.txt`) and `renv.lock` pin the Python and R environment that produced the committed results, and `docs/reproducibility.md` lists the model snapshots and the commands to rerun everything: `uv sync --frozen --all-extras`, or `pip install -r requirements-lock.txt`.

**Documentation site.** `pip install --group docs`, then `mkdocs serve` builds the pages in `docs/` with an API reference generated from the code.

### 2) Put your dataset somewhere simple

For example:

- `data/raw/my_study.csv` **or**
- `data/raw/my_study.xlsx`

### 3) (Recommended) Add your own small YAML alias file

This is the most beginner-friendly way to help the tool understand your study-specific column names.

Create a file like `data/raw/my_mapping.yaml`:

```yaml
# canonical DV id: aliases used in your dataset
task_completion_time:
  - taskTime
  - completion_time
  - time_to_finish

user_satisfaction:
  - sus_score
  - subjective_rating
  - ux_satisfaction
```

> Tip: Canonical IDs (left side) should come from the project schema in `schemas/standard_dv_mapping.yaml`; aliases (right side) are the names your dataset currently uses.

### 4) Run standardization

```bash
python -m opendv.convert_dv \
  --input data/raw/my_study.csv \
  --schema data/raw/my_mapping.yaml \
  --output data/processed/my_study-standardized.csv
```

What this does:
- applies your YAML aliases,
- keeps canonical OpenDV names from the standard schema as the default authority,
- writes a standardized output file.

### 5) Optional: also generate metadata + suggestions

```bash
python -m opendv.convert_dv \
  --input data/raw/my_study.csv \
  --schema data/raw/my_mapping.yaml \
  --output data/processed/my_study-standardized.csv \
  --with-metadata
```

This creates sidecar files to help you iterate:
- `*_metadata.json` (measurement metadata + review flags)
- `*_schema_suggestions.yaml` (unknown aliases you may want to add to your mapping)

### 6) How the local LLM is used

LLM-assisted alias deduction is integrated in **batch mode** (`opendv/run_batch_standardization.py`), but it is now a fallback rather than the first step.

Per dataset, the runner does this in order:
- classifies the dataset type,
- checks for an explicit repository mapping YAML (requested `mapping_path` first, then the nearest matching YAML),
- applies the relevant built-in schema family (`dv`, `sensor`, `detection`, `metadata`),
- maps question-text headers deterministically (`opendv/header_matching.py`): a header whose anchors or item number hide a known alias ("Mental Demand (0 = Low, 100 = High)"), and a block of adjacent headers that are the items of a registered questionnaire, matched one to one with the item wordings in `schemas/instruments.yaml` by multilingual sentence embeddings (`intfloat/multilingual-e5-small`, CPU); these rows have their own provenance (`header_match`), and `--no-header-matching` turns the step off,
- only then asks the local LLM about remaining eligible DV-style aliases.

The LLM is not used for blocked admin fields such as `UserID` or `ConditionID`, and it is also skipped for metadata/process columns and non-DV dataset types such as object-detection files.

**Plausibility check.** Before and after each LLM call, `opendv/llm_plausibility.py` applies the rules in `schemas/llm_plausibility_rules.yaml`:

- columns whose names mark them as demographics, identifiers, random seeds, timestamps, survey timings, coordinates, experimental conditions or rankings are never sent to the model;
- columns that are not at least 90% numeric are never sent;
- a suggestion is rejected when the observed values fit neither the canonical DV's range nor a standard response scale;
- a column holding only 0 and 1 (for example a recoded yes/no answer) is never accepted for a rating-scale DV.

Every rejection, with its reason, is written to `llm_rejected_suggestions.json` and listed in `llm_deductions.log`. Use `--no-llm-plausibility-check` only for ablation.

**Candidate retrieval.** The LLM chooses from a shortlist of candidate DVs. By default (`--llm-shortlist definition`), `opendv/dv_retrieval.py` builds it by TF-IDF similarity to each DV's definition (id, label, aliases, instruments, notes, cluster, unit). The earlier alias-string matching (`--llm-shortlist fuzzy`) missed the correct DV for most real columns. `--llm-shortlist dense` fuses TF-IDF with sentence embeddings (`BAAI/bge-small-en-v1.5`, downloaded on first use, runs on CPU): the correct DV is among 8 candidates for 97% of held-out real columns, against 83% for TF-IDF alone. It is not the default: end to end, the LLM chose the right DV less often from the fused list (41 vs. 52 of 101 columns, paired p = 0.11), because the extra candidates are near-synonyms that a small model confuses (`docs/research_agenda.md` §2.4).

**How good is the LLM fallback?** `opendv/analysis/evaluate_llm_mapping.py` replays the LLM step with each curated mapping hidden (leave-alias-out). With the local Gemma-4-E2B model and the plausibility check on, the rerun of 2026-11-04 on the 23 development studies (after a fix: earlier runs showed the model the held-out alias for a third of the items) finds:

- **Columns:** `definition` maps 41% of 255 DV columns correctly, and 31% of its accepted mappings are right (55% on the original 11 studies, 23% on the 12 added ones). The older fuzzy shortlist reached 22% precision on 11 studies.
- **Dense shortlists:** `dense_h` and `mixed_h` map 49% and 48% correctly (paired p = 0.009 and 0.008), but only on the original studies they were designed on. On the 12 added studies they are not better (63 and 62 vs. 57 of 155, p = 0.34 and 0.27), nor in a pre-registered confirmatory test on 168 DV columns of 7 new, non-automotive studies (53 and 56 vs. 55, [`docs/confirmatory_shortlist_results.md`](docs/confirmatory_shortlist_results.md)). `definition` stays the default.
- **Error patterns** on the added studies: misread item numbers (`sus0`–`sus9`, `TLX 2`–`TLX 6`), an abbreviation missing from the shortlist (`CIT`), and a scale chosen for its subscale or item columns.
- **Effect of the check:** non-DV columns mapped to a DV drop from 62% to 6% (blocklisted) and from 87% to 50% (curated non-DVs); 1 of 106 correct mappings is lost (a column whose sampled file holds only 1s).
- **Rerun of 2026-11-08** (schema 3.3 with `touch_offset`, road_bumps_touch curated, all branches combined): `definition` 105 of 258 DV columns (41%), `dense_h` 127 (paired p = 0.006) and `mixed_h` 122 (p = 0.008); on the 12 added studies 56, 63 and 61 of 156 (p = 0.27 for both). The conclusions above stand.
- **The 16 studies added on 2026-11-05:** the curated DV for 71 of 423 curated DV columns (17%; `analyses/output_llm_evaluation/added_2026_11_05/`). Qualtrics codes and semantic differentials defeat it.
- **Rerun of 2026-11-14** (FOV Snap-Turn's and Gaze Platformer's questionnaire columns locked as non-DVs): the DV counts repeat (105, 127 and 122 of 258; 71 of 423). The 76 locked columns are now asked about as curated non-DV columns, and with the check on the LLM still maps 74–75 of them to a DV (the VRNQ and PXI items to mental demand, eye-strain symptoms to the SSQ total). With `definition`, 271 of 408 curated non-DV columns end up mapped (196 of 332 before) and 21% of accepted DV mappings are right (25%).
- **In situ, after the audit of 2026-11-15:** of the 378 LLM-mapped columns the all-mappings analysis still pooled, 34 had the right DV (9.0%, Wilson [6.5, 12.3]; [`analyses/llm_mapping_audit/`](analyses/llm_mapping_audit/)); 276 had no schema DV at all. The fixes add the audit's curated columns to the benchmark: `definition` 110, `dense_h` 138 and `mixed_h` 130 of 301 DV columns (5, 11 and 8 of the 43 new ones, osf_cwd6h's perceived risk among them), 16–21% of accepted DV mappings right, 380–392 of 540 curated non-DV columns mapped to a DV; on the 16 added studies 71 of 423 as before, and 206 of the 217 newly locked columns mapped to a DV.
- **Conclusions, not columns:** with the LLM's answers in place of the curated mappings, the 39-study analysis recovers 10 of the 25 within-person relations found with curated mappings (13 of 16 before the audit added curated findings), but the shared schema alone recovers 14, and none of the 20 between-person relations (with 23 studies it recovered none of the within-person relations); relations both pool agree closely (see [Cross-study relations](#cross-study-relations)).

Treat LLM-deduced mappings as provisional. `multi_study_analysis.py --exclude-llm-deduced` writes the `*_llm_excluded` outputs without them; these are the primary results. The analysis reads the mapping of every standardized column from `meta_view.csv` and decides column by column, before the columns of a DV are combined:

- **Without LLM mappings** (`*_llm_excluded`), every LLM-mapped DV column is left out. A study's curated columns and the scores computed from its curated items stay, even when an LLM column has the same DV.
- **With all mappings**, a study's LLM-mapped columns of a DV are set aside when the study has a curated (study mapping, schema or header-match) column of that DV, and a curated column or score is kept before an LLM column. LLM columns therefore add studies to a pool but never replace a study's curated data. The columns set aside are listed in `llm_columns_set_aside.csv`. The `llm` level of the cross-study relations follows the same rule (see below).
- **Since the audit of 2026-11-15 no LLM-mapped column is pooled**, so the two analyses give the same tables (62 meta-analyzable DVs, 49 with k ≥ 3). The audit checked every LLM-mapped column the all-mappings analysis pooled against the studies' documentation and fixed the mappings; `analyses/llm_mapping_audit/inventory.py` lists any LLM column a new batch would pool (the rerun commands in [`docs/reproducibility.md`](docs/reproducibility.md) run it after the batch).

Until 2026-11-14 one LLM-mapped column marked its whole study × DV as LLM-deduced, so the primary results lost curated data whenever an LLM column shared its DV (see the changelog). Details and further results are in [`docs/research_agenda.md`](docs/research_agenda.md).

Use the provided manifest example as a template:

```bash
python -m opendv.run_batch_standardization \
  --manifest sources_manifest_example.yaml \
  --output-dir data/processed/batch_runs/latest \
  --snapshot-manifest
```

Or create your own **beginner local batch manifest** (example: `data/raw/my_sources_manifest.yaml`):

```yaml
sources:
  - source_id: my_local_study_folder
    source_type: local_path
    location: data/raw/my_batch_folder
    include_globs:
      - "**/*.csv"
      - "**/*.xlsx"
      - "**/*.xls"
      - "**/*.tsv"
    # Optional: skip files you do not want standardized
    exclude_globs:
      - "**/pilot/**"
    # Optional, per file (path relative to `location`, or a glob): which sheet,
    # which 0-based row holds the column names, rows below it that are not
    # records, pivoting a long table (one row per subscale) to one column per
    # subscale, columns to drop, and columns to rename (applied in this order).
    table_options:
      results.xlsx: {sheet: Results, header: 1}
      qualtrics_export.csv:
        skip_rows: [0, 1]            # question texts and import ids under the header
      workload_*.xlsx:
        pivot: {index: [participant, condition], columns: subscale, values: score}
      "**/ObservationsPerEvaluation.csv":
        drop_columns: [MentalLoad]   # columns that must not be read as data
      "**/trust_items.csv":
        rename: {item_1: trust_1}    # another file of this source also has item_1
    # Optional: read this source's .pkl/.pickle files. Off by default, because
    # unpickling runs code from the file; only for files you created yourself.
    # allow_pickle: true
```

Run it like this:

```bash
python -m opendv.run_batch_standardization \
  --manifest data/raw/my_sources_manifest.yaml \
  --output-dir data/processed/batch_runs/my_first_batch \
  --snapshot-manifest
```

You should then see:
- `data/processed/batch_runs/my_first_batch/meta_view.csv`
- `data/processed/batch_runs/my_first_batch/meta_view.json`
- `data/processed/batch_runs/my_first_batch/run_summary.json`
- `data/processed/batch_runs/my_first_batch/standardized/<source_id>/...`

To improve local LLM inference quality in practice:
- include a clear `README` in your source folder/repo (the tool reads it as context),
- keep meaningful column names,
- optionally include PDFs/manuscripts in the source root (or one level deep) for richer context extraction,
- optionally add `publication_doi`, `publication_pdf_url`, or `llm_context` to a manifest source entry when the paper metadata lives outside the dataset repository.

### 7) Running on a powerful machine (GPU recommended for LLM mode)

LLM-assisted alias deduction is the heaviest step in the pipeline:
the first source with unmapped columns triggers a download of the
preferred local model into `~/.cache/huggingface/hub/`
(Gemma-4-E4B is ~8 GB on disk). A CUDA-capable GPU is strongly
recommended for this step.

> **Windows note (updated 2026-06):** the Gemma-4 weight loader now
> loads and generates correctly on Windows with recent CUDA wheels
> (verified: `google/gemma-4-E4B-it` on torch 2.12+cu130, RTX 4090).
> Earlier toolchains could segfault during tensor materialization, so
> if you hit a hard crash on load, upgrade `torch`/CUDA first rather
> than assuming Windows is unsupported.

```bash
# 1. Clone and install (editable, with LLM extras)
git clone https://github.com/M-Colley/dv-standardization-tool
cd dv-standardization-tool
python -m venv .venv && source .venv/bin/activate
pip install -e .[llm]

# 2. Authenticate with HuggingFace (Gemma is gated — accept the
#    license once at https://huggingface.co/google/gemma-4-E4B-it)
huggingface-cli login

# 3. GPU sanity check
python -c "import torch; print('CUDA:', torch.cuda.is_available(), '| Device:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"

# 4. Run the batch with LLM enabled (default)
python -m opendv.run_batch_standardization \
  --manifest sources_manifest_no4tu.yaml \
  --output-dir batch_outputs/llm_run \
  --snapshot-manifest \
  --cache-dir batch_outputs/.cache
```

First-run notes:
- The model download happens lazily — the runner only loads a model
  when an unmapped column actually reaches the LLM step.
- LLM deduction is automatically skipped for `id` / `Timestamp` /
  YOLO bbox / other admin fields. See
  `opendv/run_batch_standardization.py:LLM_EXCLUDED_NORMALIZED_COLUMNS`.
- Override the model priority list per run:
  `--llm-models google/gemma-2-2b-it,google/gemma-4-E4B-it`
- For a deterministic schema-only run (no model download, no
  inference): `--disable-llm-deduction`.
- `--cache-dir` materializes upstream GitHub/OSF/web sources to disk
  so subsequent runs reuse the local copy instead of re-cloning.
- `--workers N` standardizes datasets in N worker processes (default:
  CPU count − 1, at most 8; `--workers 1` is fully sequential). Outputs
  are aggregated in file order, so they are identical to a sequential
  run. Datasets that need LLM deduction are handed back to the main
  process, which owns the model, and are processed in file order there.

### Catalog-driven URL workflow

If you already have a CSV/Excel sheet listing dataset URLs or local study folders, you can now run the full workflow from that table:
- deduplicate the URL/path column into unique sources,
- download or load each source,
- standardize the datasets,
- run cross-study meta-analysis,
- export DV overlap artifacts such as a presence matrix and pairwise overlap table.

Example:

```bash
python -m opendv.run_catalog_meta_analysis \
  --catalog data/raw/study_catalog_example.csv \
  --url-column dataset_url \
  --source-id-column study_name \
  --source-type-column source_type \
  --context-columns domain,task \
  --output-dir data/processed/catalog_meta_analysis
```

The repository now includes a starter catalog at `data/raw/study_catalog_example.csv` with GitHub, OSF, scoped GitHub tree, and 4TU examples.

Outputs include:
- `generated_sources_manifest.yaml`
- `catalog_source_summary.csv`
- batch standardization artifacts under `standardized/`
- `meta_view.csv` (per-(source_id, canonical_dv) mapping provenance used by meta-analysis)
- analysis files under `analysis/`, including `meta_analysis_summary.csv`, `study_vs_pool_standardized_deviation.csv`, `dv_overlap_matrix.csv`, `dv_presence_matrix.csv`, and `dv_overlap_details.csv`. When any LLM-deduced mappings are present, sensitivity copies are also written as `*_llm_excluded.csv`.

If you want deterministic behavior (no model downloads/inference), provide a repository mapping YAML in the source so the pipeline uses explicit aliases instead.


---

## Tool Description
The core functionality is a **conversion pipeline** for standardizing column names in `.csv` files using a YAML-based DV mapping schema. The tool allows researchers to rapidly harmonize datasets, reducing manual effort and promoting reproducibility.

```bash
python -m opendv.convert_dv \
  --input data/raw/sample.csv \
  --output data/processed/standardized.csv
```

Example schema (`schemas/standard_dv_mapping.yaml`):

```yaml
task_completion_time:
  - taskTime
  - completionTime
  - time_to_complete_task

user_satisfaction:
  - SUS
  - satisfaction_score
  - subjective_rating
```
> For practical workflows and applied examples, refer to [`docs/usage_workflows.md`](docs/usage_workflows.md).

---

## Batch standardization (manifest-driven)

You can now process multiple data sources (local folders, GitHub repositories or scoped tree URLs, OSF projects, and supported web dataset landing pages such as 4TU) with a single manifest and produce a consolidated meta-view.
The included `sources_manifest_example.yaml` is preconfigured for:
- `https://github.com/M-Colley/roads-chi25-data`
- `https://github.com/M-Colley/ehmi-optimization-chi25-data`

### Process overview

1. The runner validates the manifest and iterates through each source with a `tqdm` progress tracker.
2. For each source, supported datasets (`.csv`, `.tsv`, `.xls`, `.xlsx`, `.parquet`, `.sav`, `.dta`, `.json`, ...) are discovered and processed with a per-dataset progress tracker. MATLAB `.mat` (v4 to v7.2), `.txt` and `.dat` files are read only when a source's `include_globs` name them, since such files often hold raw signals or notes; the table options `variable`, `columns` and `dims` say which MATLAB variable becomes the table. Pickled files (`.pkl`, `.pickle`) are refused and listed under `refused_pickle_files` in `run_summary.json`: unpickling runs code from the file. `allow_pickle: true` on a source reads them, for files you created yourself only (see [docs/reproducibility.md](docs/reproducibility.md#pickled-data-files)).
3. Each dataset is classified into `results_table`, `questionnaire`, `sensor_stream`, `object_detection`, or `process_log`.
4. If a source/repository includes a mapping YAML, the runner first uses the requested `mapping_path` or the nearest matching mapping file for that dataset.
5. Built-in schema families are then applied as appropriate:
   - `schemas/standard_dv_mapping.yaml`
   - `schemas/standard_sensor_mapping.yaml`
   - `schemas/standard_detection_mapping.yaml`
   - `schemas/standard_metadata_mapping.yaml`
6. In `results_table` and `questionnaire` datasets, question-text headers are matched to aliases and questionnaire item wordings, and local LLM deduction is only used for the DV-style aliases still unmapped after that.
7. Outputs include standardized files, quality sidecars, an aggregated meta-view, `unknown_alias_summary.json`, `mapping_debug_summary.json`, and source-level availability statuses when a catalog URL is not publicly accessible (`not_available`, `login_required`, `access_restricted`, or `temporarily_unavailable` for 502/503/504 outages such as OSF maintenance windows).

Datasets are processed in parallel (`--workers`, see above); a run with `--workers 1` produces the same files.

### Reviewing mappings

LLM-deduced mappings are right only about six times in ten, so check them before relying on them:

```bash
opendv review queue --batch-dir data/processed/catalog_meta_analysis --output review_queue.csv
# fill in the decision / target / note columns, then
opendv review apply --decisions review_queue.csv --manifest sources_manifest_no4tu.yaml --reviewer "Your Name"
opendv review summary
```

The queue lists LLM-mapped columns first (they are used in the analysis), then header-matched columns (also used), suggestions the plausibility check rejected, unmapped survey columns and screened-out columns. Each row shows the observed n, mean, SD and range, the suggested DV's canonical range (`outside_range` flags values that cannot lie on it without rescaling) and the top retrieval candidates. Decisions are `accept`, `map` (to the DV in `target`), `non_dv` (written as `meta_<name>`, so the LLM never sees the column again) and `study_specific` (an outcome without a schema DV). They are written into the source's mapping YAML with a reviewer/date comment, keeping existing comments; a source without one gets `schemas/<source_id>_mapping.yaml`, registered in the manifest. Every decision is appended to `schemas/mapping_review_log.csv`, and `summary` reports the share of LLM mappings reviewers kept. After the next batch run, reviewed mappings are curated mappings and gold labels of `opendv/analysis/evaluate_llm_mapping.py`. The same workflow is the **Review Mappings** tab of the Streamlit UI.

### Python package, API and plugins

The code is the `opendv` package (`pip install .`; the schemas are installed inside it). The modules formerly under `scripts/` and `analyses/` are `opendv.<module>` and `opendv.analysis.<module>`; in a source checkout the old paths (`python -m scripts.run_batch_standardization`, `python analyses/multi_study_analysis.py`, `from scripts.x import y`) are aliases of the same modules and keep working.

```python
import opendv

opendv.run_batch("sources_manifest_no4tu.yaml", "out", workers=8)       # fetch + standardize
opendv.analyze("out/standardized", "results")                           # meta-analysis, contrasts, invariance, ...
queue = opendv.review_queue("out")                                       # columns needing a human decision
df = opendv.standardize("my_study.csv")                                  # one table -> canonical DV names
scored = opendv.score(df)                                                # questionnaire scores (SUS, TLX, ...)
```

Command line: `opendv standardize | batch | analyze | validate | review | ui | plugins` (`opendv <command> --help`).

**Plugins.** Another installed package can add source types, file formats and instruments through entry points, without forking OpenDV-HCI (`opendv/plugins.py`):

```toml
[project.entry-points."opendv.sources"]
my_archive = "my_plugin:materialize"      # materialize(source, target, refresh) -> (base_dir, version)

[project.entry-points."opendv.loaders"]
sav2 = "my_plugin:load_sav2"              # load(path) -> DataFrame, for *.sav2 files

[project.entry-points."opendv.instruments"]
my_scales = "my_plugin:REGISTRY_PATH"     # a YAML in the format of schemas/instruments.yaml
```

`opendv plugins` lists what is installed. A plugin that fails to load is logged and skipped.

### Research-data repositories

Besides local folders, GitHub, OSF and web landing pages, sources can come from data repositories, through their APIs:

| `source_type` | `location` |
|---|---|
| `zenodo_record` | `https://zenodo.org/records/<id>` or `10.5281/zenodo.<id>` |
| `figshare_article` | `https://figshare.com/articles/<type>/<slug>/<id>[/<version>]` or `10.6084/m9.figshare.<id>` |
| `fourtu_dataset` | `https://data.4tu.nl/datasets/<uuid>[/<version>]` or a legacy `.../articles/_/<id>` |
| `dataverse_dataset` | `https://<server>/dataset.xhtml?persistentId=doi:...` |

Only data, archive and mapping files are downloaded, and every file is checked against the size and checksum the repository publishes. Dataverse tables are fetched as originally uploaded, not as Dataverse's `.tab` conversion. The record version is recorded as the provenance id of each dataset. `max_file_mb` skips larger files. Missing or restricted records are reported as unavailable instead of failing the run. Other repositories can be added the same way (`opendv/sources/repositories.py`, `register_source_type`).

### Self-describing outputs

Every run also writes standard metadata (`opendv/fair_export.py`; skip it with `--no-fair-export`):
- **`standardized/<source>/datapackage.json`**: a [Frictionless Data Package](https://datapackage.org/) per source. Each column records its canonical DV, label, range, direction and unit, the raw column names it came from, how it was mapped (`schema`, `repo_mapping`, `llm_deduced`, `blocked`), any recoding of text labels or negative answer codes, and the composite an `__item_N` column belongs to. Validate with `frictionless validate standardized/<source>/datapackage.json`.
- **`ro-crate-metadata.json`**: an [RO-Crate](https://www.researchobject.org/ro-crate/) for the run, linking the sources (repository URL, publication DOI), the code version and git commit, the schema and plausibility-rule versions, the LLM model, and every output.

Add both to an existing run with `python -m opendv.fair_export <output dir> [--llm-model <id>] [--validate]`. `--output-format parquet` writes standardized tables as Parquet instead of each input's own format; the analysis reads either and gives identical results.

### Robustness analyses

- `opendv/analysis/multi_study_analysis.py` reports Hartung-Knapp-Sidik-Jonkman intervals (`hksj_ci95_low/high`) next to the Wald intervals; with the k = 2–3 studies typical here, Wald intervals are far too narrow. All meta-analytic estimators (DL, REML, Egger, trim-and-fill, HKSJ) are validated against R's `metafor` in `tests/test_meta_analysis_reference.py`.
- `opendv/analysis/measurement_invariance.py` tests whether shared scales measure the same thing in every study before their means are pooled: a one-factor multi-group CFA per scale (configural, metric, scalar) fitted with R's lavaan (MLR, participant-clustered unless a study has one observation per participant), with Chen's (2007) ΔCFI/ΔRMSEA/ΔSRMR rules. `meta_analysis_summary.csv` gets a `measurement_invariance` column (level reached and the studies tested). It needs `Rscript` with lavaan and jsonlite and is skipped otherwise (`--no-measurement-invariance` to turn it off). Of the seven scales testable in the 39 development studies, none reaches even configural invariance: SUS, both Van der Laan scales, perceived safety and both UEQ-S scales misfit at the configural level, and NASA-TLX cannot be fitted because one study's physical demand has no variance (NL2TAP, a desk task, rates it 0 throughout). With 23 studies Van der Laan *satisfying* reached metric and *usefulness* configural invariance; the AR pedestrian survey (1,174 answers) breaks both.
- `opendv/analysis/multiverse_analysis.py` re-runs the meta-analysis across every combination of 5 choices (32 specifications per DV) and writes specification curves:
  - LLM mappings included or excluded;
  - scale harmonization on or off;
  - observation- or participant-level n;
  - DL or REML;
  - Wald or HKSJ intervals.

### Instruments

`schemas/instruments.yaml` records how standard questionnaires are scored (items, reverse keys, response codings, scoring rule, citation): SUS, raw NASA-TLX (on 0–100 whatever the subscales' coding), Van der Laan acceptance, the four-item perceived-safety scale, UEQ-S, SSQ and Körber's TiA. Scores are computed from it whenever all items of a scale are present; a new questionnaire needs only a YAML entry. See `docs/schema_design.md`.

Items may carry their `wording`, which header matching uses. After standardization, a **keying check** (`opendv.instruments.keying_check`) looks at the items of each registered scale in a table (at least 3 items and 20 complete rows): an item whose loading on the first principal component of the item correlations runs against its registered key (key × loading ≤ −0.3) is reported in `-quality.json` and `run_summary.json` (`instrument_keying_warnings`), like R's `psych::check.keys`. It found the reversed NASA-TLX performance item of Running into Traffic (loading −0.59, n = 288) before that was fixed by hand. It is a warning, never a correction: in small samples a real anomaly can trigger it, and a reversed item can go unnoticed.

### Condition contrasts

Study means alone cannot say what a manipulation did. `schemas/study_designs.yaml` declares, per study, the participant column and the manipulated factors, and maps their levels onto canonical independent variables such as `ehmi_presence` (absent / present). `opendv/analysis/contrast_meta_analysis.py`, run by `multi_study_analysis.py`, then:
- computes each condition's effect against its reference on participant means: Hedges' g between subjects, and the standardized mean change (metafor `SMCRPH`) within subjects, on the same d metric;
- combines the dependent contrasts of a study into their mean, with its variance under a correlation `rho` = 0.5 (0.2 and 0.8 as sensitivity; the GLS combination, used until 2026-11-06, is reported as `estimate_gls`), and pools studies that share a canonical factor;
- writes `contrast_effects.csv`, `contrast_study_effects.csv` and `contrast_meta_analysis.csv` (plus an `_llm_excluded` variant).

All 39 development studies declare their participant columns, and 24 declare factors: 14 of the first 23 (the ROADS and Psych-Conflict condition codes are taken from the studies' own analysis scripts) and 10 of the 16 added on 2026-11-05, whose condition columns and level codes were checked against the data and the READMEs, codebooks or papers. The other six keep their conditions only as wide columns (one column per condition and measure: eHMI on the car body, driving style, the AR pedestrian and eHMI crowd surveys, reflexion mapping, music tempo), and a factor reads a row's level from a column; visual fidelity's NASA-TLX sheet is long and declared, its SDLP sheet is wide. A factor can leave rows out (`exclude`: short videos' pre-break blocks, the hard-braking event in which gap and braking were not crossed) and can read a group from the participant id when only a file without measures records it (NL2TAP's experts and non-experts).

Two canonical factors were added, each tagged only where a study's README, script or paper states the direction: `task_demand` (more vehicles requesting remote help at once in ROADS, two speech streams at once instead of one after the other, four difficulty variables of the NASA-TLX response-format study, NL2TAP's scenario complexity) and `situation_criticality` (a smaller merging gap or harder braking of the merging vehicle; an automated vehicle that does not yield to a pedestrian). Eleven contrasts are now shared by two or three studies (Wald 95% CI; at k = 2 the pool is fixed-effect and HKSJ is very wide):
- **eHMI vs. none** (2 studies): mental demand −0.54 SD [−0.73, −0.35]; perceived safety +1.05 [0.75, 1.36], possible since perceived safety is scored from its four items.
- **Higher vs. lowest task demand** (3 studies: ROADS, concurrent speech, response formats; NL2TAP rated the TLX once per participant and adds no TLX contrast): every NASA-TLX measure rises, from +0.54 SD (physical demand, [0.29, 0.79]) to +0.97 (TLX total, [0.41, 1.53]); mental demand +0.72 [0.14, 1.29], performance +0.59 [0.16, 1.03]. How much depends on the manipulation (I² 62–92%, every HKSJ interval reaches 0): the TLX total rises by 1.31 SD with concurrent speech, 1.16 with more requests and 0.52 with the response-format study's difficulty variables.
- **More vs. least critical encounter** (2 studies): trust falls, −0.75 [−1.03, −0.47] (I² = 32%). Perceived risk has no common effect (I² = 96%): a smaller gap or harder braking raises drivers' perceived risk by 1.24 SD, a non-yielding vehicle leaves pedestrians' unchanged (−0.06).

None of these rests on an LLM-mapped column, so the `_llm_excluded` table is the same. The GLS combination was dropped because the new tags showed it misbehaving: with correlated contrasts of unequal precision (SMCRPH variances grow with the effect) it gives negative weights, and it put the response-format study's effect on the TLX total at −0.14, below five of its six demand contrasts (+0.19 to +1.40), and drivers' perceived risk at +0.19, below all four of theirs (+0.34 to +2.30). The eHMI estimates were −0.51 and +1.02 with it.

The study-vs-pool deviations pooled per schema cluster (`subgroup_meta_analysis.csv`) combine a study's effects in a cluster the same way since then, with the GLS pool kept as `pooled_g_gls`. There GLS failed more often: a one-group g's variance grows with g², and 17 of the 63 study × cluster combinations with more than one effect fell outside the range of their own effects (tactile SA display's safety and trust deviations of −1.87 and +8.51 combined to −2.67; 4 of 63 with the participant counts below).

Since 2026-11-07 the deviations count a study's participants as `n` (for the grand mean, the pooled SD and `var_g`), and the cluster pool is random-effects (DL, HKSJ, prediction interval) like the other pools, with the fixed-effect pool kept as `fixed_effect_g`. Before, `n` was the row count and the pool fixed-effect, so Road Bumps (16 participants, 70,000–216,000 rows per DV, all seven DVs LLM-mapped) set the grand mean of its DVs, had SEs around 0.004 and carried about 90% of the weight in `behavioral_interaction` and `safety_trust`. Now no study carries more than 20% of a cluster's weight, and no cluster's HKSJ interval excludes 0 (Wald 95% CI, fixed-effect with rows → random-effects with participants):

| cluster | studies | before | after | HKSJ | I² |
|---|---|---|---|---|---|
| `affective_emotion` | 5 | −0.10 [−0.15, −0.04] | +0.11 [−0.81, 1.03] | [−1.33, 1.55] | 97% |
| `behavioral_interaction` | 14 | −0.11 [−0.12, −0.10] | −0.02 [−0.59, 0.54] | [−1.04, 0.99] | 98% |
| `cognitive_load` | 28 | −0.06 [−0.08, −0.04] | +0.08 [−0.14, 0.30] | [−0.27, 0.42] | 97% |
| `performance` | 15 | +0.04 [0.03, 0.05] | −0.05 [−0.34, 0.23] | [−0.39, 0.28] | 90% |
| `physiological_biometric` | 6 | +0.11 [0.04, 0.17] | +0.40 [0.01, 0.79] | [−0.11, 0.91] | 90% |
| `safety_trust` | 24 | −0.44 [−0.45, −0.44] | +0.08 [−0.07, 0.24] | [−0.18, 0.35] | 93% |
| `ux_satisfaction` | 27 | +0.00 [−0.004, 0.005] | −0.01 [−0.18, 0.16] | [−0.27, 0.25] | 94% |

The table is the run of 2026-11-07. In the rerun of 2026-11-08 (all branches combined; road_bumps_touch, ARTV ornaments and tactile SA display lost their LLM-mapped DVs, so clusters have one to three studies fewer) the random-effects pools moved by at most 0.16 (`behavioral_interaction` now +0.14 over 11 studies, `cognitive_load` +0.14, `safety_trust` +0.13). `physiological_biometric`'s Wald interval now includes 0 (+0.36 [−0.06, 0.77], five studies), no HKSJ interval excludes 0, and the largest weight is 23% (FOV snap-turn in `physiological_biometric`). Since 2026-11-14 a study's LLM-mapped columns are set aside where it has a curated column of the same DV. That moves `performance` from −0.11 to −0.01 (curated task times of myocontrol and task success of in-car VR gain replace LLM-mapped columns), `safety_trust` from +0.13 to +0.12, `cognitive_load` to +0.12 and `physiological_biometric` from +0.36 to +0.37 (Wald [−0.07, 0.82]); still no HKSJ interval excludes 0. Locking FOV Snap-Turn's and Gaze Platformer's questionnaire items later that day (their LLM mappings read VRNQ, PXI, IMI and eye-strain items as NASA-TLX, trust, sickness and crossing DVs) takes both studies out of every cluster where they had only LLM-mapped DVs, and concurrent speech out of `behavioral_interaction` (its LLM-mapped `gaze_on_road` is no longer pooled): `behavioral_interaction` goes from +0.14 over 11 studies to −0.05 over 8, `physiological_biometric` from +0.37 to +0.22 over 4 (Wald [−0.18, 0.61]; FOV Snap-Turn's curated sickness scores now carry 29% of its weight), `cognitive_load` to +0.11, `performance` to −0.03, `safety_trust` to +0.13 and `ux_satisfaction` from −0.04 to −0.01. No HKSJ interval excludes 0. The audit of 2026-11-15 took every LLM-mapped column out of the pools and added curated TiA, SART, perceived-safety and STS-AD items: `safety_trust` rises to +0.29 over 15 studies (Wald [0.04, 0.54], HKSJ [−0.09, 0.67]), `behavioral_interaction` keeps two studies (−0.34), `performance` 8 (−0.04), `ux_satisfaction` 16 (+0.07), `affective_emotion` 4 (+0.19); still no HKSJ interval excludes 0. The fixes later that day (osf_cwd6h's perceived risk, with its drive logs' participants, and columns on scales narrower than their DV's) move `safety_trust` to +0.28 over 16 studies (Wald [0.04, 0.53], HKSJ [−0.07, 0.64]), `affective_emotion` to +0.04 (Scrolling in the Deep's valence now on 1–9) and `cognitive_load` to +0.12; still no HKSJ interval excludes 0. `subgroup_meta_analysis.csv` holds the current values.

Both changes are needed. Random effects alone, on the row-count deviations, put `behavioral_interaction` at +1.13 and `safety_trust` at +0.68, because those deviations are measured from a grand mean that sat on Road Bumps. Participants alone, pooled with fixed effects, hand the weight to the largest surveys (eHMI crowd survey and AR pedestrian survey, 44–54% in `cognitive_load`, `safety_trust` and `ux_satisfaction`). With participant weights a study with many rows and a small SD no longer sets the pooled SD, so the extreme deviations shrink (NL2TAP's interaction events +9.24 → +0.52, tactile SA display's headway +8.51 → +1.87). A pooled deviation says where the typical study of a cluster sits relative to the participant-weighted grand mean of each DV (positive = better), and an I² of 90–98% says the studies do not share a location: read these as descriptions of spread, not as cluster effects.

### Cross-study relations

Because no shared scale supports pooling means, `opendv/analysis/construct_relations.py` pools what harmonized open data can support: correlations between constructs, which no linear rescaling changes. It computes them per study between persons (participant means) and within persons (repeated-measures r, Bakdash & Marusich 2017), pools them on Fisher's z (REML, HKSJ, prediction interval, Benjamini-Hochberg q), and traces every column to the step that mapped it: identical raw names, the shared schema, a curated study mapping, or the local LLM. In the 39 development studies (exploratory; the finding rule was fixed after a first look at the first 23):

- **What each step makes estimable.** Pooling by identical column names now reaches 17 pairs in three or more studies and the shared schema 21. All the schema's, and 14 of the names level's, are NASA-TLX subscale pairs that several added studies name by the subscale's own words; the other three are SART subscale pairs whose items one lab names alike. No pair of *different* constructs reaches three studies without the curated mappings; with them there are 28 between and 19 within persons (12 and 2 before the audit of 2026-11-15 curated the TiA, SART, perceived-safety and STS-AD items of three studies). The LLM fallback adds none since the audit (53 and 19 before).
- **Relations no single study shows.** Between persons, higher mental demand goes with lower SUS usability in all four studies that measured both (r = −0.42, HKSJ [−0.51, −0.31], I² = 0%, prediction interval [−0.66, −0.09]); frustration, effort, temporal demand and the TLX total do the same in three. Within persons, higher mental demand goes with lower perceived safety in the seven studies that measured both repeatedly (r = −0.38, q = .009; four before the audit curated the perceived-safety items of three more) and with lower TiA trust in three studies of one lab (r = −0.35, q = .009). TiA trust × perceived safety (r = 0.69 between, 0.62 within persons after the audit) is no finding since one study's web participants were scored on 2026-11-16 (0.56 [−0.05, 0.87] and 0.57 [0.05, 0.84]). The NASA-TLX subscales covary within persons in eight studies and now between persons over 10–12, with *performance* the weakest link.
- **What the LLM adds, and its cost.** Since the audit of 2026-11-15, nothing that is pooled: the `llm` level equals the curated one. Before, the LLM reached 36 studies instead of 31, and its extra cross-construct findings rested on wrong mappings: TiA understanding items and a ride-relaxation rating read as trust in automation (perceived safety × TiA trust, mental demand × TiA trust; on correctly scored subscales the second is a curated finding, the first not), an undocumented item read as trust (trust × UEQ-S hedonic quality, gone), and a driving-style rating, a usability item and a motion-sickness maximum read as STS-AD trust (mental demand × STS-AD trust, gone). On the 16 added studies the LLM gives the curated DV for 17% of the curated columns (36% on the first 23).
- **The LLM does not replace curation.** `--llm-replay-items` runs the analysis with the LLM's leave-alias-out answers in place of the curated mappings. It recovers 10 of the 25 within-person findings, but the shared schema alone recovers 14 of them; of the 20 between-person findings it recovers none, nor any of the usability–workload relations. It compares conclusions, not single columns.

Method and results: [`docs/cross_study_insights.md`](docs/cross_study_insights.md).

### Extending the batch runner

- **New dataset type**: add a profile to `schemas/dataset_type_profiles.yaml`. Its `schema` field selects the alias family; a YAML file that is not built in is loaded from `schemas/` on first use. The optional `llm_deduction` and `item_composition` switches default to on for profiles that use `standard_dv_mapping.yaml` and off otherwise.
- **New source type**: register a materializer that fetches files into the cache directory and returns `(base_dir, provenance_id)`. Archive extraction and include/exclude matching are shared by all source types, and manifest validation accepts the new `source_type` automatically:

  ```python
  from opendv.run_batch_standardization import register_source_type

  @register_source_type("zenodo_record")
  def materialize_zenodo(source, target, refresh_remote_cache):
      ...  # download files for source["location"] into target
      return target, record_id
  ```
- **Negative answer codes**: LimeSurvey exports negative scale points as `neg1`, `neg2`, …; in questionnaire/results tables these are recoded to −1, −2, … (counted in `-quality.json` as `negative_answer_codes_recoded`). Before this, numeric coercion silently dropped every negative answer.
- **Survey answer codes**: array sub-questions (`Q[SQ001]`, `Q_sq001`) whose answers are all LimeSurvey answer codes (`A1`, `A01`, …) become their numbers, and yes/no columns (`Y`/`N`, `Yes`/`No`, `Ja`/`Nein`) and `True`/`False` columns become 1/0 (`survey_answer_codes_recoded` in `-quality.json`). Without this, such items were screened out as non-numeric before the LLM.
- **Decimal commas**: a semicolon- or tab-separated file whose numbers use decimal commas (`24,825`, common in German or French spreadsheet exports) is read with `decimal=","`. The loader decides per file, and only when the sample has decimal-comma numbers and no decimal-point ones. Before this, numeric coercion kept only the integer-valued cells of such columns, so summaries came from a biased subset (in one VR study, 259 of 8,640 trial times, mostly 30 s timeouts).
- **Text-labelled responses**: if a dataset stores Likert answers as labels ("Rather agree"), declare the codes once in its mapping YAML under `value_labels:` (columns + label → number; see `schemas/psych_conflict_handling_mapping.yaml`). Cells are recoded before standardization; labels that are not declared become missing and are counted in the dataset's `-quality.json` (`value_labels_applied`). Without this, such a dataset contributes no numeric DV.
- **Rows that are not records**: a Qualtrics export has two rows under its header, the question texts and the import ids (`{"ImportId":"QID7_TEXT"}`). Read as data, they become a participant and a condition level, and every item column holds text, so the analysis (which reads only numeric columns) drops it. Skip them in the manifest with the `skip_rows` table option (0-based rows counted from the row below the header; spreadsheets and delimited text; see `artv_ornaments_2025` in `sources_manifest_no4tu.yaml`). They are skipped while the file is parsed, so the columns are typed from the answers alone. A listed row the file lacks stops the run.
- **Missing-value codes**: if a dataset stores "no answer" as a number (98, 99, −99), declare it in its mapping YAML under `missing_values:` (`columns:` a list or `"*"`, `values:`, `reason:`; see `schemas/fido2_auth_chi23_mapping.yaml`). These cells become missing before anything else is recoded, and are counted in `-quality.json` (`missing_value_codes`). Without this, a 99 inside a 1–5 SUS item is summarized as an answer.
- **Units**: if a dataset records a time DV in another unit than the schema states (milliseconds where `crossing_initiation_time` is in seconds), declare it under `unit_conversions:` (`columns:`, `from:`, `to:`, `reason:`; any time unit pandas knows, e.g. `ms`, `s`, `min`; see `schemas/ehmi_state_intent_mtap24_mapping.yaml`). The values are converted before they are summarized and listed in `-quality.json` (`unit_conversions`).
- **Scales**: the analysis rescales a DV only when its values leave the DV's range, so a narrower recording scale that fits inside it (NASA-TLX subscales stored 0–10 where the schema uses 0–20) must be declared under `scale_conversions:` (`columns:`, `from: [min, max]`, `to: [min, max]`, `reason:`; see `schemas/woz_adaptation_ijhcs24_mapping.yaml`). The mapping is linear and listed in `-quality.json` (`scale_conversions`).
- **Same raw column names, different meanings**: a mapping file applies one target per column name to every file of its source. If two files of a source reuse names for different measures (NL2TAP's `sus_responses.csv` and `toast_responses.csv` both have `item_1`..), rename one file's columns in the manifest with the `rename` table option and map the new names (see `nl2tap_filter_2026` in `sources_manifest_no4tu.yaml`):

  ```yaml
  table_options:
    "**/toast_responses.csv":
      rename: {item_1: toast_1, item_2: toast_2}   # then `toast_1: trust_rating` in the mapping
  ```

  The renaming happens when the file is read, after `pivot` and `drop_columns`; the output, `meta_view.csv` and the data package carry the new names. A name in `rename` that the file lacks, or a rename that would duplicate a column, stops the run.
- **Excluded rows**: if a trial-level file keeps rows its authors left out of their analysis and flags them in a column (outlier, practice trials), declare the filter under `exclude_rows:` (`column:`, `values:`, `reason:`, the reason being required; see `schemas/handsize_touch_mobilehci19_mapping.yaml`). Those rows are dropped before anything else, on the values as read (`true` also matches the text `TRUE`/`True`). `-quality.json` (`rows_excluded`) and the data package (`opendv:rowsExcluded`) record the rows before and dropped, per block. Without this, the flagged trials were pooled with the rest.
- **Item-level DVs**: name item DVs `<construct id>_item_NN` (e.g. `perceived_safety_item_01`) or declare `subitem_of: <construct id>` in the schema entry. The causal analysis then drops the items whenever their construct is present, so item → scale edges cannot appear in the DAG.

```bash
python -m opendv.run_batch_standardization \
  --manifest sources_manifest_example.yaml \
  --output-dir data/processed/batch_runs/latest \
  --snapshot-manifest
```


### OSF sources

The batch runner supports public OSF projects directly via `source_type: osf_project`.
This is useful for datasets that do not provide a repository-local mapping YAML (for example `https://osf.io/cwd6h/overview`).
OSF sources can include raw tabular files directly, or archives such as `.zip` files containing tabular data in nested subfolders. The runner extracts supported archives recursively and then classifies each discovered dataset before mapping.

For OSF sources, local LLM alias deduction is enabled by default unless you pass `--disable-llm-deduction`, but the same fallback rule still applies: mapping YAML first, built-in schemas second, LLM last.

```yaml
sources:
  - source_id: osf_cwd6h
    source_type: osf_project
    location: https://osf.io/cwd6h/overview
    include_globs: ["**/*.csv", "**/*.tsv", "**/*.xlsx", "**/*.xls"]
    use_llm_deduction: true
    llm_models:
      - google/gemma-4-E4B-it
      - google/gemma-4-E2B-it
      - meta-llama/Llama-3.2-3B-Instruct
```

Run it with caching:

```bash
python -m opendv.run_batch_standardization \
  --manifest sources_manifest_osf_example.yaml \
  --output-dir data/processed/batch_runs/osf_cwd6h \
  --cache-dir data/processed/batch_runs/.cache/sources
```

Deterministic mode (no LLM deduction):

```bash
python -m opendv.run_batch_standardization \
  --manifest sources_manifest_osf_example.yaml \
  --output-dir data/processed/batch_runs/osf_cwd6h_deterministic \
  --disable-llm-deduction
```
Outputs include:
- `meta_view.csv` and `meta_view.json` (cross-source harmonized summary backbone)
- per-source standardized files under `standardized/<source_id>/`
- per-dataset quality sidecars (`*-quality.json`)
- run-level unknown-alias aggregation (`unknown_alias_summary.json`)
- run-level condensed mapping debug summary (`mapping_debug_summary.json`)
- run-level provenance/status log (`run_summary.json`)



---
## Methodology
This project followed a structured literature review methodology. Key steps included:

* Review of 300+ papers across CHI (2015-2025), CHI PLAY, AutoUI, and IMWUT, etc. — using PRISMA principles.
* Thematic coding of DV terminology, transparency practices, and naming patterns.
* Development of schema based on recurring inconsistencies in the literature (cf. Aeschbach et al., 2021; Putze et al., 2022).
* Evaluation through a pilot case study using the ROADS dataset (Colley et al., 2024).

> The literature review underpinning this tool was conducted using **Sysrev** ([https://sysrev.com](https://sysrev.com)), a collaborative web-based platform designed for systematic evidence synthesis. Sysrev was selected for its ability to support structured review workflows, including multi-level screening, custom tag definitions, and collaborative annotation. A bespoke review protocol was implemented to identify empirical HCI papers reporting dependent variables, with a focus on CHI, CHI PLAY, AutoUI, and related venues between 2017 and 2024. Custom tagging schemes were developed to encode variable names, study domains, and transparency indicators. This approach enabled rigorous extraction and cross-referencing of DV naming inconsistencies, which directly informed the construction of the canonical naming schema embedded in this tool. The use of Sysrev also ensured traceability of decisions, reproducibility of screening logic, and exportability of encoded metadata into structured formats for further analysis.

---

## Future Work
* Extend the mapping schema to cover qualitative and mixed-method dependent variables, accounting for construct diversity in mixed designs.
* Investigate interoperability with semantic frameworks and metadata standards (e.g., CEDAR, BioPortal) to facilitate alignment with existing ontology-driven research infrastructures.
* Deepen the existing LLM-assisted alias deduction with confidence scoring, retrieval-augmented suggestion from past mappings, and context-aware dataset labeling.
* Pilot the tool across a broader range of HCI datasets and venues, and refine it into a reusable, community-adoptable research artifact supporting long-term reproducibility and responsible data practices.

Already delivered (formerly listed here): fuzzy column matching via `rapidfuzz` (`opendv/convert_dv.py`), a Streamlit upload-to-export UI (`opendv/ui/app.py`), local-LLM alias deduction as a batch fallback (`opendv/llm_utils.py`), and pre/post-standardization visual analytics (`opendv/visual_helpers.py`, `notebooks/visual_validation.ipynb`).
---

## References

*The following represent a selected subset of key academic references that informed the design rationale, methodological approach, and conceptual framing of this project. While not exhaustive, these citations reflect foundational contributions to discussions on reproducibility, open science, and metadata standardization in empirical HCI research:*

* **Ebel, P., Bazilinskyy, P., Colley, M., Goodridge, C. M., Hock, P., Janssen, C. P., Sandhaus, H., Srinivasan, A. R., & Wintersberger, P. (2024).** *Changing Lanes Toward Open Science: Openness and Transparency in Automotive User Research*. In *Proceedings of the 16th International Conference on Automotive User Interfaces and Interactive Vehicular Applications (AutomotiveUI ’24)*. ACM. [https://doi.org/10.1145/3640792.3675730](https://doi.org/10.1145/3640792.3675730)

* **Wilkinson, M. D., Dumontier, M., Aalbersberg, I. J., et al. (2016).** The FAIR Guiding Principles for scientific data management and stewardship. *Scientific Data*, 3, 160018. [https://doi.org/10.1038/sdata.2016.18](https://doi.org/10.1038/sdata.2016.18)

---

## Citation
If you use this repository or the accompanying tool, please cite:


#### BibTeX


## Contact Details







## Repository Structure & Rationale
This repository functions as a testbed to evaluate the viability of a canonical naming scheme for dependent variables (DVs) in HCI research and to empirically ground the hypothesis that harmonizing DV nomenclature can significantly enhance dataset interoperability, reuse, and reproducibility. Each folder and script within the repository was carefully aligned with dissertation components to ensure traceability across research stages. The `schemas/` directory houses the naming scheme that operationalizes the standardization logic. The `opendv/` package contains the tool's implementation (`scripts/` and `analyses/` keep aliases of the old module paths), demonstrating how real datasets can be mapped using this schema. The notebooks/ directory supports schema ideation (schema_builder.ipynb), validation testing (prototype_notebook.ipynb), visual exploration (visual_validation.ipynb), and forward-looking LLM prototyping (llm_inference_prototype.ipynb). Raw input data and standardized outputs are stored respectively in `data/raw/` and `data/processed/`, thereby offering before/after evidence for tool performance and transformation fidelity. Additional design rationale, transparency strategies, and schema expansion plans are documented in `docs/`, reinforcing the project’s alignment with open science principles. Altogether, the repository serves not only as a demonstration artifact but also as an empirical anchor for validating the dissertation’s core research claims.

```bash
dv-standardization-tool/
├── data/
│   ├── raw/                      # Original datasets + starter catalog
│   │   └── study_catalog_example.csv
│   └── processed/                # Standardized outputs (gitignored)
│
├── schemas/
│   ├── standard_dv_mapping.yaml         # Canonical DV naming scheme
│   ├── standard_sensor_mapping.yaml     # Sensor/telemetry canonicalization
│   ├── standard_detection_mapping.yaml  # YOLO-style detection fields
│   ├── standard_metadata_mapping.yaml   # Metadata / process columns
│   ├── schema_meta.yaml                 # Schema metadata (versioning, authorship)
│   ├── schema_validation_rules.yaml     # Optional constraint rules
│   ├── example_alias_submissions.yaml   # Sample community submissions
│   └── schema_changelog.yaml            # Manual schema evolution tracking
│
├── opendv/                          # The Python package (pip install .)
│   ├── __init__.py                   # Public API: standardize, run_batch, analyze, review_queue, score
│   ├── cli.py                        # `opendv` command (standardize/batch/analyze/validate/review/ui/plugins)
│   ├── run_batch_standardization.py  # Manifest-driven batch runner
│   ├── convert_dv.py                 # Single-file standardization
│   ├── instruments.py                # Instrument registry scoring
│   ├── mapping_review.py             # Human review of mappings
│   ├── fair_export.py                # Data packages and RO-Crate
│   ├── plugins.py                    # Entry-point plugins (sources, loaders, instruments)
│   ├── sources/                      # OSF, GitHub, Zenodo, figshare, 4TU, Dataverse
│   ├── analysis/                     # Multi-study analysis, contrasts, invariance, multiverse, figures
│   └── ui/                           # Streamlit app, components and assets (`opendv ui`)
│
├── scripts/, analyses/*.py, ui/app.py  # Aliases of the old paths (source checkouts only)
├── analyses/output_*/, analyses/figures_chi/  # Committed analysis outputs and figures
│
├── tests/                       # Pytest suite covering pipeline + analyses
│
├── .github/
│   └── ISSUE_TEMPLATE/
│       └── contribution-suggestion.md
│   └── PULL_REQUEST_TEMPLATE.md
│
├── docs/
│   ├── overview.md
│   ├── architecture.md
│   ├── usage_workflows.md
│   ├── multi_study_analysis_guide.md
│   ├── schema_design.md
│   ├── dataset_guidelines.md
│   ├── future_plans.md
│   ├── directory_map.md
│   ├── troubleshooting_index.md
│   └── changelog.md
│
├── troubleshooting/
│   ├── known_issues.md
│   ├── schema_mismatches.md
│   ├── notebook_dependency_notes.md
│   ├── llm_prompt_failures.md
│   ├── trace_convert_dv.txt
│   ├── notebook_kernel_error.txt
│   └── broken_schema_preview_example.png
│
├── sources_manifest_example.yaml   # Example batch manifest
├── LICENSE
├── .gitignore
├── README.md
├── requirements-core.txt
├── requirements-llm.txt
├── requirements-ui.txt
└── requirements.txt
```
