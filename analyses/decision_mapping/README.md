# Mapping dataset columns with a local decision model

The committed benchmark of the generative models ([research agenda](../../docs/research_agenda.md), sections 2.2 to 2.7) shows two errors of the pipeline's LLM step. The model has to name one of eight candidate DVs, so it also names one for a condition, an age or a log entry. In the 39 development studies, 1,395 of 1,942 columns received a DV and 181 of these answers were right. Nothing in the output tells the right answers from the wrong ones.

This folder tests a different step ([`opendv/decision_mapping.py`](../../opendv/decision_mapping.py)). It can answer "none of these", and it states a probability.

## Design

The commit that adds this section also adds the code, the weights and the development results. It comes before every commit that adds an answer of a decision model for a held-out study.

### Mappers

| Name | Input | Answer |
|---|---|---|
| `model` | Column name, values, four neighbouring columns on each side, file name, definitions of 15 candidate DVs | Probability of every candidate and of "none of these" |
| `names` | Column name and the names in the DV definitions | The same, without a language model |
| `baseline` | Column name and definitions of eight candidate DVs | One DV, from the committed runs of `google/gemma-4-E2B-it` |

`model` is `tev1:0.8b` in Ollama (0.83 GB, Apache-2.0, fine-tuned from Qwen3.5 0.8B, digest `abc31fdb0bf52506cc47091145ac19c4cfb509b73a6841789324f9e32200c099`). It runs on a laptop without a GPU.

A conditional logit combines the evidence. The utility of a DV is `w1 * log(p) + w2 * s`, where `p` is the model's probability and `s` is the similarity between the column name and the DV's names. The utility of "none of these" is `w1 * log(p) + w3`. `names` uses the same formula with `w1 = 0`. Maximum likelihood on the development studies gives the weights in [`schemas/decision_weights.yaml`](../../schemas/decision_weights.yaml).

A DV is accepted when its probability is at least .5. This threshold follows from the costs: if a wrong mapping costs as much as a right one gains, accepting pays off above .5. The pipeline's plausibility rules then apply to all three mappers (for example, a value of 5,000 cannot be a NASA-TLX rating).

### Data

| Set | Studies | DV columns | Other columns |
|---|---|---|---|
| Development | 39 | 724 | 1,218 |
| Held-out | 49 (19 and 30) | 509 | 425 |

The columns are those of the published benchmark. A curator mapped the DV columns, and the others are marked as no DV or stand on the pipeline's list of excluded names. The name of the tested column is removed from the DV definitions before a mapper sees them.

Two columns are left out for all mappers ([`excluded_items.csv`](excluded_items.csv)). The curated label of both is wrong: `PE` holds the performance item of the NASA-TLX, and the schema read it as performance expectancy. A secondary analysis includes them.

### Primary tests

| | Question | Measure | Comparison |
|---|---|---|---|
| A | Does the mapper find the right DV more often? | Share of DV columns whose likeliest DV is the curated one | `model` against `baseline` |
| B | Does the mapping do more good than harm? | Right minus wrong mappings, divided by all columns. A table without automatic mapping has 0 | `model` against `baseline` |
| C | Does the language model add information to the names? | Mean log probability of the right option | `model` against `names` |

Each test is a two-sided sign-flip test over whole studies, because columns of one study depend on each other. Holm's method corrects the three p-values (α = .05). The intervals are percentile bootstrap intervals over studies.

### Decisions that follow from the results

1. Automatic mapping stays the default only if at least 80% of the accepted mappings of `model` or of `names` are right in the held-out studies. Otherwise the user has to switch it on, and the pipeline only suggests DVs for a person to check.
2. `model` is the recommended mapper if test C favours it. Otherwise `names` is, because it needs no model.

### Secondary results

- The three measures for the pairs that the primary tests leave out
- Share of DV columns whose curated DV is among the three likeliest (the case of a person who picks from a list)
- Share of right answers per level of the stated probability
- Share of DV columns found at 70%, 80% and 90% right answers
- Results per held-out set, and results with the two excluded columns

### What was known before the design was fixed

- The benchmark results of `baseline` on the held-out studies are published: it names the curated DV for 32% and 24% of the DV columns.
- A check for leakage computed the names-only ranking on the held-out studies. The curated DV was first for .475 and .403 of the DV columns. Removing all names that a study itself contributed to the schema gave .471 and .403, so the schema holds no shortcut from a study to its own mapping. No setting changed after this check.
- Claude drafted the 206 DV definitions after the held-out mappings existed, from the names, instruments and notes in the schema. The definitions may therefore fit the held-out studies better than those of a new study.
- No decision model had answered a question about a held-out study.

### Expected limits

- The share of DV columns is 54% in the held-out studies and 37% in the development studies. The weights assume the development share, so the stated probabilities will tend to be too low.
- "Other columns" includes real measures that the curator did not map. Some answers counted as wrong are defensible.
- The curated mappings come from the authors of this tool and from Claude. The benchmark therefore cannot compare Claude with other models.

## Choices made on the development studies

- **Model.** Two decision models below 1 GB answered 120 development columns. The curated DV was among the three likeliest options for 80% (`tev1:0.8b`) and 62% (`laya`). Larger decision models (2 to 26 GB) were not tested, since the tool should run on a laptop.
- **Candidates.** The names rank the 206 DVs, and the first 15 are offered. The curated DV is among them for 84% of the development columns. An embedding model (`embeddinggemma-2:270m`) raised the share among the first three from 69% to 73% on a sample and did not raise the share among the first 15, so it was left out.

