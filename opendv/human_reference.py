"""What human participants answered on the measures of the open-data corpus, and what follows from it.

The corpus maps the columns of 88 studies to shared measures. That makes three things possible
that a single study cannot offer:

* ``describe``: where studies sit on a measure, how much participants differ, and how strongly
  two answers of one participant correlate;
* ``plan``: the sample size of a new study from the spread and the retest correlation that
  earlier studies found, instead of a guessed standardized effect;
* ``compare``: whether a data set looks like the human studies. This is meant for answers that a
  language model simulated, and it also finds mis-scaled or wrongly mapped columns.

The reference holds one row per study and measure (``schemas/human_reference_measures.csv``) and
per study and pair of measures (``schemas/human_reference_relations.csv``). It contains no
participant data. ``compare`` asks where a new study would fall: the predictive distribution of a
random-effects model (Higgins et al. 2009, https://doi.org/10.1111/j.1467-985X.2008.00552.x) with
the new data's own sampling error. ``validate`` leaves out every human study once and reports how
often ``compare`` flags it and how well ``plan`` predicts it.

    python -m opendv.human_reference describe mental_demand
    python -m opendv.human_reference plan mental_demand --difference 2 --design within
    python -m opendv.human_reference compare answers.csv --participant participant_id
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from functools import lru_cache, reduce
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from opendv._paths import SCHEMAS_DIR
from opendv.analysis import construct_relations as relations
from opendv.analysis import multi_study_analysis as msa
from opendv.analysis.contrast_meta_analysis import DEFAULT_DESIGNS_PATH, StudyDesign, load_study_designs
from opendv.convert_dv import RESERVED_MAPPING_KEYS, load_schema, strip_duplicate_suffix
from opendv.instruments import item_column_names, load_instruments, normalize_column_name, score_item_columns

MEASURES_PATH = SCHEMAS_DIR / "human_reference_measures.csv"
RELATIONS_PATH = SCHEMAS_DIR / "human_reference_relations.csv"
MEASURE_COLUMNS = ["study", "dv", "participants", "answers", "mean", "sd_participants", "sd_answer", "retest_r",
                   "share_lowest", "share_highest", "scale_note"]
RELATION_COLUMNS = ["study", "dv_x", "dv_y", "participants", "r"]
MIN_PARTICIPANTS = 8
#: Studies a statement about a new study needs at least.
MIN_STUDIES = 5
#: More rows per participant than this are a log; they say nothing about the retest correlation.
MAX_ANSWERS = 50
_REPEATED = re.compile(r"(?P<measure>.+)__(?P<kind>dup|item)_(?P<n>\d+)")
REPETITION = "repetition"


# ── Statistics of one study ──────────────────────────────────────────────────

def stack_conditions(df: pd.DataFrame, conditions: Iterable[str] | None = None) -> pd.DataFrame:
    """The table with conditions that stand side by side below each other, as in a long table.

    Several columns of one measure are ``x``, ``x__dup_2``, ... Where the batch averaged them, ``x`` holds
    the mean and ``x__item_1``, ``x__item_2``, ... hold the columns. They are separate answers on the items of
    a questionnaire and on the measures in *conditions* (None: on every measure). Columns of any other
    measure are the items of a scale, and their mean stays the answer. Questionnaire scores are
    computed for each condition. The index holds the repetition and the row of *df*."""
    items = item_column_names(load_instruments())
    columns: dict[str, dict[int, dict[str, str]]] = {}
    for column in map(str, df.columns):
        match = _REPEATED.fullmatch(column)
        if match and (conditions is None or match["measure"] in conditions
                      or normalize_column_name(match["measure"]) in items):
            columns.setdefault(match["measure"], {}).setdefault(int(match["n"]), {})[match["kind"]] = column
    if not columns:
        return pd.concat({1: df}, names=[REPETITION])
    scores = [score for score, used in score_item_columns(df).items()
              if any(strip_duplicate_suffix(column) in columns for column in used)]
    repeated = [column for numbers in columns.values() for kinds in numbers.values() for column in kinds.values()]
    first = df.drop(columns=[*repeated, *(score for score in scores if score in df)])
    further: dict[int, dict[str, pd.Series]] = {}
    for measure, numbers in columns.items():
        averaged = df[[kinds["item"] for kinds in numbers.values() if "item" in kinds]].notna().any(axis=1)
        if 1 in numbers:
            first[measure] = df[measure].where(~averaged, df[numbers.pop(1)["item"]])
        for n, kinds in numbers.items():
            further.setdefault(n, {})[measure] = reduce(pd.Series.combine_first, (df[c] for c in kinds.values()))
    tables = {n: pd.DataFrame(answers).dropna(how="all") for n, answers in sorted(further.items())}
    return msa.add_derived_scale_scores(pd.concat({1: first, **tables}, names=[REPETITION]))


def _answers(df: pd.DataFrame, participant: pd.Series, design: StudyDesign | None) -> dict[str, pd.DataFrame]:
    """``{measure: participant, value}`` with one row per participant and condition.

    Rows of one participant in the same condition (trials) are averaged. Without declared factors every
    row counts as one answer. Without a *design* the table comes straight from a file, and
    several columns of one measure are separate answers. ``attrs["recorded"]`` holds the lowest and highest
    answer before averaging."""
    levels = [factor.level_series(df) for factor in design.factors] if design else []
    levels += [df[column] for column in design.timepoint if column in df.columns] if design else []
    condition = pd.Series("", index=df.index)
    for level in levels:  # a file without the column of a factor leaves its level empty
        condition = condition + "|" + level.astype("string").fillna("")
    table = stack_conditions(df.reset_index(drop=True), design.conditions_as_columns if design else None)
    row = table.index.get_level_values(1)
    keys = pd.DataFrame({"participant": participant.to_numpy()[row], "condition": condition.to_numpy()[row],
                         REPETITION: table.index.get_level_values(REPETITION)})
    recorded: dict[str, tuple[float, float]] = {}
    canonical = msa._canonical_numeric_frame(table, recorded=recorded)
    tables = {}
    for dv in relations.construct_level_dvs(canonical.columns, "curated"):
        answers = keys.assign(value=canonical[dv].to_numpy()).dropna(subset=["participant", "value"])
        if design and design.factors:
            answers = answers.groupby(["participant", "condition", REPETITION], as_index=False)["value"].mean()
        answers.attrs["recorded"] = recorded[dv]
        tables[dv] = answers
    return tables


def variance_components(answers: pd.DataFrame) -> tuple[float, float, float]:
    """SD of participant means, SD of one answer, and correlation of two answers of one participant.

    One-way random-effects analysis of variance for unequal group sizes. Condition effects count
    as variation within participants, which makes the correlation conservative."""
    groups = answers.groupby("participant")["value"]
    n, total = groups.ngroups, len(answers)
    means, sizes = groups.mean(), groups.size()
    sd_participants = float(means.std(ddof=1))
    if total == n:
        return sd_participants, sd_participants, np.nan
    within = float(((answers["value"] - answers["participant"].map(means)) ** 2).sum() / (total - n))
    between = float((sizes * (means - answers["value"].mean()) ** 2).sum() / (n - 1))
    size = (total - (sizes ** 2).sum() / total) / (n - 1)
    component = (between - within) / size
    spread = max(component, 0.0) + within
    if spread <= 0:
        return sd_participants, 0.0, np.nan
    r = component / (component + within) if total / n <= MAX_ANSWERS else np.nan
    return sd_participants, float(np.sqrt(spread)), float(r)


@lru_cache(maxsize=1)
def _scales() -> dict[str, tuple[float, float]]:
    """Measures with a fixed answer scale. Times and counts depend on the task and are left out."""
    return {dv: info["canonical_range"] for dv, info in msa._load_dv_measurement_metadata().items()
            if info["fixed_scale"]}


def study_measures(study: str, df: pd.DataFrame, participant: pd.Series,
                   design: StudyDesign | None = None) -> list[dict]:
    """One row per measure with a fixed answer scale, on the scale of the schema."""
    rows = []
    for dv, answers in _answers(df, participant, design).items():
        scale = _scales().get(dv)
        if scale is None or answers["participant"].nunique() < MIN_PARTICIPANTS:
            continue
        if msa.is_standardized(answers["value"]):
            continue
        detected = msa._detect_scale_range(answers["value"], scale, answers.attrs.get("recorded"))
        if detected is None:
            continue
        note = ""
        if detected != scale:
            answers = answers.assign(value=msa._rescale_to_canonical(answers["value"], detected, scale))
            note = f"rescaled from {detected[0]:g}-{detected[1]:g}"
        sd_participants, sd_answer, r = variance_components(answers)
        if not sd_answer > 0 and len(answers) > 1:
            sd_participants = sd_answer = 0.0
        rows.append({
            "study": study, "dv": dv, "participants": int(answers["participant"].nunique()), "answers": len(answers),
            "mean": float(answers.groupby("participant")["value"].mean().mean()), "sd_participants": sd_participants,
            "sd_answer": sd_answer, "retest_r": r,
            "share_lowest": float((answers["value"] <= scale[0]).mean()),
            "share_highest": float((answers["value"] >= scale[1]).mean()), "scale_note": note,
        })
    return rows


def study_relations(study: str, df: pd.DataFrame, participant: pd.Series) -> list[dict]:
    """Correlations of participant means for every pair of measures."""
    canonical = msa._canonical_numeric_frame(df)
    dvs = [dv for dv in relations.construct_level_dvs(canonical.columns, "curated") if dv in _scales()]
    means = canonical[dvs].groupby(participant).mean()
    rows = []
    for i, x in enumerate(dvs):
        for y in dvs[i + 1:]:
            found = relations.between_person(means, x, y)
            if found:
                rows.append({"study": study, "dv_x": x, "dv_y": y, "participants": int(found["n"]), "r": found["r"]})
    return rows


def load_batch(input_dir: Path) -> dict[str, pd.DataFrame]:
    """The studies of a standardized batch as the analysis reads them, without the columns that a model mapped
    (*input_dir* holds one folder per study)."""
    return msa.load_studies(input_dir, skip_files_without_dvs=True, llm_columns="exclude",
                            column_provenance=msa.load_column_provenance(input_dir.parent / "meta_view.csv"))


def study_tables(studies: Mapping[str, pd.DataFrame], with_relations: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The measures and relations tables of the loaded *studies*."""
    registry = load_study_designs(DEFAULT_DESIGNS_PATH)
    measures: list[dict] = []
    pairs: list[dict] = []
    for study, df in sorted(studies.items()):
        participant = msa._participant_ids(study, df)
        if participant is not None:
            design = registry.studies.get(study) or StudyDesign(study, ())
            measures += study_measures(study, df, participant, design)
            pairs += study_relations(study, df, participant) if with_relations else []
    return pd.DataFrame(measures, columns=MEASURE_COLUMNS), pd.DataFrame(pairs, columns=RELATION_COLUMNS)


