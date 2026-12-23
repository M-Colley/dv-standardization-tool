"""Does a second person map the columns like the curated files do?

    python -m analyses.mapping_agreement.agreement sheet            # sheet.csv and codebook.csv for the second person
    python -m analyses.mapping_agreement.agreement score FILLED     # results.json and disagreements.csv

``sheet`` needs the evidence files of analyses/decision_mapping (run.sh there writes them). ``score`` needs only
committed files and the filled sheet (CSV or Excel). The sheet does not show the curated answers.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from difflib import get_close_matches
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from sklearn.metrics import cohen_kappa_score

from opendv.analysis.construct_relations import item_level_dvs
from opendv.analysis.decision_benchmark import KEY, read_jsonl
from opendv.instruments import load_instruments
from opendv.schema_export import records

HERE = Path(__file__).parent
SOURCES = [HERE.parent / name / "sources.yaml" for name in ("heldout", "heldout_2")]
CURATED = HERE.parent / "decision_mapping" / "heldout" / "predictions.csv"
EVIDENCE = [Path(f"data/processed/decision/evidence_heldout_{i}.jsonl") for i in (0, 1)]
NO_MEASURE = "none"
CODEBOOK_COLUMNS = ["id", "label", "definition", "cluster", "primary_unit", "range_min", "range_max", "instruments"]


def make_sheet(evidence: Sequence[dict], per_study: int, seed: int) -> pd.DataFrame:
    """At most *per_study* random columns of each study. Columns that a rule skips by name or type are left out,
    because identifiers and text would raise the agreement without telling much."""
    rows = [{**{k: r[k] for k in KEY}, "values": r["evidence"]["values"],
             "columns_before": " | ".join(r["evidence"]["before"][-5:]),
             "columns_after": " | ".join(r["evidence"]["after"][:5])}
            for r in evidence if r["pre_rejection"] is None]
    frame = pd.DataFrame(rows).sample(frac=1, random_state=seed).groupby("source_id").head(per_study)
    studies = {s["source_id"]: s for path in SOURCES
               for s in yaml.safe_load(path.read_text(encoding="utf-8"))["sources"]}
    frame.insert(1, "paper", ["https://doi.org/" + studies[s]["doi"] for s in frame["source_id"]])
    frame.insert(2, "data", [studies[s]["repository"] for s in frame["source_id"]])
    frame = frame.assign(measure="", comment="").sort_values(KEY, ignore_index=True)
    frame.insert(0, "id", frame.index + 1)
    return frame


def read_table(path: Path) -> pd.DataFrame:
    """Every cell as text. The answer "None" stays an answer, and line breaks in names are the same on every system."""
    options = {"dtype": str, "keep_default_na": False}
    if path.suffix.lower() == ".xlsx":
        frame = pd.read_excel(path, engine="openpyxl", **options)
    else:
        frame = pd.read_csv(path, sep=None, engine="python", encoding="utf-8-sig", **options)
    return frame.replace({"\r\n": "\n"}, regex=True)


@lru_cache(maxsize=1)
def _measures() -> dict[str, str]:
    """The measure of every answer that is allowed: a measure, an item of a questionnaire, or `none`."""
    known = {row["id"]: row["id"] for row in records()[1]}
    single = item_level_dvs()
    known |= {row["id"]: row["subitem_of"] for row in records()[1] if row["id"] in single and row["subitem_of"]}
    known |= {item: score.dv for instrument in load_instruments() for score in reversed(instrument.scores)
              for item in score.items if item in single or item not in known}
    return known | {"": NO_MEASURE, NO_MEASURE: NO_MEASURE}


def measure_of(answer: str) -> str:
    """The measure that an answer stands for. An item of a questionnaire stands for the questionnaire's score."""
    known, text = _measures(), answer.strip()
    if found := known.get(text) or known.get(text.lower()):
        return found
    near = get_close_matches(text, known, n=3)
    raise ValueError(f"{text!r} is not in the codebook" + (f"; similar: {', '.join(near)}" if near else ""))


