# How well do the reference values describe a new human study?

[`opendv reference`](../../opendv/human_reference.py) summarizes what human participants answered on the shared measures. It checks a data set against these studies (`compare`) and plans a sample from their spread (`plan`). Here, every human study is left out once and predicted from the others. The tables hold 95% bootstrap intervals over studies.

## Does `compare` leave human studies alone?

A human study should look like the other human studies. With a correct method, about 5% of the checks have p < .05.

<!-- table: reference_checks -->
| Check | Human studies with p < .05 [95% CI] | Checks | Studies |
| --- | --- | --- | --- |
| Mean | 5.9% [2.1%, 10.8%] | 289 | 65 |
| Spread of the answers | 7.3% [2.9%, 13.2%] | 289 | 65 |
| Correlation between two answers of a person | 5.1% [1.4%, 10.3%] | 176 | 33 |
| Correlation between two measures | 5.8% [2.8%, 10.1%] | 636 | 48 |
| **All checks** | 6.0% [3.6%, 9.1%] | 1,390 | 67 |
<!-- /table -->

The rates are close to 5%, and every interval contains it.

`compare` flags a value after a correction for the number of checks. Five of the 67 studies receive a flag. In two of them, 60 participants answered the NASA-TLX with a far smaller spread than in the other studies. One study measured a login method that nearly all participants liked. The flags therefore mark unusual studies, and somebody has to look at the reason.

Most data errors that this method found are corrected by now ([corrections](../../docs/opendv_corpus.md)). The rates above describe the corrected corpus.

## Does `plan` give a better sample size?

The question is how many participants a study with two conditions per person needs. Each study's own spread and its own correlation between repeated answers give the right number. The table compares four ways to plan this number in advance, over 176 measures in 33 studies.

<!-- table: reference_plans -->
| Sample planned from | Large enough [95% CI] | Within a factor of 2 [95% CI] |
| --- | --- | --- |
| **Corpus, cautious values** | 83.5% [73.7%, 92.5%] | 46.0% [32.4%, 60.2%] |
| Corpus, typical values | 52.8% [37.6%, 67.9%] | 67.6% [55.9%, 78.0%] |
| Rule of thumb (SD a quarter of the scale, r = .5) | 56.8% [42.7%, 70.4%] | 68.2% [57.3%, 78.3%] |
| One earlier study | 50.0% [40.5%, 59.8%] | 52.4% [47.2%, 57.2%] |
<!-- /table -->

- **The typical values of the corpus do not plan better than the rule of thumb.** Both miss often, because studies differ in spread and correlation.
- **The cautious values protect against small samples.** They are the values that 80% of new studies would not exceed. The sample is then large enough in more than four of five cases. The price is a median sample of twice the size that is needed.
- **One earlier study is a poor basis.** It is right in half of the cases.

`opendv reference plan` therefore prints both numbers. We recommend the cautious one.

## Which differences can a study of the usual size detect?

The table shows the smallest difference between two conditions that a paired t-test detects with a power of 80%. It uses the median sample of the studies with repeated answers and the typical spread and correlation of each measure.

<!-- table: detectable -->
| Measure | Studies | Median participants | Detectable difference | in SD |
| --- | --- | --- | --- | --- |
| Mental Demand | 24 | 24 | 2.7 | 0.63 |
| Effort | 20 | 24 | 2.6 | 0.65 |
| Frustration | 19 | 24 | 2.8 | 0.67 |
| Physical Demand | 19 | 24 | 2.5 | 0.60 |
| NASA-TLX Composite Score | 18 | 24 | 9.6 | 0.62 |
| Temporal Demand | 18 | 24 | 2.6 | 0.65 |
| Performance (TLX) | 17 | 24 | 2.9 | 0.66 |
| Perceived Safety | 8 | 29 | 0.94 | 0.63 |
| van der Laan Acceptance: Usefulness Subscale | 7 | 40 | 0.36 | 0.51 |
| van der Laan Acceptance: Satisfying Subscale | 7 | 40 | 0.41 | 0.54 |
| Usability (SUS Total) | 7 | 36 | 8.5 | 0.52 |
| Trust in Automation / eHMI | 6 | 30 | 0.57 | 0.66 |
| Understanding / Comprehension (eHMI) | 6 | 26 | 0.70 | 0.74 |
| UEQ: Pragmatic Quality (PQ) | 5 | 35 | 0.69 | 0.63 |
| UEQ: Hedonic Quality (HQ) | 5 | 35 | 0.69 | 0.59 |
<!-- /table -->

The usual study has 24 participants. It detects differences of 2.5 to 2.9 points on a NASA-TLX subscale from 0 to 20. Smaller differences are often missed. For these measures, the corpus contains 56 differences between declared conditions, from seven studies. Four in ten are as large as the detectable difference. A study that expects a smaller difference needs more participants, or more answers per person and condition.

## Limits

- Conditions count as variation within a person. The correlation between repeated answers is therefore a lower bound, and the planned samples are on the large side.
- Many measures of a study come from the same people. The intervals treat a study as one unit for this reason.
- 36 of the 88 studies are about driving. Studies in other fields can have another spread.

## Files

| File | Content |
|---|---|
| `checks.csv` | every check of every left-out study |
| `plans.csv` | planned over needed sample size for every left-out study and measure |
| `detectable.csv` | the third table |
| `summary.csv` | the shares of the first two tables |

```bash
python -m analyses.human_reference.validate
```

The script needs only the two reference tables in `schemas/` and takes about 20 seconds.
