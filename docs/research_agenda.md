# Research Agenda: From a Harmonization Tool to a Paper

This document proposes how OpenDV-HCI can become a full research contribution
(target venues: CHI, TOCHI, *Behavior Research Methods*, *Research Synthesis
Methods*, *Scientific Data*). It separates **evidence that already exists in
this repository** (with the scripts that reproduce it) from **proposed
studies**, ranked by expected scientific value per unit of effort.

---

## 1. Framing

**Working title.** *What Can We Pool? Measuring and Repairing the
Comparability Gap in Open HCI Data.*

**Core argument.** Open HCI data is rarely reusable for evidence synthesis.
Shared files are not the obstacle; the dependent variables (DVs) inside them
are named, scaled and structured inconsistently. Automated harmonization
(schemas, fuzzy matching, LLMs) closes part of that gap but introduces
*silent* failure modes that change the scientific answer. A credible pipeline
has to measure its own error, abstain when unsure, and expose how much each
harmonization decision moves the result.

**Research questions.**

- **RQ1 — Fragmentation.** How much DV vocabulary do open datasets from one
  research area actually share after standardization?
- **RQ2 — Automated mapping.** How accurate is LLM-assisted DV mapping on
  real repositories, and can cheap plausibility constraints make it safe?
- **RQ3 — Analytic robustness.** How sensitive are pooled estimates to
  harmonization choices (mapping provenance, rescaling, unit of analysis,
  estimator, interval method)?
- **RQ4 — Silent failures.** Which failure modes of automated evidence
  synthesis are invisible in ordinary output, and how can a tool expose them?

**Contributions.**

1. A canonical DV schema (206 DVs in thematic clusters, with definitions,
   measurement metadata and item → construct structure) and an open, tested
   pipeline.
2. An empirical audit of 88 studies with open data (RQ1,
   [results](opendv_corpus.md)).
3. A leave-alias-out benchmark of DV mapping with language models, and a
   mapper that can decline (RQ2, `opendv/analysis/evaluate_llm_mapping.py`,
   `opendv/analysis/decision_benchmark.py`).
4. A harmonization multiverse showing how much pooled estimates depend on
   analytic choices (RQ3), seeded by `opendv/analysis/multiverse_analysis.py`.
5. A taxonomy of silent failures with concrete instances from this
   pipeline (RQ4) and the guards that now catch them.
6. A harmonization ladder and a conclusion-level evaluation of LLM
   harmonization: which cross-study relations each step (identical names,
   shared schema, curated mappings, LLM) makes estimable, and which
   conclusions survive when the LLM stands in for curation (§2.5,
   `opendv/analysis/construct_relations.py`).

---

## 2. Evidence already produced

All numbers below are reproducible from this repository; see the script named
in each row. "E1" uses real dataset columns (leave-alias-out against curated
mappings); "E2" holds out schema aliases. Model: `google/gemma-4-E2B-it`
(local, RTX 5080). Proportions are given with Wilson 95% CIs in
`analyses/output_llm_evaluation/`.

### 2.1 Silent failure modes found in the pipeline (RQ4)