## Development results

Weights come from the studies of the other nine folds of a cross-validation over studies.

| | `model` | `names` | `baseline` |
|---|---|---|---|
| Likeliest DV is right (DV columns) | .481 | .384 | .250 |
| Right DV among the first three | .732 | .619 | |
| Columns that receive a DV | 187 | 114 | 1,395 |
| Share of these that is right | .60 [.41, .77] | .64 [.43, .80] | .13 [.08, .21] |
| Right minus wrong mappings per column | .019 [−.017, .059] | .017 [−.007, .045] | −.532 [−.658, −.376] |
| Mean log probability of the right option | −1.069 | −1.253 | |

Neither new mapper reaches the 80% that automatic mapping would need. The probabilities are close to the observed shares below .7. Above .8, 64% of the answers of `model` are right although it states 88%.

## Held-out results

The mapper, the weights and the rules above were fixed in commit `e39d7a6`. All three primary tests favour `model` (Holm-corrected p < .001 each).

| | `model` | `names` | `baseline` |
|---|---|---|---|
| Likeliest DV is right (DV columns) | .489 | .434 | .277 |
| Right DV among the first three | .690 | .674 | |
| Columns that receive a DV | 149 | 92 | 537 |
| Share of these that is right | .859 [.674, .974] | .859 [.738, .930] | .263 [.196, .354] |
| Right minus wrong mappings per column | .115 [.051, .185] | .071 [.029, .128] | −.273 [−.374, −.161] |
| Mean log probability of the right option | −1.183 | −1.507 | |

| Test | Difference | Corrected p |
|---|---|---|
| A, first choice right, `model` against `baseline` | .212 [.118, .317] | .0006 |
| B, right minus wrong mappings, `model` against `baseline` | .388 [.277, .486] | .0006 |
| C, log probability, `model` against `names` | .324 [.152, .544] | .0006 |

**Decision 1.** 86% of the accepted mappings of both mappers are right, so automatic mapping stays the default. The lower ends of the intervals are 67% and 74%. A person should therefore still check the accepted mappings. **Decision 2.** Test C favours `model`, so it is the recommended mapper. The batch uses `names` unless the user selects the model, because `names` needs no download and is right equally often.

Both mappers accept few columns. `model` maps 25% of the DV columns correctly without help, and the right DV is among its first three for 69%.

### Secondary results

**The second held-out set is harder.** Its files use shorter and more unusual column names. There, 77% of the accepted mappings are right for both mappers. This share is below the 80% of the first decision rule, which applies to all 49 studies together. Test C alone is not significant in this set.

| | First set, 19 studies | Second set, 30 studies | All, with the two excluded columns |
|---|---|---|---|
| Likeliest DV is right, `model` / `names` | .588 / .475 | .402 / .399 | .491 / .436 |
| Right DV among the first three, `model` / `names` | .836 / .819 | .561 / .546 | .691 / .675 |
| Accepted mappings that are right, `model` | .947 [.857, .989] | .770 [.488, .984] | .859 [.674, .974] |
| Accepted mappings that are right, `names` | .903 [.756, .968] | .767 [.591, .897] | .859 [.738, .930] |
| Test A, corrected p | .0068 | .0064 | .0006 |
| Test B, corrected p | .0024 | .0006 | .0006 |
| Test C, corrected p | .0006 | .1328 | .0006 |

**Both mappers are too cautious.** A stated probability of .5 to .7 is right in 77% to 83% of the cases for `model`, and the pattern is the same for `names` ([`calibration.csv`](heldout/calibration.csv)).

| Mean probability of `model` | .09 | .30 | .50 | .70 | .86 |
|---|---|---|---|---|---|
| Share right | .14 | .40 | .77 | .83 | .95 |

| Mean probability of `names` | .07 | .29 | .49 | .70 | .88 |
|---|---|---|---|---|---|
| Share right | .19 | .42 | .63 | .76 | 1.00 |

**`model` finds more columns at the same precision, except at the highest one.** The table shows the share of the DV columns found if the threshold is set for 70%, 80% or 90% right answers.

| | 70% | 80% | 90% |
|---|---|---|---|
| `model` | .375 | .324 | .130 |
| `names` | .214 | .179 | .136 |

**`model` is better than `names` in the remaining comparisons as well.** Its first choice is right more often, by .055 [.010, .104], and it maps more DV columns correctly, by .096 [.042, .165]. Both send 1% of the other columns to a DV.

**Deviation from the design.** The first run covered 903 of the 934 columns (commit `7d2c3bd`). Git writes line breaks in CSV headers as CRLF on Windows, and the preparation did not find 31 headers in the tables. The same mapper then answered the missing columns. The first run led to the same decisions (85% and 86% right, corrected p = .0006 in every test). The answers used the DV definitions of commit `e39d7a6`. A later commit changed the definition of `headway` and removed one of its names.

## Reproduce

```bash
ollama pull tev1:0.8b
bash analyses/decision_mapping/run.sh development
bash analyses/decision_mapping/run.sh heldout
```

The script needs the downloaded studies ([`docs/reproducibility.md`](../../docs/reproducibility.md)). The answers of the model are committed, so the evaluation can be repeated without a model. `MODEL=<tag>` tests another decision model.
