"""Checks on the data of a standardized batch, which ``check-mapping`` cannot see.

    opendv check-data data/processed/<batch> [--study ID ...] [--json]

``check-mapping`` reads a mapping file; this command reads what the batch made of the data:

- **summary rows**: rows below the participants that hold the column means, standard deviations or
  sums. They would count as participants. Remedy: ``exclude_rows`` in the study mapping.
- **mixed scales**: files or columns of one study hold the same measure on different scales. The
  analysis detects one scale per study and measure, so the others end up too small, or no scale fits
  and the measure is not pooled. A part is reported if it fits a scale of half the length, or if chance
  would hardly place all the higher answers in the other parts. Remedy: ``scale_conversions``, with
  ``files`` when the column names are the same.
- **short scales**: no answer exceeds a value that ends a shorter common scale (5 on a measure from 1
  to 7) or that many participants chose. On a longer scale, some of them would have chosen the next
  value. The analysis pools the answers as if the study had used the longer scale.
  Remedy: ``scale_conversions``, when the study's documentation confirms the shorter scale.
- **questionnaire totals**: a study's own total differs from the total of its items, or its values are
  impossible for whole answers. The study then used weights, percentages or another formula, or an
  item runs in the opposite direction. The items can stand in another file than the total.
- **units**: the header of a column names another unit than the measure has, a time in seconds lasts for
  hours, or a time in milliseconds is too short. Remedy: ``unit_conversions``, or no label when the column
  holds something else.
- **standardized values**: a column of a measure has a mean of 0 and an SD of 1. Such z-scores have no unit.
  The analysis uses them for correlations and leaves them out of pooled means.
- **text cells**: a column of a measure holds text. The analysis reads the column as numbers when at
  least 90% of its cells are numbers, and leaves the measure out otherwise. The usual causes are a row of
  question texts (``exclude_rows``), answers stored as labels (``value_labels``) and damaged numbers.
- **item direction**: an item of a questionnaire that correlates with the other items against its key,
  as noted by the batch (``opendv.instruments.keying_check``). Either the item is stored in the
  opposite direction, which ``reverse_items`` corrects, or participants gave the same answer to all items.
- **unusual values**: the mean, the spread, the retest correlation or the correlation of two
  measures lies outside what the other studies of the corpus predict (``opendv.human_reference``;
  false discovery rate 5% within the study). The usual causes are a column mapped to the wrong
  measure, an undeclared scale and an item that runs in the opposite direction. A study can also
  simply be unusual, so every finding needs a look at the data.

The checks miss some errors: a scale that is one step shorter stays hidden when few participants chose its
highest value, and two exchanged measures mostly have similar values.
``analyses/opendv_corpus/planted_errors.py`` measures how many errors they find.

Exit code 1 when there are findings.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import re
import sys
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from opendv.analysis import multi_study_analysis as msa
from opendv.instruments import item_column_names, load_instruments, normalize_column_name, total_check

FINDING_COLUMNS = ["study", "check", "where", "finding"]
#: Upper ends of common rating scales.
SCALE_ENDS = (5, 7, 9, 10, 20)
#: Items of one questionnaire share a scale: item -> questionnaire.
_QUESTIONNAIRE = {item: instrument.id for instrument in load_instruments() for item in instrument.items}


def _measure_columns(meta_view: pd.DataFrame) -> pd.DataFrame:
    """The columns that hold a measure of the schema, as ``dv``, with their statistics as numbers."""
    table = meta_view.assign(dv=meta_view["canonical_dv"].astype(str).str.replace(r"__dup_\d+$", "", regex=True))
    for column in ("n", "mean", "sd", "min", "max"):
        if column in table:
            table[column] = pd.to_numeric(table[column], errors="coerce")
    return table[table["dv"].isin(list(msa._load_dv_measurement_metadata()))]


def _rated(meta_view: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, tuple[float, float]]]:
    """The columns of measures with a scale or range (5 values or more), and the scale of every measure.

    A mean over several columns is left out, because these columns have their own rows. ``scale_group`` is the
    questionnaire of an item, and the measure itself for all others."""
    ranges = {dv: info["canonical_range"] for dv, info in msa._load_dv_measurement_metadata().items()
              if info.get("canonical_range")}
    table = _measure_columns(meta_view)
    if "composite_items" in table:
        table = table[table["composite_items"].isna()]
    table["counts"] = [_counts(text) for text in table.get("highest_answers", [None] * len(table))]
    table["scale_group"] = table["dv"].map(_QUESTIONNAIRE).fillna(table["dv"])
    return table[table["dv"].isin(list(ranges)) & (table["n"] >= 5)].dropna(subset=["min", "max"]), ranges


def _counts(text: object) -> list[tuple[float, int]]:
    """``highest_answers`` of ``meta_view.csv`` as pairs of a value and its number of answers, highest first."""
    pairs = (pair.rsplit(":", 1) for pair in text.split()) if isinstance(text, str) else ()
    return [(float(value), int(n)) for value, n in pairs]


def answers_above(columns: pd.DataFrame) -> float:
    """Answers to expect one step above the highest value, if the scale went on.

    Towards the end of a scale, the values become rarer step by step. The highest value holds a share of the
    answers of its most frequent neighbour, and the next value would hold the same share of the highest one's."""
    top = columns.loc[columns["max"] == columns["max"].max(), "counts"]
    ends = [[n for _, n in counts[:3]] for counts in top if len(counts) >= 3]
    return sum(end[0] for end in ends) ** 2 / sum(map(max, ends)) if ends else 0.0


