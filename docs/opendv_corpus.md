# Results on 88 studies with open data

This page shows what can be combined when many studies use one vocabulary. We mapped the files of 88 studies with open data to the measures of OpenDV-HCI and analysed them as one corpus. Each study has a mapping file that was written from its documentation. No column is mapped automatically.

The results are in [`analyses/opendv_corpus`](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/opendv_corpus). A script writes every table on this page from these files.

## The studies

<!-- table: corpus -->
| Venue | Development | Held-out 1 | Held-out 2 | All |
| --- | --- | --- | --- | --- |
| SIGCHI conferences and journals | 17 | 3 | 1 | 21 |
| Other ACM venues | 3 | 2 | 5 | 10 |
| IEEE venues | 5 | 4 | 7 | 16 |
| Other journals and conferences | 12 | 10 | 17 | 39 |
| Data repository without a paper | 2 | 0 | 0 | 2 |
| **All** | 39 | 19 | 30 | 88 |
<!-- /table -->

The schema was built on the 39 development studies. The two held-out sets were searched, mapped and frozen later, each with its own [pre-registration](preregistration_heldout_relations_2.md). The papers appeared between 2010 and 2026. 36 studies are about driving and seven about human-robot interaction. The others cover virtual and augmented reality, games, usable security, software tools, input techniques, media and education.

The corpus has 1,944 tables with 31,639 columns. Of these columns, 6,190 hold a dependent variable. They come from 87 studies. The files of the remaining study do not say what its answers mean, so its mapping leaves them out.

## One measure has many names

The 6,190 columns have 1,155 different names, even if case, spaces and punctuation are ignored. They stand for 155 measures: 125 measures of the schema and 30 questionnaire items.

<!-- table: names -->
| DV | Studies | Columns | Distinct names | Examples |
| --- | --- | --- | --- | --- |
| NASA-TLX mental demand | 40 | 97 | 35 | `MentalLoad`, `mental_demand`, `MD`, `TLX1`, `Mental`, `tlx1_sq001` |
| NASA-TLX effort | 34 | 58 | 37 | `Effort`, `EF`, `TLX5`, `tlx.effort`, `Effort-NASA`, `TLX 5.1` |
| NASA-TLX frustration | 33 | 52 | 34 | `Frustration`, `fr`, `TLX6`, `FL`, `tlx.stress`, `Frustration-NASA` |
| Task completion time | 19 | 750 | 21 | `total time`, `completion_time_s`, `MT`, `rt`, `total_time_s`, `TaskCompletionTime.A` |
| SUS item 1 | 12 | 17 | 11 | `SUS1`, `u1`, `a_sus0`, `b_sus0`, `item_1`, `Mid-Air Gesture_Q1` |
<!-- /table -->

