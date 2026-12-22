"""How well the human reference values describe a study that is not part of them (README.md).

Every human study is left out once:

* ``plans.csv``: for each of its measures, the sample size planned from the other studies, from a
  rule of thumb and from one earlier study, divided by the sample size its own data ask for;
* ``checks.csv``: the result of ``opendv reference compare``;
* ``detectable.csv``: the difference between two conditions that a study of the usual size detects.

``summary.csv`` holds the shares that the documentation reports, with 95% bootstrap intervals over
studies.

    python -m analyses.human_reference.validate
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.power import TTestPower

from opendv import human_reference as reference

HERE = Path(__file__).resolve().parent
PLANS = {
    "ratio_corpus": "Corpus, typical values",
    "ratio_corpus_cautious": "Corpus, cautious values",
    "ratio_guess": "Rule of thumb (SD a quarter of the scale, r = .5)",
}


def share(hits: pd.Series, study: pd.Series) -> dict[str, float]:
    """Mean of *hits* with a bootstrap interval that draws whole studies."""
    by_study = hits.astype(float).groupby(study).agg(["sum", "size"])
    interval = stats.bootstrap(
        (by_study["sum"], by_study["size"]), lambda hit, n, axis=-1: hit.sum(axis) / n.sum(axis), paired=True,
        method="percentile", n_resamples=5000, rng=np.random.default_rng(0)).confidence_interval
    return {"share": hits.mean(), "low": interval.low, "high": interval.high, "cases": len(hits),
            "studies": len(by_study)}


def summarize(plans: pd.DataFrame, checks: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for column, label in PLANS.items():
        off = np.log2(plans[column])
        rows += [{"result": "planned within a factor of 2", "group": label, **share(off.abs() <= 1, plans["study"])},
                 {"result": "planned enough", "group": label, **share(off >= 0, plans["study"])}]
    for column, result in (("within_factor_2_one_study", "planned within a factor of 2"),
                           ("enough_one_study", "planned enough")):
        rows.append({"result": result, "group": "One earlier study", **share(plans[column], plans["study"])})
    below = checks["p"] < 0.05
    for kind in checks["check"].unique():
        part = checks["check"] == kind
        rows.append({"result": "p < .05", "group": kind, **share(below[part], checks.loc[part, "study"])})
    rows.append({"result": "p < .05", "group": "all checks", **share(below, checks["study"])})
    flagged = checks.groupby("study")["flag"].any()
    rows.append({"result": "study with a flag", "group": "all checks",
                 **share(flagged, pd.Series(flagged.index, flagged.index))})
    return pd.DataFrame(rows).sort_values(["result", "group"], kind="stable")


def detectable(measures: pd.DataFrame, power: float = 0.8, alpha: float = 0.05) -> pd.DataFrame:
    """The difference that a paired comparison with the median sample of the corpus detects."""
    rows = []
    for dv, group in measures.groupby("dv"):
        repeated = group[group["retest_r"].notna()]
        if len(repeated) < reference.MIN_STUDIES:
            continue
        found = reference.describe(dv, measures)
        sd, r = found["sd_of_one_answer"]["typical"], found["retest_r"]["typical"]
        participants = int(repeated["participants"].median())
        effect = TTestPower().solve_power(nobs=participants, alpha=alpha, power=power)
        difference = effect * sd * np.sqrt(2 * (1 - r))
        low, high = found["scale"]
        rows.append({"dv": dv, "studies": len(repeated), "median_participants": participants, "sd": sd, "retest_r": r,
                     "detectable_difference": difference, "share_of_scale": difference / (high - low),
                     "detectable_in_sd": difference / sd})
    return pd.DataFrame(rows).sort_values("studies", ascending=False)


def main() -> None:
    measures, pairs = reference.load_reference()
    plans, checks = reference.validate_plans(measures), reference.validate_compare(measures, pairs)
    for name, table in (("plans", plans), ("checks", checks), ("detectable", detectable(measures)),
                        ("summary", summarize(plans, checks))):
        table.round(4).to_csv(HERE / f"{name}.csv", index=False, lineterminator="\n")
        if name != "checks":
            print(f"{name}\n{table.head(24).round(3).to_string(index=False)}\n")


if __name__ == "__main__":
    main()