def statistics(frame: pd.DataFrame) -> dict[str, float]:
    """Share of equal answers and Cohen's kappa, for the measure and for the question whether there is one."""
    a, b = frame["curated"], frame["second"]
    both = (a != NO_MEASURE) & (b != NO_MEASURE)
    return {"same_measure": float((a == b).mean()), "kappa": float(cohen_kappa_score(a, b)),
            "kappa_is_a_measure": float(cohen_kappa_score(a != NO_MEASURE, b != NO_MEASURE)),
            "same_measure_if_both_see_one": float((a == b)[both].mean())}


def intervals(frame: pd.DataFrame, resamples: int) -> pd.DataFrame:
    """95% bootstrap intervals. Whole studies are drawn again, because the columns of a study resemble each other."""
    rows = list(frame.reset_index(drop=True).groupby("source_id").indices.values())
    draws = np.random.default_rng(0).integers(0, len(rows), (resamples, len(rows)))
    values = pd.DataFrame([statistics(frame.iloc[np.concatenate([rows[i] for i in draw])]) for draw in draws])
    return values.quantile([0.025, 0.975])


def score(filled: pd.DataFrame, sheet: pd.DataFrame, curated: pd.DataFrame,
          resamples: int = 1999) -> tuple[dict, pd.DataFrame]:
    """The agreement and the columns with different answers. Only the id, the measure and the comment are read from the
    filled sheet, because a spreadsheet can change the other cells. Columns without an answer are counted."""
    answers = filled.loc[filled["measure"].str.strip() != "", ["id", "measure", "comment"]]
    if answers.empty:
        raise SystemExit("The column 'measure' is empty.")
    frame = sheet.drop(columns=["measure", "comment"]).merge(answers, on="id", validate="one_to_one")
    frame = frame.merge(curated[[*KEY, "gold"]], on=KEY, validate="one_to_one")
    if len(frame) != len(answers):
        raise ValueError(f"{len(answers) - len(frame)} answers belong to no column of the sheet")
    frame = frame.assign(curated=frame["gold"].map(measure_of), second=frame["measure"].map(measure_of))
    results = {"columns": len(frame), "without_answer": len(sheet) - len(frame),
               "studies": int(frame["source_id"].nunique())}
    ci = intervals(frame, resamples)
    for name, value in statistics(frame).items():
        results[name] = {"value": round(value, 3), "ci95": ci[name].round(3).tolist()}
    differ = frame.loc[frame["curated"] != frame["second"], ["id", *KEY, "values", "curated", "second", "comment"]]
    return results, differ


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("sheet", help="write the sheet and the codebook")
    p.add_argument("--evidence", type=Path, nargs="+", default=EVIDENCE)
    p.add_argument("--per-study", type=int, default=4)
    p.add_argument("--seed", type=int, default=1)
    p = sub.add_parser("score", help="compare the filled sheet with the curated mappings")
    p.add_argument("filled", type=Path, help="the filled copy of sheet.csv (CSV or Excel)")
    for p in sub.choices.values():
        p.add_argument("--output", type=Path, default=HERE, help="folder (default: %(default)s)")
    args = parser.parse_args(argv)
    if args.command == "sheet":
        sheet = make_sheet([row for path in args.evidence for row in read_jsonl(path)], args.per_study, args.seed)
        sheet.to_csv(args.output / "sheet.csv", index=False, lineterminator="\n")
        codebook = pd.DataFrame([row for row in records()[1] if row["id"] not in item_level_dvs()])
        codebook[CODEBOOK_COLUMNS].to_csv(args.output / "codebook.csv", index=False, lineterminator="\n")
        print(f"{len(sheet)} columns of {sheet['source_id'].nunique()} studies")
        return
    results, differ = score(read_table(args.filled), read_table(HERE / "sheet.csv"), read_table(CURATED))
    (args.output / "results.json").write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8", newline="\n")
    differ.to_csv(args.output / "disagreements.csv", index=False, lineterminator="\n")
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