def ends_short(lowest: float, highest: float, scale: tuple[float, float]) -> bool:
    """The highest answer is the end of a common rating scale, and *scale* goes on."""
    return scale[0] >= 0 and lowest >= 0 and highest < scale[1] and (
        highest in SCALE_ENDS or (scale[1] >= 100 and highest <= 21))


def short_scales(meta_view: pd.DataFrame, min_answers: int = 10, expected: float = 5) -> list[dict[str, str]]:
    """Measures whose answers end where a shorter scale ends."""
    table, ranges = _rated(meta_view)
    ratings = {dv for dv, info in msa._load_dv_measurement_metadata().items() if info["fixed_scale"]}
    table = table[table["dv"].isin(list(ratings))]  # shares and counts can stay low
    found: dict[tuple, list[str]] = {}
    for (study, _), group in table.groupby(["source_id", "scale_group"]):
        dvs = sorted(set(group["dv"]))
        lowest, highest = group["min"].min(), group["max"].max()
        read = _scale(lowest, highest, ranges[dvs[0]])  # the analysis reads answers from 1 to 6 on 1 to 7
        if read is None or group["n"].sum() < min_answers or not highest < read[1]:
            continue
        if ends_short(lowest, highest, read) or answers_above(group) >= expected:
            found.setdefault((study, highest, *read), []).extend(dvs)
    return [{"study": study, "check": "short scales", "where": ", ".join(sorted(dvs)), "finding": (
        f"no answer above {highest:g} on a scale from {low:g} to {high:g}; declare the scale if the study used "
        f"a shorter one")} for (study, highest, low, high), dvs in found.items()]


def _parts(group: pd.DataFrame, most_files: int = 10) -> Iterator[tuple[pd.DataFrame, pd.DataFrame]]:
    """What can have a scale of its own, and what it is compared with: a file with the other files, and one of
    several columns of a measure with the others. Different items are not compared, because their answers differ."""
    files = group.groupby("dataset_id")
    if 1 < files.ngroups <= most_files:  # a file of many holds one participant or trial, and one person can
        for file, mine in files:         # use a part of the scale
            yield mine, group[(group["dataset_id"] != file) & group["dv"].isin(mine["dv"])]
    for _, same in group.groupby(["dataset_id", "dv"]):
        for index in same.index if len(same) > 1 else ():
            yield same.loc[[index]], same.drop(index)


def _none_above(mine: pd.DataFrame, others: pd.DataFrame) -> float:
    """The probability that chance places every answer above the highest one of *mine* in *others*."""
    highest = max((counts[0][0] for counts in mine["counts"] if counts), default=np.inf)
    above = sum(n for counts in others["counts"] for value, n in counts if value > highest)
    n = int(mine["n"].sum())
    return float(stats.hypergeom.pmf(0, n + int(others["n"].sum()), above, n))


