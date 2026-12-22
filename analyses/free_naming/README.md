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

## Reproduce

```bash
ollama pull gemma4:e2b
bash analyses/free_naming/run.sh
```

The script needs the evidence files of [`analyses/decision_mapping`](../decision_mapping/README.md). The answers of the model are committed, so the evaluation can be repeated without a model.
