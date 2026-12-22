# Figures

[`make_chi_figures.py`](../../opendv/analysis/make_chi_figures.py) draws these figures from the results of the 88-study corpus. It reads every number from the result files, so the figures follow each new run. Each figure exists as a vector PDF for LaTeX and as a PNG with 300 dpi, in the width of the ACM two-column template.

| File | Content | Source |
|---|---|---|
| `fig0_teaser` | (a) pairs of studies that share a measure, (b) the relation between workload and usability in eight studies, (c) correlations between measures, pooled over three or more studies | [`value`](../opendv_corpus/value/), [`relations`](../opendv_corpus/relations/) |
| `fig1_pipeline` | from 88 studies to the measures that several studies share. Scores that the analysis computes from items count as measures | [`analysis`](../opendv_corpus/analysis/), run summary of the batch |
| `fig2_presence_matrix` | which study has which measure, for the measures of three or more studies. Questionnaire items are left out, and studies without such a measure are not shown | [`dv_presence_matrix.csv`](../opendv_corpus/analysis/dv_presence_matrix.csv) |
| `fig4_forest_mental_demand` | mean NASA-TLX mental demand per study, with the pooled mean and its prediction interval | [`meta_analysis_summary_llm_excluded.csv`](../opendv_corpus/analysis/meta_analysis_summary_llm_excluded.csv) |
| `fig5_construct_relations` | all correlations between measures that three or more studies share | [`relations_pooled.csv`](../opendv_corpus/relations/relations_pooled.csv) |

```bash
python -m opendv.analysis.make_chi_figures
```

`OPENDV_ANALYSIS_DIR`, `OPENDV_RELATIONS_DIR`, `OPENDV_VALUE_DIR` and `OPENDV_BATCH_DIR` select the results of another run, and `OPENDV_FIGURES_DIR` selects the output folder. The script stops if the analysis ran without `--exclude-llm-deduced`.

Version 4.0 removed two figures. The map of shared measures between all pairs of studies repeated panel (a) of the teaser. The chart of mapped columns showed how thoroughly we had mapped each file, and it said nothing about the schema.
