"""Benchmark of the decision-model mapping (:mod:`opendv.decision_mapping`).

The items are the columns of the earlier LLM benchmark (:mod:`opendv.analysis.evaluate_llm_mapping`,
experiment E1): columns that a curator mapped to a DV, columns the curator marked as no DV, and
names on the pipeline's blocklist. The name of the column under test is removed from the schema
before the mapper sees the candidates (leave-alias-out). The committed answers of the earlier
runs are the baseline, so every comparison is paired by column.

Four steps, each with its own output, so that a rerun repeats only what changed::

    python -m opendv.analysis.decision_benchmark prepare --items ITEMS.csv --manifest M.yaml \\
        --cache-dir data/processed/cache --output EVIDENCE.jsonl
    python -m opendv.analysis.decision_benchmark ask --evidence EVIDENCE.jsonl --model tev1:0.8b \\
        --output ANSWERS.jsonl
    python -m opendv.analysis.decision_benchmark fit --answers ANSWERS.jsonl --model tev1:0.8b
    python -m opendv.analysis.decision_benchmark evaluate --evidence EVIDENCE.jsonl \\
        --answers ANSWERS.jsonl --model tev1:0.8b --baseline ITEMS.csv --output DIR

``ask`` skips the columns that the pipeline rejects by name or values before it asks a model. It
appends one line per column and skips the columns that are already in the file. ``fit`` writes
the weights to ``schemas/decision_weights.yaml`` and belongs to the development studies only.
"""

from __future__ import annotations

import argparse
import gzip
import json
import logging
import time
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, fields, replace
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml
from scipy import optimize, stats
from scipy.special import log_softmax
from sklearn.metrics import roc_auc_score
from statsmodels.stats.multitest import multipletests

from opendv._paths import SCHEMAS_DIR
from opendv.decision_mapping import (
    FLOOR,
    NAMES_ONLY,
    NONE_OPTION,
    WEIGHTS_PATH,
    Asker,
    ColumnEvidence,
    DecisionMapper,
    DecisionSettings,
    Weights,
    column_evidence,
    combine,
    fitted_weights,
)
from opendv.llm_plausibility import (
    ColumnProfile,
    check_llm_suggestion,
    data_rejection_reason,
    name_rejection_reason,
    profile_columns,
)
from opendv.run_batch_standardization import SchemaFamilies

logger = logging.getLogger(__name__)

KEY = ["source_id", "dataset_id", "alias"]
#: Neighbours stored per side; the settings show at most this many.
STORED_NEIGHBOURS = 10
N_RESAMPLES = 9999
#: Precision levels at which the recall is reported.
PRECISIONS = (0.7, 0.8, 0.9)
WEIGHTS_HEADER = """\
# Weights of opendv/decision_mapping.py (class Weights), fitted on the development studies with
#   python -m opendv.analysis.decision_benchmark fit
# One entry per model; `none` uses the column names alone. A model without an entry is used as it is.
"""


def _key(row: Mapping[str, Any]) -> tuple[str, ...]:
    return tuple(row[k] for k in KEY)


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt", encoding="utf-8") as lines:
        return [json.loads(line) for line in lines if line.strip()]


def load_items(path: Path) -> pd.DataFrame:
    """The E1 items of a committed benchmark run, one row per column."""
    items = pd.read_csv(path, low_memory=False)
    items = items[items["experiment"] == "E1"].copy()
    items["alias"] = items["alias"].astype(str).map(_unix_lines)
    return items.reset_index(drop=True)


def _unix_lines(name: str) -> str:
    """A header with line breaks as ``\\n``. Git writes them as ``\\r\\n`` when it checks out a CSV file on Windows."""
    return name.replace("\r\n", "\n")


# ── prepare ──────────────────────────────────────────────────────────────────

