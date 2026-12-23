# What this project contributes

This page lists what the project claims, the evidence for each claim, and its limits. It also names what is still missing.

## 1. Open HCI data cannot be combined by column name

Studies with open data name the same measure in many ways. NASA-TLX mental demand has 35 different names in 40 studies. One name can also stand for different measures: 17 of the 109 names that occur in two or more studies mean different things in them. A shared vocabulary with a mapping per study changes what can be combined:

<!-- table: evidence -->
| In 88 studies with open data | Column names | OpenDV mapping |
| --- | --- | --- |
| Names or measures behind the same dependent-variable columns | 1,155 | 155 |
| Pairs of studies that share a measure | 3.1% | 31.0% |
| Measures found in 10 or more studies | 1 | 20 |
| Correlations of two different constructs that can be pooled over 3 or more studies | 3 | 102 |
<!-- /table -->

**Evidence:** one analysis of 88 studies with a curated mapping file per study ([results](opendv_corpus.md)). No column is mapped automatically.

**Limits:** 36 studies are about driving. The same team wrote the vocabulary and the mappings, partly with Claude. The number of names depends on how studies label their columns, and one lab's studies often share labels.

## 2. The vocabulary carries over to files it was not built on

The vocabulary was built on 39 studies. We then mapped 49 later studies and fixed these mappings before we computed any statistic between their columns. The later files use other names and layouts, and their columns map to the same measures.

**Evidence:** the fixed mappings (`analyses/heldout/`, `analyses/heldout_2/`) and the Git history of the schema (`analyses/opendv_corpus/value/schema_growth.csv`).

**Limits:** we selected the later studies because they hold at least two measures of the vocabulary. They do not show how much of HCI the vocabulary covers. In the second search, 30 of 84 data sets were left out because their files held fewer than two of its measures. Schema 3.4 has since added 43 instruments that are common at SIGCHI venues. Items that a study wrote for itself stay unmapped. Claude wrote the mappings of the later studies from their documentation, and no second person has mapped them.

## 3. Harmonized data show relations that one study cannot show

Participants who report more workload (NASA-TLX total) rate a system as less usable (SUS). The correlation is similar in all eight studies that measured both. The corpus can pool the correlations of 102 pairs of different constructs over at least three studies. The median study contains seven of these pairs, and column names alone identify three of them.

We tested the relations of the first 39 studies on the later ones. Hypotheses, data selection and decision code were committed to this repository before the data were downloaded.

| Test | Studies | Main result |
|---|---|---|
| [First](heldout_results.md) | 19 | The core NASA-TLX relations were positive but missed the criterion (Holm-corrected p = .052). |
| [Second](heldout_results_2.md) | 30 | The same relations met the criterion. Of 32 further relations that could be tested, 27 appeared again, and all 32 had the predicted sign. |

