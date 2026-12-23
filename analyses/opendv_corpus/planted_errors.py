"""How many mapping and data errors does ``opendv check-data`` find?

The corpus is corrected, so every error is known: this script plants it. Each kind of error is planted
once in every study and measure where it can occur, and the checks of ``opendv.data_checks`` read the changed
data. An error counts as found when a check names the changed measure and did not name it before.

* ``shorter scale``: the study used a shorter rating scale than the measure has, and the mapping does not say so.
  Only scales that the analysis then reads wrongly are planted. It recognises the others by itself. Scales that end
  at 5, 7, 10 or 20 and scales that end at 4, 6 or 8 are planted separately, because the checks know the first ones.
* ``shorter scale in one part``: the same in one file or column of the study.
* ``reversed item``: one item of a questionnaire runs in the opposite direction. The items of the SUS and the
  performance item of the NASA-TLX correlate less with the others, so they are counted separately.
* ``swapped measures``: the columns of two measures on the same scale are exchanged. Every measure is in one pair
  at most.
* ``wrong time unit``: milliseconds instead of seconds or the reverse, with a header that names no unit.
* ``summary rows``: the column means and standard deviations stand below the participants in one table per study,
  with two decimals, with one, and as whole numbers.

Scores that the analysis computes from their items are no columns of a study, so no error is planted in them.
``planted_errors.csv`` holds the shares with 95% bootstrap intervals over studies.

    python -m analyses.opendv_corpus.planted_errors --batch data/processed/corpus88
"""

from __future__ import annotations

import argparse
import contextlib
import io
import logging
import re
import warnings
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from analyses.human_reference.validate import share
from opendv import data_checks as checks
from opendv import human_reference as reference
from opendv.analysis import multi_study_analysis as msa
from opendv.analysis.contrast_meta_analysis import StudyDesign, load_study_designs
from opendv.instruments import KEYING_MIN_ITEMS, keying_check, load_instruments
from opendv.value_labels import find_summary_rows, highest_answers

OUT = Path(__file__).resolve().parent / "planted_errors.csv"
#: Rating scales that a study can use without saying so, by their highest answer.
SCALES = {"to 5, 7, 10 or 20": ((1, 5), (1, 7), (0, 10), (1, 10), (0, 20)),
          "to 4, 6 or 8": ((0, 4), (1, 4), (0, 6), (1, 6), (1, 8))}
FILE = msa.SOURCE_FILE_COLUMN
Change = Callable[[pd.Series], pd.Series]


class Study:
    """One study of the corpus, its columns per measure and its checks before any change."""

    def __init__(self, name: str, df: pd.DataFrame, participant: pd.Series | None, design: StudyDesign,
                 others: tuple[pd.DataFrame, pd.DataFrame]):
        self.name, self.df, self.participant, self.design, self.others = name, df, participant, design, others
        self.columns: dict[str, list[str]] = {}
        averaged = {str(c).split("__item_")[0] for c in df if "__item_" in str(c)}
        info = msa._load_dv_measurement_metadata()
        for column in map(str, df.columns):
            base = re.sub(r"__(dup|item)_\d+$", "", column)
            dv = msa._canonicalize_dv_name(base)
            if dv and dv in info and column not in averaged and msa._dv_numbers(df[column], dv) is not None \
                    and df[column].count() >= 5:
                self.columns.setdefault(dv, []).append(column)
        scores = [c for i in load_instruments() for score in i.scores for c in self.columns.get(score.dv, [])]
        raw = df.drop(columns=scores)
        for column in set(msa.add_derived_scale_scores(raw)) - set(raw):
            self.columns.pop(msa._canonicalize_dv_name(column), None)
        self.before = self.flags(df, list(self.columns))
        self.checks = self.compared(df)

    def statistics(self, df: pd.DataFrame, dvs: list[str]) -> pd.DataFrame:
        """The columns of ``meta_view.csv`` that the scale checks read."""
        rows = []
        for dv in dvs:
            for column in self.columns.get(dv, []):
                numbers = msa._dv_numbers(df[column], dv)
                for file, values in numbers.dropna().groupby(df[FILE]):
                    rows.append((self.name, file, dv, "value", len(values), values.mean(), values.std(), values.min(),
                                 values.max(), highest_answers(values)))
        return pd.DataFrame(rows, columns=["source_id", "dataset_id", "canonical_dv", "original_alias", "n", "mean",
                                           "sd", "min", "max", "highest_answers"])

    def flags(self, df: pd.DataFrame, dvs: list[str]) -> set[tuple[str, str]]:
        """``(check, measure)`` of the scale and unit checks."""
        table = self.statistics(df, dvs)
        hits = checks.short_scales(table) + checks.mixed_scales(table) + checks.units(table, {})
        return {(hit["check"], dv) for hit in hits for dv in hit["where"].split(", ")}

    def compared(self, df: pd.DataFrame, only: set[str] | None = None) -> pd.DataFrame:
        """The comparison with the other studies. *only*: new values for the checks that involve these measures."""
        if self.participant is None:
            return pd.DataFrame(columns=["check", "measure", "p", "flag"])
        measures = pd.DataFrame(reference.study_measures(self.name, df, self.participant, self.design),
                                columns=reference.MEASURE_COLUMNS)
        pairs = pd.DataFrame(reference.study_relations(self.name, df, self.participant),
                             columns=reference.RELATION_COLUMNS)
        if only is None:
            return reference.compare_tables(measures, pairs, self.others)
        pairs = pairs[pairs["dv_x"].isin(only) | pairs["dv_y"].isin(only)]
        new = reference.compare_tables(measures[measures["dv"].isin(only)], pairs, self.others)
        kept = self.checks[~self.checks["measure"].map(lambda name: bool(only & set(name.split(" × "))))]
        table = pd.concat([new, kept], ignore_index=True)
        if len(table):
            table["flag"] = (table["value"] == 0) | (stats.false_discovery_control(table["p"].astype(float)) < 0.05)
        return table

    def found(self, df: pd.DataFrame, dvs: set[str]) -> str:
        """The first check that names a changed measure and did not name it before."""
        related = {dv for dv in self.columns for group in [checks._QUESTIONNAIRE.get(dv, dv)]
                   if group in {checks._QUESTIONNAIRE.get(d, d) for d in dvs}} | dvs
        new = {check for check, dv in self.flags(df, sorted(related)) - self.before if dv in dvs}
        if new:
            return min(new)

        def flagged(table: pd.DataFrame) -> set[tuple[str, str]]:
            rows = table[table["flag"].astype(bool)] if len(table) else table
            return {(row.check, row.measure) for row in rows.itertuples() if dvs & set(row.measure.split(" × "))}

        return "unusual values" if flagged(self.compared(df, dvs)) - flagged(self.checks) else ""