def prepare(items: pd.DataFrame, manifest: Path, cache_dir: Path) -> Iterable[dict[str, Any]]:
    """What a mapper may know about every item: names, values and neighbours, never the label's source."""
    from opendv.analysis.evaluate_llm_mapping import prepared_tables

    families = SchemaFamilies.load(SCHEMAS_DIR / "standard_dv_mapping.yaml")
    settings = DecisionSettings(neighbours=STORED_NEIGHBOURS)
    asked = items.rename(columns={"alias": "original_alias"})
    for item, df, _, _ in prepared_tables(manifest, cache_dir, families, asked):
        alias = item.original_alias
        names = [str(c) for c in df.columns]
        column = {_unix_lines(name): name for name in names}.get(alias)
        if column is None:
            logger.warning("%s / %s: column %r is not in the table", item.source_id, item.dataset_id, alias)
            continue
        profile = profile_columns(df, [column])[column]
        yield {
            "source_id": item.source_id, "dataset_id": item.dataset_id, "alias": alias,
            "label_kind": item.label_kind, "gold": item.gold if isinstance(item.gold, str) else None,
            "evidence": asdict(column_evidence(df, [column], settings)[0]),
            "profile": {f.name: getattr(profile, f.name) for f in fields(ColumnProfile)},
            "pre_rejection": name_rejection_reason(column, names) or data_rejection_reason(profile),
        }


# ── ask ──────────────────────────────────────────────────────────────────────

def ask(rows: Sequence[Mapping[str, Any]], model: str, settings: DecisionSettings,
        output: Path | None = None, asker: Asker | None = None) -> list[dict[str, Any]]:
    """Name match and model probabilities for every item that the pipeline would ask about;
    resumes from *output*."""
    done = {_key(r): r for r in (_read_jsonl(output) if output and output.exists() else [])}
    mapper = DecisionMapper(model, settings, asker)
    rows = [r for r in rows if not r["pre_rejection"]]
    todo = [r for r in rows if _key(r) not in done]
    started = time.perf_counter()
    for i, row in enumerate(todo, start=1):
        known = row["evidence"]
        evidence = ColumnEvidence(known["name"], known["values"], tuple(known["before"]), tuple(known["after"]),
                                  Path(row["dataset_id"]).name)
        similarity, answers = mapper.ask(evidence, exclude_alias=True)
        record = {**{k: row[k] for k in (*KEY, "label_kind", "gold")},
                  "match": {k: float(f"{v:.6g}") for k, v in similarity.items()},
                  "probabilities": {k: float(f"{v:.6g}") for k, v in (answers or {}).items()}}
        done[_key(row)] = record
        if output:
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        if i % 25 == 0 or i == len(todo):
            logger.info("%d of %d columns, %.0f s", i, len(todo), time.perf_counter() - started)
    return [done[_key(r)] for r in rows if _key(r) in done]


# ── fit ──────────────────────────────────────────────────────────────────────

def right_option(answer: Mapping[str, Any]) -> str:
    """The curated DV if it was offered, else none_of_these."""
    return answer["gold"] if answer["label_kind"] == "dv" and answer["gold"] in answer["match"] else NONE_OPTION


def fit_weights(answers: Sequence[Mapping[str, Any]], use_model: bool = True) -> Weights:
    """Maximum-likelihood weights of :func:`opendv.decision_mapping.combine`."""
    width = max(len(a["match"]) for a in answers) + 1  # none_of_these takes the last place
    features = np.zeros((len(answers), width, 3))
    offered = np.zeros((len(answers), width), dtype=bool)
    right = np.empty(len(answers), dtype=int)
    for i, answer in enumerate(answers):
        for j, option in [*enumerate(answer["match"]), (width - 1, NONE_OPTION)]:
            none = option == NONE_OPTION
            features[i, j] = (np.log(max(answer["probabilities"].get(option, 0.0), FLOOR)) if use_model else 0.0,
                              0.0 if none else answer["match"][option], none)
            offered[i, j] = True
            if option == right_option(answer):
                right[i] = j
    free = [0, 1, 2] if use_model else [1, 2]

    def loss(b: np.ndarray) -> float:
        utility = np.where(offered, features[:, :, free] @ b, -np.inf)
        return -float(log_softmax(utility, axis=1)[np.arange(len(answers)), right].mean())

    fitted = np.zeros(3)
    fitted[free] = optimize.minimize(loss, np.zeros(len(free)), method="BFGS").x
    return Weights(*(round(float(v), 3) for v in fitted))