def mixed_scales(meta_view: pd.DataFrame, chance: float = 1e-4) -> list[dict[str, str]]:
    """Measures that the files or columns of one study hold on different scales."""
    table, ranges = _rated(meta_view)
    found = []
    for (study, _), group in table.groupby(["source_id", "scale_group"]):
        scale, lowest, highest = ranges[group["dv"].iloc[0]], group["min"].min(), group["max"].max()
        whole = _scale(lowest, highest, scale)
        if whole is None:
            found.append({"study": study, "check": "mixed scales", "where": ", ".join(sorted(set(group["dv"]))),
                          "finding": f"no common scale holds all answers ({lowest:g} to {highest:g}), so the pooled "
                                     "means leave the measure out"})
            continue
        fits = [_scale(low, high, scale) for low, high in zip(group["min"], group["max"], strict=True)]
        half = [fit is not None and (fit[1] - fit[0]) * 2 <= whole[1] - whole[0] for fit in fits]
        ends = {i for mine, others in _parts(group) if _none_above(mine, others) < chance for i in mine.index}
        short = group[(half | group.index.isin(ends)) & (group["max"] > group["min"])]
        if 0 < len(short) < len(group):
            example = short.iloc[0]
            found.append({"study": study, "check": "mixed scales", "where": ", ".join(sorted(set(short["dv"]))),
                          "finding": (
                f"read on {whole[0]:g} to {whole[1]:g}, but {len(short)} of {len(group)} columns end earlier, "
                f"e.g. '{example['original_alias']}' in {example['dataset_id']} "
                f"({example['min']:g} to {example['max']:g})")})
    return found


#: Units at the end of a header: "min_THW (s)", "VisitDuration_ms", "RT.ms", "DurationMS", "SelectionTimeSeconds".
_HEADER_UNIT = re.compile(
    r"(?:[(\[_ ./-](?P<short>(?i:ms|msec|s|sec|secs|min|mins|mm|cm|m|px))|(?<=[a-z])(?P<camel>M[Ss]|MM)"
    r"|(?P<long>(?i:milliseconds|seconds|minutes|millimeters|pixels)))[)\]]?\W*$")
_UNITS = {"msec": "ms", "milliseconds": "ms", "sec": "s", "secs": "s", "seconds": "s", "mins": "min",
          "minutes": "min", "millimeters": "mm", "meters": "m", "pixels": "px"}
#: Longest plausible time of one trial or task, in the unit of the measure.
LONGEST_TIME = {"s": 4 * 3600, "ms": 4 * 3600 * 1000}
#: The measures in milliseconds describe eyes and heartbeats. Ten or more of their values exceed this limit.
SHORTEST_TIME = {"ms": 20}
#: Time gaps between road users, whose "TTC_min" is the smallest value and no time in minutes.
_TIME_GAPS = {"ttc", "headway"}


def header_unit(name: str) -> str | None:
    """The unit that a column name ends with, or None."""
    hit = _HEADER_UNIT.search(str(name))
    if not hit:
        return None
    unit = (hit["short"] or hit["camel"] or hit["long"]).lower()
    return _UNITS.get(unit, unit)


def units(meta_view: pd.DataFrame, converted: Mapping[str, set[str]]) -> list[dict[str, str]]:
    """Measures whose header names another unit, and times that last for hours or for a few milliseconds.

    *converted* holds the columns per study whose unit the mapping converts."""
    unit_of = {dv: _UNITS.get(info["primary_unit"], info["primary_unit"])
               for dv, info in msa._load_dv_measurement_metadata().items() if not info.get("canonical_range")}
    table = _measure_columns(meta_view)
    table = table[table["dv"].isin([dv for dv, unit in unit_of.items() if unit in {"s", "ms", "mm", "m"}])
                  & (table["n"] > 0)]
    found: dict[tuple, list[str]] = {}
    for row in table.itertuples(index=False):
        name, unit = str(row.original_alias), unit_of[row.dv]
        named = header_unit(name)
        if named == "min" and row.dv in _TIME_GAPS:
            named = None
        if named and named != unit and name not in converted.get(row.source_id, set()):
            text = f"the header names {named}, the measure is in {unit}"
        elif row.max > LONGEST_TIME.get(unit, float("inf")):
            text = f"values up to {row.max:g} {unit}, which is more than four hours"
        elif row.n >= 10 and row.min >= 0 and 0 < row.max < SHORTEST_TIME.get(unit, 0):
            text = f"no value above {row.max:.3g} {unit}, which is too short; the values may be in seconds"
        else:
            continue
        found.setdefault((row.source_id, row.dv, text), []).append(name)
    return [{"study": study, "check": "units", "where": dv, "finding": f"{text}: {_some(names)}"}
            for (study, dv, text), names in found.items()]


