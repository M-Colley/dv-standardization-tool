# OpenDV corpus: 88 studies with open data

This folder analyses every study that the repository maps as one corpus. Only curated mapping files are used, and no column is mapped automatically. The results are described in [docs/opendv_corpus.md](../../docs/opendv_corpus.md).

| File | Content |
|---|---|
| `build_manifest.py` → `sources_manifest.yaml` | batch manifest of the 39 development and 49 held-out studies |
| `corrections.py` → `mappings/` | corrected copies of held-out mappings, each with the reason for the correction. The frozen files stay unchanged. |
| `studies.py` → `corpus_studies.csv` | one row per study: set, venue, year, DOI and venue group |
| `analysis/` | tables of `opendv analyze` (leave out `--no-plots` for the plots of every measure) |
| `relations/` | output of `construct_relations` for raw names, the shared schema and curated mappings |
| `multiverse/` | the pooled means under every combination of the analysis choices |
| `value.py` → `value/` | what the mapping adds: names per measure, shared measures, ambiguous names, growth of the schema, pooled values and a scale audit |
| `data_checks.txt` | the findings of `opendv check-data` for the corrected data. Each one was compared with the documentation of its study |
| `planted_errors.py` → `planted_errors.csv` | how many errors these checks find, measured with errors that the script plants in the corrected data |
| `heldout_sensitivity.py` → `heldout_sensitivity.json` | the two pre-registered tests with the corrected data, and with a stricter interval |
| `report.py` | writes the tables of the documentation from these files |

The folders `analyses/heldout/` and `analyses/heldout_2/` are pre-registered records. This folder only reads their manifests and mappings.

## Reproduce

[docs/reproducibility.md](../../docs/reproducibility.md) describes the data of the development studies. The held-out studies are downloaded with:

```bash
python -m opendv.analysis.confirmatory fetch --sources analyses/heldout/sources.yaml --data-dir data/raw/heldout
python -m opendv.analysis.confirmatory fetch --sources analyses/heldout_2/sources.yaml --data-dir data/raw/heldout_2
```

Then:

```bash
bash analyses/opendv_corpus/run.sh
```

The script runs every step in order. It takes about ten minutes on a desktop computer once the data sets are downloaded, and each batch worker needs about 4 GB of memory. A repeated run gives the same files, except for the time stamp `generated_at` in `analysis/analysis_results.json`.

`value.py` reads the Git history of the schema and of the mapping files, so it needs a Git checkout.