def cross_validated(answers: Sequence[Mapping[str, Any]], use_model: bool = True, folds: int = 10,
                    seed: int = 0) -> list[dict[str, float]]:
    """Combined probabilities of every answer, with weights from the studies of the other folds."""
    studies = np.unique([a["source_id"] for a in answers])
    np.random.default_rng(seed).shuffle(studies)
    fold = {study: i % folds for i, study in enumerate(studies)}
    weights = [fit_weights([a for a in answers if fold[a["source_id"]] != f], use_model) for f in range(folds)]
    return [combine(a["match"], a["probabilities"] if use_model else None, weights[fold[a["source_id"]]])
            for a in answers]


# ── evaluate ─────────────────────────────────────────────────────────────────

def predictions(evidence: Sequence[Mapping[str, Any]], answers: Sequence[Mapping[str, Any]],
                combined: Sequence[Mapping[str, float]], threshold: float = DecisionSettings.threshold,
                checks: bool = True) -> pd.DataFrame:
    """The DV (or None) every item gets. Items without an answer were rejected before the model.

    *combined* holds the probabilities of :func:`opendv.decision_mapping.combine` in the order of
    *answers*. ``rank`` is the place of the curated DV among the candidates. *checks* applies the
    pipeline's plausibility rules to the accepted DV, as in the baseline's ``final_checked``."""
    families = SchemaFamilies.load(SCHEMAS_DIR / "standard_dv_mapping.yaml") if checks else None
    given = {_key(a): (a, p) for a, p in zip(answers, combined, strict=True)}
    rows = []
    for item in evidence:
        row = {**{k: item[k] for k in (*KEY, "label_kind", "gold")}, "predicted": None, "best_dv": None,
               "probability": 0.0, "p_right": np.nan, "rank": np.nan}
        rows.append(row)
        if _key(item) not in given:
            continue
        answer, p = given[_key(item)]
        ranked = sorted((option for option in p if option != NONE_OPTION), key=lambda option: -p[option])
        best = ranked[0]
        row.update(best_dv=best, probability=p[best], p_right=p[right_option(answer)],
                   rank=ranked.index(item["gold"]) + 1 if item["gold"] in p else np.nan)
        if p[best] < threshold or p[best] < p[NONE_OPTION]:
            continue
        if families and check_llm_suggestion(item["alias"], best, ColumnProfile(**item["profile"]),
                                             families.canonical_ranges, rating_scales=families.rating_scales):
            continue
        row["predicted"] = best
    return pd.DataFrame(rows)


def ranking(frame: pd.DataFrame) -> dict[str, float]:
    """How well the probabilities separate right answers from the rest, without a threshold."""
    asked = frame[frame["best_dv"].notna()]
    dv = asked["label_kind"] == "dv"
    right = dv & (asked["best_dv"] == asked["gold"])
    order = np.argsort(-asked["probability"].to_numpy(), kind="stable")
    hits = right.to_numpy()[order].cumsum()
    precision = hits / np.arange(1, len(hits) + 1)
    total = int((frame["label_kind"] == "dv").sum())
    return {
        "columns_asked": len(asked), "among_candidates": asked["rank"].notna().sum() / total,
        "among_first_3": (asked["rank"] <= 3).sum() / total, "first_choice_right": right.sum() / total,
        "auc_right": roc_auc_score(right, asked["probability"]),
        "log_score": np.log(asked["p_right"].clip(lower=FLOOR)).mean(),
        **{f"recall_at_precision_{level:g}": hits[precision >= level].max(initial=0) / total for level in PRECISIONS},
    }