| Failure mode | Instance | Effect before the fix | Guard now in place |
|---|---|---|---|
| Wrong estimator implementation | `trim_and_fill` mirrored every study on one side of the mean | Hackshaw (1998) data: 19 imputed studies vs. 7 in `metafor`. In the committed 11-study run every evaluated DV was "adjusted" (e.g. `retention_time` 85.4 → 33.8) | Duval & Tweedie L0/R0 implementation validated against `metafor::trimfill` (`tests/test_meta_analysis_reference.py`) |
| Imputation of empty rows | PCA composite median-imputed rows with no shared DV observed | `ehmi_for_all_chi26` counted 924,223 rows (mostly telemetry); PC1 "explained variance" 0.50 → 0.24 on real observations | Rows with no observed shared DV are dropped before imputation |
| Semantically absurd LLM mappings | Participant **age** → `retention_time`; a survey's **random seed** → `trust_rating`; total survey duration → `sart_total`; participant IDs → Godspeed intelligence | Pooled `retention_time` (k = 3) in the committed results was built partly from participant ages | Plausibility layer (`schemas/llm_plausibility_rules.yaml`): name, data-type and range rules, all rejections logged |
| Tautological causal edges | Item columns (`perceived_safety_item_0x`) entered the LiNGAM DAG next to their own scale score | DAG edges "item → scale" reported as causal structure | Construct → item hierarchy derived from the schema (`subitem_of`, `<construct>_item_NN`) |
| Silent no-ops | Bootstrap edge stability and PC skeleton returned nothing whenever DVs only partly overlapped | No stability estimate for the reported DAG | Both ran on the exact matrix the DAG was fit on; the causal step was removed in 4.0 (P6) |
| Silent data loss | `psych_conflict_handling` stores Likert answers as text labels ("Rather agree") | The study was in the committed 11-study run but contributed **0** numeric DVs | Declarative `value_labels` in mapping YAMLs; all 432 rows of each item recoded, unmatched labels counted |
| Silent truncation of a scale | LimeSurvey exports negative AOA answers as `neg1`/`neg2`; numeric coercion turned them into missing values | eHMI-for-All and ROADS lost 30% of AOA answers (1,868/6,480 and 749/2,484 cells), all of them negative, so the AOA means were biased upward | `negN` codes recoded to −N in survey-like tables, counted in `-quality.json` |
| Wrong scale assumption | The derived AOA usefulness/satisfying formula hard-coded the 1–5 midpoint (3) | For studies coding items −2…+2 the composite was shifted and then mis-rescaled | Each study's coding midpoint is used, so 1–5 and −2…+2 give identical scores (regression test) |
| Off-range scales read as 0–20 | Harmonization took the first listed alternative scale that held the data, and 0–20 came first | 1–5 Van der Laan answers (canonical −2…+2) became −1.7 with SD 0.1; 12 study means in six of the original studies were squeezed the same way (e.g. Running into Traffic's perceived safety −1.93 instead of +0.85 on −3…+3) | The narrowest common scale that holds every value is taken (regression test) |
| Reversed item keying | ROADS and eHMI-for-All store Van der Laan items with +2 at each item's first word; the registry's −2…+2 coding puts −2 there | Their usefulness and satisfying scores had the wrong sign (−0.5 and −0.9 instead of +0.5 and +0.9) and correlated −0.72 to −0.83 with SUS; found when a third study (+0.42) joined | `reverse_items` declared in both studies' mapping files; correlation with SUS is now a check worth running for every bipolar scale |
| Mixed units | One added study records crossing initiation times in ms, pooled with another study's seconds | A pooled estimate across units | `unit_conversions` in mapping files |
| Fit errors reported as non-invariance | lavaan refuses participant clusters when a study has one observation per participant; the error was reported as level "none" | Every scale shared with an added study showed "none", like a real misfit | Such scales are fitted without clusters (noted per row); an unfittable model is `not_fitted` |
| Anti-conservative intervals at small k | Most pooled DVs have k = 2–3 | Wald intervals far narrower than warranted | Hartung-Knapp-Sidik-Jonkman intervals reported next to Wald (validated against `metafor`, `test = "knha"`) |
| Studies that agree by chance | The factor of the Hartung-Knapp interval fell below 1 when studies agreed more closely than their sampling errors predict | 5 of 13 findings between different constructs and the only pooled effect of a manipulation that excluded 0 rested on such intervals, e.g. heart rate × temporal demand, r = 0.07 [0.04, 0.11] over three studies ([−0.36, 0.48] with the limit) | The factor is at least 1 (`test = "adhoc"` in `metafor`); the pre-registered tests keep the registered interval |
| Columns combined by the sign of their correlation | When several columns mapped to one DV, the batch averaged them and first flipped any that correlated negatively with an anchor column | AV Acceptance VR's three curated perceived-safety items were flipped to match LLM-mapped anxiety items; 28 column groups in the 23 studies would have been flipped | Never flip on the evidence of the data; leave such groups apart; never combine LLM columns with deterministic ones (2026-11-04 review) |
| An optimizer's copy of an answer | eHMI Optimization logs each rating twice, the optimizer's mental demand inverted (11 − answer) | Participant means of the two cancelled out; pooled `mental_demand` (k = 13) shifted | Per-file `drop_columns` table option |
| A score on the wrong scale | The registry scored raw NASA-TLX on its items' 0–20 coding; `TLX_SCORE` is 0–100 | Pooled `TLX_SCORE` (LLM-excluded) 5.95 instead of 34.7 | Subscales put on 0–100 before averaging; declared `scale_conversions` for narrower recording scales (WoZ's 0–10 TLX) |
| A baseline as the study's value | FOV Snap-Turn's eight FMS time points mapped to one DV could not be averaged | The minute-0 rating (mean 0.18) stood for a 20-minute VR session | Session average mapped; uncomposed duplicates averaged |
| The benchmark showed the answer | The prompt lists three aliases per candidate DV, including the held-out one | 86 of 265 E1 and 216 of 300 E2 items had it in view (E2 accuracy 0.82 vs. 0.74 without it) | Aliases equal to the queried column are hidden (no effect in the pipeline) |
| LLM data in LLM-excluded outputs | Composite items were read as real scale items; scores computed from LLM-mapped items had no provenance | Pooled `perceived_safety_item_04` (LLM-excluded) rested on 5 studies instead of 3, two of them LLM composites with wrong item positions | Composite items not read as scale items; scores inherit their items' provenance |
| Curated data dropped with an LLM column | Provenance was one category per study × DV, so one LLM-mapped column marked a DV whose other columns were curated; when several columns stood for one DV, the one with more rows won | 20 study × DV pairs: the LLM-excluded `mental_demand` pool left out five studies that report it (k = 14 instead of 19); with all mappings SenseCobot's EEG ratios were stacked with its NASA-TLX ratings (study mean 0.39 of 20, 17.5% of Fig. 4's weight) | Provenance per column; LLM columns left out column by column, and a study's curated column of a DV preferred over its LLM columns (2026-11-14, `tests/test_llm_column_exclusion.py`) |
| Another questionnaire read as the NASA-TLX | The plausibility rules check names, types and ranges, not the instrument. The LLM composed four VRNQ game-mechanics items of FOV Snap-Turn (physical movement, picking up items, using items, two-handed interaction; 1–7, higher = better) and two PXI enjoyment items of Gaze Platformer into NASA-TLX mental demand; neither study used the NASA-TLX | Fig. 4 (all mappings) pooled 21 studies, 7.73 [6.41, 9.05] (HKSJ), with FOV Snap-Turn at 28.9% of the weight; 55 more columns of the two studies were read as other DVs (e.g. eye-strain symptoms as pedestrian crossing time, IMI competence as TiA reliability) | Every column of the two studies without a schema DV locked as `meta_*` in its mapping (2026-11-14). Fig. 4 is now 19 curated studies, 8.14 [6.83, 9.45], the same pool as without LLM mappings, and is drawn from the LLM-excluded pool |
| LLM mappings checked only where they surfaced | Wrong LLM columns were locked one study at a time, after they showed up in a figure (Curved Dragging, FOV Snap-Turn, Gaze Platformer), so the errors found were the conspicuous ones | Of the 378 LLM-mapped columns the all-mappings analysis still pooled (22 studies; 56 of its 88 DVs had LLM rows), 34 had the right DV: in-situ precision 9.0% [6.5, 12.3] (Wilson), 14.0% [8.2, 22.8] of 86 decisions. The three STS-AD trust columns behind the `llm`-level finding mental demand × STS-AD trust were a driving-style rating, a usability item and a maximum motion-sickness rating; SenseCobot's NASA-TLX performance was 36 EEG band powers | Every pooled LLM column audited against its study's documentation, verdicts committed before the fixes (`analyses/llm_mapping_audit/`, 2026-11-15); right ones curated, wrong ones remapped or locked. Locking part of a table moved the LLM to its other columns (40 new wrong mappings), so the gate in the rerun repeats the inventory after the batch, SenseCobot is left out of the LLM step and eHMI on the car body is fully mapped. No LLM column is pooled now |
| A shared alias over a study mapping | osf_cwd6h's mapping sends `ArduinoData1` (its perceived-risk VAS) to `perceived_risk` and says it overrides the sensor schema; without `override_standard_aliases` the shared sensor alias won | The study's main DV never reached a pool; once the LLM audit locked its LLM-mapped demographic items it contributed no DV at all | Flag set (2026-11-15): perceived risk pools three studies. `opendv check-mapping` (PR #50) lists study aliases a shared schema captures first; across 88 studies this was the only DV target lost that way |
| A scale narrower than the DV's | Values inside the canonical range are taken to be on it, so 1–7 SART items under 0–20 subscales, a 5-point SAM under the 9-point, 0–10 and 1–5 risk ratings under a 1–100 VAS and a 0–21 NASA-TLX pass unconverted | Pooled perceived risk 2.88 from a 0–10 and a 1–5 rating; the instrument registry scored Running into Traffic's 0–21 TLX on 0–100 (total 3.89 instead of 18.52) | Declared `scale_conversions`, endpoint to endpoint (2026-11-15), from PR #50's scale screen and each study's documentation (Running into Traffic: the paper's workload means are reproduced on 0–21) |
| Samples counted as participants | osf_cwd6h's drive logs carry no participant id (it is their folder), so each of their 1,811,262 samples of perceived risk counted as a participant | The fixed-effect safety/trust subgroup pool gave osf_cwd6h 99.8% of its weight; the random-effects pools hardly moved | Participant ids from the log folders (`participant_from_file`, 2026-11-15): 27 participants. Since 4.0 every pool of means takes a study's variance from its participants (row below), and the PCA composite is gone |
| Answers counted as participants in the pooled means | Every pool of means used sd²/rows, although most studies ask each participant several times | Studies with many answers per person claimed too much precision, so the confidence intervals of single studies were too narrow and I² too high | Pools use the mean answer of each participant (4.0, `participant_level`); `--unit rows` keeps the old behaviour for comparison |
| An index that cannot differ between studies | The cross-study composite was a PCA over values that had been z-scored within each study | Every study mean was 0 by construction, so the comparison of studies showed nothing | Removed in 4.0 |
| Raw scales pooled by a second entry point | The catalog workflow pooled values without rescaling them, unlike `opendv analyze` | NASA-TLX answers on 0–100 and 0–20 entered one mean | Both entry points rescale (4.0) |
| Warnings that nobody read | The batch had reported 17 reversed items and several mixed scales in the held-out studies | 23 of 88 studies entered the corpus with undeclared scales, wrong units, summary rows or reversed items ([corrections](opendv_corpus.md#errors-that-the-comparison-found)) | `opendv check-data` lists these findings and compares every study with the others (4.0) |
| One text cell in a numeric column | A single comment or symbol made pandas read the whole column as text | 13 of 631 pairs of study and measure disappeared from the analysis without a message | A column is numeric if 90% of its cells are numbers, and `n_text` counts the others (4.0) |
| Values without a common unit | One study reports its takeover times as z-scores. Error rates are counts in some studies and shares in others | They entered pooled means | Neither is pooled. `check-data` reports z-scores and wrong units (4.0) |
| One of several conditions scored | In tables with one column per condition, the scoring read the first condition only | The SUS scores of two studies rested on a part of their answers | All conditions of a person are averaged (4.0) |
| Percentages read as weighted scores | One study reports its SSQ subscales in percent, and the mapping did not say so | The pooled SSQ subscales were 4 to 13% too low | The mapping of the corpus declares the percentages, and `check-data` reports sums that whole answers cannot give (4.0) |
| A study's own total among raw ones | One study computed its NASA-TLX total with weights. The total of another one correlates with the mean of its items at only r = 0.30, and it stands in a separate file | The first total was 4 points above the raw one. The second had an SD of 9 instead of 13 | A total computed from the items stands before a study's own, and `check-data` compares both, also across files (4.0) |
| One person under several labels | The files of one study spell the participants `P100`, `p100` and `p-102` | 40 participants had 82 labels, and 21 correlations between the files were missing | Labels that differ only in case, separators or leading zeros are one person (4.0) |
| Checks tested with the errors they were built for | The first test of `check-data` planted only scales that end at 5, 7, 10 or 20, and it left out exchanged measures that few other studies have | Reported: 50% of the shorter scales in one part and 19% of the exchanged measures. A review found 1% for other scales and 8.5% of the exchanged measures | The checks use the counts of all answers, and the test covers every case ([rates](opendv_corpus.md#how-many-errors-do-the-checks-find)) |
| Each item read on its own scale | The scale was read from the answers to a single item, so NASA-TLX answers from 0 to 100 that never exceeded 21 counted as answers from 0 to 20 | No published value changed | The items of a questionnaire share their scale (4.0) |
| A model that cannot decline | The generative model had to name one of eight measures for every column | 1,214 of its 1,395 answers in the development studies were wrong | The new mappers can answer "none of these" (4.0) |
| One constant item | Physical demand is 0 for every participant of NL2TAP | The NASA-TLX was not tested for invariance in any study | The study is left out of this test and named (4.0) |
| Fixed-effect meta-regression | The slope test ignored residual heterogeneity | p < .05 for 60% of null slopes (τ = 0.5, k = 6); 36 of 50 DVs "significant" | Random-effects meta-regression with the Knapp-Hartung test |
| Participant ids from the wrong column | Aggregation used the first ID-like column | eHMI for All lost every survey DV at the participant level | Declared participant columns for all studies (23 then, 39 now) |
| An implausible questionnaire coding | The instrument registry took the first coding that holds every answer; Running into Traffic's NASA-TLX subscales run 0..21, which only 0–100 holds | Its `TLX_SCORE` was 3.89 instead of 18.52, in the development pool | A coding four or more times wider than one the answers miss by a single point is not used; the answers are read on the narrow coding widened by that point, 0–21 (2026-11-15, `tests/test_scale_plausibility.py`). Running into Traffic's mapping now also declares 0–21 → 0–20 (row above); the rule is for studies whose scale nobody declared |
| A scale read off the data | Values on no common scale were rescaled from their observed minimum and maximum | Music Intensity's NASA-TLX totals (193–1493, formula unstated) became 0–100 with a mean set by their spread (corpus only) | Such values are not pooled; the scale note says why (2026-11-15) |
| Undeclared scales in held-out mappings | Six held-out mappings note NASA-TLX scales of 1–10, 1–9, 1–7 or 0–1 but declare no `scale_conversions`; a partial TLX was captured by the shared alias `tlxscore` | Pooled as 0–20 subscales and 0–100 totals, pulling the corpus's NASA-TLX means down | Corrected copies for the corpus (`analyses/opendv_corpus/corrections.py`; the frozen mappings stay as they were); a scale audit flags values that stay in the bottom half of a DV's range |

### 2.2 LLM mapping is weak on real columns; plausibility checks are cheap (RQ2)

Pilot results (10 studies, fuzzy shortlist, plausibility rules v1.0, before
any tuning; superseded by the final table in §2.4):

| Metric | E1 unchecked | E1 checked | E2 unchecked | E2 checked |
|---|---|---|---|---|
| Gold DV in the candidate shortlist | 42% (45/106) | — | 77% (230/300) | — |
| Accuracy on true DV columns | 18% | 16% | 55% | 55% |
| Precision of accepted DV mappings | 21% | 25% | 62% | 62% |
| Curated non-DV columns mapped to a DV | 41% (7/17) | 24% (4/17) | — | — |
| Blocklisted non-DVs mapped to a DV | 41% (18/44) | 5% (2/44) | — | — |
| True mappings lost to the check | — | 2/19 | — | 2/166 (1.2%); 1/166 (0.6%) with rules v1.1 |

With rules v1.1 every other number in the table is unchanged; the model's
answers are identical across runs (greedy decoding). The two E1 losses are
STS-AD items stored as text labels ("strongly agree"). The `value_labels`
recoding added afterwards makes them numeric, so the check no longer rejects
them in a recoded run.

Readings:

- **Retrieval, not generation, is the bottleneck.** For 58% of real columns
  the correct DV never reaches the model, because the fuzzy-string shortlist
  misses it. Ranking DVs by their *definitions* instead (§2.4) fixes most of
  this.
- **A small local model is not safe as an unsupervised mapper.** With the
  fuzzy shortlist only about one in four accepted DV mappings is correct on
  real columns. Even with definition retrieval it is 59% (§2.4). LLM-deduced
  rows must be quarantined (the `*_llm_excluded` outputs) or human-reviewed.
  A larger model does not change this. On the full benchmark E4B (8 B)
  raises E1 accuracy from 25% to 43%, but it maps as many curated non-DV
  columns to a DV (63%), so only 22% of its accepted mappings are right
  (§2.4).
- **The plausibility layer removes the most damaging errors** (ages, seeds,
  IDs, timestamps, free text) at about 1% cost on genuine DV names. Its two
  E2 false rejections led to one rule refinement (v1.1, documented in the
  YAML); `tia_id` remains a known trade-off of the identifier rule.

### 2.4 Definition-aware retrieval more than doubles LLM mapping quality (RQ2)

`opendv/dv_retrieval.py` ranks DVs by character n-gram TF-IDF similarity to
their definitions: the mean of a name similarity (id, label, aliases,
instruments) and a full-definition similarity (adding notes, cluster and
unit). It needs no model download, only scikit-learn.

**Rerun after the 2026-11-04 review.** Until then the prompt listed each
candidate DV's first three schema aliases including the held-out one, for
86 of 265 E1 and 216 of 300 E2 items, and E1 skipped the unit conversions
the pipeline applies before the LLM step. The rerun on the 23 development
studies (definition shortlist, rules v1.3, the default sample of 40 items
per source and label kind) gives:

| Metric | before the fix | rerun |
|---|---|---|
| E1 accuracy on true DV columns | 45% (120/265) | 41% (105/255) |
| E1 precision of accepted DV mappings | 37% (120/323) | 31% (105/340) |
| E1 curated non-DVs mapped to a DV (checked) | 52% | 50% |
| E1 abstentions on DV columns (checked) | 21% | 10% |
| E2 accuracy | 68% (203/300) | 60% (181/300) |
| E2 precision | 74% | 65% |

Fewer abstentions and more wrong answers on DV columns: with milliseconds
converted to seconds, wrong suggestions for crossing times now pass the
range check, as they do in the pipeline. The tables below are the earlier
runs and overstate accuracy on columns whose name is a schema alias.

Final evaluation (11 studies, rules v1.2, Gemma-4-E2B, check on; E1:
106 real DV columns, 69 non-DV columns; E2: 300 schema aliases):

| Metric | fuzzy shortlist | definition shortlist (default) |
|---|---|---|
| E1 recall@8 (gold DV among candidates) | 42% (44/106) | 83% (88/106) |
| E1 accuracy on true DV columns | 18% | 49% |
| E1 precision of accepted DV mappings | 23% (19/83) | 60% (52/87) |
| E1 curated non-DVs mapped to a DV, unchecked → checked | 30% → 17% | 74% → 30% |
| E1 blocklisted non-DVs mapped to a DV, unchecked → checked | 41% → 4% | 54% → 7% |
| E2 accuracy | 55% | 67% |
| E2 precision | 62% | 75% |
| True mappings lost to the check (E1; E2) | 0/19; 1/166 | 0/52; 0/200 |

Rank fusion of the two retrievers is worse than definition retrieval alone
(E1 recall@8 55%).

**Dense retrieval (P2, 2026-10-18).** Sentence embeddings of the same
definitions, same leave-alias-out items, CPU, no tuning
(`opendv/analysis/evaluate_shortlist_retrieval.py --dense-model ...`):

| E1 (106 real columns) | recall@1 | recall@3 | recall@8 [95% CI] |
|---|---|---|---|
| TF-IDF definitions | 56% | 59% | 83% [75, 89] |
| bge-small-en-v1.5 | 72% | 94% | 97% [92, 99] |
| multilingual-e5-small | 75% | 85% | 95% [89, 98] |
| TF-IDF + bge (rank fusion) | 58% | 86% | 97% [92, 99] |

On E2 (300 schema aliases) recall@8 rises from 84% to 88% (bge), 91%
(fusion) and 92% (e5). The dense model alone can miss exact lexical matches
("MentalDemand" ranks `sart_demand` first), so the pipeline option
`--llm-shortlist dense` uses the fusion. The TF-IDF blend weight was tuned on
the E1 items and the dense models were not, so the comparison if anything
favours TF-IDF.

**End to end, higher recall did not help (2026-10-19).** Same LLM
(Gemma-4-E2B), plausibility check on, same 101 real DV columns (E1; the
items changed slightly with the UEQ-S remapping) and 300 schema aliases (E2):

| | fuzzy | definition (default) | dense (fused) |
|---|---|---|---|
| E1 gold DV among candidates | 39 | 83 | 97 |
| E1 correct mappings | 17 | 52 | 41 |
| E1 precision of accepted DV mappings | 22% | 62% | 47% |
| E1 true mappings lost to the check | 0 | 0 | 3 |
| E2 correct mappings | 169 | 203 | 196 |

Paired on the same items, definition vs. dense differs by 25 vs. 14 E1
columns that only one of them gets right (exact McNemar p = 0.11; E2 34 vs.
27, p = 0.44). The mechanism is visible: on the 83 E1 columns whose gold DV
is in *both* shortlists the model picks it 52 times from the TF-IDF list but
33 times from the fused list, while it picks 11 of the 14 gold DVs that only
dense retrieval surfaces. Dense candidates are semantically closer to each
other, and a 2B model confuses near-synonyms. Recall@k is therefore not a
sufficient objective for the shortlist (cf. P3): candidate *diversity* and
ordering matter. TF-IDF stays the default; `--llm-shortlist dense` remains
available. Next: append only the dense-only candidates to the TF-IDF list,
or use dense retrieval to decide when to abstain.

**Pre-specified follow-up (written 2026-10-24, before running it).** The
*mixed* shortlist keeps the TF-IDF top 6 in order and gives the last 2 of 8
slots to the best dense candidates not among them
(`opendv.dv_retrieval.mix_rankings`, `N_DENSE_EXTRA = 2`).
Hypothesis: it keeps most of the recall gain while the model chooses as
well as from the TF-IDF list. Primary outcome: E1 correct mappings with
the check on, mixed vs. definition, paired exact McNemar test on the same
items (two-sided, α = 0.05). Secondary: E1 precision of accepted mappings,
true mappings lost to the check, E2 correct mappings. Same model, items,
seed and harness as the 2026-10-19 runs. A variant with 4 dense slots
(`mixed4`) is exploratory. The default changes only if mixed is not worse
than definition on E1 correct mappings and precision and loses no true
mapping.

**Result (2026-10-24).** The mixed list keeps nearly all of the recall
(gold DV in the top 8 for 96 of 101 real columns, vs. 83 for TF-IDF and 98
for dense), but the model maps fewer columns correctly:

| E1 (101 real DV columns), check on | definition | mixed (primary) | mixed4 (exploratory) | dense |
|---|---|---|---|---|
| Correct mappings | 52 | 46 | 36 | 41 |
| Paired exact McNemar vs. definition | | p = 0.38 | p = 0.020 | p = 0.11 |
| Precision of accepted mappings | 62% | 52% | 41% | 47% |
| True mappings lost to the check | 0 | 0 | 2 | 3 |
| E2 correct (of 300) | 203 | 206 | 210 | 196 |

The primary hypothesis is not supported, so TF-IDF stays the default. The
loss is not noise: of the 19 E1 columns that definition maps correctly and
mixed does not, 18 went to one of the two added dense candidates, almost
always the scale-level DV instead of the item (`SUS3`…`SUS10` mapped to
`usability`). Dense retrieval adds the parent construct, and the small model
prefers it over the item. The shortlist should therefore respect the
construct hierarchy (never offer a scale together with its own items, or
decide scale vs. item in a separate step) rather than chase recall. This
also ties the retrieval result to the construct/instrument/item conflation
in the schema.

A GPU-only rerun of the definition baseline (the 2026-10-19 run had part of
the model offloaded to the CPU) gave the same LLM answer on all 470 items:
generation is deterministic (greedy decoding) and the comparisons above are
on equal terms.

**Pre-specified follow-up (written 2026-10-25, before running it).** The
*hierarchy filter* (`opendv.dv_retrieval.apply_hierarchy`) walks a ranking
and skips a candidate when its scale or one of its own items is already
listed, so the higher-ranked of the two stays and lower candidates fill the
slot. Scale/item pairs come from the instrument registry, `subitem_of` and
the `<construct>_item_NN` convention (`construct_hierarchy`).
Hypothesis: with the filter, the dense fusion's recall gain turns into
correct mappings. Primary outcome: E1 correct mappings with the check on,
`dense_h` (fusion + filter, pipeline option `--llm-shortlist hierarchical`)
vs. definition, paired exact McNemar (two-sided, α = 0.05). Secondary: E1
precision, true mappings lost to the check, E2 correct mappings.
Exploratory: `definition_h` (filter on the TF-IDF list) and `mixed_h`. Same
model, items, seed and harness as before. The default becomes
`hierarchical` only if `dense_h` has more E1 correct mappings than
definition, precision at least as high, and loses no true mapping; the
p-value is reported either way.

**Result (2026-10-25).**

| E1 (101 real DV columns), check on | definition | dense_h (primary) | mixed_h (expl.) | definition_h (expl.) |
|---|---|---|---|---|
| Gold DV among candidates | 83 | 96 | 95 | 82 |
| Correct mappings | 52 | 61 | 65 | 55 |
| Paired exact McNemar vs. definition | | p = 0.14 (19 vs. 10 discordant) | p = 0.004 (16 vs. 3) | p = 0.38 |
| Precision of accepted mappings | 62% | 73% | 76% | 62% |
| True mappings lost to the check | 0 | 4 | 4 | 4 |
| E2 correct (of 300) | 203 | 201 | 205 | 195 (p = 0.021) |

The filter reverses the dense-retrieval result: with scale/item conflicts
removed, more recall now means more correct mappings (dense 41 → dense_h
61; mixed 46 → mixed_h 65), and precision rises to 73–76%.

The pre-specified decision rule is **not met**: dense_h has more correct
mappings (not significantly, p = 0.14) and higher precision, but "loses" 4
true mappings to the check. All filtered variants lose the same 4:
eHMI-for-All's `PerSafe01`–`04`, which the check screens out *before* the
LLM as non-numeric in every condition. Without the filter the LLM picked
the scale (`perceived_safety`, wrong) for them; with it, the item (right),
so the unchecked answer became correct while the checked result stayed
"unmapped". The criterion therefore counted columns the deployed pipeline
never maps under any shortlist; the rule was nonetheless pre-specified, so
the default stays `definition`. `mixed_h` is the best variant, but it is
exploratory and one of several comparisons on the same items (p = 0.004
survives a Bonferroni correction for the six comparisons run so far); it
needs a confirmatory test on new items (P1's held-out split). Applying the
filter to the TF-IDF list alone gains little on E1 and loses 8 schema
aliases on E2, where the scale is often the right answer.

**Data bug found on the way.** The screened columns are non-numeric because
eHMI-for-All exports negative answers as `1neg`/`2neg`/`3neg` (suffix), a
LimeSurvey variant that `recode_negative_answer_codes` (prefix `negN` only)
did not recognize. The four perceived-safety items therefore stayed text
columns and were left out of every analysis of that study (14–24% of their
answers carry a suffix code). Fixed on 2026-10-25: the items now enter with
all 720 answers, and each pooled perceived-safety item gains a study
(k 4 → 5, or 5 → 6 for item 1); other pooled estimates are unchanged.

**Post hoc, after the fix (2026-10-25).** Rerunning the same harness on the
corrected data (labelled post hoc: the pre-specified test above stands):

| E1 (101 real DV columns), check on | definition | dense_h | mixed_h |
|---|---|---|---|
| Correct mappings | 52 | 65 | 69 |
| Paired exact McNemar vs. definition | | p = 0.035 (23 vs. 10) | p < 0.001 (20 vs. 3) |
| Precision of accepted mappings | 60% | 76% | 78% |
| True mappings lost to the check | 0 | 0 | 0 |

With the `PerSafe` columns now reaching the LLM, the "lost" mappings
disappear: TF-IDF maps them to the scale (wrong, so its precision falls
from 62% to 59%) and the filtered lists to the item (right). On the
corrected data dense_h would meet the pre-specified rule. Because this was
not the pre-specified test, `definition` remains the default; a
confirmatory evaluation on new datasets (P1) should test `hierarchical`
(dense_h) as its primary hypothesis.

**Confirmatory test (2026-10-26, pre-registered in
`docs/preregistration_confirmatory_shortlist.md`).** On 168 DV columns of
seven new, non-automotive studies with frozen gold labels, `dense_h` mapped
53 correctly and `definition` 55 (8 vs. 10 discordant, p = 0.81); `mixed_h`
56 (p = 1.0). The post hoc advantage does not replicate, and `definition`
stays the default. All shortlists do much worse on new studies than on the
development set: 33% of DV columns correct (51% before), 35% precision (59%),
gold among the candidates for 68% (82%). The losses come from outside the
shortlist: text answer codes screened out before the LLM, long
question-text headers, and wrong choices although the right DV was offered
(44 of 78 errors). Details: `docs/confirmatory_shortlist_results.md`.

**Post hoc, after fixing two of those gaps (2026-11-03).** This is not part of the
pre-registered test, and header matching was designed on these studies'
headers. Answer codes and (since 2026-11-04) `True`/`False` columns are now
recoded before the screen, so 29 of the 31 screened DV columns reach the
LLM. `definition` then maps 64 columns correctly (8 more Hoffman trust items
and the VR study's `Success`, none lost, p = 0.004), while `dense_h` and
`mixed_h` reach 54 and 57, so the shortlist conclusion holds. Header
matching against instrument item wording assigns 45 question-text columns
(Hi-Audio, VR; English and German), all correct, with no non-DV column
matched. Header matching first and the LLM for the rest gives 106 correct
with `definition` (precision 60% [53, 67], up from 36%). New studies are
needed to confirm both gains. Still open: the LLM's wrong choices among
correct candidates, and the name rule that screens the VR study's `Time`.

**Reproducibility of LLM results (2026-11-04).** Two ways for a rerun to
change without any input changing were found and closed. (1) A failed
generation call (e.g. CUDA out of memory on a shared GPU) was logged at
DEBUG and counted as an abstention; in one development batch it silently
removed all 32 FACT-AV LLM mappings. Failures are now recorded, retried once
after an out-of-memory error, reported in `run_summary.json`, and make the
benchmark harness exit with an error. (2) The prompt's manuscript context was
fetched live from the DOI landing page, which served a different PDF excerpt
for Hi-Audio in one run and changed 41 `mixed_h` answers. Fetched text is now
cached per source and shared by the batch and every shortlist, and each
source's context fingerprint is recorded. Neither problem affected the
committed results: no committed run shows the fast unanswered calls a
failure leaves, and the three pre-registered shortlist runs logged the same
PDF context. A full development rerun with both fixes reproduced every
benchmark item of the three shortlists.

**Twelve added studies (2026-11-04, not pre-registered).** Twelve open-data
studies joined the development set (`docs/open_data_candidates.md`). Their
curated mappings were committed before any LLM run on them, and none of the
current methods was tuned on them, so their first benchmark run is reported
apart from the original 11 (`evaluate_llm_mapping.py --subset`):

| E1, check on | definition | dense_h | mixed_h |
|---|---|---|---|
| Correct, of 164 DV columns | 68 (41%) | 70 (43%) | 70 (43%) |
| Paired exact McNemar vs. definition | | p = 0.85 (15 vs. 13) | p = 0.81 (10 vs. 8) |
| Gold among the candidates | 77% | 78% | 73% |
| Precision of accepted mappings | 29% | 30% | 29% |
| Curated non-DVs mapped to a DV | 54% | 54% | 56% |
| Original 11 studies: correct, of 101 | 52 | 65 | 69 |

Rerun after the 2026-11-04 review (held-out alias no longer shown, unit and
scale conversions applied, rules 1.3; the review fixes changed the DV
columns of four studies, so there are 155 and 100):

| E1, check on | definition | dense_h | mixed_h |
|---|---|---|---|
| 12 added studies: correct, of 155 | 57 (37%) | 63 (41%) | 62 (40%) |
| Paired exact McNemar vs. definition | | p = 0.34 (17 vs. 11) | p = 0.27 (9 vs. 4) |
| Precision of accepted mappings | 23% | 25% | 24% |
| Original 11 studies: correct, of 100 | 48 | 63 (p = 0.011) | 60 (p = 0.023) |
| All 23: correct, of 255 | 105 (41%) | 126 (49%, p = 0.009) | 122 (48%, p = 0.008) |
| All 23: precision | 31% | 37% | 36% |
| E2 accuracy, of 300 | 60% | 56% | 62% |

The fix cost `definition` more than the filtered dense shortlists, which now
lead over all 23 studies. The lead comes from the original 11 studies, on
which they were designed; on the 12 added studies, as in the pre-registered
confirmatory test, it is not significant. `definition` therefore stays the
default.

Rerun on 2026-11-08 with every column asked about (`--max-per-source 1000`,
the committed `analyses/output_llm_evaluation/`), after schema 3.3 added
`touch_offset` and road_bumps_touch got a curated mapping (102 and 156 DV
columns): `definition` 105 of 258 (41%), `dense_h` 127 (49%; 41 vs. 19,
p = 0.006), `mixed_h` 122 (47%; 27 vs. 10, p = 0.008). Original 11: 49,
64 (p = 0.011) and 61 (p = 0.023) of 102; 12 added: 56, 63 (p = 0.27) and
61 (p = 0.27) of 156. E2: 183, 184 and 192 of 300. The conclusion is the
same. One added DV in the schema also changes the LLM's answers in studies
whose mappings did not change: 19 column mappings of the 39-study batch in
five studies (see the changelog).

Rerun on 2026-11-14 after every column of FOV Snap-Turn and Gaze Platformer
without a schema DV was locked (VRNQ, PXI, IMI and eye-strain items, exposure
time): the DV results repeat, and no other answer changed. The 76 columns
become curated non-DV items. Unchecked, the LLM maps all 76 to a DV; the
check stops 1 (`definition`, `dense_h`) or 2 (`mixed_h`). The VRNQ
game-mechanics and PXI enjoyment items become mental demand, eye-strain
symptoms the SSQ total or pedestrian crossing time. With `definition`,
curated non-DVs mapped to a DV rise from 59% (196 of 332) to 66% (271 of
408) and precision falls from 25% to 21%: more of the pattern described
below, questionnaires the schema does not cover.

**In situ the LLM is worse than the benchmark says (2026-11-15).** The
benchmark asks about columns a curator mapped, half of them DV columns. The
columns the LLM maps in the pipeline are the ones nobody mapped, mostly not
DVs. An audit of every LLM-mapped column the all-mappings analysis pooled
(378 columns of 22 studies, verdicts from each study's documentation,
committed before any fix; `analyses/llm_mapping_audit/`) found 34 with the
right DV: 9.0% [6.5, 12.3] (Wilson; 9.5% leaving out the 19 columns the
documentation does not settle), 14.0% [8.2, 22.8] of the 86 decisions. 276
had no schema DV at all: EEG band powers, heart-rate statistics, IMI and
VRNQ-like questionnaires, design preferences, demographics. The right ones
are columns whose names already say what they are (Faas perceived-safety
items, UEQ-S pragmatic items, TiA trust items). After the fixes the audit's
curated columns join the gold set: with `definition` the LLM gives the
curated DV for 110 of 301 DV columns (37%; 5 of the 43 new ones, osf_cwd6h's
perceived risk among them), `dense_h` 138 (47 vs. 19 discordant, p = 0.001),
`mixed_h` 130 (30 vs. 10, p = 0.002); checked precision 16%, 21% and 20%; curated non-DVs mapped to a
DV 392, 381 and 380 of 540. On the 16 added studies 71 of 423 as before, and
the LLM maps 206 of the 217 newly locked non-DV columns to a DV after the
check (precision 13.7% → 9.8%). Locking only the wrong columns of a table is
not stable either: the LLM then mapped 40 other columns of two studies, none
of them right (round 2 of the audit).

In the first run the original 11 studies' items were identical to the
previous run, and, as in the confirmatory test, the filtered dense shortlists
did not beat `definition` on studies they were not tuned on. Three patterns
accounted for 80 of `definition`'s 96 errors:

- **Item numbers misread (31).** Zero-based SUS items (`sus0`–`sus9`) are
  mapped one item too low, and the numbered NASA-TLX columns `TLX 2`–`TLX 6`
  all become mental demand.
- **An abbreviation the shortlist misses (27).** `CIT_*` (crossing initiation
  time) does not bring `crossing_initiation_time` into the candidates. The LLM
  picks trust items instead, which the range check rejects (the values are
  milliseconds).
- **A scale for its parts (22).** SART items become the SART total,
  perceived-safety items the scale, NASA-TLX subscales the TLX score.

Precision falls mainly because columns of questionnaires the schema does not
cover (ATI, MSSQ, privacy concern), demographics and condition aggregates are
mapped to some DV. Any fix for these patterns would be designed on these
studies, so confirming it needs another held-out set.

**A larger model on the same benchmark (2026-11-17, pre-specified in
`docs/model_comparison_design.md`).** `gemma-4-E4B-it` (8 B parameters, run
on the 16 GB GPU with its per-layer embeddings on the CPU) against E2B on the
full benchmark: E1 over the 39 studies (724 DV and 1,136 curated non-DV
columns) and E2's 300 aliases, both shortlists, the same prompts. Answers are
paired by item; intervals resample studies (E2: the aliases' DVs), p comes
from a permutation test that swaps the two models' answers within studies,
and Holm runs over the 12 E1 tests (E2's 4 separately). Outputs in
`analyses/output_llm_evaluation/model_comparison/`.

| Checked answers | `definition`: E2B | E4B | E4B − E2B [95% CI] | Holm p | `dense_h`: E2B | E4B | E4B − E2B [95% CI] | Holm p |
|---|---|---|---|---|---|---|---|---|
| E1 accuracy on DV columns | 25.0% (181) | 43.1% (312) | +18.1 [8.2, 28.2] | 0.001 | 32.2% (233) | 44.3% (321) | +12.2 [3.5, 21.4] | 0.070 |
| E1 curated non-DVs mapped to a DV | 62.9% (714) | 63.4% (720) | +0.5 [−1.8, 3.0] | 1.0 | 57.2% (650) | 62.2% (707) | +5.0 [0.6, 10.5] | 0.31 |
| E1 precision of accepted DV mappings | 13.0% | 22.3% | +9.3 [3.5, 16.8] | 0.002 | 17.8% | 22.7% | +4.9 [−0.05, 10.9] | 0.43 |
| E2 accuracy | 61.0% (183) | 71.7% (215) | +10.7 [5.5, 15.9] | < 0.001 | 61.3% (184) | 75.7% (227) | +14.3 [9.8, 19.1] | < 0.001 |

- **The hypothesis holds for `definition`, not at the pre-specified level
  for `dense_h`.** With `definition` E4B gets 149 DV columns right that E2B
  gets wrong, and E2B 18 that E4B gets wrong. With `dense_h` it is 117
  against 29: the interval excludes zero, but p = 0.009 becomes 0.070 after
  Holm. Unchecked answers give the same accuracy differences.
- **A larger model chooses better but does not abstain more.** E4B maps as
  many curated non-DV columns to a DV (63%; unchecked 88% against 92%, Holm
  0.37), so precision rises only through the right answers, to 22%: four in
  five accepted mappings are still wrong. In the pipeline, where most columns
  the LLM sees are not DVs (the audit above), that is the number that
  matters.
- **Half the `definition` gain is two studies:** driving style (+37), whose
  Godspeed semantic-differential items E2B maps to crossing time, brake
  reaction time or skin conductance, and music tempo (+33), whose NASA-TLX
  subscale columns E2B makes all mental demand ("item numbers misread",
  above). 23 studies gain, 2 lose and 13 do not change; the study-level
  interval includes this concentration. "A scale for its parts" remains:
  E4B maps FACT-AV's SART items to the SART total (−4).
- **By half:** first 23 studies 36.5% → 49.8% (`definition`) and
  45.8% → 53.8% (`dense_h`); added 16 studies 16.8% → 38.3% and
  22.5% → 37.6%. When the gold DV is in the shortlist (542 of 724 columns
  with `definition`, 519 with `dense_h`), E4B picks it 58% and 62% of the
  time, E2B 33% and 45%.
- **Mostly not new evidence for `definition`.** 680 of the 724 DV columns
  were items of the schema-stability test (§2.6), whose E4B result motivated
  this one. On the 44 DV columns the audit added since, E4B is no better
  (2 against 5 right with `definition`, 9 against 11 with `dense_h`), and it
  maps 96% and 93% of the 348 new curated non-DV columns to a DV (E2B 93%
  and 79%). New are `dense_h`, E2 and the precision and non-DV outcomes.
- **Checks.** The E2B reruns reproduce the committed outputs answer for
  answer (3,452 items). The 1,500 prompts also asked in §2.6 get the same
  answers from the same model there and here (E2B with both shortlists, E4B
  with `definition`), so E4B with CPU per-layer embeddings is as
  reproducible as E2B. No generation errors; E4B peaked at 10.1 GB of GPU
  memory and took 28–39 minutes per run.

**Exploratory, added after the runs: with E4B the shortlist matters less.**
`dense_h` minus `definition` (accuracy, checked, all 39 studies, resampling
studies) is +7.2 points [−0.4, 13.4] for E2B (p = 0.09; the item-level test
on the first 23 studies above gave p = 0.001) and +1.2 [−6.4, 7.5] for E4B.
The difference between the two models' gains is −5.9 [−12.0, −0.9]. Part of
`dense_h`'s lead looks like help for a small model's choices: E4B picks from
the `definition` shortlist about as well as from `dense_h`. Not tested; P1
should cross shortlists with models.

**Deviations from the design note.** Items, conditions, outcomes and tests
are as written. After the note, and before any E4B answer, two safeguards for
the shared GPU were added (wait for free GPU memory before each run; stop
after 20 failed generations in a row); neither changes an answer. The first
attempt stopped before its first answer, because the worktree lacked the local
study folders (`data/raw/development`). Accuracy has 38 study clusters, not
39: one study has no DV column. Seconds per prompt are not comparable between
the models: the E2B runs mostly shared the GPU with other jobs and the E4B runs
did not (the one E2B run without competition, `dense_h` on the added 16, took
19 minutes against E4B's 28).

**Trade-off.** Because a plausible-looking candidate is always available, the
model maps non-DV columns more often with the definition shortlist (74% of
curated non-DVs, unchecked). The plausibility check more than halves that
rate (to 30%). In the deployed pipeline, where the older LLM-exclusion list
also applies, 2 of 23 curated non-DV columns end up mapped:
Scrolling-in-the-Deep's context variables `Current_Activity` and
`Multitasking`. A third, the 0/1 indicator `At_Home`, has been rejected
since rules v1.2, because a 0/1 column is never accepted for a rating-scale
DV. No true DV column is blocked.

**Caveat.** The 50/50 blend weight was chosen on the 10-study pilot items, so
P1 must confirm it on a held-out split.

### 2.3 Pooled estimates depend on harmonization choices (RQ3)

This section describes runs over the 39 development studies. Their output files were
removed in 4.0 and are in commit `58a91dc`. The multiverse of the 88-study corpus is in
`analyses/opendv_corpus/multiverse/`.

The multiverse crosses five binary choices (32 specifications). Results for
the 39 development studies (rerun of 2026-11-15 after the LLM-mapping audit,
`analyses/output_multiverse/`; the 23-study run after the 2026-11-04 review
fixes in parentheses). Since 2026-11-14 the "without LLM" arm leaves out
LLM-mapped columns one by one and keeps a study's curated columns of the same
DV, and the "all" arm sets a study's LLM columns aside where it has a curated
column of the DV. Since the audit no LLM-mapped column is left to pool, so the
two arms give the same pools and the multiverse varies four choices in
effect:

- **Scale harmonization now decides the NASA-TLX subscales.** With 23
  studies `mental_demand` was robust: all 32 estimates lay in 7.35–8.13 and
  every interval covered the default. With 39 studies (k = 19 in every
  specification) the estimates range from 8.20 to 17.54 and 44% of the
  intervals miss the default. The harmonized specifications stay together
  (8.20–8.25; 8.12–8.15 until Longitudinal US/DE's web study joined on
  2026-11-16); the raw ones (15.5–17.5) pool six added studies' 0–100
  ratings with 0–20 ones. Until FOV Snap-Turn's and Gaze Platformer's
  questionnaire items were locked (later on 2026-11-14) the specifications
  with LLM mappings had k = 21 and the range was 7.73–17.48 (harmonized
  7.73–8.16, raw 13.3–17.5): their 1–7 VRNQ and PXI items, read as mental
  demand, pulled the estimate down.
  Before 2026-11-14 the range was 7.44–21.12 over k = 14–21: five studies
  with a curated mental-demand column next to an LLM-mapped one were
  missing from the LLM-excluded specifications, and SenseCobot's EEG ratios
  were pooled with its ratings in the others.
  Effort, frustration, temporal and physical demand and performance behave
  the same (harmonized ranges within 1, raw ones 13–23). A choice that did
  not matter for 23 studies decides the estimate once studies with another
  response format join.
- **Robust:** the NASA-TLX total `TLX_SCORE` (k = 13), 39.12–39.17 on its
  0–100 scale (27.4–34.7), every interval covering the default; SUS
  `usability` (k = 6), 74.24–74.42. Until 2026-11-15 Running into Traffic's
  total was scored on 0–100 (3.89 instead of 18.52): its subscales run 0–21,
  which fits no coding the registry knew (37.98–38.03). Until the audit (2026-11-15) the
  specifications with LLM mappings added SenseCobot's EEG features and its
  undocumented `NASA_3` as a 14th TLX total (35.46–38.03). Until Curved Dragging's end-point
  columns were locked (2026-11-14) the range was 32.95–38.69 (k = 11–14):
  the LLM read Curved Dragging's effective target width, in degrees, as the
  NASA-TLX total, and that column displaced the study's total computed from
  its curated subscales. Until the per-column exclusion of the same day it
  was 35.46–38.50 (k = 12–14) and `usability` 74.2–75.5 (k = 5–6): in-car VR
  gain's total and ROADS' SUS score, computed from curated items, were left
  out without LLM mappings because another column of their items' DVs was
  LLM-mapped.
- **Fragile:**
  - `perceived_safety` (k = 10) moves from 1.32 to 2.67, entirely with
    scale harmonization (raw 2.65–2.67, harmonized 1.32–1.34; 1.38–2.72
    until Longitudinal US/DE's web files were scored on 2026-11-16); 6% of the
    intervals miss the default. Until the audit the Faas items of 3D
    display, FACT-AV and Longitudinal US/DE were LLM-mapped, so k was 7
    without and 11 with LLM mappings (with osf_cwd6h's self-rated driving
    safety), the range 1.18–3.12 (0.93 to 4.04) and 28% of the intervals
    missed the default (28%);
  - `understanding_rating` (k = 5) is 3.77 in every specification. Until the
    audit it ranged from 3.80 to 5.73 (3.71–7.56), by scale harmonization
    alone: FACT-AV's SART understanding sum (3–21) reached it through the
    shared alias `Understanding`, against the intent of FACT-AV's mapping
    file, whose one line named a column the data do not have.

  Before 2026-11-08 the two ranges were 0.85–3.70 and 3.51–7.64: wrong LLM
  mappings of road_bumps_touch (a speed bin as perceived safety) and ARTV
  ornaments widened them, and both studies' columns are no longer offered
  to the LLM.
- **Fragility from LLM rows (until the audit):** with LLM-mapped columns
  included, `task_completion_time` spanned 6.1 to 685 (to 1,331), because
  the LLM mapped AV Prevalence's decision times, in milliseconds, which its
  curated mapping leaves out (locked since 2026-11-15). Until 2026-11-14 it also averaged myocontrol's
  `table_path_efficiency` (up to 1.4 million), LLM-mapped to task
  completion time, into the study's curated task times (range 5.1–806); the
  column is now set aside. It now spans 6.03 to 35.77 (k = 7) in every
  arm, by the τ² estimator alone (2.73–37.56 over k = 6 without LLM
  mappings before eHMI-for-All's scenario time, LLM-mapped and right, was
  curated in the audit; 0.70–0.90 with 23 studies; 1.25–42.27 before
  myocontrol's curated task times joined on 2026-11-14): an NL2TAP scenario
  takes 209 s, an eHMI-for-All run 26 s, a myocontrol trial 15 s, a trial
  of the other studies (VR dragging, touch selection on a phone and in a
  car, memory reaction time) 0.6–2 s, and REML weights the studies nearly
  equally. Times of different tasks are not one quantity.
  `pedestrian_crossing_time` is no longer pooled: until the audit it was
  pooled only with LLM-mapped columns (18.5–20.4 over 5 studies; 10.9–14.8
  over 7 until Gaze Platformer's eye-strain ratings and FOV Snap-Turn's
  share of the session played were locked on 2026-11-14), and none of them
  was a crossing time (Longitudinal US/DE's crossing-decision ratings,
  myocontrol's fine/gross ratio, PairSonic's perceived security, WoZ's
  liking VAS). The plausibility
  rules check names, types and ranges, not whether a DV fits the study's
  domain: the LLM reads SenseCobot's EEG beta/alpha ratios as mental demand
  (until 2026-11-14 pooled with its ratings, 17.5% of the weight in the
  all-mappings pool). It also read FOV Snap-Turn's VRNQ game-mechanics
  items `Mechanics1_2`–`Mechanics1_5` and Gaze Platformer's PXI enjoyment
  items `Enjoyment_fun` and `Enjoyment_entertaining` as mental demand
  (28.9% and 5.0% of the all-mappings pool's weight). Since 2026-11-14
  every column of the two studies without a schema DV is locked, and the
  all-mappings mental-demand pool is the LLM-excluded one (k = 19, 8.20).
  The audit of 2026-11-15 found 344 of the 378 LLM-mapped columns still
  pooled not to have the right DV (`analyses/llm_mapping_audit/`).
- **Fragility that was a data error:** `performance` ranged from 8.73 to
  15.01, the widest range of any DV, until Running into Traffic's
  reverse-keyed "success" item was fixed (2026-10-26); with 23 studies it
  lay in 6.31–7.30 (k = 5–7), with 39 in 8.01–8.11 when harmonized
  (k = 12; 7.17–8.11 over k = 12–15 until the audit, when SenseCobot's EEG
  band powers and the STS-AD Performance item of 3D display and FACT-AV,
  read as NASA-TLX performance, entered with LLM mappings). Van der Laan usefulness was negative in every specification
  (−0.63) until the item keying of ROADS and eHMI-for-All was fixed; it now
  lies in 0.73–1.57 (0.81–1.85). A wide or implausible multiverse range can
  flag a polarity error, not only a consequential harmonization choice.
- **Interval width:** 95% interval widths differ by up to an order of
  magnitude between Wald and HKSJ at small k (e.g. `perceived_safety`: 1.0
  to 3.6, 0.9 to 5.6 before the audit; `mental_demand` 2.5 to 17.0). More studies narrow the widest:
  `TLX_SCORE`'s widths, 12 to 143 over 3–5 studies, are 16 to 32 over 13–14.

The multiverse turns "we pooled k studies" into "this estimate survives N of
32 defensible pipelines" — a reporting standard worth proposing (P5).

### 2.5 Harmonization reveals relations no single study shows (RQ1, RQ3)

Means need scalar invariance, which no shared scale reaches (§4);
correlations do not change under rescaling. `opendv/analysis/construct_relations.py`
therefore pools within-study correlations between harmonized constructs
(Fisher z, REML, HKSJ, prediction intervals; between persons on participant
means and within persons as repeated-measures correlations) and traces every
column to the step that mapped it. Details and figures:
[`docs/cross_study_insights.md`](cross_study_insights.md). Exploratory; the
finding rule was fixed after a first look at the first 23 studies. Numbers
for the 39 development studies (2026-11-05); the 23-study values of
2026-11-04 in parentheses.

- **Harmonization ladder.** Pairs of constructs measured together in at
  least three studies (between persons): 14 (0) when studies are pooled by
  identical column names, 21 (0) with the shared schema and header matching,
  35 (29) with the curated study mappings, 82 (54) with the LLM fallback;
  within persons 12 / 21 / 24 / 49 (0 / 0 / 23 / 41). All pairs the two
  cheap steps reach are NASA-TLX subscale pairs, which four added studies
  name by the subscales' own words. Pairs of *different* constructs in three
  or more studies need the curated mappings: 0 / 0 / 12 / 59 between and
  0 / 0 / 2 / 27 within persons.
- **Workload and usability (new).** Between persons, participants who rated
  the task more mentally demanding rated the system less usable (SUS) in all
  four studies that measured both: r = −0.42, HKSJ [−0.51, −0.31], BH
  q = .004, I² = 0%, prediction interval [−0.66, −0.09]. Frustration,
  effort, temporal demand and the TLX total do the same in three studies.
  With 23 studies only two measured both.
- **Workload and perceived safety (unchanged).** Within persons, occasions
  with higher mental demand are rated less safe in all four studies that
  measured both repeatedly (pooled r = −0.44, HKSJ [−0.72, −0.05], BH
  q = .04; I² = 94%); no added study measured both. Between persons the
  relation is uncertain (r = −0.27 [−0.62, 0.16], five studies): a
  state-level coupling, not a trait-level one.
- **NASA-TLX structure.** The subscales covary within persons in all eight
  studies that measured them repeatedly (four before), and now between
  persons over 10–12 studies (12 of 15 pairs; none with 23 studies).
  *Performance* is the weakest link (between persons r = 0.13–0.24),
  consistent with the TLX's one-factor misfit (§4).
- **The LLM's contribution.** It reached 36 studies (31 without it). Its
  extra cross-construct findings needed review, and the audit of 2026-11-15
  settled them: perceived safety × TiA trust (four studies, r = 0.63) rested
  on correct mappings in two studies, TiA understanding items averaged into
  trust in a third and a ride-relaxation rating in the fourth; trust × UEQ-S
  hedonic quality on an undocumented BVI item; mental demand × STS-AD trust
  (found on 2026-11-14) on three columns none of which is an STS-AD item.
  With the mappings fixed no LLM column is pooled and the `llm` level equals
  the curated one; the curated level gains mental demand × TiA trust
  (within, r = −0.35, q = .009, three studies), now on correctly scored TiA
  subscales, and workload × perceived safety within persons rests on seven
  curated studies (r = −0.38, q = .009). Perceived safety × TiA trust (r =
  0.69 between, 0.62 within) was a curated finding only until 2026-11-16:
  an LLM column of a perceived-safety item had kept Longitudinal US/DE's web
  study (29 of 55 participants) out of the score, and with them it is r =
  0.56 [−0.05, 0.87] and 0.57 [0.05, 0.84], no finding, as in PR #50's
  corpus without the LLM. So even with every LLM column set aside, the LLM
  could still change a curated result through a column's name. On the 16 added studies the LLM gives the curated
  DV for 17% of the curated columns (36% on the first 23 since the audit;
  41% before).
- **Can the LLM replace curation? No.** With the LLM's leave-alias-out
  answers in place of the curated mappings, 67 of 314 curated DV columns
  kept their DV (999 of 1,332 since the fixes of 2026-11-15, 720 of them
  eHMI-for-All's total time and 216 osf_cwd6h's perceived risk in their log
  files). Within persons the replay recovers 10 of
  the 25 curated findings (13 of 16 before the audit added curated
  findings), but the shared schema alone recovers 14, because the added
  TLX studies name their subscales plainly; between persons it recovers
  none of 20 (one of 19 before), and none of the usability–workload
  relations. Where both pool
  a pair the correlations agree closely (median |Δr| 0.06–0.07), so the
  cost is coverage and misassignment, not distorted estimates. This is a
  conclusion-level evaluation of LLM harmonization; column accuracy alone
  does not show which findings are lost. With 23 studies the replay
  recovered none of the 16 within-person findings (one with `dense_h`).

### 2.6 LLM mappings move when unrelated DVs change (RQ2, RQ4)

Adding one DV in schema 3.3 (`touch_offset`) changed 19 LLM mappings in
five studies whose curated mappings had not changed (changelog,
2026-11-08). A pre-specified experiment measures how often an LLM mapping
changes when the schema changes in ways unrelated to the column, and tests
three ways to reduce it. Design:
[`docs/schema_stability_design.md`](schema_stability_design.md), committed
before any answer under a changed schema was generated. Code:
`opendv/analysis/schema_stability.py` (`analyses/schema_stability/run.sh`).
Outputs, including every answer of every run:
`analyses/output_llm_evaluation/schema_stability/`. Results of 2026-11-16.

- **Design.** The 1,468 E1 items of the benchmark (681 DV columns and 787
  curated non-DV columns in 39 studies, leave-alias-out). 30 *schema
  edits*, five draws each: one or five of 20 new DVs added, or one or five
  of the 62 DVs that are neither a column's gold label nor named in a
  curated mapping removed, or their label and notes reworded with the
  meaning kept. Controls: the DV list permuted, the shortlist listed in a
  random order, a rerun without the response cache, and schema 3.2 itself
  (`touch_offset` removed). Outcome: the share of perturbations in which a
  column's checked answer (the DV accepted after the plausibility rules, or
  no DV) differs from its answer under the unchanged schema, averaged over
  columns. 95% intervals resample the 39 studies (10,000 times); conditions
  are compared with paired sign-flip tests on study totals, Holm-adjusted
  over the four comparisons.

Flip rates (%, [95% CI]) of the reference (`gemma-4-E2B-it`, `definition`
shortlist, greedy) and of E4B:

| Perturbation | Prompts changed | Shortlists changed | Flips, checked | Flips, unchecked | Columns that ever flip | E4B, checked |
|---|---|---|---|---|---|---|
| 1 DV added | 10% | 6% | 1.3 [0.7, 2.0] | 2.6 [1.5, 3.6] | 70 | 0.9 [0.4, 1.5] |
| 5 DVs added | 31% | 23% | 6.4 [3.7, 9.5] | 9.7 [5.7, 13.6] | 200 | 4.3 [2.5, 6.6] |
| 1 DV removed | 8% | 5% | 1.3 [0.5, 2.4] | 2.2 [1.0, 3.5] | 68 | 1.5 [0.5, 3.0] |
| 5 DVs removed | 36% | 21% | 5.4 [3.3, 7.7] | 8.8 [6.6, 10.8] | 229 | 3.8 [2.2, 5.4] |
| 1 DV reworded | 5% | 2% | 0.6 [0.1, 1.2] | 1.6 [0.2, 4.0] | 43 | 0.2 [0.1, 0.3] |
| 5 DVs reworded | 19% | 5% | 1.7 [1.0, 2.4] | 4.1 [1.8, 7.3] | 81 | 1.0 [0.5, 1.6] |
| **All 30 schema edits (primary)** | 18% | 10% | **2.8 [1.8, 3.9]** | 4.8 [3.0, 6.8] | 372 of 1,468 | **1.9 [1.1, 3.0]** |
| DV list permuted | 13% | 7% | 0.9 [0.4, 1.5] | 1.6 [0.8, 2.7] | 17 | 1.4 [0.6, 2.6] |
| Shortlist in random order | 98% | 0% | 33.5 [26.2, 40.7] | 45.0 [39.3, 49.8] | 730 | 24.6 [17.6, 30.7] |
| Schema 3.2 (`touch_offset` removed) | 19% | 10% | 2.0 [1.0, 3.3] | 4.2 [2.1, 6.6] | 30 | 3.2 [0.9, 6.0] |

- **Size.** A column's answer changes in 2.8% of unrelated schema edits,
  and 372 of the 1,468 columns (25%) change under at least one of the 30.
  One added or removed DV changes 1.3% of answers, five change 5–6%;
  rewordings change fewer. The rerun without the cache changed no answer
  in any condition, and no answer changed without its prompt changing, so
  the flips come from the schema text, not from GPU nondeterminism.
  Accuracy does not change on average (+0.06 points [−0.33, +0.43] on DV
  columns): a correct answer turns wrong in 1.0% of edits, a wrong one
  right in 0.4%, and wrong answers are the majority.
- **Order matters more than content.** Listing the same candidates in a
  random order changes a third of the answers, ten times the effect of a
  schema edit. Permuting the DV list, which reaches retrieval only through
  exact score ties, changes 0.9%.
- **Schema 3.2.** Removing `touch_offset` again changes 30 answers in 12
  studies (2.0%), the same order as the 19 mappings in five studies its
  addition changed in the pipeline. The columns differ, since the benchmark
  asks about every curated column with its own alias held out.

| Condition | DV columns correct (of 681) | Non-DV columns mapped (of 787) | Flips, schema edits | Difference to reference, points | p (Holm) |
|---|---|---|---|---|---|
| E2B, `definition`, greedy (reference) | 176 (25.8% [22.7, 29.3]) | 387 (49.2%) | 2.79% [1.81, 3.94] | – | – |
| E2B, `dense_h` | 222 (32.6% [29.2, 36.2]) | 373 (47.4%) | 3.21% [2.36, 4.11] | +0.42 [−0.20, +0.90] | 0.19 (0.58) |
| E4B, `definition` | 310 (45.5% [41.8, 49.3]) | 383 (48.7%) | 1.94% [1.12, 2.95] | −0.85 [−1.42, −0.32] | 0.005 (0.022) |
| E2B, self-consistency (5 samples, majority vote) | 174 (25.6% [22.4, 29.0]) | 389 (49.4%) | 2.90% [1.88, 4.08] | +0.11 [−0.05, +0.27] | 0.21 (0.58) |
| E2B, alphabetical order (exploratory) | 221 (32.5% [29.0, 36.1]) | 370 (47.0%) | 2.38% [1.46, 3.58] | −0.41 [−0.97, +0.19] | 0.20 (0.58) |

Checked answers; accuracy intervals Wilson, differences paired by column.

- **E4B** is the only change that makes the mappings more stable. Its
  answers flip a third less often (1.9% against 2.8%; 266 columns ever
  flip against 372), it is less sensitive to candidate order (24.6%
  against 33.5%), and given a changed prompt it changes its answer less
  often (10.6% against 15.3%). It also gets 310 of the 681 DV columns
  right against 176 (exploratory paired difference +19.7 points
  [9.4, 30.2]; 149 gained, 15 lost) and maps as many curated non-DV
  columns after the check (383 against 387; unchecked 653 against 707).
  It ran on the 16 GB GPU with its per-layer embedding table on the CPU,
  which leaves the logits unchanged (design note), in 2 h 44 min for the
  whole condition. Its flips can come in blocks: under schema 3.2, 23 of
  the eHMI crowd survey's "the instructions of the car … are clear" items
  move together from UTAUT facilitating conditions to perceived conflict
  (47 flips in all).
- **`dense_h`** does not help (3.2%) and is more sensitive to the order of
  the DV list (3.9% [1.4, 7.7] against 0.9%); why was not examined. It
  gets 46 more DV columns right than `definition`, as in §2.4.
- **Self-consistency** does not help (2.9%). Its own sampling noise is
  larger than the effect it should remove: with another sampling seed and
  unchanged prompts, 3.5% [2.4, 5.0] of the voted answers change, more
  than an unrelated schema edit changes the greedy answer. The vote
  differs from the greedy answer on 47 of the 1,468 columns.
- **Alphabetical order** (exploratory) removes order changes by
  construction: 12% of prompts change instead of 18%. The remaining
  changes flip more often (19% against 15%), and the net reduction
  (2.4% against 2.8%) is not significant. Its 45 extra correct DV columns
  look like a position effect, not better mapping: 35 of its 77 gains are
  Van der Laan items (`AOA1`–`AOA9`) of the AR pedestrian survey, whose
  ids sort to the top of their shortlists, and on the 16% of DV columns whose gold DV is listed first
  alphabetically, accuracy is 40.5% against 12.6% in rank order. Paired by
  study cluster: +6.6 points [−1.0, +15.5], p = 0.21.

**Mechanism** (exploratory; added after the runs,
`python -m opendv.analysis.schema_stability explore`):

- **Flips re-choose among the same candidates.** A schema edit changes
  18% of prompts and 10% of shortlists as a set. 20.5% of pairs with a
  changed shortlist flip, and 9.2% of pairs whose prompt changed with the
  same shortlist. Three quarters of the flips to a DV (839 of 1,119) go
  to a DV that was already on the column's reference shortlist; 78 (7%)
  go to an added or reworded DV, and every answer that moves to an added
  DV is wrong by construction.
- **Ties explain the list-order control, not the edits.** The `definition`
  shortlist takes as many candidates as the fuzzy shortlist (up to eight),
  even when fewer DVs share an n-gram with the column. 39 of the 1,433
  shortlists the LLM is asked about are padded with zero-score DVs, whose
  order then follows the DV list, and 100 more tie at the cut. Permuting
  the DV list flips 20.5% [9.6, 35.0] of the padded columns and 0.2% of
  those without a tie; schema edits flip 3.5% and 2.9%.
- **Position.** With the candidates shuffled, the model picks the
  first-listed one in 26% of prompts (E2B) and 25% (E4B), against about
  11% if position did not matter. In rank order the first candidate is the answer
  in 36% (E2B) and 48% (E4B) of prompts.
- **Unstable answers are mostly wrong.** In the reference, correct DV
  answers flip in 1.0% of edits, wrong DV answers in 3.4%, curated non-DV
  columns mapped to a DV in 5.1% and unmapped non-DV columns in 0.7%.
  Accepted DV answers that never flip are correct 22.7% [13.2, 38.3] of
  the time, those that flip at least once 6.2% [2.7, 12.8]; `dense_h`
  30.4% against 9.2%, E4B 36.5% against 7.5%.
- **Least stable columns.** The driving-style study's Godspeed "Anxious vs
  Relaxed" items (gold: Godspeed perceived safety) flip in up to 73% of
  the edits, among Godspeed animacy, SUS items and arousal (E4B: up to
  67%); Scrolling in the Deep's `Multitasking` (not a DV) in 73%, among no
  DV, task completion time and efficiency; Gaze Platformer's eye-strain
  items (locked in the pipeline since 2026-11-14) and PairSonic's `ati0`
  in up to 50%. 57 columns flip in at least 20% of the edits (E4B: 43).

**What follows.**

- An LLM mapping depends on the schema version as well as on the column.
  Store the schema version with each LLM mapping, and rerun and diff the
  LLM mappings when the schema changes. The primary analyses exclude LLM
  mappings and are unaffected.
- Candidate order moves ten times more answers than a schema edit. A
  fixed order does not remove the effect (alphabetical order favours
  whichever DV sorts first); asking under several orders and voting, or
  abstaining when they disagree, is the next thing to test (P3). §2.7
  tests both; neither makes the answers more stable.
- Stability is a cheap confidence signal: accepted answers that never flip
  are three to five times as often correct as those that flip, so a
  perturbation-based score is a candidate for P3's conformal abstention.
- A larger model helps more than any prompt-level change tested here.
  E4B runs on a 16 GB GPU with its per-layer embeddings on the CPU; P1
  should report it alongside E2B. On the full benchmark it is more accurate
  but no more willing to abstain (§2.4, 2026-11-17).

**Deviations from the design note.**

- The note's "flip rate given a change of order only" is reported as the
  flip rate given a changed prompt with an unchanged candidate set
  (`flip_rate_given_same_set_prompt_change`). A rewording changes the
  prompt while the set and order stay the same, so "order only" would
  mislabel those pairs.
- `comparisons.csv` also gives sign-flip p-values for the unchecked
  answers. The note pre-specified tests only for the checked answers, so
  these are descriptive (unchecked: E4B −1.6 points [−2.9, −0.5],
  alphabetical −1.1 [−2.2, −0.0]).
- The mechanism analyses, the analyses by answer status and the paired
  accuracy comparisons (`stability_by_answer.csv`, `shortlist_ties.csv`,
  `flip_rate_by_tie.csv`, `answer_positions.csv`,
  `accuracy_comparisons.csv`, `exploratory.json`) were added after the
  results were seen.
- Otherwise as specified: all five conditions ran in the planned order
  with no generation errors, and no answer changed without its prompt
  changing, except across sampling seeds, which is what that control
  measures. The dry-run prompt counts of both shortlists are in
  `dry_run_prompt_changes.csv`.

### 2.7 Neither unpadded shortlists nor order votes stabilize the mappings (RQ2, RQ4)

§2.6's exploratory analyses suggested two changes to how the LLM is
asked. Both were pre-specified in
[`docs/schema_stability_followup_design.md`](schema_stability_followup_design.md),
committed before any of their answers was generated, and tested on
§2.6's items and perturbations against its committed reference answers
(E2B, `definition` shortlist, greedy). Code: `opendv/analysis/schema_stability.py`
(`analyses/schema_stability_followup/run.sh`). Outputs, including every
answer: `analyses/output_llm_evaluation/schema_stability_followup/`.
Results of 2026-11-17.

- **Design.** *No padding* (`nopad`): DVs whose definition score is 0
  (no shared character n-gram with the column) leave the shortlist
  instead of filling it up in the order of the DV list. *Order votes*:
  each column is asked three times, with the shortlist in rank order and
  in two seeded random orders (the reference's `candidate_order` draws 1
  and 2). The answer is the majority (`vote3`), or it is kept only if all three
  agree and otherwise no DV (`vote3u`). Four outcomes per condition, paired
  by column against the reference: DV accuracy, curated non-DV columns
  mapped, precision of accepted DV mappings, and the schema-edit flip rate
  (§2.6's primary endpoint). 95% intervals resample the 39 studies; p from
  sign-flip tests on study totals (precision: swapping the two conditions
  within whole studies); Holm over the 12 tests.
- **Same prompts as the reference.** Since §2.6 ran, the LLM-mapping audit
  changed 21 of the 36 study mapping files the benchmark reads to build
  its prompts. The runs therefore read copies of the files the reference
  read (`freeze-mappings`). With them the runs reproduce the reference
  wherever a condition leaves its prompt alone: `nopad` has the
  reference's prompt and answers in all 56,506 item-runs where its
  shortlist is the reference's, and each vote has the reference's
  shortlist and, in rank order, its answer in all 52,700 item-runs both
  ran. `nopad`'s rerun without the response cache changes none of 1,550
  answers.

| Condition | DV columns correct (of 681) | Non-DV columns mapped (of 787) | Accepted DV mappings | Precision | Flips, schema edits |
|---|---|---|---|---|---|
| Reference (rank order, padded) | 176 (25.8%) | 387 (49.2%) | 1,021 | 17.2% [15.1, 19.7] | 2.79% [1.81, 3.94] |
| No zero-score padding | 176 (25.8%) | 382 (48.5%) | 1,016 | 17.3% [15.1, 19.8] | 2.70% [1.70, 3.84] |
| Majority of three orders | 192 (28.2%) | 387 (49.2%) | 1,027 | 18.7% [16.4, 21.2] | 2.72% [1.81, 3.83] |
| All three orders agree, else no DV | 121 (17.8%) | 139 (17.7%) | 418 | 28.9% [24.8, 33.5] | 2.14% [1.26, 3.13] |

Checked answers under the unchanged schema (flips: under the 30 edits);
precision Wilson intervals, flip intervals cluster bootstrap.

| Against the reference, points | DV accuracy | Non-DV mapped | Precision | Flips, schema edits |
|---|---|---|---|---|
| No padding | 0.0, p = 1 | −0.6 [−1.7, −0.1], p = 0.12 (0.87) | +0.1 [+0.0, +0.3], p = 0.12 (0.87) | −0.09 [−0.20, −0.02], p = 0.031 (0.25) |
| Majority | +2.4 [−0.4, +5.1], p = 0.14 (0.87) | 0.0 [−1.1, +0.9], p = 1 | +1.5 [−0.5, +3.4], p = 0.14 (0.87) | −0.07 [−0.37, +0.24], p = 0.67 (1) |
| Unanimous | **−8.1 [−12.8, −4.5], p < 0.001 (< 0.001)** | **−31.5 [−44.2, −16.3], p < 0.001 (< 0.001)** | +11.7 [+6.9, +17.6], p = 0.008 (0.077) | −0.66 [−1.12, −0.17], p = 0.020 (0.18) |

Paired differences [95% CI], two-sided p (Holm over the 12 tests).

- **No padding** does what it was meant to and nothing more. On the
  unchanged schema it shortens 45 analysed shortlists (39 of them asked;
  the fuzzy gate never asks the other 6). Nine lose every candidate and
  are no longer asked, and five curated non-DV columns that were mapped
  to a DV now get none. No DV column's answer changes. Permuting the DV
  list now flips 0.31% [0.04, 0.63] of answers instead of 0.85% (7 columns
  ever flip instead of 17). Too few columns are padded to move any of the
  four outcomes after correction.
- **A majority over three orders** is no more stable under schema edits
  (2.72% against 2.79%). It gets 16 more DV columns right (30 gained, 14
  lost, spread over 14 and 10 studies; at most +5 in one), which is not
  significant. Its answer is the rank-1 candidate as often as the
  reference's (36%). The vote itself depends on which orders it uses:
  with the two shuffles drawn from other seeds, 17.4% [14.6, 20.2] of its
  answers change. That is half the 33.5% a single order changes under a
  random order, but six times a schema edit's effect. The three orders
  agree on only 40% of the asked columns; 43% are 2–1 majorities and 17%
  three different answers, decided by retrieval rank. A schema edit that
  changes one of the three prompts can easily tip such a majority.
- **Abstaining unless all three orders agree** is a trade-off, as
  expected. It maps 139 curated non-DV columns instead of 387 and gets 121
  DV columns right instead of 176, both significant. Of the 1,021 accepted
  mappings it removes 603: 55 correct, 300 wrong DVs on DV columns and 248
  non-DV columns, about ten wrong mappings per correct one lost.
  Precision rises from 17.2% to 28.9% (+11.7 points [6.9, 17.6]; p = 0.008),
  short of significance after Holm (0.077). Schema edits flip 2.1% of its
  answers (p = 0.020, Holm 0.18), most of them between a DV and no DV.
- **Agreement is a confidence score** (pre-specified, descriptive).
  Accepted majority answers are correct 28.9% [18.9, 42.7] of the time when
  all three orders agree, 13.8% [7.6, 24.3] when two do and 7.1%
  [3.8, 13.0] when all differ (DV accuracy 42%, 21% and 12%). This is the
  same gradient as stability under 30 schema edits in §2.6 (22.7% against
  6.2%), from three prompts per column.

**What follows.**

- Neither change makes E2B's mappings stable under schema edits. E4B
  (§2.6) remains the only intervention tested that does.
- Dropping zero-score candidates lost no correct answer and makes the
  padded shortlists independent of the DV list's order. It is a safe
  default for the pipeline, though it changes too few columns to matter
  for accuracy. The pipeline's default is unchanged until it is adopted.
- Voting needs more than three orders to give a stable majority, at a
  cost that grows with every order. Abstaining on disagreement buys
  precision with recall: even unanimous E2B answers are wrong 71% of the
  time, so LLM mappings stay out of the primary analyses.
- Order agreement is a cheap confidence score for P3's conformal
  abstention, alongside stability under schema edits.

**Deviations from the design note.**

- The note expected `nopad` to change "exactly the 39 padded shortlists
  of the analysed columns". It changes 45: the 39 asked ones and 6 the
  fuzzy gate never asks (their shortlists are built but not asked; 10 of
  the 45 are empty, 9 of them asked before). Asked columns fall from 1,433
  to 1,424.
- One generation failed in the first pass of `vote3`'s `add_k1_d1`. The
  perturbation was redone in a second pass, as the runs' restart rule
  provides. By then its prompt had been answered under another
  perturbation, so it came from the cache. No analysed answer has a
  generation error.
- Compute: 19,256 generations (`nopad` 1,753, 1,491 of them its identity
  rerun; `vote3` 17,503, of which 4,498 for the order seeds; `vote3u` none),
  10 h 15 min on the shared GPU against the note's 7–9 h estimate.
  `nopad`'s identity rerun ran at 3.4 s per prompt (the reference's at 2.1
  s). Dry-run and run counts are in `dry_run_prompt_changes.csv` and
  `generations.csv`.
- `outcome_comparisons.csv` also gives p-values for the unchecked
  answers. They are descriptive, since the note specified tests for the
  checked answers only (unanimous rule: flips 3.7% against 4.9%,
  p = 0.005; precision 23.0% against 13.1%). `vote_agreement.csv` adds the
  "all three differ" group. The integrity checks also compare the two vote
  rules' three answers (identical in all 55,800 item-runs).
- `exploratory.json` was added after the results were seen: the share of
  answers that are the rank-1 candidate, the accepted mappings by kind,
  and the majority vote's accuracy changes by study.

---

### 2.8 Results of version 4.0

| Question | Result | Where |
|---|---|---|
| Do free names of a language model make studies comparable? (RQ1) | No. 509 columns received 389 names, and 5% of the links between studies appeared. The same model with the names of the schema finds 19%, and the mappers of OpenDV find 41% to 44% | [`analyses/free_naming`](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/free_naming) |
| Can a small local model map columns without harm? (RQ2) | Yes, if it may decline. 86% of the accepted mappings are right, against 26% with a forced choice | [`analyses/decision_mapping`](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/decision_mapping) |
| Which analysis choice changes a pooled mean? (RQ3) | Only the conversion of the scales. Mental demand is 8.9 of 20 with converted scales and about 20 without | [corpus](opendv_corpus.md#which-analysis-choices-matter) |
| Which errors stay invisible within one study? (RQ4) | Undeclared scales, wrong units, summary rows and reversed items, in 23 of 88 studies | [corpus](opendv_corpus.md#errors-that-the-comparison-found) |
| Do human studies help to plan a new one? | The cautious values do. The sample is large enough in 84% of 244 cases, against 57% for a rule of thumb | [`analyses/human_reference`](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/human_reference) |
| Do simulated participants answer like people? | Those of one small model do not. 49% of 312 checks have p < .05, against 6% for human studies | [`analyses/simulated_participants`](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/simulated_participants) |

---

## 3. Proposed studies (ranked by value / effort)

### P1. OpenDV-Bench: a public benchmark for DV harmonization *(high value, low effort)*

Turn the E1/E2 harness into a released benchmark: gold (column → DV | none)
labels from curated mappings across all catalog datasets, plus a human-labeled
set of currently unmapped columns (two raters, Cohen's κ; the sheet for
the mapped columns is in [`analyses/mapping_agreement`](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/mapping_agreement)). Report
retrieval@k, accuracy, abstention and precision at fixed coverage for
string matching, embeddings, small and large LLMs, and LLM + plausibility.
**Deliverable:** benchmark + leaderboard; this alone is a strong
*Scientific Data* / *Behavior Research Methods* paper.

### P2. Retrieval-augmented, definition-aware mapping *(high value — lexical and dense versions done)*

The lexical definition retriever (§2.4) lifts recall@8 on real columns from
42% to 83% and precision from 23% to 59%; dense embeddings fused with it
reach 97% recall@8 (§2.4). Next steps:

- **Shortlist design beyond recall.** Dense retrieval reaches 97% recall@8
  but lowers end-to-end accuracy (52 → 41 of 101) because its candidates are
  near-synonyms (§2.4). Test diversity-aware shortlists (TF-IDF list plus
  dense-only additions) and larger models; German labels need the
  multilingual model.
- **Value-aware features.** Use the observed range, number of distinct levels,
  integer-ness, and correlation with already-mapped items of the same
  instrument.
- **Context.** Add repository context (README, paper abstract) to the query.

Hypothesis: recall@10 > 95% and precision > 80% at 80% coverage. Evaluate on
P1's held-out split.

### P3. Mappings with a precision guarantee *(first version done, high value)*

Version 4.0 contains a mapper that can answer "none of these" and states a probability ([results](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/decision_mapping)). A decision model of 0.83 GB combined with the similarity of the names maps 149 of 934 held-out columns, and 86% of these mappings are right. The generative model with its forced choice maps 537 columns, and 26% are right.

Open questions:

- **A guarantee for one study.** The share of right mappings was 95% in the first held-out set and 77% in the second. Conformal methods assume that new columns resemble the calibration columns. Columns of one study depend on each other, so the calibration has to work on studies.
- **More columns at the same precision.** The mapper finds 25% of the DV columns alone, and the right DV is among its first three for 69%. The question texts, the codebook and the paper of a study contain the missing information.
- **Larger decision models.** The benchmark runs with any model that returns probabilities (`MODEL=<tag> bash analyses/decision_mapping/run.sh development`).

Agreement between several prompts is another score for calibration. Accepted answers of the generative model were right in 29% of the cases if three candidate orders agreed, in 14% if two agreed, and in 7% if all differed (§2.7).

### P4. Psychometrics-in-the-loop instrument recognition *(medium–high value, medium effort)*

Many DVs are items of standard instruments (NASA-TLX, SUS, TiA, UEQ-S,
STS-AD, SART). Detect instruments from *structure* rather than names: the
number of items, response scale, inter-item correlations (Cronbach's α,
already computed in `opendv/item_composition.py`) and one-factor fit
(lavaan, as in `measurement_invariance.py`). Map whole instruments at once,
including reverse-keyed items. This also enables
**measurement-invariance tests** across studies (configural / metric /
scalar), which ask whether "trust" means the same thing in five eHMI
studies before anyone pools it.

### P5. The harmonization multiverse as a reporting standard *(high value, low effort — prototype exists)*

Extend `opendv/analysis/multiverse_analysis.py` with:

- participant-level vs. observation-level variance (cluster-robust
  variance estimation, three-level models);
- linear vs. equipercentile / POMP rescaling;
- inclusion of composites vs. items.

Propose a "harmonization robustness statement" for papers that pool open
data: the share of specifications that support the headline claim. Pair it
with a simulation study quantifying the bias of linear Likert rescaling
(5 → 7 points) under realistic response distributions.

### P6. Studies as environments *(medium value, blocked by the data)*

Version 4.0 removed the LiNGAM graph, because its complete rows came from one study. A causal claim across studies needs relations that stay stable while the design changes (invariant causal prediction; Peters, Bühlmann & Meinshausen, 2016). The method needs several studies that measure the same four or more constructs and manipulate different factors. The corpus has no such set beyond the NASA-TLX subscales. The pooled correlations with their prediction intervals (`analyses/opendv_corpus/relations/`) are what the data support today.

### P7. Human-in-the-loop curation study *(high HCI value, medium effort)*

A controlled study in which HCI researchers curate mappings for an unfamiliar
dataset in the Streamlit UI under three conditions:

1. column names only;
2. plus LLM suggestions;
3. plus LLM suggestions with plausibility evidence (observed range,
   rejection reason, instrument guess).

Measures: accuracy against gold, time, calibration of trust in the
suggestions, and over-acceptance of wrong suggestions (automation bias).
This is the CHI-shaped paper of the agenda.

The instrument exists: the Review Mappings tab and `opendv review`
(`opendv/mapping_review.py`) show exactly condition 3's evidence (observed
range vs. the suggested DV's range, rejection reason, retrieval candidates)
and log every decision with reviewer and timestamp, so agreement between
reviewers and over-acceptance can be computed from
`schemas/mapping_review_log.csv`. Conditions 1 and 2 need only hiding
columns of the queue.

### P8. Vocabulary saturation: how many datasets until the schema converges? *(medium value, low effort)*

Fit a Heaps'-law curve to the number of *new* aliases per added dataset
(from `meta_view.csv` / `unknown_alias_summary.json` as datasets are added in
catalog order). Saturation would mean a community schema is feasible for a
subfield; non-saturation quantifies the long tail and motivates P2/P3.

### P9. FAIR packaging of harmonization decisions *(medium value, low effort)*

Emit each run as an RO-Crate (or MLCommons Croissant) package. Record the
mapping decisions as W3C PROV:

- explicit / LLM / rejected mapping, with the rule that fired;
- schema version and model id.

Publish a per-dataset *harmonization card* listing DVs, scales,
transformations and quarantined mappings, so a reader can audit a pooled
estimate down to the source column.

### P10. Living, sequential evidence synthesis *(medium value, higher effort)*

Make the meta-analysis continuous: every new dataset (a pull request to the
catalog) re-runs standardization and updates pooled estimates with
cumulative meta-analysis and trial-sequential monitoring boundaries. This
shows when a question is answered and when more studies are futile.

---

## 4. Threats to validity (to address in the paper)

- **Domain concentration.** 10 of the original 11 datasets come from
  automotive / eHMI research, several from the same lab. The 12 studies
  added on 2026-11-04 bring 7 from other HCI fields (authentication, VR
  interaction, touch input, games, adaptive interfaces), and the 16 added
  on 2026-11-05 another 8 (software tools, human-robot interaction, audio
  interfaces, augmented reality, media, human factors), so 23 of the 39
  are automotive (15 of 23 before). Extend the catalog further before
  generalizing RQ1.
- **Gold-label circularity.** E1 gold labels come from mappings written by
  the tool's authors. P1's independent human labels address this.
- **Measurement non-invariance.** Pooling means assumes a scale measures
  the same construct on the same metric in every study (scalar invariance).
  Tested where item data exist (`opendv/analysis/measurement_invariance.py`,
  lavaan multi-group CFA with robust MLR; 39 studies, 2026-11-06; the
  23-study result of 2026-11-04 in the last column):

  | Scale | Studies | Level reached | Why | 23 studies |
  |---|---|---|---|---|
  | SUS (10 items) | eHMI-for-All, ROADS, FIDO2, PairSonic, NL2TAP | none | one factor misfits (robust RMSEA 0.13, CFI 0.89); with four studies items 4 and 10 loaded weakly everywhere, in line with SUS's usability/learnability split, and FIDO2's loadings were low throughout (ceiling: SUS 90) | none (RMSEA 0.13) |
  | NASA-TLX (6 subscales) | ten studies (five added) | not fitted | NL2TAP's physical demand is 0 for every participant (a desk task), and lavaan refuses a group whose item has no variance | none (RMSEA 0.17); *performance* loaded −0.04 to +0.59 |
  | Van der Laan usefulness | eHMI-for-All, ROADS, FIDO2, AR pedestrian online | none | RMSEA 0.082 against the 0.08 limit (CFI 0.99); the AR survey adds 1,174 answers | configural; item 9 barely loaded (−0.14 to +0.26) |
  | Van der Laan satisfying | eHMI-for-All, ROADS, FIDO2, AR pedestrian online | none | misfit (RMSEA 0.33, CFI 0.93) | metric (scalar failed: ΔCFI −0.022) |
  | UEQ-S pragmatic | Running into Traffic, three automotive studies of 2026-11-04 | none | misfit (RMSEA 0.13) | unchanged |
  | UEQ-S hedonic | the same four | none | misfit (RMSEA 0.28); item 7 (inventive) loads 0.44–0.58 in three of the four studies | unchanged |
  | Perceived safety (4 items, scored since 2026-11-04) | BVI auditory HAV, eHMI for All | none | misfit (RMSEA 0.21, CFI 0.97), participant-clustered | unchanged |

  With the original two studies, Van der Laan *satisfying* reached scalar
  and *usefulness* metric invariance; adding FIDO2 removed both, and the AR
  survey removes the rest. No shared scale reaches even configural
  invariance, so none supports pooling means. A scale is fitted without the
  cluster correction when one of its studies has one observation per
  participant, because lavaan refuses singleton clusters.
  The same holds for the 88 studies of version 4.0. Twelve scales were
  tested, each in 2 to 21 studies, and none reaches configural invariance.
  The NASA-TLX is now tested as well, in 21 studies without NL2TAP
  (7,169 answers): robust CFI .905, robust RMSEA .149 against the limit
  of .08 ([table](https://github.com/M-Colley/dv-standardization-tool/blob/main/analyses/opendv_corpus/analysis/measurement_invariance.csv)).
  Correlations need less than means (metric invariance at most), which is
  why §2.5 pools relations instead.
  The negative *performance* loading of the 2-study run revealed that Running
  into Traffic's "success" item is keyed opposite to the TLX performance
  scale (high = success rather than failure; mean 17.7 of 21, negative
  correlations with the other five subscales), like the reverse-poled UEQ-S
  items of the same study. It is reverse-scored since 2026-10-26
  (`schemas/running_into_traffic_mapping.yaml`).
  `meta_analysis_summary.csv` now carries a `measurement_invariance` column.
- **Model and hardware dependence.** The committed LLM results are for one
  small local model (Gemma-4-E2B), the one the pipeline picks on a 16 GB
  GPU. E4B fails that memory check but runs there with its per-layer
  embedding table on the CPU (`evaluate_llm_mapping --cpu-ple`, same
  logits, answers reproducible across runs). On the full benchmark it gets
  43% of DV columns right against 25% (`definition`; `dense_h` 44% against
  32%, Holm p = 0.07), and it changes fewer answers under schema edits
  (§2.6). It maps as many non-DV columns to a DV, though, so precision only
  rises from 13% to 22% (§2.4). Accuracy figures therefore hold for the
  model the hardware allows; report the model with every LLM result. Which
  shortlist is best may depend on the model too (exploratory, §2.4). P1
  should compare model sizes and hosted models.
- **Schema dependence of LLM mappings.** An LLM mapping can change when an
  unrelated DV is added, removed or reworded: 2.8% of answers per edit,
  and 25% of columns under at least one of 30 edits (§2.6). A third
  change when only the order of the candidates changes. Results that use
  LLM mappings hold for one schema version; report it, and rerun the LLM
  mappings when the schema changes. Neither dropping zero-score
  candidates nor a majority over three candidate orders reduces the
  effect (§2.7).
- **Rule tuning on the evaluation set.** The plausibility rules were refined
  once after the v1.0 evaluation. Report v1.0 and v1.1 (both kept in
  `analyses/output_llm_evaluation/`), and freeze the rules before P1's test
  split.

---

## 5. Reproduction

See [Reproducing the results](reproducibility.md).
