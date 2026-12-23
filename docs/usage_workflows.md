# Usage workflows

This page shows the common ways to run OpenDV-HCI. All commands also have `--help`.

## One file

`opendv standardize` renames the columns of one table and writes the result next to it.

```bash
opendv standardize --input my_study.csv --schema my_mapping.yaml --output my_study-standardized.csv --with-metadata
```

A mapping file lists the columns of your study and the measure that each one holds:

```yaml
taskTime: task_completion_time
sus_score: usability
```

- `opendv suggest my_study.csv --yaml --output my_mapping.yaml` drafts this file ([how it works](llm_use.md)).
- `opendv check-mapping my_mapping.yaml` checks it against the schema.
- The shared schema applies as well. When both know a name, the shared schema wins. `--alias-conflict-policy prefer_custom` reverses this, and `error` stops the run.
- `--with-metadata` also writes `*_metadata.json` and `*_schema_suggestions.yaml`. They list the unknown columns.
- `--input` also accepts a folder that contains exactly one table.

From Python:

```python
from opendv import score, standardize

table = standardize(raw, {"TLX1": "mental_demand", "sus_score": "usability"})
scored = score(table)  # adds questionnaire totals whose items are all present
```

## Many studies

1. List the studies in a manifest ([reference](batch_runner.md)).
2. Run `opendv batch --manifest manifest.yaml --output-dir out`.
3. Run `opendv check-data out`. It lists rows that hold means instead of participants, scales that differ within a study, and values that no other study shows.
4. Run `opendv review queue --batch-dir out`. It writes a table of the columns that need a decision. `opendv review apply` writes your decisions into the study mapping, which then takes precedence in every later run.
5. Run `opendv analyze --input-dir out/standardized --output-dir results` ([outputs](multi_study_analysis_guide.md)).

## An agent

`opendv mcp` serves the vocabulary, the mapping check and the human reference values to any client of the Model Context Protocol ([tools](llm_use.md#agents)).

## Streamlit app and notebooks

`opendv ui` starts an app for single files and for a catalog of links. It needs the `ui` extra. The notebooks in `notebooks/` show the conversion step by step (`prototype_notebook.ipynb`), compare names before and after the mapping (`visual_validation.ipynb`) and edit the schema (`schema_builder.ipynb`).

## Add a name or a measure to the schema

Add a name to the shared schema only if several studies use it for the same measure. A name such as `Q1` or `PE` belongs in the study's own mapping. The [mapping guide](sigchi_mapping_guide.md) lists the rules, and the [schema design](schema_design.md) describes the fields of a new measure.
