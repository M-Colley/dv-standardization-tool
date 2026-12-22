"""Do studies become comparable when a language model names their measures freely?

A language model can name a column without any schema. Pooling needs more: the same measure must
get the same name in every study. This script asks a local generative model to name the
dependent-variable columns of the held-out studies, one column at a time, and counts how many
measures two studies share under those names. The curated mapping says which columns hold the same
measure.

    ollama pull gemma4:e2b
    python -m analyses.free_naming.free_naming ask --evidence EVIDENCE.jsonl ... --output answers.jsonl
    python -m analyses.free_naming.free_naming evaluate --evidence EVIDENCE.jsonl ... --answers answers.jsonl \
        --decisions analyses/decision_mapping/heldout/predictions.csv --output-dir analyses/free_naming

The evidence files come from ``opendv.analysis.decision_benchmark prepare``, the decisions from
its ``evaluate`` step. The design is in README.md.
"""

from __future__ import annotations

import argparse
import itertools
import json
import re
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering
from sklearn.feature_extraction.text import TfidfVectorizer

MODEL = "gemma4:e2b"
PROMPT = """You prepare the data of a human-computer interaction study for a meta-analysis across many studies.
Name the measure that the column "{name}" contains.
- Use the established name of the measure or questionnaire subscale, in English and in lower_snake_case.
- Other people name the columns of other studies with the same instructions.
- The same measure must get the same name in every study.

Column: {name}
Values: {values}
Columns before it: {before}
Columns after it: {after}
File: {file}"""
SCHEMA = {"type": "object", "properties": {"measure": {"type": "string"}}, "required": ["measure"]}
KEY = ["study", "file", "column"]
#: Kinds of names that are compared. ``raw`` to ``merged`` need no schema; the others are the DV
#: that a mapper finds most likely, without a threshold, because free names have none either.
LABELS = {
    "raw": "column names",
    "free": "free names",
    "merged": "free names, similar ones merged",
    "baseline": "OpenDV, same model",
    "names_first": "OpenDV, word match",
    "best_dv": "OpenDV, decision model",
}
CHOICES = ["baseline", "names_first", "best_dv"]


def normalize(name: object) -> str:
    return re.sub(r"[^0-9a-z]+", "", str(name).lower())


def load(paths: Iterable[Path]) -> pd.DataFrame:
    """The dependent-variable columns with their curated DV."""
    items = [json.loads(line) for path in paths for line in path.read_text(encoding="utf-8").splitlines()]
    rows = [{"study": i["source_id"], "file": i["dataset_id"], "column": i["alias"], "dv": i["gold"],
             **{k: i["evidence"][k] for k in ("values", "before", "after")}} for i in items if i["label_kind"] == "dv"]
    return pd.DataFrame(rows).drop_duplicates(KEY, ignore_index=True)


# ── Asking ───────────────────────────────────────────────────────────────────

def ask(columns: pd.DataFrame, model: str, output: Path) -> None:
    import ollama

    done = set()
    if output.exists():
        done = {tuple(json.loads(line)[k] for k in KEY) for line in output.read_text(encoding="utf-8").splitlines()}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("a", encoding="utf-8", newline="\n") as out:
        for row in columns.itertuples():
            if (row.study, row.file, row.column) in done:
                continue
            prompt = PROMPT.format(name=row.column, values=row.values, before=", ".join(row.before) or "none",
                                   after=", ".join(row.after) or "none", file=Path(row.file).name)
            reply = ollama.chat(model, [{"role": "user", "content": prompt}], format=SCHEMA, think=False,
                                options={"temperature": 0, "seed": 0, "num_predict": 60}, keep_alive="10m")
            try:
                name = json.loads(reply.message.content)["measure"]
            except (json.JSONDecodeError, KeyError):
                name = ""
            out.write(json.dumps({"study": row.study, "file": row.file, "column": row.column, "model": model,
                                  "measure": name}, ensure_ascii=False) + "\n")
            out.flush()


# ── Evaluating ───────────────────────────────────────────────────────────────

def links(columns: pd.DataFrame, label: str) -> pd.DataFrame:
    """One row per pair of studies and shared measure: is it found, and is a found one right?

    ``shared``: both studies hold the DV. ``found``: a column of the DV in each study has the same
    label. ``wrong``: a label the two studies share stands for different DVs."""
    named = columns[columns[label].fillna("").astype(str) != ""]
    by_study = {study: set(zip(g[label], g["dv"], strict=True)) for study, g in named.groupby("study")}
    dvs = {study: set(g["dv"]) for study, g in columns.groupby("study")}
    rows = []
    for a, b in itertools.combinations(sorted(dvs), 2):
        pairs = {(x[1], y[1]) for x in by_study.get(a, ()) for y in by_study.get(b, ()) if x[0] == y[0]}
        for dv in dvs[a] & dvs[b]:
            rows.append((a, b, True, (dv, dv) in pairs, False))
        rows += [(a, b, False, False, True) for x, y in pairs if x != y]
    return pd.DataFrame(rows, columns=["a", "b", "shared", "found", "wrong"])


