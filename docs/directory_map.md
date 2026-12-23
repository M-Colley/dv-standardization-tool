# Repository Directory Map

This document outlines the folder structure and purpose of each key directory.

```
.github/                 → GitHub workflow & community templates
opendv/                  → The Python package (installed with `pip install .`)
    __init__.py          → Public API: standardize, run_batch, analyze, review_queue, score, load_plugins
    cli.py               → `opendv` command line
    plugins.py           → Entry-point plugins (opendv.sources, opendv.loaders, opendv.instruments)
    _paths.py            → Where schemas are found (package data, or schemas/ in a checkout)
    sources/             → Repository sources (OSF, GitHub, Zenodo, figshare, 4TU, Dataverse)
    analysis/            → Multi-study analysis, condition contrasts, measurement invariance (+ .R),
                           multiverse, LLM benchmarks, CHI figures
    ui/                  → Streamlit app (`opendv ui`), components and assets
scripts/, analyses/*.py  → Aliases of the pre-3.1 module paths (source checkouts only)
analyses/                → Committed results, each folder with its README and run script
    opendv_corpus/       → The 88 studies as one corpus: corrections, pooled values, relations
    heldout/, heldout_2/ → The two pre-registered tests (frozen)
    decision_mapping/, free_naming/, simulated_participants/
                         → Experiments with local language models
    mapping_agreement/   → Sheet and script to measure the agreement with a second person
    human_reference/     → Validation of the human reference values
    figures_chi/         → Figures
    output_*/            → Benchmark of the generative models and relations of the 39 development studies
data/
    raw/                 → Unprocessed CSVs and the example catalog file
    processed/           → Standardized datasets and batch outputs (gitignored)
docs/                    → Project documentation (this folder)
notebooks/               → Prototyping and testing notebooks
schemas/                 → Canonical schemas, instrument registry, study designs, dataset mappings
                           (installed as opendv.schemas)
tests/                   → Pytest suite
troubleshooting/         → Notes from the 2025 prototype (current help: docs/troubleshooting_index.md)
sources_manifest_example.yaml → Example batch manifest covering GitHub / OSF / 4TU / ACM
```

## Key CLI entrypoints

| script | role |
| --- | --- |
| `opendv/convert_dv.py` | Standardize a single dataset against the schema(s). |
| `opendv/run_batch_standardization.py` | Standardize many sources from a manifest; writes `meta_view.csv` and per-source standardized trees. |
| `opendv/run_catalog_meta_analysis.py` | End-to-end: CSV/Excel catalog → batch standardization → meta-analysis artifacts. |
| `opendv/analysis/multi_study_analysis.py` | Overlap / pooled-mean / random-effects meta-analysis on a folder of standardized files. |
| `opendv/validate_schema.py` | Schema sanity check. |
| `opendv/ui/app.py` | Streamlit entry point (single-file + catalog modes). |
