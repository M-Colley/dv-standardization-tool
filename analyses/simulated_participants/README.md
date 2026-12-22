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

## Reproduce

```bash
ollama pull gemma4:e2b
python -m analyses.simulated_participants.simulate ask --output analyses/simulated_participants/answers.jsonl
python -m analyses.simulated_participants.simulate evaluate --answers analyses/simulated_participants/answers.jsonl \
  --output-dir analyses/simulated_participants
```

The answers are committed, so the evaluation can be repeated without a model.