One name can also stand for different measures. 109 names occur in at least two studies, and 17 of them have more than one meaning. `A1` is an acceptance item in one study, an efficiency measure in another and a feasibility rating in a third. `TLX 1.2` is mental demand in one study and physical demand in another. [`label_ambiguity.csv`](https://github.com/M-Colley/dv-standardization-tool/blob/main/analyses/opendv_corpus/value/label_ambiguity.csv) lists all of them.

## What becomes comparable

The table identifies the same columns in four ways. "Shared schema aliases" uses the name lists of the schema without the mappings of the studies.

<!-- table: poolability -->
| Identifier | Measures in 3 or more studies | in 10 or more | Study pairs that share a measure | Mean Jaccard overlap |
| --- | --- | --- | --- | --- |
| Raw column name | 50 | 0 | 1.5% | 0.003 |
| Normalized name | 52 | 1 | 3.1% | 0.007 |
| Shared schema aliases | 51 | 1 | 2.8% | 0.006 |
| **OpenDV mapping** | 76 | 20 | 31.0% | 0.095 |
<!-- /table -->

- **With the mapping, ten times as many pairs of studies share a measure as with column names.**
- **The name lists of the schema add nothing on their own.** The mapping of each study does the work, because names such as `Q3_md` mean something only within their study.
- **Column names work within one lab.** Most names that occur in three or more studies are items that one lab labels alike, or the names of NASA-TLX subscales and SUS items.

## Pooled values

The answers of each participant are averaged first, so a study counts with its participants and not with its rows. The studies are then combined in a random-effects model (REML). The interval of the mean follows Hartung, Knapp, Sidik and Jonkman (HKSJ), with a correction factor of at least 1. Without this limit, studies that agree by chance give an interval that is too narrow (Röver et al. 2015, [doi](https://doi.org/10.1186/s12874-015-0091-1)). A new study is expected to fall into the prediction interval in 95% of the cases.

<!-- table: pooled_values -->
| DV | k (development) | Pooled mean | HKSJ 95% CI | 95% prediction interval | I² |
| --- | --- | --- | --- | --- | --- |
| NASA-TLX mental demand (0 to 20) | 40 (19) | 8.90 | [8.04, 9.76] | [3.58, 14.22] | 97.9% |
| NASA-TLX effort (0 to 20) | 34 (13) | 9.00 | [7.96, 10.03] | [3.00, 14.99] | 99.0% |
| NASA-TLX frustration (0 to 20) | 33 (13) | 6.48 | [5.72, 7.24] | [2.30, 10.65] | 97.7% |
| NASA-TLX total (0 to 100) | 30 (13) | 39.17 | [35.52, 42.81] | [19.56, 58.78] | 96.6% |
| SUS usability (0 to 100) | 15 (6) | 71.67 | [67.57, 75.76] | [56.42, 86.91] | 96.8% |
| Perceived safety, Faas (−3 to 3) | 12 (10) | 1.17 | [0.66, 1.68] | [−0.65, 2.99] | 98.8% |
| UEQ pragmatic quality (−3 to 3) | 10 (6) | 1.36 | [0.95, 1.76] | [0.02, 2.69] | 98.3% |
| UEQ hedonic quality (−3 to 3) | 10 (6) | 1.07 | [0.69, 1.44] | [−0.17, 2.30] | 97.6% |
| Trust rating (1 to 5) | 10 (6) | 3.75 | [3.46, 4.04] | [2.79, 4.70] | 97.5% |
<!-- /table -->

74 measures can be pooled over two or more studies, and 41 over five or more. For 15 of the 74, such as times and counts, the mean depends on the task. The column `fixed_scale` marks them, and their pooled means have no general meaning.

The studies differ far more than chance explains. None of the 12 shared questionnaire scales reaches measurement invariance either ([`measurement_invariance.csv`](https://github.com/M-Colley/dv-standardization-tool/blob/main/analyses/opendv_corpus/analysis/measurement_invariance.csv)), so participants of different studies may understand the items differently. The pooled means therefore describe where published studies lie. Use the [reference values](contribution.md#4-harmonized-human-data-are-a-reference-for-other-data) to judge a new study.

### Which analysis choices matter?

We repeated the pooling with 32 combinations of choices: with and without converted scales, participants or rows as the unit, two estimators of the variance between studies, two kinds of intervals, and with and without mappings by a model.

<!-- table: multiverse -->
| Measure | k | Default analysis | Range, scales converted | Range, scales as recorded |
| --- | --- | --- | --- | --- |
| NASA-TLX mental demand (0 to 20) | 40 | 8.90 | 8.86 to 8.90 | 19.84 to 22.14 |
| NASA-TLX effort (0 to 20) | 34 | 9.00 | 8.98 to 9.00 | 23.79 to 25.03 |
| NASA-TLX frustration (0 to 20) | 33 | 6.48 | 6.47 to 6.49 | 15.90 to 18.09 |
| NASA-TLX total (0 to 100) | 30 | 39.17 | 39.03 to 39.17 | 39.03 to 39.17 |
| SUS usability (0 to 100) | 15 | 71.67 | 71.47 to 71.67 | 71.47 to 71.67 |
| Perceived safety, Faas (−3 to 3) | 12 | 1.17 | 1.17 to 1.19 | 2.95 to 2.96 |
| UEQ pragmatic quality (−3 to 3) | 10 | 1.36 | 1.35 to 1.37 | 2.15 to 2.18 |
| UEQ hedonic quality (−3 to 3) | 10 | 1.07 | 1.06 to 1.07 | 1.86 to 1.87 |
| Trust rating (1 to 5) | 10 | 3.75 | 3.75 to 3.76 | 4.77 to 4.78 |
| Understanding rating (1 to 5) | 8 | 3.62 | 3.62 to 3.62 | 4.04 to 4.09 |
<!-- /table -->

Only the conversion of scales changes the means. Without it, the mean mental demand is about 20 on a scale that ends at 20, because some studies record the NASA-TLX from 0 to 100. A shared name alone is therefore not enough. The other choices move these means by less than 1% of the scale, and they change the width of the intervals.

## Relations between measures

Correlations need no common scale. The analysis computes every correlation inside each study and pools it across the studies that measured the same pair.

<!-- table: ladder -->
| Harmonization level | Studies with relations | Measure pairs in 2 or more studies | in 3 or more | Pairs of different constructs in 3 or more | Findings | Findings on different constructs |
| --- | --- | --- | --- | --- | --- | --- |
| Identical raw column names | 72 | 67 | 45 | 3 | 3 | 0 |
| Shared schema, header matching, instrument scoring | 21 | 25 | 21 | 0 | 11 | 0 |
| **Study mappings (OpenDV)** | 77 | 195 | 131 | 102 | 25 | 8 |
<!-- /table -->

A finding is a pooled correlation from at least three studies whose HKSJ interval excludes 0 after a correction for multiple tests (false-discovery rate of 5%). Pairs that share items are left out. A finding generalizes if its prediction interval excludes 0 as well.

Column names alone link three pairs of different constructs over three or more studies, and none of these pairs is a finding. With the mappings of the studies there are 102 such pairs and 8 findings. The three findings by column name are pairs from one questionnaire.

<!-- table: relations -->
| Relation | Level | k | Pooled r [HKSJ 95% CI] | I² | Finding | Generalizes |
| --- | --- | --- | --- | --- | --- | --- |
| NASA-TLX total and SUS usability | between persons | 8 | −0.41 [−0.51, −0.31] | 0% | yes | yes |
| NASA-TLX frustration and SUS usability | between persons | 7 | −0.51 [−0.60, −0.41] | 0% | yes | yes |
| NASA-TLX temporal demand and SUS usability | between persons | 7 | −0.36 [−0.51, −0.19] | 0% | yes | yes |
| Van der Laan satisfying and SUS usability | between persons | 4 | 0.69 [0.45, 0.84] | 69% | yes | no |
| NASA-TLX total and SUS usability | within persons | 5 | −0.60 [−0.77, −0.34] | 88% | yes | no |
| Perceived risk and trust | within persons | 3 | −0.62 [−0.71, −0.51] | 10% | yes | yes |
| NASA-TLX mental demand and perceived safety | within persons | 7 | −0.38 [−0.56, −0.17] | 97% | yes | no |
<!-- /table -->

People who report more workload rate a system as less usable. The correlation is similar in all eight studies that measured both. The two [pre-registered](heldout_results.md) [tests](heldout_results_2.md) examined whether such relations appear again in new studies.

## Effects of manipulations

24 studies declare conditions that can be compared with those of other studies (`schemas/study_designs.yaml`). Only these effects occur in two or more of them:

<!-- table: effects -->
| Manipulation | Measure | k | Pooled difference in SD [HKSJ 95% CI] | I² |
| --- | --- | --- | --- | --- |
| Higher task demand | NASA-TLX Composite Score | 3 | 0.92 [−0.08, 1.92] | 86% |
| Higher task demand | Effort | 3 | 0.79 [−0.52, 2.09] | 91% |
| Higher task demand | Frustration | 3 | 0.64 [−0.03, 1.31] | 68% |
| Higher task demand | Mental Demand | 3 | 0.71 [−0.40, 1.82] | 92% |
| Higher task demand | Performance (TLX) | 3 | 0.60 [−0.59, 1.80] | 86% |
| Higher task demand | Physical Demand | 3 | 0.54 [−0.01, 1.09] | 62% |
| Higher task demand | Temporal Demand | 3 | 0.90 [−0.62, 2.41] | 91% |
| Display on the outside of the vehicle (eHMI) | Mental Demand | 2 | −0.54 [−1.91, 0.84] | 18% |
| Display on the outside of the vehicle (eHMI) | Perceived Safety | 2 | 1.05 [−0.91, 3.02] | 0% |
| More critical situation | Perceived Risk | 2 | 0.56 [−7.65, 8.76] | 96% |
| More critical situation | Trust in Automation / eHMI | 2 | −0.75 [−2.95, 1.45] | 32% |
<!-- /table -->

No pooled interval excludes 0. A display on the outside of an automated vehicle raised the perceived safety of pedestrians in both studies that tested it, by 1.02 [0.66, 1.39] and 1.12 [0.58, 1.67] standard deviations. Two studies cannot show how much this effect varies, so the pooled interval is wide. Studies share measures far more often than manipulations. A shared vocabulary for independent variables would change this.

## Errors that the comparison found

Some errors are invisible inside one study and stand out next to the others. We compared every study with the rest of the corpus and with its documentation. 23 of the 88 studies needed a correction, 17 of them in the held-out sets.

| Problem | Studies | Example |
|---|---|---|
| The mapping did not declare the scale of the answers | 14 | Ratings from 1 to 5 were read as ratings from 1 to 7 |
| The column has another unit than the measure | 3 | Reaction times in milliseconds were read as seconds |
| The column holds another measure than the mapping says | 7 | `PE` is a NASA-TLX item in two studies, and the schema read it as performance expectancy |
| The table contains rows that are not participants | 3 | Column means and standard deviations below the last participant |
| An item runs in the opposite direction | 2 | High values of NASA-TLX performance meant success |
| A cell is damaged | 1 | A mean heart rate of 0.83 beats per minute |

Some studies have more than one problem. Most problems were gaps in our mappings, and a few lie in the published files.

The frozen mappings of the held-out studies stay unchanged as a record. The corpus uses corrected copies, each with the reason ([`mappings`](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/opendv_corpus/mappings)). We repeated both pre-registered tests with the corrected data, and no decision changed ([`heldout_sensitivity.json`](https://github.com/M-Colley/dv-standardization-tool/blob/main/analyses/opendv_corpus/heldout_sensitivity.json)).

### How many errors do the checks find?

`opendv check-data` looks for these patterns. To measure how many errors it finds, a script plants errors in the corrected corpus ([`planted_errors.py`](https://github.com/M-Colley/dv-standardization-tool/blob/main/analyses/opendv_corpus/planted_errors.py)). Each kind of error is planted once in every study and measure where it can occur.

<!-- table: planted_errors -->
| Planted error | Cases | Studies | Found [95% CI] |
| --- | --- | --- | --- |
| An undeclared shorter scale that ends at 5, 7, 10 or 20 | 118 | 60 | 95% [90%, 99%] |
| An undeclared shorter scale that ends at 4, 6 or 8 | 206 | 73 | 84% [76%, 91%] |
| A scale that ends at 5, 7, 10 or 20 in one file or column | 62 | 27 | 87% [75%, 97%] |
| A scale that ends at 4, 6 or 8 in one file or column | 79 | 31 | 75% [58%, 89%] |
| A questionnaire item in the opposite direction (without the next two) | 257 | 43 | 95% [90%, 98%] |
| The performance item of the NASA-TLX in the opposite direction | 27 | 27 | 74% [56%, 89%] |
| An item of the SUS in the opposite direction | 120 | 12 | 65% [39%, 89%] |
| Means and standard deviations below the participants, with two decimals | 85 | 85 | 100% [96%, 100%] |
| The same with one decimal | 85 | 85 | 98% [94%, 100%] |
| The same as whole numbers | 85 | 85 | 1% [0%, 4%] |
| Milliseconds instead of seconds or the reverse, and the header names no unit | 35 | 28 | 74% [57%, 88%] |
| The columns of two measures on the same scale exchanged | 184 | 47 | 7% [3%, 11%] |
<!-- /table -->

- **Undeclared scales are mostly found.** They stay hidden if few participants chose the highest value, or if a file or column has few answers.
- **Some reversed items stay hidden.** The performance item of the NASA-TLX and the items of the SUS correlate less with the other items of their questionnaire.
- **Summary rows need decimals.** Means that are rounded to whole numbers look like the answers of a participant.
- **Exchanged measures are almost never found.** Two ratings on the same scale have similar values. A person has to compare the mapping with the questionnaire, and this also holds for mappings by a language model.

We set the limits of the checks on this corpus, so they can find fewer errors in other data. Correct data can cause findings, too. The corrected corpus still has 45 findings in 16 studies, and we compared each of them with the documentation of its study ([`data_checks.txt`](https://github.com/M-Colley/dv-standardization-tool/blob/main/analyses/opendv_corpus/data_checks.txt)).

### Which values stay in the low part of their scale?

An audit compares the values of every study and measure with the scale of the measure:

<!-- table: scale_audit -->
| Status | Pairs |
| --- | --- |
| in the canonical range | 395 |
| on a common scale outside it, rescaled by the analysis | 158 |
| on no known scale, left out | 3 |
| in the bottom half of the range or up to the end of a shorter scale, such as 5 of 7: compared with the documentation of the study | 18 |
<!-- /table -->

The last group has 18 pairs. Seven are symptoms of simulator sickness, which most participants do not have, and one is an item of the SUS. The other ten are NASA-TLX answers of two studies by one group. Their documentation names a scale up to 20, and no answer exceeds 9. We kept the documented scale. Without these two studies, the pooled means of the five subscales rise by 0.2 to 0.4 points.

### Open questions about three data sets

The documentation of these studies does not explain the following values. We have not asked the authors yet, and the data stay in the corpus as published.

- `physio_hrc_2025`: the answers of one participant in different conditions are no more alike than the answers of different participants (60 measures, median intraclass correlation 0.00). In other studies, repeated answers to the NASA-TLX correlate with about .4 to .5. The participant numbers may not refer to the same person in all conditions.
- `nl2tap_filter_2026` and `build_pc_mar_2026`: physical demand has the same value for all participants (0 for 85 participants and 1 for 60). The value may be a default of the form.

### For a new mapping

Declare the scale of every rating and run `opendv check-data`. The [mapping guide](sigchi_mapping_guide.md) describes both.

## Limits

- **Fields.** Driving is over-represented, and 21 of the studies come from SIGCHI venues. The pooled values cover the instruments that are common there.
- **Selection.** The held-out studies were chosen because their files hold at least two measures of the schema. The corpus therefore says little about how much of HCI the schema covers.
- **One team.** The same team built the schema and mapped all studies. Claude wrote the mappings of the 49 later studies. Another group might map some columns differently.
- **Undetected errors.** The checks miss some errors, above all exchanged measures. The documentation of each study remains the only proof.
