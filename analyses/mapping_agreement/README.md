# Agreement with a second person

Claude wrote the mappings of the 49 held-out studies from each study's documentation. Nobody has measured yet whether a person maps the same columns in the same way. This folder prepares that test with 189 columns.

**Status:** prepared on 2026-12-22, no answers yet.

## For the second person

1. Copy `sheet.csv`. Each row is one column of a data file. The links lead to the paper and to the data, where many studies have a codebook or a questionnaire.
2. Write the `id` of a measure from `codebook.csv` into the column `measure`. Write `none` if the column holds no measure of the codebook. An item of a questionnaire gets the measure of its subscale, or of the whole questionnaire if there are no subscales. One item of the System Usability Scale is therefore `usability`.
3. Write doubts into `comment`.

The folder `schemas/`, the schema reference and the mapping files hold the curated answers. Please open them only when the sheet is complete.

## Compute the agreement

```bash
python -m analyses.mapping_agreement.agreement score filled_sheet.xlsx
```

The filled sheet can be a CSV or Excel file. The command writes `results.json` and `disagreements.csv`:

| Value | Meaning |
| --- | --- |
| `same_measure` | share of columns with the same measure, or with `none` in both |
| `kappa` | Cohen's κ for the same answers |
| `kappa_is_a_measure` | κ for the question whether the column holds a measure at all |
| `same_measure_if_both_see_one` | share of the same measure among the columns to which both give one |

The 95% intervals come from a bootstrap that draws whole studies. If a quarter of the answers differ, the interval of κ is about .13 wide.

## Decisions before the answers exist

- `kappa` decides. From .80 the mappings count as reproducible. From .67 to .80 the conclusions of the corpus stay tentative. These are the limits that Krippendorff ([2004](https://doi.org/10.1111/j.1468-2958.2004.tb00738.x)) gives for his α. Below .67 the definitions are revised and the held-out studies are mapped again before a paper reports the results.
- The published agreement is the one before any discussion.
- Both persons then discuss every row of `disagreements.csv`. Errors are corrected in `analyses/opendv_corpus/mappings/`, and `analyses/opendv_corpus/run.sh` repeats the analysis.

## How the columns were chosen

The sheet holds four random columns per study (seed 1), or all of them if a study has fewer. Identifiers, conditions, demographics and text are left out, because the rules of the tool already skip them and they would raise the agreement.

`python -m analyses.mapping_agreement.agreement sheet` writes the sheet and the codebook again. It needs the evidence files of [`analyses/decision_mapping`](../decision_mapping/README.md).
