# Troubleshooting

This page lists problems that came up while the 88 studies of the corpus were mapped, with their causes and remedies.

## A measure is missing from the results

| Look at | It shows |
|---|---|
| `unknown_alias_summary.json` in the run folder | the columns that no alias, header or mapping matched |
| `meta_view.csv` | the measure and the mapping step of every column |
| `opendv check-data <run folder>`, finding `text cells` | columns with text among the numbers; a column counts as numeric when at least 90% of its cells are numbers |
| `scale_note` in `harmonized_dv_summary.csv` | measures that the analysis did not pool, with the reason |

A questionnaire score needs all of its items. `opendv check-mapping <mapping>` lists the scores that a mapping makes possible.

## A column got the wrong measure

The shared schema applies before the study mapping when both know a name. A short name such as `PE` or `A1` then takes the measure of the shared alias. `opendv check-mapping` lists these names. Set `override_standard_aliases: true` for the study in the manifest, or `--alias-conflict-policy prefer_custom` in `opendv standardize`.

A column that no measure describes should map to `meta_<name>`. The mapping step then leaves it alone.

## The mean of a measure is too high or too low

- **Scale.** The analysis rescales answers that leave the range of the measure. Answers from 1 to 5 on a measure from 1 to 7 stay inside the range, and the analysis cannot tell them from low answers. Declare the recorded scale with `scale_conversions`. The findings `short scales` and `mixed scales` of `opendv check-data` point at such measures.
- **Unit.** A time in milliseconds needs `unit_conversions` if the measure is in seconds. The finding `units` names the column.
- **Direction.** An item stored in the opposite direction needs `reverse_items`. The finding `item direction` names the item.
- **Rows that are no participants.** Some tables hold means and standard deviations below the participants, or question texts above them. The finding `summary rows` names the row. Remove it with `exclude_rows`.

The [batch runner reference](batch_runner.md#declarations-in-a-study-mapping) shows these declarations.

## The number of participants is wrong

The analysis takes the participant column from `schemas/study_designs.yaml`. For a study without an entry, it takes the first column that looks like an identifier, such as a response id. Add the study with its participant and condition columns.

## A package is missing

The message names the extra that installs the package. Tables whose column names are question texts need the extra `transformers`, which compares the texts with the items of known questionnaires. `opendv batch --no-header-matching` leaves this step out.

## The decision model does nothing or stops

`opendv suggest` and `opendv batch --llm-backend decision` need a running Ollama server and the model. `ollama list` shows the installed models, and `ollama pull tev1:0.8b` installs the model. `opendv suggest --model none` and the default of `opendv batch` work without a model.

## Measurement invariance is skipped

The test needs R with the packages `lavaan` and `jsonlite`. `Rscript` must be on the `PATH`, or R must be installed in the standard folder on Windows.

## Results do not change after an edit

`opendv batch` writes the standardized tables again in every run. `opendv analyze` reads these tables, so run the batch first. Downloads stay in the folder of `--cache-dir`. `--refresh-remote-cache` fetches them again.

## Errors with special characters on Windows

Set the environment variable `PYTHONUTF8=1`. Python then reads and writes UTF-8 in every step.