def calibration(frame: pd.DataFrame, bins: Sequence[float] = (0, 0.2, 0.4, 0.6, 0.8, 1)) -> pd.DataFrame:
    """Mean probability of the likeliest DV against the share that is right, per bin."""
    asked = frame[frame["best_dv"].notna()]
    right = (asked["label_kind"] == "dv") & (asked["best_dv"] == asked["gold"])
    group = pd.cut(asked["probability"], bins, include_lowest=True)
    table = pd.DataFrame({"probability": asked["probability"], "right": right, "bin": group.astype(str)})
    return table.groupby("bin").agg(columns=("right", "size"), mean_probability=("probability", "mean"),
                                    share_right=("right", "mean")).reset_index()


def measures(frame: pd.DataFrame, column: str = "predicted") -> dict[str, float]:
    """Counts and shares over the items of *frame*."""
    dv = frame["label_kind"] == "dv"
    mapped = frame[column].notna()
    correct = dv & mapped & (frame[column] == frame["gold"])
    return {
        "dv_columns": int(dv.sum()), "other_columns": int((~dv).sum()), "mapped": int(mapped.sum()),
        "correct": int(correct.sum()),
        "dv_correct_share": correct.sum() / dv.sum() if dv.any() else np.nan,
        "dv_wrong_share": (dv & mapped & ~correct).sum() / dv.sum() if dv.any() else np.nan,
        "other_mapped_share": (~dv & mapped).sum() / (~dv).sum() if (~dv).any() else np.nan,
        "precision": correct.sum() / mapped.sum() if mapped.any() else np.nan,
        "net_benefit": (2 * correct.sum() - mapped.sum()) / len(frame),
    }


def _by_study(frame: pd.DataFrame, column: str) -> pd.DataFrame:
    dv, mapped = frame["label_kind"] == "dv", frame[column].notna()
    correct = dv & (frame[column] == frame["gold"])
    return pd.DataFrame({
        "study": frame["source_id"], "columns": 1, "dv": dv, "other": ~dv, "mapped": mapped, "correct": correct,
        "other_mapped": ~dv & mapped, "net": 2 * correct.astype(int) - mapped.astype(int),
    }).groupby("study").sum(numeric_only=False).astype(float)


RATIOS = {
    "dv_correct_share": ("correct", "dv"),
    "other_mapped_share": ("other_mapped", "other"),
    "precision": ("correct", "mapped"),
    #: Right minus wrong mappings per column. 0 is what an unmapped table has.
    "net_benefit": ("net", "columns"),
}


def study_interval(frame: pd.DataFrame, measure: str, column: str = "predicted", seed: int = 0) -> tuple[float, float]:
    """95% percentile interval of a share, resampling whole studies."""
    table = _by_study(frame, column)
    top, bottom = (table[c].to_numpy() for c in RATIOS[measure])
    result = stats.bootstrap((top, bottom), lambda a, b, axis=-1: a.sum(axis) / np.maximum(b.sum(axis), 1),
                             paired=True, n_resamples=N_RESAMPLES, method="percentile", vectorized=True,
                             rng=np.random.default_rng(seed))
    return float(result.confidence_interval.low), float(result.confidence_interval.high)


def _paired_test(n: np.ndarray, x: np.ndarray, y: np.ndarray, seed: int = 0) -> dict[str, float]:
    """Difference of two shares or means with sums *x*, *y* and *n* columns per study: study-level
    bootstrap interval and sign-flip test. The test exchanges the two mappers within whole
    studies, so columns of one study need not be independent."""
    interval = stats.bootstrap((x - y, n), lambda d, m, axis=-1: d.sum(axis) / np.maximum(m.sum(axis), 1), paired=True,
                               n_resamples=N_RESAMPLES, method="percentile", vectorized=True,
                               rng=np.random.default_rng(seed)).confidence_interval
    test = stats.permutation_test((x, y), lambda u, v, axis=-1: (u - v).sum(axis) / n.sum(), vectorized=True,
                                  permutation_type="samples", n_resamples=N_RESAMPLES,
                                  rng=np.random.default_rng(seed))
    return {"new": x.sum() / n.sum(), "old": y.sum() / n.sum(), "difference": (x - y).sum() / n.sum(),
            "low": float(interval.low), "high": float(interval.high), "p": float(test.pvalue), "studies": len(n)}


