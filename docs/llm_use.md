# Working with language models

A language model can name any column. Pooling needs more: the same measure must get the same name in every study, the numbers must be on the right scale, and somebody has to be able to check the result. OpenDV-HCI supplies the shared names and the checks. This page describes four uses and what we measured for each.

| Use | Command | Evidence |
|---|---|---|
| Draft a mapping with a local model | `opendv suggest` | [decision mapping](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/decision_mapping) |
| Give an agent the vocabulary and the checks | `opendv mcp` | tests of every tool |
| Check simulated participants | `opendv reference compare` | [human reference](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/human_reference), [simulated participants](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/simulated_participants) |
| Test a new model on the mapping task | `python -m opendv.analysis.decision_benchmark` | the same benchmark for every model |

## Why not let the model name the columns?

We let a small local model (`gemma4:e2b`) name 509 columns from 49 studies in its own words. A curator had mapped the same columns to the schema. Two columns of different studies form a link if they have the same name, and the link is right if the curator gave them the same measure.

<!-- table: free_names -->
| Names | Different names for 509 columns | Links found, of 1,455 | Wrong links | F1 [95% CI] |
| --- | --- | --- | --- | --- |
| Column names | 464 | 90 | 3 | 0.12 [0.03, 0.23] |
| Free names | 389 | 75 | 128 | 0.09 [0.03, 0.17] |
| Free names, similar ones merged | 149 | 293 | 424 | 0.27 [0.14, 0.43] |
| OpenDV, same model | 88 | 270 | 1,333 | 0.18 [0.12, 0.23] |
| OpenDV, word match | 99 | 603 | 712 | 0.44 [0.30, 0.59] |
| OpenDV, decision model | 99 | 643 | 532 | 0.49 [0.33, 0.65] |
<!-- /table -->

The model gave the 509 columns 389 different names, because it does not know the names it chose for other studies. Free names therefore link even fewer columns than the original column names. Merging similar names helps, and most of the merged links are wrong. The schema gives every study the same list of names. The same model finds more links with this list, and the mappers of OpenDV find the most ([experiment](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/free_naming)).

A larger model probably writes better names. It still cannot know which name another person's model chose for the same measure, so a shared list stays necessary.

## Draft a mapping

```bash
ollama pull tev1:0.8b
opendv suggest answers.csv --yaml --output my_study_mapping.yaml
opendv check-mapping my_study_mapping.yaml
```

`opendv suggest` runs on your computer, and no data leaves it. Names that the schema lists are taken over. For every other column it does four things:

1. It skips identifiers, conditions, demographics and text (`schemas/llm_plausibility_rules.yaml`).
2. It retrieves the 15 measures whose definitions are closest to the column name.
3. It asks a decision model which of them the column contains. The model sees the definitions, the column's values, the neighbouring columns and the file name. "Something else" is one of the options.
4. It combines the model's probabilities with the similarity of the names and accepts a measure from a probability of .5.

