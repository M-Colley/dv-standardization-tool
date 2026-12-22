# Do simulated participants answer like human participants?

Language models are used to simulate participants. Whether the simulated answers resemble human answers is often checked against a single study. The corpus allows a wider check: it knows how much the means, the spread and the correlations differ between human studies. This experiment demonstrates the check with a small local model.

## Design

The commit that adds this section comes before the commit that adds the answers.

**Simulated studies.** `gemma4:e2b` in Ollama answers the raw NASA-TLX (0 to 100) and the System Usability Scale for six tasks: text entry, driving, object placement in virtual reality, a booking website, drone steering and budgeting. Each task has two versions of the interface. For each task, the model answers as 24 persons, who differ in age (six values), experience with technology (two) and temperament (two). Every person answers for both versions, which gives 288 questionnaires.

**Checks.** [`opendv reference compare`](../../opendv/human_reference.py) places each simulated study among the human studies of the corpus. It compares

- the mean of every measure,
- the spread of the answers,
- the correlation between the two answers of a person (retest), and
- the correlations between the measures.

For each value, it predicts the range of a new human study from the human studies that report it, and returns a p-value.

**Reading the result.** A human study that is left out of the corpus and then compared has p < .05 in about 5% of the checks ([`analyses/human_reference`](../human_reference/README.md)). The result here is the share of checks with p < .05 for each kind of check, over the six simulated studies.

**Limits.**

- One model, one prompt and six tasks are tested.
- The human studies used other tasks. The check asks whether a simulated study could be one of the human studies. Whether it predicts the result of a particular study needs another test.
- Simulated answers that pass every check can still differ from human answers in ways that the checks do not cover.

## Results

The simulated studies do not pass as human studies. Every one of them receives flags after the correction for the number of checks.

<!-- table: simulated -->
| Check | Human studies, share with p < .05 | Simulated studies, share with p < .05 | Checks |
| --- | --- | --- | --- |
| Mean | 6% | 29% | 48 |
| Spread of the answers | 6% | 27% | 48 |
| Correlation between two answers of a person | 5% | 48% | 48 |
| Correlation between two measures | 6% | 62% | 168 |
| **All checks** | 6% | 50% | 312 |
<!-- /table -->

- **The means of the workload items look human.** For five of the six NASA-TLX subscales, 2 of 30 checks of the mean have p < .05. A comparison of means alone would accept these answers. The SUS scores are lower than in human studies (median 51, against a pooled mean of 72).
- **The answers agree too well with each other.** The median correlation between two measures is .83, against .50 for the same pairs in human studies (absolute values, without the performance item and the total). The two NASA-TLX totals of one simulated person correlate with .90, against .50.
- **The model reads one item in the wrong direction.** The performance item runs from 0 (perfect) to 100 (failure), and the prompt says so. The model gives high numbers for success. In all six studies, performance therefore correlates negatively with mental demand, effort and frustration and positively with usability, although high values mean failure. Its mean is 16.7 of 20 instead of 7.5.

Bisbee et al. (2024, [doi](https://doi.org/10.1017/pan.2024.5)) report a similar pattern for survey answers by ChatGPT: the averages are close to those of people, while the spread and the relations between the answers differ.

The model was `gemma4:e2b` (Q4_K_M, digest `b37049369adfe3d2b653af0ab301a062ca5cbe96ace6aa0d3f2559ee9b563fc2`) in Ollama 0.40.24 on a CPU, with temperature 1 and a fixed seed per questionnaire. All 288 answers had the requested format.

| File | Content |
|---|---|
| `answers.jsonl` | the answers of the model |
| `answers.csv` | the same answers as a table |
| `checks.csv` | every check of every simulated study |

## Reproduce

```bash
ollama pull gemma4:e2b
python -m analyses.simulated_participants.simulate ask --output analyses/simulated_participants/answers.jsonl
python -m analyses.simulated_participants.simulate evaluate --answers analyses/simulated_participants/answers.jsonl \
  --output-dir analyses/simulated_participants
```

The answers are committed, so the evaluation can be repeated without a model.