def paired_difference(frame: pd.DataFrame, measure: str, new: str = "predicted", old: str = "baseline",
                      seed: int = 0) -> dict[str, float]:
    """New minus old share of :data:`RATIOS`."""
    top, bottom = RATIOS[measure]
    a, b = _by_study(frame, new), _by_study(frame, old)
    if not a[bottom].equals(b[bottom]):
        raise ValueError(f"{measure} has no common denominator for a paired comparison")
    return _paired_test(a[bottom].to_numpy(), a[top].to_numpy(), b[top].to_numpy(), seed)


def log_score_difference(new: pd.DataFrame, old: pd.DataFrame, seed: int = 0) -> dict[str, float]:
    """New minus old mean log probability of the right option, over the columns that were asked."""
    asked = new["p_right"].notna()
    score = pd.DataFrame({"study": new["source_id"], "n": 1.0, "new": np.log(new["p_right"].clip(lower=FLOOR)),
                          "old": np.log(old["p_right"].clip(lower=FLOOR))})[asked].groupby("study").sum()
    return _paired_test(*(score[c].to_numpy() for c in ("n", "new", "old")), seed)


def with_baseline(frame: pd.DataFrame, items: pd.DataFrame, column: str = "final_checked") -> pd.DataFrame:
    """Add the committed answer of the earlier run to every item."""
    merged = frame.merge(items[[*KEY, column]].rename(columns={column: "baseline"}), on=KEY, how="left",
                         validate="one_to_one", indicator=True)
    if (merged["_merge"] != "both").any():
        raise ValueError("some items have no baseline answer")
    return merged.drop(columns="_merge")


def evaluate(evidence: Sequence[Mapping[str, Any]], answers: Sequence[Mapping[str, Any]], items: pd.DataFrame,
             model: str, cross_validate: bool, threshold: float = DecisionSettings.threshold,
             ) -> tuple[dict[str, Any], pd.DataFrame, pd.DataFrame]:
    """The mapper with the model, the same mapper with the names alone, and the committed baseline.

    *cross_validate* takes the weights from the other studies of the same answers (development);
    otherwise the weights in ``schemas/decision_weights.yaml`` are used (held-out studies)."""
    answers = [a for a in answers if _key(a) in {_key(e) for e in evidence}]
    frames, summary = {}, {}
    for name, use_model in (("model", True), ("names", False)):
        if cross_validate:
            combined = cross_validated(answers, use_model)
        else:
            weights = fitted_weights()[model if use_model else NAMES_ONLY]
            combined = [combine(a["match"], a["probabilities"] if use_model else None, weights) for a in answers]
        frames[name] = predictions(evidence, answers, combined, threshold)
        summary[name] = {**measures(frames[name]), **ranking(frames[name])}
    frame = with_baseline(frames["model"], items)
    frame["names"] = frames["names"]["predicted"].to_numpy()
    summary["baseline"] = measures(frame, "baseline")
    columns = {"model": "predicted", "names": "names", "baseline": "baseline"}
    for name, column in columns.items():
        for measure in RATIOS:
            summary[name][f"{measure}_interval"] = study_interval(frame, measure, column)
    frame["names_first"] = frames["names"]["best_dv"].to_numpy()
    tests = {
        "A_first_choice_model_vs_baseline": paired_difference(frame, "dv_correct_share", "best_dv"),
        "B_net_benefit_model_vs_baseline": paired_difference(frame, "net_benefit"),
        "C_log_score_model_vs_names": log_score_difference(frames["model"], frames["names"]),
    }
    for test, adjusted in zip(tests.values(), multipletests([t["p"] for t in tests.values()], method="holm")[1],
                              strict=True):
        test["p_holm"] = float(adjusted)
    secondary = {
        "first_choice_names_vs_baseline": paired_difference(frame, "dv_correct_share", "names_first"),
        "first_choice_model_vs_names": paired_difference(frame, "dv_correct_share", "best_dv", "names_first"),
        **{f"{measure}_{new}_vs_{old}": paired_difference(frame, measure, columns[new], columns[old])
           for measure in ("net_benefit", "dv_correct_share", "other_mapped_share")
           for new, old in (("names", "baseline"), ("model", "names"), ("model", "baseline"))
           if (measure, new, old) != ("net_benefit", "model", "baseline")},
    }
    bins = pd.concat([calibration(f).assign(mapper=name) for name, f in frames.items()], ignore_index=True)
    report = {"model": model, "threshold": threshold,
              "weights": "cross-validated by study" if cross_validate else "schemas/" + WEIGHTS_PATH.name,
              "items": len(evidence), "studies": int(frame["source_id"].nunique()),
              "mappers": summary, "tests": tests, "secondary": secondary}
    return report, frame, bins


