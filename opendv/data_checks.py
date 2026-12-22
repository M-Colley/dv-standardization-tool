"""Checks on the data of a standardized batch, which ``check-mapping`` cannot see.

    opendv check-data data/processed/<batch> [--study ID ...] [--json]

``check-mapping`` reads a mapping file; this command reads what the batch made of the data:

- **summary rows**: rows below the participants that hold the column means, standard deviations or
  sums. They would count as participants. Remedy: ``exclude_rows`` in the study mapping.
- **mixed scales**: files or columns of one study hold the same measure on different scales. The
  analysis detects one scale per study and measure, so the others end up too small. Remedy:
  ``scale_conversions``, with ``files`` when the column names are the same.
- **short scales**: every answer stays below the end of a shorter common scale, such as 1 to 5 for a
  measure from 1 to 7. The analysis then pools the answers as if the study had used the longer scale.
  Remedy: ``scale_conversions``, when the study's documentation confirms the shorter scale.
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

Exit code 1 when there are findings.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import sys
from pathlib import Path

import pandas as pd

from opendv.analysis import multi_study_analysis as msa

FINDING_COLUMNS = ["study", "check", "where", "finding"]
#: Upper ends of common rating scales.
SCALE_ENDS = (5, 7, 9, 10)


def _rated(meta_view: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, tuple[float, float]]]:
    """The columns of measures with a fixed scale (5 values or more), and the scale of every measure."""
    ranges = {dv: info["canonical_range"] for dv, info in msa._load_dv_measurement_metadata().items()
              if info.get("canonical_range")}
    table = meta_view.assign(dv=meta_view["canonical_dv"].astype(str).str.replace(r"__dup_\d+$", "", regex=True))
    for column in ("n", "min", "max"):
        table[column] = pd.to_numeric(table[column], errors="coerce")
    return table[table["dv"].isin(list(ranges)) & (table["n"] >= 5)].dropna(subset=["min", "max"]), ranges


def ends_short(lowest: float, highest: float, scale: tuple[float, float]) -> bool:
    """The highest answer is the end of a common rating scale, and *scale* goes on."""
    return scale[0] >= 0 and lowest >= 0 and highest in SCALE_ENDS and highest < scale[1]


def short_scales(meta_view: pd.DataFrame, min_answers: int = 10) -> list[dict[str, str]]:
    """Measures whose answers end where a shorter common scale ends."""
    table, ranges = _rated(meta_view)
    found: dict[tuple, list[str]] = {}
    for (study, dv), group in table.groupby(["source_id", "dv"]):
        highest = group["max"].max()
        if ends_short(group["min"].min(), highest, ranges[dv]) and group["n"].sum() >= min_answers:
            found.setdefault((study, highest, *ranges[dv]), []).append(dv)
    return [{"study": study, "check": "short scales", "where": ", ".join(dvs), "finding": (
        f"no answer above {highest:g} on a scale from {low:g} to {high:g}; declare the scale if the study used "
        f"a shorter one")} for (study, highest, low, high), dvs in found.items()]


def mixed_scales(meta_view: pd.DataFrame) -> list[dict[str, str]]:
    """Measures that the files or columns of one study hold on different scales."""
    table, ranges = _rated(meta_view)
    found = []
    for (study, dv), group in table.groupby(["source_id", "dv"]):
        whole = _scale(group["min"].min(), group["max"].max(), ranges[dv])
        if whole is None:
            continue
        # A column that uses only part of the study's scale is no finding: it must fit a much shorter one.
        fits = [_scale(row.min, row.max, ranges[dv]) for row in group[["min", "max"]].itertuples(index=False)]
        short = group[[row_max > row_min and fit is not None and (fit[1] - fit[0]) * 2 <= whole[1] - whole[0]
                       for row_min, row_max, fit in zip(group["min"], group["max"], fits, strict=True)]]
        if 0 < len(short) < len(group):
            example = short.iloc[0]
            found.append({"study": study, "check": "mixed scales", "where": dv, "finding": (
                f"read on {whole[0]:g} to {whole[1]:g}, but {len(short)} of {len(group)} columns fit a scale of "
                f"at most half that length, e.g. '{example['original_alias']}' in {example['dataset_id']} "
                f"({example['min']:g} to {example['max']:g})")})
    return found


def text_cells(meta_view: pd.DataFrame) -> list[dict[str, str]]:
    """Measures whose columns hold text among the numbers."""
    if "n_text" not in meta_view:  # batches before version 4.0
        return []
    table = meta_view.assign(dv=meta_view["canonical_dv"].astype(str).str.replace(r"__dup_\d+$", "", regex=True))
    table = table[table["dv"].isin(list(msa._load_dv_measurement_metadata())) & (table["n_text"] > 0)]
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
    return found


def unusual_values(batch_dir: Path, studies: list[str] | None = None) -> list[dict[str, str]]:
    """Measures and correlations outside the prediction from the other studies of the corpus."""
    from opendv import human_reference as hr

    with contextlib.redirect_stdout(sys.stderr):  # the loader lists its files; stdout is for the findings
        measures, pairs = hr.batch_tables(batch_dir / "standardized", studies)
    if studies:
        measures, pairs = (table[table["study"].isin(studies)] for table in (measures, pairs))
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
    meta_view = pd.read_csv(batch_dir / "meta_view.csv", low_memory=False)
    found = (recorded_warnings(batch_dir) + mixed_scales(meta_view) + short_scales(meta_view)
             + text_cells(meta_view))
    table = pd.DataFrame(found, columns=FINDING_COLUMNS)
    if studies:
        table = table[table["study"].isin(studies)]
    unusual = pd.DataFrame(unusual_values(batch_dir, studies), columns=FINDING_COLUMNS)
    return pd.concat([table, unusual], ignore_index=True).sort_values(["study", "check"], kind="stable",
                                                                      ignore_index=True)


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