def build(input_dir: Path, relations_csv: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The two reference tables from a standardized corpus and its cross-study relations."""
    measures, _ = study_tables(load_batch(input_dir), with_relations=False)
    pairs = pd.read_csv(relations_csv)
    pairs = pairs[(pairs["level"] == "curated") & (pairs["association"] == "between_person")
                  & pairs["dv_x"].isin(_scales().keys()) & pairs["dv_y"].isin(_scales().keys())]
    pairs = pairs.rename(columns={"n": "participants"}).loc[:, ["study", "dv_x", "dv_y", "participants", "r"]]
    return measures.sort_values(["dv", "study"]), pairs.sort_values(["dv_x", "dv_y", "study"])


@lru_cache(maxsize=1)
def load_reference() -> tuple[pd.DataFrame, pd.DataFrame]:
    """The shipped measures and relations tables."""
    return pd.read_csv(MEASURES_PATH, keep_default_na=True), pd.read_csv(RELATIONS_PATH)


# ── Where a new study would fall ─────────────────────────────────────────────

@dataclass(frozen=True)
class Prediction:
    """Predictive t distribution of a quantity in a new study, before that study's sampling error."""

    centre: float
    spread: float  # sqrt(tau² + SE²)
    studies: int

    def quantile(self, p: float) -> float:
        return float(self.centre + stats.t.ppf(p, self.studies - 2) * self.spread)

    def p_value(self, value: float, variance: float) -> float:
        scale = float(np.sqrt(self.spread ** 2 + variance))
        return float(2 * stats.t.sf(abs(value - self.centre) / scale, self.studies - 2))


def predict(values: Iterable[float], variances: Iterable[float], min_studies: int = MIN_STUDIES) -> Prediction | None:
    """Random-effects (REML) prediction from the studies that have both numbers."""
    y, v = np.asarray(list(values), float), np.asarray(list(variances), float)
    keep = np.isfinite(y) & np.isfinite(v) & (v > 0)
    if keep.sum() < min_studies:
        return None
    pooled = msa.pool_effects(y[keep], v[keep], "REML")
    return Prediction(pooled["random_effects_mean"], float(np.hypot(pooled["tau"], pooled["random_effects_se"])),
                      int(keep.sum()))


def quantities(rows: pd.DataFrame) -> dict[str, tuple[pd.Series, pd.Series]]:
    """``{name: (value, sampling variance)}`` on the scale used for pooling.

    The mean of participant means; the log SD of one answer (log SDs are close to normal); and
    Fisher's z of the retest correlation."""
    n, m = rows["participants"].astype(float), rows["answers"] / rows["participants"]
    r = rows["retest_r"].clip(-0.99, 0.99)
    shared = r.fillna(0.0)
    log_sd = np.log(rows["sd_answer"].where(rows["sd_answer"] > 0))
    r_variance = 2 * (1 - r) ** 2 * (1 + (m - 1) * r) ** 2 / (m * (m - 1) * (n - 1)).where(m > 1)
    return {
        "mean": (rows["mean"], rows["sd_participants"] ** 2 / n),
        "log_sd": (log_sd, (1 + (m - 1) * shared ** 2) / (2 * m * (n - 1))),
        "retest_z": (np.arctanh(r), r_variance / (1 - r ** 2) ** 2),
    }


def _predict_quantity(rows: pd.DataFrame, name: str, min_studies: int = MIN_STUDIES) -> Prediction | None:
    values, variances = quantities(rows)[name]
    return predict(values, variances, min_studies)


# ── describe and plan ────────────────────────────────────────────────────────

def _rows_of(dv: str, reference: pd.DataFrame | None) -> pd.DataFrame:
    table = load_reference()[0] if reference is None else reference
    rows = table[table["dv"] == dv]
    if rows.empty:
        raise ValueError(f"The corpus has no participant-level data on {dv!r}. "
                         f"Measures with data: {', '.join(sorted(table['dv'].unique()))}")
    return rows


def describe(dv: str, reference: pd.DataFrame | None = None) -> dict:
    """Typical mean, spread and retest correlation of a measure, with 80% ranges for a new study."""
    rows = _rows_of(dv, reference)
    out: dict = {"dv": dv, "scale": list(_scales()[dv]), "studies": len(rows),
                 "participants": int(rows["participants"].sum())}
    back = {"mean": float, "log_sd": np.exp, "retest_z": np.tanh}
    for name, label in (("mean", "mean"), ("log_sd", "sd_of_one_answer"), ("retest_z", "retest_r")):
        found = _predict_quantity(rows, name, 3)
        out[label] = None if found is None else {
            "typical": round(float(back[name](found.centre)), 3), "studies": found.studies,
            "new_study_80pct": [round(float(back[name](found.quantile(p))), 3) for p in (0.1, 0.9)]}
    return out


@dataclass(frozen=True)
class Plan:
    """Participants needed to find a raw difference between two conditions."""

    dv: str
    difference: float
    design: str
    power: float
    alpha: float
    sd: float
    retest_r: float | None
    participants: int  # at the typical SD and correlation
    sd_cautious: float
    retest_r_cautious: float | None
    participants_cautious: int  # at an SD (and correlation) that 80% of new studies would not exceed (undercut)
    studies: int


def required_participants(difference: float, sd: float, r: float | None, power: float = 0.8,
                          alpha: float = 0.05) -> int:
    """Total sample of a two-sided t test: paired when *r* is given, else two equal groups."""
    from statsmodels.stats.power import TTestIndPower, TTestPower

    if r is None:
        per_group = TTestIndPower().solve_power(abs(difference) / sd, power=power, alpha=alpha)
        return 2 * int(np.ceil(per_group))
    effect = abs(difference) / (sd * np.sqrt(2 * (1 - r)))
    # Below three participants a t test has no sensible power; very large effects end there.
    if TTestPower().power(effect, 3, alpha) >= power:
        return 3
    return int(np.ceil(TTestPower().solve_power(effect, power=power, alpha=alpha)))


def plan(dv: str, difference: float, design: str = "within", power: float = 0.8, alpha: float = 0.05,
         reference: pd.DataFrame | None = None) -> Plan:
    """Sample size for a raw *difference* on the measure's scale, from earlier studies' spread."""
    if design not in ("within", "between"):
        raise ValueError("design must be 'within' or 'between'")
    if difference == 0:
        raise ValueError("difference must not be 0")
    rows = _rows_of(dv, reference)
    sd = _predict_quantity(rows, "log_sd", 3)
    r = _predict_quantity(rows, "retest_z", 3) if design == "within" else None
    if sd is None or (design == "within" and r is None):
        raise ValueError(f"Fewer than 3 studies of the corpus have the {'retest correlation' if sd else 'spread'} "
                         f"of {dv!r}.")
    typical = (float(np.exp(sd.centre)), float(np.tanh(r.centre)) if r else None)
    cautious = (float(np.exp(sd.quantile(0.8))), float(np.tanh(r.quantile(0.2))) if r else None)
    return Plan(dv=dv, difference=difference, design=design, power=power, alpha=alpha, sd=typical[0],
                retest_r=typical[1], participants=required_participants(difference, *typical, power, alpha),
                sd_cautious=cautious[0], retest_r_cautious=cautious[1],
                participants_cautious=required_participants(difference, *cautious, power, alpha), studies=sd.studies)


# ── compare ──────────────────────────────────────────────────────────────────

CHECKS = {"mean": "mean", "log_sd": "spread", "retest_z": "retest correlation", "relation": "correlation"}


def compare_tables(measures: pd.DataFrame, pairs: pd.DataFrame,
                   reference: tuple[pd.DataFrame, pd.DataFrame] | None = None,
                   min_studies: int = MIN_STUDIES) -> pd.DataFrame:
    """Every quantity of a data set against its predictive distribution among human studies."""
    ref_measures, ref_pairs = reference or load_reference()
    back = {"mean": float, "log_sd": np.exp, "retest_z": np.tanh, "relation": np.tanh}
    rows = []

    def check(kind: str, label: str, value: float, variance: float, found: Prediction | None) -> None:
        if found is None or not (np.isfinite(value) and np.isfinite(variance)):
            return
        rows.append({"check": CHECKS[kind], "measure": label, "value": float(back[kind](value)),
                     "typical": float(back[kind](found.centre)),
                     "low": float(back[kind](found.quantile(0.025))), "high": float(back[kind](found.quantile(0.975))),
                     "studies": found.studies, "p": found.p_value(value, variance)})

    for _, row in measures.iterrows():
        human = ref_measures[ref_measures["dv"] == row["dv"]]
        own = quantities(pd.DataFrame([row]).astype({"participants": float, "answers": float}))
        for kind, (value, variance) in own.items():
            found = _predict_quantity(human, kind, min_studies) if len(human) else None
            check(kind, row["dv"], float(value.iloc[0]), float(variance.iloc[0]), found)
        if not row["sd_answer"] > 0 and len(human) >= min_studies:
            # Every answer is the same. The logarithm has no value then, so the p-value is the share
            # of human studies in which that happens, with this study counted among them.
            constant = int((human["sd_answer"] == 0).sum())
            rows.append({"check": CHECKS["log_sd"], "measure": row["dv"], "value": 0.0,
                         "typical": float(human["sd_answer"].median()), "low": float(human["sd_answer"].min()),
                         "high": float(human["sd_answer"].max()), "studies": len(human),
                         "p": (constant + 1) / (len(human) + 1)})
    for _, row in pairs.iterrows():
        human = ref_pairs[(ref_pairs["dv_x"] == row["dv_x"]) & (ref_pairs["dv_y"] == row["dv_y"])]
        found = predict(np.arctanh(human["r"].clip(-0.999, 0.999)), 1 / (human["participants"] - 3), min_studies)
        check("relation", f"{row['dv_x']} × {row['dv_y']}", float(np.arctanh(np.clip(row["r"], -0.999, 0.999))),
              1 / (row["participants"] - 3), found)
    table = pd.DataFrame(rows, columns=["check", "measure", "value", "typical", "low", "high", "studies", "p"])
    same = (table["check"] == CHECKS["log_sd"]) & (table["value"] == 0)  # always worth a look
    table["flag"] = same | (stats.false_discovery_control(table["p"]) < 0.05) if len(table) else []
    return table.sort_values("p", ignore_index=True)


def compare(df: pd.DataFrame, participant: str, mapping: Mapping[str, str] | None = None) -> pd.DataFrame:
    """Compare one table with the human studies. Columns are matched to measures by *mapping*
    (raw name -> measure) and by the names of the schema; questionnaire totals are scored from their items.
    ``attrs["not_compared"]`` of the result lists the columns that no check covers, and
    ``attrs["separate_answers"]`` the measures with several columns. Each of these columns counts as one answer
    of a participant (a condition), so the items of one scale must be averaged first."""
    from opendv import standardize

    ids = df[participant]
    raw = df.drop(columns=[participant])
    known = load_schema(str(SCHEMAS_DIR / "standard_dv_mapping.yaml"))["mapping"]
    named = standardize(raw, {**known, **(mapping or {})})
    frame = msa.add_derived_scale_scores(named)
    measures = pd.DataFrame(study_measures("new", frame, ids), columns=MEASURE_COLUMNS)
    pairs = pd.DataFrame(study_relations("new", frame, ids), columns=RELATION_COLUMNS)
    table = compare_tables(measures, pairs)
    compared = set(table["measure"])
    items = item_column_names(i for i in load_instruments() if any(score.dv in compared for score in i.scores))
    table.attrs["not_compared"] = [
        str(column) for column, name in zip(raw.columns, map(strip_duplicate_suffix, named.columns), strict=True)
        if name not in compared and normalize_column_name(name) not in items and not str(name).startswith("meta_")]
    table.attrs["separate_answers"] = sorted({
        name for name in map(strip_duplicate_suffix, map(str, named.columns[named.columns.str.contains("__dup_")]))
        if name in compared and normalize_column_name(name) not in item_column_names(load_instruments())})
    return table


# ── Validation on the human studies ──────────────────────────────────────────

def validate_plans(measures: pd.DataFrame) -> pd.DataFrame:
    """Predict every study's spread and retest correlation from the other studies.

    ``ratio_*`` is the planned over the needed sample size of a paired comparison. The planned
    sample uses, in turn, the other studies' typical values, the usual guess without data (SD = a
    quarter of the scale's length, r = .5) and one earlier study (every other study once)."""
    rows = []
    for dv, group in measures.groupby("dv"):
        usable = group[(group["sd_answer"] > 0) & group["retest_r"].notna()]
        lo, hi = _scales()[dv]
        for i, row in usable.iterrows():
            rest = usable.drop(index=i)
            sd, r = (_predict_quantity(rest, q) for q in ("log_sd", "retest_z"))
            if sd is None or r is None:
                continue
            need = row["sd_answer"] ** 2 * (1 - row["retest_r"])
            planned = np.exp(2 * sd.centre) * (1 - np.tanh(r.centre))
            cautious = np.exp(2 * sd.quantile(0.8)) * (1 - np.tanh(r.quantile(0.2)))
            single = rest["sd_answer"] ** 2 * (1 - rest["retest_r"])
            rows.append({"dv": dv, "study": row["study"], "studies": len(rest), "ratio_corpus": planned / need,
                         "ratio_corpus_cautious": cautious / need, "ratio_guess": ((hi - lo) / 4) ** 2 * 0.5 / need,
                         "log2_error_one_study": float(np.abs(np.log2(single / need)).mean()),
                         "within_factor_2_one_study": float((np.abs(np.log2(single / need)) <= 1).mean()),
                         "enough_one_study": float((single >= need).mean())})
    return pd.DataFrame(rows)


def validate_compare(measures: pd.DataFrame, pairs: pd.DataFrame) -> pd.DataFrame:
    """:func:`compare_tables` for every human study against the others."""
    parts = []
    for study in sorted(set(measures["study"]) | set(pairs["study"])):
        own = measures[measures["study"] == study], pairs[pairs["study"] == study]
        rest = measures[measures["study"] != study], pairs[pairs["study"] != study]
        parts.append(compare_tables(*own, reference=rest).assign(study=study))
    return pd.concat(parts, ignore_index=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="opendv reference", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("describe", help="typical mean, spread and retest correlation of a measure")
    p.add_argument("dv")
    p = sub.add_parser("plan", help="sample size for a raw difference between two conditions")
    p.add_argument("dv")
    p.add_argument("--difference", type=float, required=True, help="smallest difference of interest, in scale points")
    p.add_argument("--design", choices=("within", "between"), default="within")
    p.add_argument("--power", type=float, default=0.8)
    p.add_argument("--alpha", type=float, default=0.05)
    p = sub.add_parser("compare", help="compare a table (for example simulated answers) with the human studies")
    p.add_argument("table", type=Path)
    p.add_argument("--participant", required=True, help="column with the participant id")
    p.add_argument("--mapping", type=Path, help="study mapping (YAML), such as the corrected draft of `opendv suggest`")
    p = sub.add_parser("build", help="write the reference tables from a standardized corpus")
    p.add_argument("--input-dir", type=Path, required=True)
    p.add_argument("--relations", type=Path, required=True, help="relations_by_study.csv of construct_relations")
    args = parser.parse_args(argv)
    if args.command == "describe":
        print(json.dumps(describe(args.dv), indent=2))
    elif args.command == "plan":
        print(json.dumps(asdict(plan(args.dv, args.difference, args.design, args.power, args.alpha)), indent=2))
    elif args.command == "compare":
        from opendv.data_loaders import load_input_file

        study = load_schema(str(args.mapping)) if args.mapping else {"mapping": None, "schema": {}}
        if options := sorted(RESERVED_MAPPING_KEYS & set(study["schema"])):
            print(f"Only the names in {args.mapping} are used. `opendv batch` also applies: {', '.join(options)}.",
                  file=sys.stderr)
        table = compare(load_input_file(str(args.table)), args.participant, study["mapping"])
        if not table.empty:
            print(table.round(3).to_string(index=False))
        if several := table.attrs["separate_answers"]:
            print(f"Several columns: {', '.join(several)}. Each column counts as one answer, such as one condition. "
                  "Average the columns first if they are the items of one scale.", file=sys.stderr)
        if missed := table.attrs["not_compared"]:
            print(f"Not compared: {', '.join(missed)}. The name matches no measure, or the measure has too few "
                  "participants or human studies.", file=sys.stderr)
    else:
        measures, pairs = build(args.input_dir, args.relations)
        measures.round(4).to_csv(MEASURES_PATH, index=False, lineterminator="\n")
        pairs.round(4).to_csv(RELATIONS_PATH, index=False, lineterminator="\n")
        print(f"{len(measures)} study x measure rows, {len(pairs)} study x pair rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