def _plain(value: Any) -> Any:
    """Rounded built-in numbers for JSON."""
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if isinstance(value, np.generic):
        value = value.item()
    return round(value, 4) if isinstance(value, float) else value


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    for noisy in ("httpx", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="step", required=True)
    p = sub.add_parser("prepare", help="extract names, values and neighbours of every item")
    p.add_argument("--items", type=Path, required=True)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--cache-dir", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("ask", help="ask a decision model about every item")
    p.add_argument("--evidence", type=Path, required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--set", action="append", default=[], metavar="FIELD=VALUE",
                   help="change a DecisionSettings field, e.g. --set candidates=8")
    p = sub.add_parser("fit", help="weights for the package, from the development answers")
    p.add_argument("--answers", type=Path, required=True)
    p.add_argument("--model", required=True)
    p = sub.add_parser("evaluate", help="shares, tests and calibration against the committed baseline")
    p.add_argument("--evidence", type=Path, nargs="+", required=True)
    p.add_argument("--answers", type=Path, nargs="+", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--baseline", type=Path, nargs="+", required=True)
    p.add_argument("--exclude", type=Path, help="CSV with source_id, dataset_id, alias of items to leave out")
    p.add_argument("--cross-validate", action="store_true", help="weights from the other studies of these answers")
    p.add_argument("--threshold", type=float, default=DecisionSettings.threshold)
    p.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)

    if args.step == "prepare":
        rows = list(prepare(load_items(args.items), args.manifest, args.cache_dir))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        print(f"{len(rows)} items -> {args.output}")
    elif args.step == "ask":
        settings = DecisionSettings()
        for pair in args.set:
            name, value = pair.split("=", 1)
            settings = replace(settings, **{name: json.loads(value)})
        print(f"{len(ask(_read_jsonl(args.evidence), args.model, settings, args.output))} answers in {args.output}")
    elif args.step == "fit":
        answers = _read_jsonl(args.answers)
        weights = {**fitted_weights(), NAMES_ONLY: fit_weights(answers, use_model=False),
                   args.model: fit_weights(answers)}
        WEIGHTS_PATH.write_text(WEIGHTS_HEADER + yaml.safe_dump({k: asdict(w) for k, w in weights.items()},
                                                                default_flow_style=None, sort_keys=True),
                                encoding="utf-8", newline="\n")
        print(WEIGHTS_PATH.read_text(encoding="utf-8"))
    else:
        excluded = {tuple(row) for row in pd.read_csv(args.exclude)[KEY].astype(str).itertuples(index=False)} \
            if args.exclude else set()
        evidence = [r for path in args.evidence for r in _read_jsonl(path) if _key(r) not in excluded]
        answers = [r for path in args.answers for r in _read_jsonl(path)]
        items = pd.concat([load_items(path) for path in args.baseline], ignore_index=True)
        report, frame, bins = evaluate(evidence, answers, items, args.model, args.cross_validate, args.threshold)
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / "results.json").write_text(json.dumps(_plain(report), indent=1) + "\n", encoding="utf-8",
                                                  newline="\n")
        frame.round(4).to_csv(args.output / "predictions.csv", index=False, lineterminator="\n")
        bins.round(4).to_csv(args.output / "calibration.csv", index=False, lineterminator="\n")
        print(json.dumps(_plain(report), indent=1))


if __name__ == "__main__":
    main()
