# Batch runner reference

`opendv batch` fetches the sources of a manifest, maps their columns and writes standardized tables with the provenance of every column. This page lists the manifest fields, the order in which a column is mapped, the declarations of a study mapping, and the outputs. The [mapping guide](sigchi_mapping_guide.md) shows how to map one study step by step.

```bash
opendv batch --manifest studies.yaml --output-dir out
```

The [README](https://github.com/M-Colley/dv-standardization-tool#use) has a small manifest to start with. `--cache-dir` sets the folder of the downloads, which several runs can share.

## Manifest

```yaml
sources:
  - source_id: my_study                 # lower_snake_case, unique
    source_type: local_path
    location: data/raw/my_study
    include_globs: ["**/*.csv", "**/*.xlsx"]
    exclude_globs: ["**/pilot/**"]      # optional
    mapping_path: my_study_mapping.yaml
    publication_doi: 10.1145/xxxxxxx.xxxxxxx
    license: CC-BY-4.0
    table_options:                      # optional, per file (path relative to location, or a glob)
      results.xlsx: {sheet: Results, header: 1}
      qualtrics_export.csv: {skip_rows: [0, 1]}
      workload_*.xlsx:
        pivot: {index: [participant, condition], columns: subscale, values: score}
      "**/ObservationsPerEvaluation.csv": {drop_columns: [MentalLoad]}
      "**/trust_items.csv": {rename: {item_1: trust_1}}
```

A relative `location` starts at the current folder. A relative `mapping_path` starts at the source, at the current folder or at the package, which contains the mappings of the corpus (`schemas/<source_id>_mapping.yaml`). A study fails if its mapping is missing or cannot be read.

These fields are optional as well:

| Field | Effect |
|---|---|
| `ref` | branch, tag or commit on GitHub, or version of a figshare or 4TU record |
| `max_file_mb` | leaves out the larger files of a Zenodo, figshare, 4TU or Dataverse record, such as videos |
| `extract_archives`, `archive_max_depth` | whether archives are unpacked (default: `true`), and how many levels of nested archives (default: 3) |
| `override_standard_aliases` | `true`: the study mapping wins when the shared schema knows the same name |
| `use_llm_deduction` | `false`: columns that no mapping knows stay open (steps 4 and 5 [below](#how-a-column-is-mapped)) |

### Source types

| `source_type` | `location` |
|---|---|
| `local_path` | a folder |
| `github_repo` | a repository or a tree URL |
| `osf_project` | a public OSF project |
| `web_dataset` | a supported landing page |
| `zenodo_record` | `https://zenodo.org/records/<id>` or `10.5281/zenodo.<id>` |
| `figshare_article` | `https://figshare.com/articles/<type>/<slug>/<id>[/<version>]` or `10.6084/m9.figshare.<id>` |
| `fourtu_dataset` | `https://data.4tu.nl/datasets/<uuid>[/<version>]` or a legacy `.../articles/_/<id>` |
| `dataverse_dataset` | `https://<server>/dataset.xhtml?persistentId=doi:...` |

Archives are extracted, and nested folders are searched. Files from data repositories are checked against the size and checksum that the repository publishes. Each dataset records the version it was read from. A source that is missing or restricted is reported as unavailable, and the run continues. The ACM Digital Library blocks automated downloads. Download such files by hand and list their folder as `local_path`.

### File types

The runner reads delimited text, Excel and OpenDocument spreadsheets, Parquet, Feather, SPSS (`.sav`), Stata (`.dta`) and JSON tables. It reads MATLAB `.mat` files (v4 to v7.2), `.txt` and `.dat` only when `include_globs` names them. It refuses pickled files, because unpickling runs code from the file. `allow_pickle: true` reads them for files you created yourself ([details](reproducibility.md#pickled-data-files)).

### Table options

| Option | Effect |
|---|---|
| `sheet`, `header` | which sheet, and which 0-based row holds the column names |
| `skip_rows` | 0-based rows below the header that are not records, such as Qualtrics question texts and import ids |
| `row_id` | adds a column with the row number, for tables without a participant column |
| `wide_to_long` | one column per condition becomes one row per record and condition |
| `pivot` | one row per subscale becomes one column per subscale |
| `drop_columns`, `rename` | columns to leave out, and columns to rename in one file |
| `variable`, `columns`, `dims` | which MATLAB variable becomes the table |

Options are applied in this order: reading options, `row_id`, `wide_to_long`, `pivot`, `drop_columns`, `rename`. A `rename` entry that names a missing column stops the run.

## How a column is mapped

1. The table is classified as `results_table`, `questionnaire`, `sensor_stream`, `object_detection` or `process_log` (`schemas/dataset_type_profiles.yaml`).
2. The study mapping applies: the manifest's `mapping_path`, else the nearest mapping YAML in the source.
3. The shared schemas apply: dependent variables, sensors, object detection, metadata.
4. Question-text headers are matched to an alias or to the item wordings of a registered questionnaire (`opendv/header_matching.py`). The item wordings need the extra `transformers`. `--no-header-matching` turns this step off.
5. The suggestion step maps numeric columns that are still open. By default it compares the column name with the names of the measures and needs no model. `--llm-backend decision` adds a local language model. [Working with language models](llm_use.md#in-a-batch) describes the options and their measured accuracy. `--disable-llm-deduction` turns the step off.

Every column records the step that mapped it. `opendv analyze --exclude-llm-deduced` leaves out the columns of the suggestion step.

## Declarations in a study mapping

A study mapping lists `raw name: target` pairs. It can also declare what the numbers mean. Each declaration takes a `reason`, and `-quality.json` records what it changed.

| Key | Use | Example |
|---|---|---|
| `value_labels` | text answers to numbers | `psych_conflict_handling_mapping.yaml` |
| `missing_values` | codes such as 99 that mean "no answer" | `fido2_auth_chi23_mapping.yaml` |
| `reverse_items` | items or ratings stored against the direction of the DV | `artv_ornaments_2025_mapping.yaml` |
| `scale_conversions` | ratings recorded on another range than the DV's | `woz_adaptation_ijhcs24_mapping.yaml` |
| `unit_conversions` | times in another unit than the DV's | `ehmi_state_intent_mtap24_mapping.yaml` |
| `exclude_rows` | rows the authors left out, practice trials, and summary rows | `handsize_touch_mobilehci19_mapping.yaml` |

A declaration applies to all files of the source, or to the files named under `files:`. The analysis rescales a DV when its values leave the DV's range. It cannot recognise a narrower scale inside the range, so declare the recording scale of every rating. `opendv check-data` points at measures whose answers seem to end early, in the whole study or in one file or column.

The runner recodes three survey exports without a declaration: LimeSurvey answer codes (`A1`, `neg1`), yes/no columns, and decimal commas.

## Outputs

| File | Content |
|---|---|
| `standardized/<source>/` | the standardized tables, in the input's format or as Parquet (`--output-format parquet`) |
| `standardized/<source>/*-quality.json` | recodings, rows left out, values outside the DV's range, items that run against their key |
| `standardized/<source>/datapackage.json` | a [Frictionless Data Package](https://datapackage.org/): DV, label, range, direction, unit, raw names and mapping step of every column |
| `ro-crate-metadata.json` | an [RO-Crate](https://www.researchobject.org/ro-crate/) of the run: sources, code version, schema version, outputs |
| `meta_view.csv` | one row per column with its DV, mapping step, size and value range |
| `unknown_alias_summary.json` | the columns that nothing matched |
| `run_summary.json` | status and provenance of every source; the command ends with exit code 1 if a file failed |

`opendv check-data <run folder>` then checks each study's values. It reports summary rows, mixed and short scales, units that do not fit the measure, standardized values, text among numbers, items that run against their key, questionnaire totals that contradict their items (also if these stand in another file), and means, spreads and correlations that differ from those of the other studies. The checks do not find every error ([detection rates](opendv_corpus.md#how-many-errors-do-the-checks-find)).

## Reviewing mappings

```bash
opendv review queue --batch-dir data/processed/my_run --output review_queue.csv
# fill in the decision / target / note columns, then
opendv review apply --decisions review_queue.csv --manifest my_manifest.yaml --reviewer "Your Name"
```

The queue lists the columns that need a person: model suggestions first, then header matches, rejected suggestions and unmapped survey columns. A decision is `accept`, `map` (to the DV in `target`), `non_dv` or `study_specific`. `apply` writes the decisions into the study mapping, keeps its comments, and logs them in `schemas/mapping_review_log.csv`. Rerun the batch to use them. The **Review Mappings** tab of `opendv ui` does the same.

## Runs from a table of links

`python -m opendv.run_catalog_meta_analysis --catalog data/raw/study_catalog_example.csv --url-column dataset_url --output-dir <folder>` reads dataset links from a CSV or Excel file, writes the manifest, runs the batch and pools the shared DVs.

## Parallel runs

`--workers N` standardizes tables in N processes and gives the same outputs as one process. `--cache-dir` keeps downloads for later runs.

## Extending

- **Item-level DVs:** name them `<construct>_item_NN`, or declare `subitem_of: <construct>` in the schema entry. The cross-study relations then use the construct and leave out its items.
- **Dataset types:** add a profile to `schemas/dataset_type_profiles.yaml`. Its `schema` field selects the aliases.
- **Source types, file formats and questionnaires:** see [plugins](api.md#plugins).