The mappings or files of 17 of the 49 studies later turned out to contain errors, such as an undeclared rating scale ([list](opendv_corpus.md#errors-that-the-comparison-found)). Correcting them changes no decision of either test (`analyses/opendv_corpus/heldout_sensitivity.py`). The registered interval can be too narrow if studies agree by chance. With the stricter interval that the other analyses use, 26 instead of 27 relations appear again, and the other decisions stay the same.

**Limits:** the relations are correlations. They do not show causes. Most pairs rest on three to eight studies. The Git history is the only timestamp of the two plans, because they were not deposited in an external registry.

## 4. Harmonized human data are a reference for other data

For each measure, the corpus shows what participants of earlier studies answered, how much they differed, and how strongly two answers of one person correlate. These values help to plan a new study and to check a data set.

**Evidence:** we compared each human study with the others ([validation](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/human_reference)). 6% of the checks had p < .05, where a correct method expects 5%. A sample planned with the cautious values of the corpus was large enough in 84% of 244 cases.

**Limits:** the typical values of the corpus do not plan a sample clearly better than a common rule of thumb. Both are large enough in about half of the cases. The cautious values need a sample twice as large as necessary in the median case. 17 of the 62 measures have reference values from five or more studies.

## 5. What does not work

These results are negative, and they set the limits of the tool.

- **Pooled means are not comparable measurements.** No shared scale reaches measurement invariance across studies. Among the 40 rating measures with five or more studies, the median heterogeneity (I²) is 97%.
- **Pooled effects of manipulations are rare.** Eleven effects occur in two or three studies, and none in more. Studies share measures and rarely share manipulations. A vocabulary for independent variables is the next step.
- **A small language model that must choose a measure makes the mapping worse.** Earlier versions asked a generative model to choose one of eight measures for every open column. In 49 studies, 26% of these mappings were right, and 28% of the columns without a measure received one. An earlier audit of 378 mapped columns found the reason: the schema had no suitable measure for 276 of them. This step now runs only if a user selects it.
- **A causal graph over the studies was wrong and has been removed.** Its data came from one study, and a fallback filled gaps with random numbers. A composite index over standardized studies was removed as well, because every study mean was zero by construction.

## Why this matters when language models are everywhere

Language models rename columns, write analysis code and simulate participants. These uses need things that a model does not have by itself.

- **The same names everywhere.** A small model gave 509 columns 389 different names, and only 5% of the links between studies appeared. People and models need one list of measures if their results are to be combined.
- **Checks that do not trust the mapper.** A wrong mapping looks like a right one. 23 of our 88 studies contained an error that became visible when we compared the studies. `opendv check-data` runs this comparison for mappings by people and by models. It finds most undeclared scales and reversed items, and it misses almost all exchanged measures ([detection rates](opendv_corpus.md#how-many-errors-do-the-checks-find)).
- **Human data to compare with.** Simulated participants are only useful if they answer like people. In our test, the mean workload of a small model looked human. Its answers to different questions agreed far too well, and it read one item in the wrong direction. The comparison with human studies found both.
- **An interface for agents.** `opendv mcp` gives agents the vocabulary, the checks and the reference values, so an agent does not have to invent them.

[Working with language models](llm_use.md) describes the experiments and the commands.

## Related work

- **metaBUS** (Bosco et al. 2017, [doi](https://doi.org/10.1016/j.hrmr.2016.09.013)) and the **Cooperation Databank** (Spadaro et al. 2022, [doi](https://doi.org/10.1177/17456916211053319)) index published effects of one field with a shared vocabulary. OpenDV does this for HCI and works on participant data instead of published statistics. This makes scale checks, item scores and correlations possible that the papers do not report.
- **Harmony** (McElroy et al. 2024, [doi](https://doi.org/10.1186/s12888-024-05954-2)) matches questionnaire items by the similarity of their wording. Files with HCI data often hold only short column names, so OpenDV also uses the values, the neighbouring columns and the study's documentation.
- **Reviews of the NASA-TLX** report typical workload scores from papers (Grier 2015, [doi](https://doi.org/10.1177/1541931215591373); Hertzum 2021, [doi](https://doi.org/10.1080/00140139.2021.1876927)). OpenDV adds the spread between people, the correlation of repeated answers and the relations to other measures, which sample planning needs.
- **Simulated participants:** language models can estimate correlations between questionnaire items from their wording (Hommel and Arslan 2025, [doi](https://doi.org/10.1177/25152459251377093)), and simulated survey answers vary less than human answers (Bisbee et al. 2024, [doi](https://doi.org/10.1017/pan.2024.5)). Kuo et al. (2026, [arXiv](https://arxiv.org/abs/2609.12273)) let agents predict NASA-TLX scores. OpenDV provides human NASA-TLX scores from 40 studies for the evaluation of such predictions.

## What is missing

1. **Independent mapping.** A second person should map a sample of the columns, so that the agreement can be measured. [A sheet with 189 columns](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/mapping_agreement) and the script for the comparison are ready.
2. **Checked definitions.** Claude drafted the 206 definitions of the measures. A person has to review them.
3. **An archived copy of the data.** The analysis downloads files from the original repositories, and some links will break. Studies with a permissive licence should be archived under one DOI.
4. **More fields.** Games, accessibility and visualization are rare in the corpus.
5. **Independent variables.** See section 5.