def standardized_values(meta_view: pd.DataFrame, tolerance: float = 0.002) -> list[dict[str, str]]:
    """Measures that a study reports as z-scores (SD divided by n - 1 or by n)."""
    table = _measure_columns(meta_view)
    by_n = table["sd"] * np.sqrt((table["n"] - 1) / table["n"])
    unit_sd = ((table["sd"] - 1).abs() <= tolerance) | ((by_n - 1).abs() <= tolerance)
    hits = table[(table["n"] >= 10) & (table["mean"].abs() <= tolerance) & unit_sd]
    return [{"study": study, "check": "standardized values", "where": dv,
             "finding": f"mean 0 and SD 1, so the values have no unit: {_some(group['original_alias'])}"}
            for (study, dv), group in hits.groupby(["source_id", "dv"])]


def _some(names: Iterable[str], shown: int = 3) -> str:
    names = [f"'{name}'" for name in dict.fromkeys(str(name) for name in names)]
    return ", ".join(names[:shown]) + (f" and {len(names) - shown} more" if len(names) > shown else "")


def text_cells(meta_view: pd.DataFrame) -> list[dict[str, str]]:
    """Measures whose columns hold text among the numbers."""
    if "n_text" not in meta_view:  # batches before version 4.0
        return []
    table = _measure_columns(meta_view)
    table = table[table["n_text"] > 0]
    found: dict[tuple, dict] = {}
    for (study, dv), group in table.groupby(["source_id", "dv"]):
        text, cells = int(group["n_text"].sum()), int((group["n"] + group["n_text"]).sum())
        used = bool((group["n"] >= msa.MIN_NUMERIC_SHARE * (group["n"] + group["n_text"])).all())
        example = group.loc[group["n_text"].idxmax()]
        hit = found.setdefault((study, text, cells, used), {"dvs": [], "example": example})  # one row of texts
        hit["dvs"].append(dv)
    return [{"study": study, "check": "text cells", "where": ", ".join(hit["dvs"]), "finding": (
        f"{text} of {cells} cells are text, e.g. in '{hit['example']['original_alias']}' of "
        f"{hit['example']['dataset_id']}; "
        + ("they count as missing" if used else "the measure can be missing from the analysis"))}
        for (study, text, cells, used), hit in found.items()]


def _scale(lowest: float, highest: float, canonical: tuple[float, float]) -> tuple[float, float] | None:
    return msa._detect_scale_range(pd.Series([lowest, highest], dtype=float), canonical)


def converted_units(batch_dir: Path) -> dict[str, set[str]]:
    """The raw columns per study whose unit or scale the study's mapping converts."""
    out: dict[str, set[str]] = {}
    for path in (batch_dir / "standardized").glob("*/*-quality.json"):
        quality = json.loads(path.read_text(encoding="utf-8"))
        for key in ("unit_conversions", "scale_conversions"):
            if isinstance(quality.get(key), dict):
                out.setdefault(path.parent.name, set()).update(quality[key])
    return out


def recorded_warnings(batch_dir: Path) -> list[dict[str, str]]:
    """Summary rows and item directions that the batch noted in the quality reports of its tables."""
    found = []
    for path in sorted((batch_dir / "standardized").glob("*/*-quality.json")):
        quality = json.loads(path.read_text(encoding="utf-8"))
        table = {"study": path.parent.name, "where": path.name.removesuffix("-quality.json")}
        found += [{**table, "check": "summary rows",
                   "finding": f"row {hit['row']} holds the {hit['statistic']} of the rows above in {hit['cells']} of "
                              f"{hit['of']} numeric columns"} for hit in quality.get("possible_summary_rows") or []]
        found += [{**table, "check": "item direction",
                   "finding": f"{hit['item']} ('{hit['original_column']}') runs against its key in {hit['instrument']} "
                              f"(loading {hit['loading']:.2f}, {hit['n']} rows)"}
                  for hit in quality.get("instrument_keying_warnings") or []]
        for hit in quality.get("questionnaire_total_warnings") or []:
            found.append({**table, "check": "questionnaire totals", "finding": (
                _other_formula(hit, "rows") if hit["problem"] == "other formula" else
                f"{hit['score']} holds values such as {hit['example']:.2f}, and whole answers give multiples of "
                f"{hit['step']:g}")})
    return found


