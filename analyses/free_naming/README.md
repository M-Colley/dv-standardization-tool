# Is a shared vocabulary still needed when a language model can name every column?

A language model can name a column without a schema. A meta-analysis needs more: the same measure must have the same name in every study. This experiment counts how many shared measures two studies find under each kind of name.

## Design

The commit that adds this section comes before the commit that adds the answers.

**Data.** The 509 DV columns of the 49 held-out studies, with the curated DV as the truth. Other columns are left out, so no kind of name is penalized for naming a column that holds no measure.

**Names.** Every kind of name gives each column a name and has no threshold.

| Name | Source |
|---|---|
| Column names | The table itself, in lower case and without punctuation |
| Free names | `gemma4:e2b` in Ollama gets the column name, values, neighbouring columns and file name. It is asked for the established name of the measure and told that the same measure must get the same name in every study |
| Free names, similar ones merged | The same names after clustering similar spellings. The threshold is the one with the best result on these data, so this is the best case for merging names afterwards |
| OpenDV, same model | The committed benchmark run of the same model (`google/gemma-4-E2B-it`), which chose from eight DVs of the schema |
| OpenDV, word match | The likeliest DV by word similarity, without a model |
| OpenDV, decision model | The likeliest DV of [`tev1:0.8b`](../decision_mapping/README.md) |

**Measure.** Two studies are linked by a measure if both contain it. A link is found if both studies have a column of this measure with the same name. A link is wrong if a name that the two studies share stands for different measures. Recall is the share of the links that is found, precision is the share of right links among all links found, and F1 combines the two.

**Comparison.** The primary comparison is the F1 of "OpenDV, same model" against "free names". Both come from the same model, so the difference is the vocabulary. A 95% bootstrap interval over studies that excludes 0 counts as a difference. The other comparisons are secondary.

**Limits.**

- One small model that runs on a laptop is tested. A larger model may name measures more consistently.
- The two runs of the model differ in more than the vocabulary. The benchmark run had full precision and saw the column name and the definitions of the candidates. The free names come from the quantized model, which also saw values and neighbours.
- The model may know some of the published datasets.

## Results

The free names of the model find 5% of the links between studies. The 509 columns received 389 different names, so two studies seldom use the same name for a measure.

| Names | Different names | Links found, of 1,455 | Wrong links | Recall | Precision | F1 |
|---|---|---|---|---|---|---|
| Column names | 464 | 90 | 3 | .062 [.014, .130] | .968 [.818, 1.000] | .116 [.028, .228] |
| Free names | 389 | 75 | 128 | .051 [.018, .102] | .369 [.154, .732] | .090 [.032, .169] |
| Free names, similar ones merged | 149 | 293 | 424 | .201 [.103, .330] | .409 [.193, .664] | .270 [.143, .429] |
| OpenDV, same model | 88 | 270 | 1,333 | .186 [.117, .273] | .168 [.116, .260] | .177 [.124, .234] |
| OpenDV, word match | 99 | 603 | 712 | .414 [.289, .543] | .459 [.282, .674] | .435 [.298, .587] |
| OpenDV, decision model | 99 | 643 | 532 | .442 [.295, .619] | .547 [.342, .742] | .489 [.328, .655] |

**The shared vocabulary helps the same model.** This is the primary comparison. The F1 of "OpenDV, same model" is higher by .086 [.019, .151] than the F1 of the free names. The gain comes from recall. Precision is lower, because the benchmark run forces a choice among eight DVs and so links columns that measure different things. The benchmark run named 419 of the 509 columns.

**Merging similar free names helps more than this forced choice.** At the best threshold for these data, the F1 rises by .179 [.069, .315]. Six in ten of the merged links are wrong.

**The mappers of OpenDV 4.0 find the most links.** The F1 is higher by .345 [.221, .477] with the word match and by .399 [.248, .559] with the decision model. In this comparison they name every column. The batch accepts a name only above a threshold, which removes most wrong links and part of the right ones ([held-out results](../decision_mapping/README.md#held-out-results)).

**Deviation.** The first start of the script stopped before it asked the model, because it split the evidence file at line separators inside column names. The fix changes how the file is read. No answer existed at that time.

## Reproduce

```bash
ollama pull gemma4:e2b
bash analyses/free_naming/run.sh
```

The script needs the evidence files of [`analyses/decision_mapping`](../decision_mapping/README.md). The answers of the model are committed, so the evaluation can be repeated without a model. They come from `gemma4:e2b` with the digest `b37049369adfe3d2b653af0ab301a062ca5cbe96ace6aa0d3f2559ee9b563fc2` (Q4_K_M, Ollama 0.40.24, CPU).