def rescaled(values: pd.Series, old: tuple[float, float], new: tuple[float, float]) -> pd.Series:
    """The same answers on another scale, as whole numbers if they were whole."""
    out = new[0] + (values - old[0]) * (new[1] - new[0]) / (old[1] - old[0])
    given = values.dropna()
    return out.round(0 if (given % 1 == 0).mean() > 0.9 else 2)


def groups(study: Study) -> Iterator[tuple[list[str], tuple[float, float], tuple[float, float], pd.Series]]:
    """Measures that share a scale: their names, the scale in use, the scale of the schema and all answers."""
    ranges = {dv: info["canonical_range"] for dv, info in msa._load_dv_measurement_metadata().items()
              if info.get("fixed_scale") and info.get("canonical_range")}
    shared: dict[str, list[str]] = {}
    for dv in study.columns:
        if dv in ranges:
            shared.setdefault(checks._QUESTIONNAIRE.get(dv, dv), []).append(dv)
    for dvs in shared.values():
        answers = pd.concat([msa._dv_numbers(study.df[c], dv) for dv in dvs for c in study.columns[dv]]).dropna()
        used = msa._detect_scale_range(answers, ranges[dvs[0]])
        if used is not None and not msa.is_standardized(answers):
            yield dvs, used, ranges[dvs[0]], answers


def changed(study: Study, columns: list[str], change: Change, rows: pd.Series | None = None) -> pd.DataFrame:
    """The study's table after *change*, with its averages and questionnaire scores computed again."""
    df = study.df.copy(deep=False)
    for column in columns:
        numbers = pd.to_numeric(df[column], errors="coerce")
        df[column] = change(numbers) if rows is None else numbers.where(~rows, change(numbers))
    for base in {column.split("__item_")[0] for column in columns if "__item_" in column}:
        items = df[[c for c in df if str(c).startswith(f"{base}__item_")]].apply(pd.to_numeric, errors="coerce")
        df[base] = items.mean(axis=1).fillna(pd.to_numeric(df[base], errors="coerce"))
    return msa.add_derived_scale_scores(df)