def _other_formula(hit: Mapping, unit: str) -> str:
    return (f"{hit['score']} has a mean of {hit['own_mean']:.2f}, and the score of its items one of "
            f"{hit['items_mean']:.2f} (r = {hit['r']:.2f}, {hit['n']} {unit})")


def totals_across_files(studies: Mapping[str, pd.DataFrame]) -> list[dict[str, str]]:
    """A study's own questionnaire totals against the items that stand in another of its files."""
    names = item_column_names(load_instruments()) | {
        normalize_column_name(score.dv) for instrument in load_instruments() for score in instrument.scores}
    found = []
    for study, df in studies.items():
        participant = msa._participant_ids(study, df)
        columns = [c for c in df if normalize_column_name(str(c)) in names]
        if participant is None or df[msa.SOURCE_FILE_COLUMN].nunique() < 2 or not columns:
            continue
        numbers = df[columns].apply(pd.to_numeric, errors="coerce")
        in_one_table = {hit["score"] for hit in total_check(numbers)}  # the batch has reported these
        found += [{"study": study, "check": "questionnaire totals", "where": hit["score"],
                   "finding": _other_formula(hit, "participants")}
                  for hit in total_check(numbers.groupby(participant).mean())
                  if hit["problem"] == "other formula" and hit["score"] not in in_one_table]
    return found


def unusual_values(studies: Mapping[str, pd.DataFrame]) -> list[dict[str, str]]:
    """Measures and correlations outside the prediction from the other studies of the corpus."""
    from opendv import human_reference as hr

    measures, pairs = hr.study_tables(studies)
    ref_measures, ref_pairs = hr.load_reference()
    found = []
    for study in sorted(set(measures["study"]) | set(pairs["study"])):
        others = ref_measures[ref_measures["study"] != study], ref_pairs[ref_pairs["study"] != study]
        table = hr.compare_tables(measures[measures["study"] == study], pairs[pairs["study"] == study], others)
        for _, hit in table[table["flag"]].iterrows():
            found.append({"study": study, "check": "unusual values", "where": hit["measure"], "finding": (
                f"{hit['check']} {hit['value']:.2f}; {hit['studies']} other studies predict {hit['low']:.2f} to "
                f"{hit['high']:.2f}")})
    return found


def check_batch(batch_dir: Path, studies: list[str] | None = None) -> pd.DataFrame:
    """All findings of a batch, one row each."""
    from opendv import human_reference as hr

    meta_view = pd.read_csv(batch_dir / "meta_view.csv", low_memory=False)
    found = (recorded_warnings(batch_dir) + mixed_scales(meta_view) + short_scales(meta_view)
             + units(meta_view, converted_units(batch_dir)) + standardized_values(meta_view) + text_cells(meta_view))
    table = pd.DataFrame(found, columns=FINDING_COLUMNS)
    with contextlib.redirect_stdout(sys.stderr):  # the loader lists its files; stdout is for the findings
        loaded = hr.load_batch(batch_dir / "standardized")
    if studies:
        table = table[table["study"].isin(studies)]
        loaded = {study: df for study, df in loaded.items() if study in studies}
    more = pd.DataFrame(totals_across_files(loaded) + unusual_values(loaded), columns=FINDING_COLUMNS)
    return pd.concat([table, more], ignore_index=True).sort_values(["study", "check"], kind="stable", ignore_index=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="opendv check-data", description=__doc__.splitlines()[0])
    parser.add_argument("batch_dir", type=Path, help="output directory of opendv batch")
    parser.add_argument("--study", action="append", help="only this study (repeatable)")
    parser.add_argument("--json", action="store_true", help="print the findings as JSON")
    args = parser.parse_args(argv)
    if not (args.batch_dir / "meta_view.csv").exists():
        parser.error(f"{args.batch_dir} has no meta_view.csv; give the output directory of opendv batch")
    table = check_batch(args.batch_dir, args.study)
    if args.json:
        print(table.to_json(orient="records", force_ascii=False, indent=2))
    else:
        for study, rows in table.groupby("study"):
            print(study)
            for _, hit in rows.iterrows():
                print(f"  [{hit['check']}] {hit['where']}: {hit['finding']}")
        print(f"{len(table)} findings in {table['study'].nunique()} studies")
    return 1 if len(table) else 0


if __name__ == "__main__":
    sys.exit(main())
