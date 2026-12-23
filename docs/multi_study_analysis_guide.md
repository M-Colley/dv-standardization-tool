# Analysing several studies

`opendv analyze` reads the standardized tables of a batch run and compares, pools and checks them across studies. `opendv batch` writes these tables ([batch runner](batch_runner.md)). A folder with one standardized table per study also works.

```bash
opendv analyze --input-dir out/standardized --output-dir results
```

| Option | Default | Meaning |
|---|---|---|
| `--unit {participants,rows}` | `participants` | What a study's mean, SD and n are taken over. `rows` counts every answer as an independent person and overstates the precision of repeated measures. |
| `--estimator {REML,DL}` | `REML` | Estimator of the between-study variance. |
| `--no-harmonize-scales` | off | Pools values as recorded, without rescaling them to the range of the measure. |
| `--exclude-llm-deduced` | off | Also writes `*_llm_excluded.csv` files without the columns that a language model mapped. |
| `--meta-view PATH` | next to the input | Provenance of every column, written by the batch. |
| `--study-designs PATH` | `schemas/study_designs.yaml` | Participant and condition columns per study. An empty string skips the contrasts. |
| `--no-measurement-invariance` | off | Skips the invariance test, which needs R with `lavaan` and `jsonlite`. |

## Outputs

| File | Content |
|---|---|
| `dv_presence_matrix.csv`, `dv_overlap_matrix.csv`, `dv_overlap_details.csv`, `dv_frequency.csv` | which study has which measure, and how much two studies share |
| `harmonized_dv_summary.csv` | one row per study and measure: `n`, `mean` and `sd` of the rows, `n_participants`, `participant_mean` and `participant_sd` of the participants' mean answers, the rescaling applied, and the step that mapped the columns |
| `meta_analysis_summary.csv` | pooled mean per measure with Wald, Hartung-Knapp-Sidik-Jonkman (HKSJ) and prediction intervals, heterogeneity, and the invariance level reached. `fixed_scale` is false for times and counts, whose means depend on the task |
| `contrast_effects.csv`, `contrast_study_effects.csv`, `contrast_meta_analysis.csv` | effects of manipulated conditions, per study and pooled |
| `measurement_invariance.csv`, `.json` | fit of the invariance models per questionnaire |
| `study_vs_pool_standardized_deviation.csv`, `subgroup_meta_analysis.csv` | how far each study lies from the grand mean of a measure, and these deviations pooled per cluster of the schema |
| `leave_one_out_sensitivity.csv`, `eggers_test.csv`, `trim_and_fill.csv`, `meta_regression.csv` | influence of single studies, small-study effects, and the relation of study means to sample size |
| `data_quality_report.csv`, `reverse_coding_warnings.csv`, `irt_rescaling_warnings.csv` | columns to check |
| `llm_columns_set_aside.csv` | columns that a model mapped and that were left out because the study has a curated column of the same measure |

Read the HKSJ interval first. With few studies the Wald interval is too narrow. The factor of the HKSJ interval is at least 1 (`test = "adhoc"` in R's `metafor`), because studies that agree by chance would otherwise give an interval that is too narrow. With two studies the pool uses fixed effects, and its interval is very wide. The prediction interval shows where the mean of a new study would lie.

## Which columns enter

- **Mapped columns only.** The analysis uses the measures that the batch assigned. It does not read a column by its name.
- **Numbers on a known scale.** Ratings that leave the range of their measure are rescaled if they fit a common scale of the instrument. The items of one questionnaire are read on the same scale. A measure on no known scale is not pooled, and `scale_note` gives the reason.
- **Totals from the items.** If a table holds the items of a questionnaire and the study's own total, the total computed from the items is used. The own total can be weighted. It is kept if it covers more rows.
- **No z-scores in means.** Values with a mean of 0 and a standard deviation of 1 have no unit. They enter correlations and stay out of pooled means.
- **No mixture of counts and shares.** Error rates come as counts, shares and percentages, so they are not pooled.

## Participants as units

A study's sampling error rests on its participants. Therefore, the answers of one person are averaged before pooling. The participant columns are declared per study in `schemas/study_designs.yaml`. Two keys cover files without such a column: `participant_from_file` takes the id from the file path, and `participant_scope: file` marks ids that restart in every file.

## Columns that a language model mapped

Every column carries the step that mapped it: `schema`, `repo_mapping` (the study's mapping), `header_match`, `llm_deduced`, `blocked` or `unknown`. A model's columns never replace a curated column of the same measure in the same study. With `--exclude-llm-deduced`, the `*_llm_excluded.csv` files leave out all of them. Use these files for conclusions, unless a person has checked the model's mappings.

## Condition contrasts

Study means show where studies lie. They do not show what a manipulation changed. `schemas/study_designs.yaml` declares the manipulated factors and maps their levels onto shared factors:

```yaml
canonical_factors:
  ehmi_presence: {levels: [absent, present], reference: absent}
studies:
  running_into_traffic_chi26:
    participant: participant
    factors:
      - name: ehmi
        canonical: ehmi_presence        # pooled with the eHMI factors of other studies
        design: within
        columns: {ehmi: null}           # the raw values are the levels
        levels: {Nothing: absent, LightRing: present, CyanBand: present}
```

A factor without `canonical` gives contrasts within the study and needs a `reference`. A factor can read its level from several columns. `exclude: {column: [values]}` leaves rows out, such as a block before the manipulation.

1. Answers are averaged per participant and level.
2. Each level is compared with the reference: Hedges' g between subjects, and the standardized mean change with the average SD within subjects (`SMCRPH` in metafor). Both are on the same metric.
3. Several contrasts of one study are averaged. Their variance assumes a correlation of 0.5; columns with 0.2 and 0.8 show the sensitivity. `estimate_gls` gives the generalized-least-squares combination, which can fall outside the range of the contrasts when their variances differ.
4. The study effects are pooled like the means.

## Measurement invariance

Pooled means are comparable only if a questionnaire measures the same thing in every study. For each registered questionnaire scale of three or more items that two or more studies contain, the analysis fits a one-factor model in R (`lavaan`, robust maximum likelihood, participants as clusters) at three levels: same structure, equal loadings, equal intercepts. The first level needs CFI ≥ .90, RMSEA ≤ .08 and SRMR ≤ .08. A stricter level fails by the rules of Chen (2007). A study in which an item never varies is left out, and the column `warning` names it. The column `measurement_invariance` in `meta_analysis_summary.csv` gives the highest level that holds.

## Further analyses

- **Relations between measures** (`python -m opendv.analysis.construct_relations`) pools correlations between and within persons. A linear rescaling does not change a correlation, so these results do not need equal scales ([results](cross_study_insights.md)).
- **Multiverse** (`python -m opendv.analysis.multiverse_analysis`) repeats the pooling for 32 combinations of five choices: columns from a model, rescaling, unit, estimator and interval. The reference combination has the default settings of `opendv analyze` and the HKSJ interval.
- **Human reference values** (`opendv reference`) use the corpus to plan a study or to check a data set ([usage](llm_use.md#simulated-participants)).

There is no analysis script in R. `harmonized_dv_summary.csv` holds everything that `metafor` needs: pass `participant_mean`, `participant_sd` and `n_participants` to `escalc(measure = "MN", ...)`. The test suite compares the pooling with `metafor`.
