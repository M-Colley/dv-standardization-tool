# How well do the reference values describe a new human study?

[`opendv reference`](../../opendv/human_reference.py) summarizes what human participants answered on the shared measures. It checks a data set against these studies (`compare`) and plans a sample from their spread (`plan`). Here, every human study is left out once and predicted from the others. The tables hold 95% bootstrap intervals over studies.

## Does `compare` leave human studies alone?

A human study should look like the other human studies. With a correct method, about 5% of the checks have p < .05.

<!-- table: reference_checks -->
| Check | Human studies with p < .05 [95% CI] | Checks | Studies |
| --- | --- | --- | --- |
| Mean | 5.7% [1.9%, 10.7%] | 314 | 67 |
| Spread of the answers | 6.4% [2.5%, 11.4%] | 314 | 67 |
| Correlation between two answers of a person | 4.9% [1.9%, 8.8%] | 244 | 49 |
| Correlation between two measures | 5.8% [2.8%, 10.1%] | 636 | 48 |
| **All checks** | 5.8% [3.4%, 8.6%] | 1,508 | 67 |
<!-- /table -->

The rates are close to 5%, and every interval contains it.

`compare` flags a value after a correction for the number of checks. Five of the 67 studies receive a flag. In two of them, 60 participants answered the NASA-TLX with a far smaller spread than in the other studies. One study measured a login method that nearly all participants liked. In another one, physical demand is 0 for every participant. In the last one, physical demand correlates with mental demand and with effort at .95. The flags therefore mark unusual studies, and somebody has to look at the reason.

Most data errors that this method found are corrected by now ([corrections](../../docs/opendv_corpus.md)). The rates above describe the corrected corpus.

## Does `plan` give a better sample size?

The question is how many participants a study with two conditions per person needs. Each study's own spread and its own correlation between repeated answers give the right number. The table compares four ways to plan this number in advance, over 244 measures in 49 studies.

<!-- table: reference_plans -->
| Sample planned from | Large enough [95% CI] | Within a factor of 2 [95% CI] |
| --- | --- | --- |
| **Corpus, cautious values** | 83.6% [75.2%, 91.3%] | 50.4% [39.9%, 61.3%] |
| Corpus, typical values | 53.7% [41.7%, 65.2%] | 73.8% [63.9%, 82.5%] |
| Rule of thumb (SD a quarter of the scale, r = .5) | 57.4% [45.9%, 68.2%] | 68.8% [59.7%, 77.4%] |
| One earlier study | 50.0% [42.4%, 57.9%] | 56.0% [51.6%, 60.0%] |
<!-- /table -->

- **The typical values of the corpus do not plan clearly better than the rule of thumb.** They come within a factor of 2 in 4.9 percentage points more cases [−0.5, 10.4], and their sample is large enough in 3.7 points fewer cases [−0.8, 8.4]. Both miss often, because studies differ in spread and correlation.
- **The cautious values protect against small samples.** They are the values that 80% of new studies would not exceed. The sample is then large enough in more than four of five cases. The price is a median sample of twice the size that is needed.
- **One earlier study is a poor basis.** It is right in half of the cases.

`opendv reference plan` therefore prints both numbers. We recommend the cautious one.

## Which differences can a study of the usual size detect?

The table shows the smallest difference between two conditions that a paired t-test detects with a power of 80%. It uses the median sample of the studies with repeated answers and the typical spread and correlation of each measure.

<!-- table: detectable -->
| Measure | Studies | Median participants | Detectable difference | in SD |
| --- | --- | --- | --- | --- |
| Mental Demand | 30 | 24 | 2.7 | 0.61 |
| Effort | 26 | 24 | 2.8 | 0.65 |
| Physical Demand | 25 | 24 | 2.4 | 0.57 |
| Frustration | 24 | 24 | 2.8 | 0.65 |
| NASA-TLX Composite Score | 24 | 24 | 9.7 | 0.61 |
| Temporal Demand | 23 | 24 | 2.6 | 0.63 |
| Performance (TLX) | 22 | 24 | 3.1 | 0.67 |
| Perceived Safety | 9 | 35 | 0.89 | 0.57 |
| Usability (SUS Total) | 9 | 36 | 9.4 | 0.55 |
| van der Laan Acceptance: Satisfying Subscale | 8 | 34 | 0.53 | 0.60 |
| van der Laan Acceptance: Usefulness Subscale | 8 | 34 | 0.46 | 0.58 |
| Trust in Automation / eHMI | 8 | 32 | 0.55 | 0.62 |
| Understanding / Comprehension (eHMI) | 8 | 26 | 0.86 | 0.73 |
| UEQ: Pragmatic Quality (PQ) | 7 | 36 | 0.71 | 0.60 |
| UEQ: Hedonic Quality (HQ) | 7 | 35 | 0.64 | 0.54 |
| Task Success Rate | 6 | 48 | 0.10 | 0.52 |
<!-- /table -->

The usual study has 24 participants. It detects differences of 2.4 to 3.1 points on a NASA-TLX subscale from 0 to 20. Smaller differences are often missed. For these measures, the corpus contains 57 differences between declared conditions within persons, from eight studies. 44% of them are as large as the detectable difference (95% interval 22% to 81%). A study that expects a smaller difference needs more participants, or more answers per person and condition.

## Limits

- Each condition of a study counts as one answer, also if the conditions are columns of one row. Items of a questionnaire are recognized. For other measures, `conditions_as_columns` in `schemas/study_designs.yaml` tells conditions from the items of a scale.
- Conditions count as variation within a person. The correlation between repeated answers is therefore a lower bound, and the planned samples are on the large side.
- Many measures of a study come from the same people. The intervals treat a study as one unit for this reason.
- 36 of the 88 studies are about driving. Studies in other fields can have another spread.

## Files

| File | Content |
|---|---|
| `checks.csv` | every check of every left-out study |
| `plans.csv` | planned over needed sample size for every left-out study and measure |
| `detectable.csv` | the third table |
| `summary.csv` | the shares of the first two tables, the differences to the rule of thumb, and the share of observed differences that the usual study detects |

```bash
python -m analyses.human_reference.validate
```

The script needs the two reference tables in `schemas/` and the contrasts of the corpus (`analyses/opendv_corpus/analysis/contrast_study_effects.csv`). It takes about 20 seconds.