def plant(study: Study, rng: np.random.Generator) -> Iterator[dict]:
    """Every error in this study: its kind, the measure and the check that found it."""

    def case(error: str, dvs: list[str], df: pd.DataFrame, found: str | None = None) -> dict:
        return {"error": error, "study": study.name, "measure": ", ".join(dvs),
                "found_by": study.found(df, set(dvs)) if found is None else found}

    scaled = list(groups(study))
    for dvs, used, scale, answers in scaled:
        columns = {c: dv for dv in dvs for c in study.columns[dv]}
        files = sorted({str(file) for c in columns for file in study.df.loc[study.df[c].notna(), FILE].unique()})
        for ends, scales in SCALES.items():
            shorter = [new for new in scales if new[1] - new[0] < used[1] - used[0]]
            misread = [new for new in shorter if msa._detect_scale_range(rescaled(answers, used, new), scale) != new]
            if misread:
                new = misread[rng.integers(len(misread))]
                yield case(f"shorter scale {ends}", dvs, changed(
                    study, list(columns), lambda x, a=used, b=new: rescaled(x, a, b)))
            if not shorter or (len(files) == 1 and len(columns) == len(dvs)):
                continue  # neither several files nor conditions side by side
            new, file = shorter[rng.integers(len(shorter))], files[rng.integers(len(files))]
            part = list(columns) if len(files) > 1 else [list(columns)[rng.integers(len(columns))]]
            yield case(f"shorter scale {ends} in one part", sorted({columns[c] for c in part}), changed(
                study, part, lambda x, a=used, b=new: rescaled(x, a, b), study.df[FILE].astype(str) == file))

    for instrument in load_instruments():
        items = [dv for dv in instrument.items if dv in study.columns]
        used = next((used for dvs, used, _, _ in scaled if items and items[0] in dvs), None)
        if len(items) < KEYING_MIN_ITEMS or used is None:
            continue
        for item in items:
            df = changed(study, study.columns[item], lambda x, scale=used: scale[0] + scale[1] - x)
            before, after = ({str(file) for file, rows in table.groupby(FILE)
                              if any(hit["item"] == item for hit in keying_check(rows, [instrument]))}
                             for table in (study.df, df))
            kind = {"performance": "performance item", "sus": "SUS item"}
            yield case(f"reversed {kind.get(item) or kind.get(instrument.id, 'item')}", [item], df,
                       "item direction" if after - before else None)

    alike: dict[tuple[float, float], list[str]] = {}
    for dvs, used, _, _ in scaled:
        alike.setdefault(used, []).extend(dv for dv in dvs if len(study.columns[dv]) == 1)
    for dvs in alike.values():
        order = [dvs[i] for i in rng.permutation(len(dvs))]
        for x, y in zip(order[::2], order[1::2], strict=False):
            a, b = study.columns[x][0], study.columns[y][0]
            df = study.df.copy(deep=False)
            df[a], df[b] = study.df[b], study.df[a]
            yield case("swapped measures", [x, y], msa.add_derived_scale_scores(df))

    unit_of = {dv: info["primary_unit"] for dv, info in msa._load_dv_measurement_metadata().items()}
    for dv, columns in study.columns.items():
        factor = {"seconds": 1000, "s": 1000, "milliseconds": 0.001, "ms": 0.001}.get(unit_of[dv])
        if factor and not any(msa.is_standardized(msa._dv_numbers(study.df[c], dv).dropna()) for c in columns):
            yield case("wrong time unit", [dv], changed(study, columns, lambda x, by=factor: x * by))

    tables = []
    for file, rows in study.df.groupby(FILE):
        table = rows.dropna(axis=1, how="all").select_dtypes("number")
        if len(table) > 6 and (table.std() > 0).sum() >= 2 and set(table) & {c for cs in study.columns.values()
                                                                             for c in cs}:
            tables.append((str(file), table))
    if tables:
        file, table = tables[rng.integers(len(tables))]
        for decimals, precision in ((2, "two decimals"), (1, "one decimal"), (0, "whole numbers")):
            below = pd.concat([table, pd.DataFrame([table.mean().round(decimals), table.std().round(decimals)])],
                              ignore_index=True)
            hits = {hit["row"] for hit in find_summary_rows(below)} & {len(table), len(table) + 1}
            yield {"error": f"summary rows, {precision}", "study": study.name, "measure": file,
                   "found_by": "summary rows" if hits else ""}


def run_study(task: tuple[int, str, pd.DataFrame]) -> tuple[list[dict], int]:
    """The planted errors of one study, and the number of scale and unit findings before any change."""
    number, name, df = task
    logging.disable(logging.WARNING)
    warnings.simplefilter("ignore")
    others = tuple(table[table["study"] != name] for table in reference.load_reference())
    study = Study(name, df, msa._participant_ids(name, df),
                  load_study_designs().studies.get(name) or StudyDesign(name, ()), others)
    return list(plant(study, np.random.default_rng(number))), len(study.before)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--batch", type=Path, required=True, help="output directory of opendv batch")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    logging.disable(logging.WARNING)
    warnings.simplefilter("ignore")
    with contextlib.redirect_stdout(io.StringIO()):
        frames = msa.load_studies(args.batch / "standardized", skip_files_without_dvs=True, llm_columns="exclude",
                                  column_provenance=msa.load_column_provenance(args.batch / "meta_view.csv"))
    tasks = [(number, name, df) for number, (name, df) in enumerate(sorted(frames.items())) if len(df)]
    with ProcessPoolExecutor(args.workers) as pool:
        results = list(pool.map(run_study, tasks))
    cases = pd.DataFrame([row for rows, _ in results for row in rows])
    table = []
    for error, part in cases.groupby("error", sort=False):
        found = part["found_by"] != ""
        by = part.loc[found, "found_by"].value_counts()
        table.append({"error": error, **share(found, part["study"]),
                      "found_by": "; ".join(f"{check} {n}" for check, n in by.items())})
    table = pd.DataFrame(table)
    table.round(4).to_csv(OUT, index=False, lineterminator="\n")
    print(table.round(3).to_string(index=False))
    print(f"{sum(before for _, before in results)} scale and unit findings before any change")


if __name__ == "__main__":
    main()