def scores(table: pd.DataFrame, weight: pd.Series | None = None) -> dict[str, float]:
    w = np.ones(len(table)) if weight is None else (table["a"].map(weight) * table["b"].map(weight)).fillna(0)
    shared, found, wrong = (float((w * table[c]).sum()) for c in ("shared", "found", "wrong"))
    recall = found / shared if shared else np.nan
    precision = found / (found + wrong) if found + wrong else np.nan
    total = shared + found + wrong
    return {"recall": recall, "precision": precision, "f1": 2 * found / total if total else np.nan}


def merged_names(columns: pd.DataFrame, label: str) -> pd.Series:
    """Names of *label* after merging similar spellings.

    Average-linkage clusters of character trigrams. The threshold is the one with the highest F1 on
    these very columns, so the result is the best case for merging names afterwards."""
    names = columns[label].replace("", np.nan).dropna().unique()
    vectors = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 3)).fit_transform(names).toarray()
    best, best_f1 = columns[label], scores(links(columns, label))["f1"]
    for threshold in np.arange(0.1, 1.0, 0.1):
        cluster = AgglomerativeClustering(None, metric="cosine", linkage="average", distance_threshold=threshold)
        merged = columns[label].map(dict(zip(names, cluster.fit_predict(vectors).astype(str), strict=True))).fillna("")
        f1 = scores(links(columns.assign(merged=merged), "merged"))["f1"]
        if f1 > best_f1:
            best, best_f1 = merged, f1
    return best


def evaluate(columns: pd.DataFrame, labels: dict[str, str], draws: int = 2000, seed: int = 20261222) -> pd.DataFrame:
    """Recall, precision and F1 per kind of name, with intervals that resample studies.

    ``f1_gain`` is the F1 minus that of the names given freely, on the same resampled studies."""
    studies = np.array(sorted(columns["study"].unique()))
    rng = np.random.default_rng(seed)
    weights = [pd.Series(np.bincount(rng.integers(len(studies), size=len(studies)), minlength=len(studies)),
                         index=studies) for _ in range(draws)]
    tables = {label: links(columns, label) for label in labels}
    boots = {label: pd.DataFrame([scores(table, w) for w in weights]) for label, table in tables.items()}
    rows = []
    for label, title in labels.items():
        table, boot = tables[label], boots[label]
        boot["f1_gain"] = boot["f1"] - boots["free"]["f1"]
        row = {"names": title, "distinct_names": columns[label].replace("", np.nan).nunique(),
               "columns_named": int((columns[label].fillna("") != "").sum())}
        result = scores(table)
        result["f1_gain"] = result["f1"] - scores(tables["free"])["f1"]
        for metric, value in result.items():
            low, high = boot[metric].quantile([0.025, 0.975])
            row |= {metric: value, f"{metric}_low": low, f"{metric}_high": high}
        rows.append(row | {"shared": int(table["shared"].sum()), "found": int(table["found"].sum()),
                           "wrong": int(table["wrong"].sum())})
    return pd.DataFrame(rows)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = parser.add_subparsers(dest="step", required=True)
    for step in ("ask", "evaluate"):
        p = sub.add_parser(step)
        p.add_argument("--evidence", type=Path, nargs="+", required=True)
    sub.choices["ask"].add_argument("--model", default=MODEL)
    sub.choices["ask"].add_argument("--output", type=Path, required=True)
    p = sub.choices["evaluate"]
    p.add_argument("--answers", type=Path, required=True)
    p.add_argument("--decisions", type=Path, required=True, help="predictions.csv of decision_benchmark evaluate")
    p.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    columns = load(args.evidence)
    if args.step == "ask":
        ask(columns, args.model, args.output)
        return
    answers = pd.DataFrame([json.loads(line) for line in args.answers.read_text(encoding="utf-8").splitlines()])
    columns = columns.merge(answers[[*KEY, "measure"]], on=KEY, how="left", validate="one_to_one")
    decisions = pd.read_csv(args.decisions, keep_default_na=False, dtype=str)
    decisions = decisions.rename(columns={"source_id": "study", "dataset_id": "file", "alias": "column"})
    columns = columns.merge(decisions[[*KEY, *CHOICES]], on=KEY, validate="one_to_one")
    columns["raw"] = columns["column"].map(normalize)
    columns["free"] = columns["measure"].fillna("").map(normalize)
    columns["merged"] = merged_names(columns, "free")
    table = evaluate(columns, LABELS)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    table.round(4).to_csv(args.output_dir / "results.csv", index=False, lineterminator="\n")
    columns[[*KEY, "dv", "measure", "merged", *CHOICES]].to_csv(args.output_dir / "names.csv", index=False,
                                                                lineterminator="\n")
    print(table.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