The draft lists every accepted measure with its probability. Undecided columns stay in the file as comments with their likeliest measures. A person has to check the draft. `opendv check-data` later finds most wrong scales, but it misses almost all exchanged measures ([detection rates](opendv_corpus.md#how-many-errors-do-the-checks-find)).

`--model none` uses the names alone and needs no model.

### How good are the suggestions?

We fixed the method in a public commit and then tested it on 934 columns of 49 studies that it had not seen. 509 of these columns hold a measure of the schema. The curated mapping files count as the right answers.

<!-- table: mappers -->
| Mapper | First choice right | Columns mapped, of 934 | of these right [95% CI] | Measures mapped correctly | Other columns mapped by mistake |
| --- | --- | --- | --- | --- | --- |
| Word match (default) | 43% | 92 | 86% [74%, 93%] | 16% | 1% |
| Decision model `tev1:0.8b` | 49% | 149 | 86% [67%, 97%] | 25% | 1% |
| Generative model that must choose (old default) | 28% | 537 | 26% [20%, 35%] | 28% | 28% |
<!-- /table -->

- **Accepted suggestions are right in 86% of the cases.** In the more difficult half of the studies, the share is 77%. A person therefore still has to check them.
- **The tool leaves most columns open.** The right measure is among the three likeliest for 69% of the columns that hold one, so a person often picks from a short list.
- **A model that has to choose does harm.** The language-model step of earlier versions could not answer "none of these". Three of four of its mappings were wrong, and it gave a measure to 28% of the columns that hold none.

The [benchmark](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/decision_mapping) runs with any decision model. It hides the name of the tested column from the schema, because the answer would be visible otherwise.

### In a batch

`opendv batch` maps the columns that no schema and no study mapping knows. `--llm-backend` selects how:

| Value | Mapper | Needs |
|---|---|---|
| `names` (default) | the similarity between the column name and the names of the measures | nothing |
| `decision` | the decision model together with this similarity | Ollama and `tev1:0.8b` |
| `generative` | a generative model that must choose one of eight measures, kept for comparison | PyTorch and `google/gemma-4-E2B-it` |

`--disable-llm-deduction` turns the step off, and we use this for every published result. Mappings of this step are marked as `llm_deduced`, even if no model took part. They never replace a curated column of the same measure in the same study. `opendv review queue` lists them for a decision, and `opendv analyze --exclude-llm-deduced` leaves them out.

## Agents

`opendv mcp` serves OpenDV-HCI to agents through the Model Context Protocol. For Claude Code:

```bash
pip install "opendv-hci[mcp] @ git+https://github.com/M-Colley/dv-standardization-tool"
claude mcp add opendv -- opendv mcp
```

Other clients start the same command, `opendv mcp`, over standard input and output.

| Tool | Purpose |
|---|---|
| `find_measures` | measures of the schema closest to a construct, a question or a column name |
| `describe_measure` | definition, scale, direction, items and scoring, and what human studies found |
| `inspect_table` | the columns of a local file with value summaries and candidate measures |
| `check_study_mapping` | checks a mapping before it is used |
| `plan_sample` | participants needed for a raw difference, from the spread of earlier studies |
| `compare_with_human_studies` | compares the answers in a file with the human studies |

The tools only read. `inspect_table` returns column names and summaries, and it quotes a text value only if three or more rows share it. If the agent uses a hosted model, these summaries reach its provider.

## Simulated participants

More and more studies let a language model answer questionnaires instead of people. `opendv reference compare` checks such data against the human studies of the corpus.

```bash
opendv reference compare simulated.csv --participant participant_id
```

Columns are matched by the names of the schema. `--mapping` takes a study mapping for other names. The command names the columns that it could not compare.

It compares four quantities per measure: the mean, the spread between answers, the correlation between repeated answers of one person, and the correlations with other measures. Each value gets the probability of a human study being at least as far from the typical value. Flags are corrected for the number of checks (false-discovery rate of 5%).

We tested the comparison on human data. Every one of 67 human studies was compared with the others, and it should look normal.

<!-- table: reference_checks -->
| Check | Human studies with p < .05 [95% CI] | Checks | Studies |
| --- | --- | --- | --- |
| Mean | 5.7% [1.9%, 10.7%] | 314 | 67 |
| Spread of the answers | 6.4% [2.5%, 11.4%] | 314 | 67 |
| Correlation between two answers of a person | 4.9% [1.9%, 8.8%] | 244 | 49 |
| Correlation between two measures | 5.5% [2.6%, 9.9%] | 636 | 48 |
| **All checks** | 5.6% [3.4%, 8.5%] | 1,508 | 67 |
<!-- /table -->

About 6% of the checks have p < .05, where a correct method expects 5%. Five of the 67 studies receive a flag after the correction. A flag on a human study usually means an unusual sample, or an error in the file ([validation](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/human_reference)).

A small model fails the same comparison. `gemma4:e2b` answered the NASA-TLX and the SUS as 24 different people in each of six tasks.

<!-- table: simulated -->
| Check | Human studies, share with p < .05 | Simulated studies, share with p < .05 | Checks |
| --- | --- | --- | --- |
| Mean | 6% | 29% | 48 |
| Spread of the answers | 6% | 27% | 48 |
| Correlation between two answers of a person | 5% | 48% | 48 |
| Correlation between two measures | 6% | 61% | 168 |
| **All checks** | 6% | 49% | 312 |
<!-- /table -->

The means of the workload items look human. The answers to different questions agree far too well with each other, and the model reads the performance item of the NASA-TLX in the wrong direction. A comparison of means alone would have missed both ([experiment](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/simulated_participants)). The experiment covers one model and one prompt.

A data set without flags is not thereby human-like. The checks cover four quantities of the measures that five or more studies share.

## Rules we follow

- Conclusions rest on curated mapping files. Each is written from the documentation of its study. The automatic mappings of a batch enter only a sensitivity analysis.
- Every mapping records who made it. The analysis can leave out all mappings of one kind.
- The benchmark hides the column's own name from the schema before it asks a model. Otherwise the answer would be visible.
- The model, its digest, the prompt and the settings are written into the results.
- Claude drafted the definitions and wrote the mapping files of the 49 later studies. Therefore, we do not report Claude's accuracy on them. No second person has mapped these studies yet.
