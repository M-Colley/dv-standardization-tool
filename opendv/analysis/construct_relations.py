#!/usr/bin/env python3
"""Relations between harmonized constructs across studies.

Pooling study *means* (:mod:`opendv.analysis.multi_study_analysis`) needs every
study to measure a DV on the same metric, i.e. scalar measurement invariance,
which no scale shared by the development studies reaches. Correlations need
less: they are unchanged by any linear rescaling, so they stay comparable when
anchors, ranges and units differ between studies (metric invariance at most).
This module asks what harmonization makes visible at that level: which pairs
of constructs are measured together in several studies, how strongly they are
related within studies, and whether the relation holds across studies, labs
and research areas.

Method
------
1. **Provenance per column.** Every DV column of every standardized file is
   traced back to its raw column through ``meta_view.csv`` (one row per
   standardized column, in column order) and assigned the harmonization step
   that mapped it:

   =========  ================================================================
   level      a DV column is usable when it was mapped by ...
   =========  ================================================================
   names      nothing: studies are pooled by identical (normalized) raw names
   automatic  the shared DV schema (the same raw name maps to the same DV in
              ``standard_dv_mapping.yaml``), question-text header matching, or
              the instrument registry's scoring of such items
   curated    a study's own mapping file (including value labels, reverse
              keying, missing-value codes and unit conversions, which only a
              mapping file declares)
   llm        the local-LLM fallback
   =========  ================================================================

   Each level includes the ones above it. The ``names`` level identifies DVs
   by their raw names, so it is what pooling open data without any
   harmonization would give. At ``llm`` the LLM fills gaps only: a study's
   LLM-mapped column of a DV is set aside when the study has a column of the
   same DV mapped without the LLM (``automatic`` or ``curated``), in the same
   table or another, and a registry score computed from such columns is kept
   before an LLM-mapped column of the score's DV. This is the rule of the
   pooled-means analysis with all mappings
   (:func:`opendv.analysis.multi_study_analysis.load_studies`,
   ``llm_columns="prefer_curated"``); the columns set aside are listed in
   ``relations_llm_columns_set_aside.csv``.
2. **Participants.** DV columns that map to the same DV within a study (wide
   repeated measures, items of one construct) are averaged per row, then per
   participant (participant columns from ``schemas/study_designs.yaml``).
3. **Per study.** The Pearson correlation of every pair of construct-level
   DVs over participants (between-person r, ``scipy.stats.pearsonr``). For
   repeated-measures studies, the repeated-measures correlation of Bakdash &
   Marusich (2017) is computed on the rows as well (within-person r: the
   correlation of the participant-centered values, df = N - P - 1).
4. **Across studies.** Correlations are pooled per pair on Fisher's z with
   :func:`opendv.analysis.multi_study_analysis.pool_effects` (REML,
   Hartung-Knapp-Sidik-Jonkman interval with a factor of at least 1,
   prediction interval) and back-transformed to r. ``--no-adhoc`` leaves out
   the limit of 1, as in the pre-registered tests.
5. **Findings.** A pooled relation is a *finding* when it rests on at least
   three studies, its HKSJ interval excludes 0 and its Benjamini-Hochberg
   q < .05 among the pairs eligible as findings (k >= 3, not scored from
   shared items) of the same level and association type
   (``statsmodels.stats.multitest``). It *generalizes* when the 95%
   prediction interval excludes 0 as well, i.e. a new study is expected to
   show the same sign.

Single questionnaire items are left out (their scales are analysed instead),
NASA-TLX subscales are kept as constructs. A pair is ``shared_items`` when
one DV is scored from the other's items or both share items (e.g. a
NASA-TLX subscale and the TLX total); such pairs are reported but never count
as findings.

Example::

    python -m opendv.analysis.construct_relations \\
        --input-dir data/processed/catalog_meta_analysis/standardized \\
        --output-dir analyses/output_relations
"""

from __future__ import annotations

import argparse
import json
import logging
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402
from statsmodels.stats.multitest import multipletests  # noqa: E402

from opendv import instruments as instruments_registry  # noqa: E402
from opendv.analysis import contrast_meta_analysis as cma  # noqa: E402
from opendv.analysis import multi_study_analysis as msa  # noqa: E402
from opendv.batch_reporting import categorize_mapping_source  # noqa: E402
from opendv.convert_dv import strip_duplicate_suffix  # noqa: E402
from opendv.item_composition import is_item_suffixed  # noqa: E402

logger = logging.getLogger(__name__)

LEVELS = ("names", "automatic", "curated", "llm")
# Not a rung of the ladder: the automatic pipeline with the LLM standing in for
# the study mappings (answers from the leave-alias-out benchmark, E1).
REPLAY_LEVEL = "llm_replay"
LEVEL_RANK = {name: rank for rank, name in enumerate(LEVELS)}
LEVEL_SHORT = {
    "names": "identical\nnames",
    "automatic": "+ shared schema,\nheader matching",
    "curated": "+ study\nmappings",
    "llm": "+ local\nLLM",
}
LEVEL_LABELS = {
    "names": "identical raw column names",
    "automatic": "+ shared schema, header matching, instrument scoring",
    "curated": "+ study mapping files",
    "llm": "+ local-LLM fallback, for DVs a study has no other column of",
}
# Levels at which a study's LLM-mapped column of a DV is set aside when the
# study has a column of that DV mapped without the LLM.
PREFER_NON_LLM_LEVELS = frozenset({"llm", REPLAY_LEVEL})
# Value transformations that only a study's mapping file declares (quality.json keys).
CURATED_TRANSFORMS = (
    "reverse_keyed_items",
    "unit_conversions",
    "value_labels_applied",
    "missing_value_codes",
)
# Instruments whose items are analysed as constructs in their own right.
STANDALONE_ITEM_INSTRUMENTS = frozenset({"nasa_tlx_raw"})
ASSOCIATIONS = ("between_person", "within_person")
MIN_PARTICIPANTS = 10
MIN_WITHIN_DF = 10
FINDING_MIN_K = 3
ALPHA = 0.05
NAME_PREFIX = "name:"
NAME_DV_SEPARATOR = "@"
STUDY_FILE_COLUMN = cma.SOURCE_FILE_COLUMN
# Pickled tables are never read: unpickling runs code from the data source.
PICKLE_SUFFIXES = (".pkl", ".pickle")

STUDY_RELATION_COLUMNS = [
    "level", "association", "dv_x", "dv_y", "study", "domain", "n", "n_participants",
    "r", "p_value", "ci95_low", "ci95_high", "z", "vi", "max_level_x", "max_level_y",
]
POOLED_RELATION_COLUMNS = [
    "level", "association", "dv_x", "dv_y", "pair_type", "k_studies", "studies", "domains",
    "n_total", "n_largest_study", "pooled_r", "ci95_low", "ci95_high",
    "hksj_ci95_low", "hksj_ci95_high", "prediction_interval_low", "prediction_interval_high",
    "p_hksj", "q_bh", "tau", "heterogeneity_i2_pct", "q_pvalue", "pooling_method",
    "k_significant_alone", "k_same_sign", "ci_width_ratio_vs_best_study",
    "k_automotive", "k_other_domains", "pooled_r_automotive", "pooled_r_other_domains",
    "includes_llm_columns", "finding", "generalizes",
]
# ``raw_column`` is the source's column name; for a column a study mapping
# locked as ``meta_*`` and the replay gave a DV, it is that standardized name.
SET_ASIDE_COLUMNS = ["level", "study", "dataset_id", "column", "raw_column", "dv", "kept_instead"]


# ── Column provenance ────────────────────────────────────────────────────────

@dataclass(frozen=True)
class ColumnInfo:
    """Where one standardized DV column came from."""

    dv: str          # base canonical DV (no __dup_N suffix)
    level: int       # LEVEL_RANK of the step that mapped it (1-3)
    raw_name: str    # normalized raw column name
    alias: str = ""  # raw column name as in the source


def _norm(name: object) -> str:
    return msa._normalize_colname(str(name))


def _name_column(info: ColumnInfo) -> str:
    """Column of the ``names`` level: the raw name and the DV it is mapped to."""
    return f"{NAME_PREFIX}{info.raw_name}{NAME_DV_SEPARATOR}{info.dv}"


def _dv_of(column: str) -> str:
    """The DV a column stands for (the mapped DV of a ``names`` column)."""
    if column.startswith(NAME_PREFIX):
        return column.rsplit(NAME_DV_SEPARATOR, 1)[-1]
    return column


def _registry() -> tuple:
    return instruments_registry.load_instruments(msa.INSTRUMENTS_PATH)


def item_level_dvs() -> frozenset[str]:
    """DV ids of single questionnaire items (left out of the relation analysis)."""
    items: set[str] = set()
    for inst in _registry():
        if inst.id in STANDALONE_ITEM_INSTRUMENTS:
            continue
        items.update(inst.items)
    for subitems in msa.CONSTRUCT_SUBITEMS.values():
        items.update(i for i in subitems if msa._SUBITEM_ID_PATTERN.match(i))
    tlx = next((i for i in _registry() if i.id in STANDALONE_ITEM_INSTRUMENTS), None)
    keep = set(tlx.items) if tlx else set()
    return frozenset(items - keep)


def _instrument_of() -> dict[str, str]:
    """DV id -> instrument id, for items and scores of the registry."""
    out: dict[str, str] = {}
    for inst in _registry():
        for item in inst.items:
            out.setdefault(item, inst.id)
        for score in inst.scores:
            out.setdefault(score.dv, inst.id)
    return out


@cache
def _is_dv(column: str) -> bool:
    """A column the analysis can use: a canonical DV or a registry item."""
    return msa._is_analysis_column(column)


def _row_level(row: pd.Series, schema_lookup: Mapping[str, str], transformed: set[str]) -> int | None:
    """Harmonization level of one meta_view row, or None for a non-DV column."""
    dv = str(row["canonical_dv"])
    if not _is_dv(dv):
        return None
    method = str(row.get("mapping_method") or "").lower()
    category = categorize_mapping_source(row.get("mapping_source"))
    if method in {"blocked", "unmapped"} or category == "blocked":
        return None
    if method == "llm" or category == "llm_deduced":
        return LEVEL_RANK["llm"]
    raw = _norm(row.get("original_alias"))
    if category == "header_match" or schema_lookup.get(raw) == dv:
        level = LEVEL_RANK["automatic"]
    else:
        level = LEVEL_RANK["curated"]
    if str(row.get("original_alias")) in transformed:
        level = max(level, LEVEL_RANK["curated"])
    return level


def _quality_reports(study_dir: Path) -> dict[str, dict]:
    """``{dataset id: quality report}`` of a study's tables."""
    reports: dict[str, dict] = {}
    for path in study_dir.glob("*-quality.json"):
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        reports.setdefault(report.get("dataset_id"), report)
    return reports


def _transformed_columns(quality: Mapping[str, Any]) -> set[str]:
    out: set[str] = set()
    for key in CURATED_TRANSFORMS:
        block = quality.get(key)
        if isinstance(block, dict):
            out.update(str(c) for c in block)
    return out


def _aligned_files(input_dir: Path, meta_view: pd.DataFrame):
    """Yield ``(study, standardized file, columns, meta_view rows, transformed raw columns)``.

    meta_view.csv has one row per standardized column, written in column
    order, so rows and columns are matched by position within each file.
    """
    reports: dict[str, dict[str, dict]] = {}
    for (study, dataset_id), rows in meta_view.groupby(["source_id", "dataset_id"], sort=False):
        study_dir = input_dir / str(study)
        if study not in reports:
            reports[study] = _quality_reports(study_dir)
        quality = reports[study].get(dataset_id, {})
        target = quality.get("standardized_file")
        transformed = _transformed_columns(quality)
        if (quality.get("rows_excluded") or {}).get("rows_dropped"):
            # The mapping's exclude_rows changed every column's values.
            transformed |= {str(alias) for alias in rows["original_alias"]}
        if not target or not (study_dir / target).is_file():
            continue
        if target.lower().endswith(PICKLE_SUFFIXES):
            continue
        columns = [str(c) for c in msa._read_header(study_dir / target)]
        if len(columns) != len(rows):
            logger.warning(
                "%s/%s: %d columns but %d meta_view rows; provenance skipped",
                study, target, len(columns), len(rows),
            )
            continue
        yield str(study), target, columns, rows, transformed


def file_aliases(input_dir: Path, meta_view: pd.DataFrame) -> dict[tuple[str, str], dict[str, str]]:
    """``{(study, standardized file): {column: raw column name}}`` for every column."""
    return {
        (study, target): {col: str(alias) for col, alias in zip(columns, rows["original_alias"], strict=True)}
        for study, target, columns, rows, _ in _aligned_files(input_dir, meta_view)
    }


def column_provenance(
    input_dir: Path, meta_view: pd.DataFrame
) -> dict[tuple[str, str], dict[str, ColumnInfo]]:
    """``{(study, standardized file name): {column: ColumnInfo}}`` for every DV column.

    Composites built by the batch inherit the highest level of their items.
    """
    schema_lookup = msa._load_standard_dv_lookup()
    out: dict[tuple[str, str], dict[str, ColumnInfo]] = {}
    for study, target, columns, rows, transformed in _aligned_files(input_dir, meta_view):
        infos: dict[str, ColumnInfo] = {}
        item_levels: dict[str, list[int]] = {}
        for column, (_, row) in zip(columns, rows.iterrows(), strict=True):
            if is_item_suffixed(column):
                level = _row_level(row, schema_lookup, transformed)
                if level is not None and isinstance(row.get("item_of"), str):
                    item_levels.setdefault(row["item_of"], []).append(level)
                continue
            level = _row_level(row, schema_lookup, transformed)
            if level is None:
                continue
            infos[column] = ColumnInfo(
                dv=strip_duplicate_suffix(column),
                level=level,
                raw_name=_norm(row.get("original_alias")),
                alias=str(row.get("original_alias")),
            )
        for column, info in list(infos.items()):
            levels = item_levels.get(info.dv)
            if levels and column == info.dv:
                infos[column] = replace(info, level=max(levels))
        out[(study, target)] = infos
    return out


def replay_map(
    input_dir: Path,
    meta_view: pd.DataFrame,
    provenance: Mapping[tuple[str, str], Mapping[str, ColumnInfo]],
    e1_items: pd.DataFrame,
) -> tuple[dict[tuple[str, str], dict[str, str | None]], dict[str, int]]:
    """The LLM's answer for every column a study mapping decided.

    *e1_items* are the E1 rows of ``evaluate_llm_mapping`` (leave-alias-out:
    the curated alias is hidden and the pipeline's LLM step asked); the
    plausibility-checked answer (``final_checked``) is used. A curated DV
    column without an E1 item counts as unanswered (dropped).
    """
    e1 = e1_items[e1_items["experiment"] == "E1"]
    answers: dict[tuple[str, str], str | None] = {}
    for row in e1.itertuples(index=False):
        answer = row.final_checked if isinstance(row.final_checked, str) and row.final_checked else None
        answers[(str(row.source_id), str(row.alias))] = answer
    replay: dict[tuple[str, str], dict[str, str | None]] = {}
    counts = {"curated_dv_columns": 0, "answered": 0, "unanswered_or_rejected": 0,
              "same_dv_as_curated": 0, "curated_non_dv_mapped_by_llm": 0}
    for (study, target), aliases in file_aliases(input_dir, meta_view).items():
        infos = provenance.get((study, target), {})
        mapping: dict[str, str | None] = {}
        for column, alias in aliases.items():
            if is_item_suffixed(column):
                continue
            info = infos.get(column)
            key = (study, alias)
            if info is not None and info.level == LEVEL_RANK["curated"]:
                answer = answers.get(key)
                mapping[column] = answer
                counts["curated_dv_columns"] += 1
                counts["answered" if answer else "unanswered_or_rejected"] += 1
                counts["same_dv_as_curated"] += int(answer == info.dv)
            elif info is None and column.startswith("meta_") and answers.get(key):
                mapping[column] = answers[key]
                counts["curated_non_dv_mapped_by_llm"] += 1
        if mapping:
            replay[(study, target)] = mapping
    return replay, counts


def compare_conclusions(pooled: pd.DataFrame, reference: str = "curated",
                        candidates: Iterable[str] = ("automatic", REPLAY_LEVEL)) -> pd.DataFrame:
    """Findings of each candidate level against the reference level's findings.

    A candidate finding is *confirmed* when the reference has the same pair as
    a finding with the same sign, *sign_flipped* when the reference finding
    has the opposite sign, and *unsupported* otherwise.
    """
    rows = []
    keys = ["association", "dv_x", "dv_y"]
    ref = pooled[pooled["level"] == reference].set_index(keys)
    ref_findings = ref[ref["finding"]]
    for level in candidates:
        cand = pooled[pooled["level"] == level].set_index(keys)
        for association in ASSOCIATIONS:
            c = cand[cand.index.get_level_values(0) == association]
            r = ref_findings[ref_findings.index.get_level_values(0) == association]
            found = c[c["finding"]]
            both = found.index.intersection(r.index)
            same_sign = int((np.sign(found.loc[both, "pooled_r"]) == np.sign(r.loc[both, "pooled_r"])).sum())
            shared = c.index.intersection(ref.index[ref.index.get_level_values(0) == association])
            rows.append({
                "level": level, "association": association,
                "reference_findings": int(len(r)),
                "findings": int(len(found)),
                "confirmed": same_sign,
                "sign_flipped": int(len(both) - same_sign),
                "unsupported": int(len(found) - len(both)),
                "pairs_pooled_in_both": int(len(shared)),
                "median_abs_difference_r": float(
                    (c.loc[shared, "pooled_r"] - ref.loc[shared, "pooled_r"]).abs().median()
                ) if len(shared) else np.nan,
            })
    return pd.DataFrame(rows)


# ── Study frames per harmonization level ─────────────────────────────────────

class LevelFrames(dict):
    """``{study: frame}`` as :func:`level_frames` returns it.

    ``column_levels[study][column]`` is the level of the step that mapped each
    DV column of the frame (a registry score computed here takes the highest
    level of its items); it is not kept at ``names``. ``set_aside`` has one
    row (:data:`SET_ASIDE_COLUMNS`) per LLM-mapped column left out because the
    study has a column of the same DV mapped without the LLM.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.column_levels: dict[str, dict[str, int]] = {}
        self.set_aside: list[dict] = []


def _matrix_dv(column: str) -> str | None:
    """The DV a standardized column stands for in :func:`dv_matrix` (a
    canonical DV or a registry item), None for any other column."""
    base = strip_duplicate_suffix(column)
    dv = msa._canonicalize_dv_name(base)
    if dv is None and msa._is_analysis_column(base):  # registry item names
        dv = base
    return dv


def _non_llm_tables(
    provenance: Mapping[tuple[str, str], Mapping[str, ColumnInfo]], replaying: bool
) -> dict[str, dict[str, set[str]]]:
    """``{study: {DV: standardized files}}``: the tables in which each study
    has a column of the DV that the LLM did not map (a study mapping, the
    shared schema or a header match: ``msa.NON_LLM_CATEGORIES``). In the
    replay the study mappings are hidden, so only automatic columns count."""
    out: dict[str, dict[str, set[str]]] = {}
    counted = {LEVEL_RANK["automatic"]} if replaying else {LEVEL_RANK["automatic"], LEVEL_RANK["curated"]}
    for (study, file_name), infos in provenance.items():
        dvs = out.setdefault(study, {})
        for column, info in infos.items():
            dv = _matrix_dv(column) if info.level in counted else None
            if dv is not None:
                dvs.setdefault(dv, set()).add(file_name)
    return out


def _add_scores(frame: pd.DataFrame, levels: dict[str, int]) -> tuple[pd.DataFrame, list[str]]:
    """:func:`msa.add_derived_scale_scores`; every score written takes the
    highest level of the columns it is computed from in *levels* (updated in
    place). Returns the frame and the score columns written."""
    instruments = _registry()
    item_columns = instruments_registry.score_item_columns(frame, instruments)
    out, records = instruments_registry.score_frame(frame, instruments)
    scores = []
    for record in records:
        if record.get("decision") != "scored":
            continue
        score = record["score"]
        scores.append(score)
        found = [levels[c] for c in item_columns.get(score, []) if c in levels]
        if found:
            levels[score] = max(found)
        else:
            levels.pop(score, None)
    return out, scores


def _prefer_non_llm_columns(
    study: str,
    frame: pd.DataFrame,
    level: str,
    levels: dict[str, int],
    scores: Sequence[str],
    raw_names: Mapping[str, str],
    set_aside: list[dict],
) -> pd.DataFrame:
    """Within each DV of a combined study frame, drop the LLM-level columns
    when a column mapped without the LLM has values: a registry score computed
    from such columns is kept before an LLM-mapped column of the score's DV,
    and a mapped column before a score computed from LLM-mapped items. (A
    table's LLM columns of a DV with a non-LLM column are dropped before the
    tables are combined.)"""
    llm = LEVEL_RANK["llm"]
    drop: list[str] = []
    for dv, members in _dv_groups(frame, level).items():
        kept = [c for c in members if levels.get(c, llm) < llm
                and pd.to_numeric(frame[c], errors="coerce").notna().any()]
        if not kept:
            continue
        for column in members:
            if levels.get(column) != llm:
                continue
            drop.append(column)
            files = frame.loc[frame[column].notna(), STUDY_FILE_COLUMN].dropna().unique()
            set_aside.append({
                "level": level, "study": study,
                "dataset_id": "" if column in scores else "; ".join(sorted(map(str, files))),
                "column": column, "raw_column": "" if column in scores else raw_names.get(column, ""),
                "dv": dv,
                "kept_instead": "computed score" if any(c in scores for c in kept) else "mapped column",
            })
    for column in drop:
        levels.pop(column, None)
    return frame.drop(columns=drop)


def level_frames(
    input_dir: Path,
    provenance: Mapping[tuple[str, str], Mapping[str, ColumnInfo]],
    level: str,
    replay: Mapping[tuple[str, str], Mapping[str, str | None]] | None = None,
) -> LevelFrames:
    """Per study: the non-DV columns plus the DV columns usable at *level*.

    At ``names`` the DV columns are renamed to ``name:<raw name>``; at the
    other levels registry scores are added from the items that remain.

    At ``llm`` a table's LLM-mapped column of a DV is set aside when the study
    has a column of that DV mapped without the LLM, in this table (a
    ``__dup_N`` column, which would be averaged in row by row) or another (one
    that would be stacked into the same column). After the tables are
    combined, a score computed from columns mapped without the LLM is kept
    before an LLM-mapped column of its DV, and a mapped column before a score
    computed from LLM-mapped items. The LLM thus adds DVs to a study but never
    changes the values of a DV the study has without it.

    At every level but ``names``, a column left out that held the bare name
    of its DV gives the name to the table's next column of that DV
    (:func:`msa.reclaim_freed_names`), so registry scores read the column
    that is kept, e.g. a curated item listed after an LLM-mapped column of
    the same item.

    At ``llm_replay`` (with *replay*: ``{(study, file): {column: DV or None}}``)
    the automatic and LLM columns are kept, and every column a study mapping
    decided (a DV, or a column it locked as ``meta_*``) takes the DV the LLM
    gave it with that mapping hidden (None drops it): the pipeline as it would
    run on the same data without curated mappings. The same rule then sets
    aside the LLM's columns of a DV the study has an automatic column of.
    """
    replaying = level == REPLAY_LEVEL
    rank = LEVEL_RANK["automatic"] if replaying else LEVEL_RANK[level]
    # At ``names`` the baseline is told which columns are DVs (those the
    # deterministic pipeline maps) but pools them by raw name only.
    limit = LEVEL_RANK["curated"] if rank == LEVEL_RANK["names"] else rank
    llm = LEVEL_RANK["llm"]
    prefer_non_llm = level in PREFER_NON_LLM_LEVELS
    non_llm = _non_llm_tables(provenance, replaying) if prefer_non_llm else {}
    frames = LevelFrames()
    by_study: dict[str, list[pd.DataFrame]] = {}
    levels_by_study: dict[str, dict[str, int]] = {}
    raw_by_study: dict[str, dict[str, str]] = {}
    # As in msa.load_studies, rows carry their table's path in the source and
    # files are read in the order of their unshortened names, so neither
    # participant ids nor row order depend on the output path.
    source_ids = {study: msa.dataset_ids_by_file(input_dir / study) for study in {study for study, _ in provenance}}

    def order(item):
        (study, file_name), _ = item
        return study, msa.unshortened_file_name(file_name, source_ids[study].get(file_name)), file_name

    for (study, file_name), infos in sorted(provenance.items(), key=order):
        if not infos:
            continue
        if file_name.lower().endswith(PICKLE_SUFFIXES):
            logger.warning("%s/%s: pickled table skipped", study, file_name)
            continue
        renames = dict((replay or {}).get((study, file_name), {})) if replaying else {}
        if replaying:
            keep_levels = {LEVEL_RANK["automatic"], LEVEL_RANK["llm"]}
            if not any(info.level in keep_levels for info in infos.values()) and not any(renames.values()):
                continue
        elif not any(info.level <= limit for info in infos.values()):
            continue
        df = msa._read_file(input_dir / study / file_name)
        df.columns = [str(c) for c in df.columns]
        read_columns = list(df.columns)
        source_file = source_ids[study].get(file_name, file_name)
        column_levels: dict[str, int] | None = None
        raw_names = {c: info.alias for c, info in infos.items()}
        if replaying:
            drop = [c for c in df.columns if c in infos and infos[c].level == LEVEL_RANK["curated"]
                    and not renames.get(c)]
            drop += [c for c, dv in renames.items() if c in df.columns and c not in infos and not dv]
            rename = {c: f"{dv}__dup_{900 + i}" for i, (c, dv) in enumerate(renames.items())
                      if dv and c in df.columns}
            df = df.drop(columns=[c for c in drop if c in df.columns]).rename(columns=rename)
            renamed = set(rename.values())
            stray = [c for c in df.columns if c not in infos and c not in renamed
                     and _is_dv(strip_duplicate_suffix(c)) and not is_item_suffixed(c)]
            df = df.drop(columns=stray)
            column_levels = {c: infos[c].level for c in df.columns if c in infos}
            column_levels.update({c: llm for c in df.columns if c in renamed})
            raw_names.update({new: raw_names.get(old, old) for old, new in rename.items()})
        else:
            drop = [c for c in df.columns if c in infos and infos[c].level > limit]
            if rank == LEVEL_RANK["names"]:
                # Items are left out as at the other levels, and a raw name pools
                # only where it means the same DV (generous to the baseline: it
                # never pools two different measures that share a name).
                items = item_level_dvs()
                drop += [c for c in df.columns if c in infos and c not in drop
                         and (infos[c].dv in items or msa._SUBITEM_ID_PATTERN.match(infos[c].dv))]
                rename = {c: _name_column(infos[c]) for c in df.columns if c in infos and c not in drop}
                df = df.drop(columns=drop).rename(columns=rename)
                df = df.loc[:, ~df.columns.duplicated()]
            else:
                df = df.drop(columns=drop)
                # DV-looking columns the provenance does not vouch for (e.g. a
                # non-DV column whose raw name happens to be a DV alias) stay out.
                stray = [c for c in df.columns if c not in infos and _is_dv(strip_duplicate_suffix(c))
                         and not is_item_suffixed(c)]
                df = df.drop(columns=stray)
                column_levels = {c: infos[c].level for c in df.columns if c in infos}
        if prefer_non_llm and column_levels:
            study_non_llm = non_llm.get(study, {})
            aside = [c for c, lv in column_levels.items() if lv == llm and _matrix_dv(c) in study_non_llm]
            for column in aside:
                tables = study_non_llm[_matrix_dv(column)]
                if file_name not in tables:
                    where = "other table"
                else:
                    where = "same and other tables" if len(tables) > 1 else "same table"
                frames.set_aside.append({
                    "level": level, "study": study, "dataset_id": source_file, "column": column,
                    "raw_column": raw_names.get(column, ""), "dv": _matrix_dv(column), "kept_instead": where,
                })
            if aside:
                df = df.drop(columns=aside)
                column_levels = {c: lv for c, lv in column_levels.items() if c not in aside}
                if not column_levels:
                    continue  # nothing of this table is left at this level
        if column_levels is not None:
            # A column of a DV left out at this level (above it, set aside, or
            # renamed in the replay) gives its bare name to the table's next
            # column of that DV, so registry scores read that column.
            renames = msa.reclaim_freed_names(df.columns, [c for c in read_columns if c not in df.columns])
            if renames:
                df = df.rename(columns=renames)
                column_levels = {renames.get(c, c): lv for c, lv in column_levels.items()}
                raw_names.update({new: raw_names.get(old, old) for old, new in renames.items()})
        df[STUDY_FILE_COLUMN] = source_file
        by_study.setdefault(study, []).append(df)
        if column_levels is not None:
            merged = levels_by_study.setdefault(study, {})
            for column, column_level in column_levels.items():
                merged[column] = max(merged.get(column, column_level), column_level)
            raw_by_study.setdefault(study, {}).update(raw_names)
    for study, parts in by_study.items():
        combined = pd.concat(parts, ignore_index=True, sort=False)
        if rank > LEVEL_RANK["names"]:
            levels = levels_by_study.setdefault(study, {})
            combined, scores = _add_scores(combined, levels)
            if prefer_non_llm:
                combined = _prefer_non_llm_columns(
                    study, combined, level, levels, scores, raw_by_study.get(study, {}), frames.set_aside,
                )
            frames.column_levels[study] = levels
        frames[study] = combined
    return frames


def _dv_groups(frame: pd.DataFrame, level: str) -> dict[str, list[str]]:
    """``{DV: the columns of frame that stand for it}`` (see :func:`dv_matrix`)."""
    groups: dict[str, list[str]] = {}
    for column in frame.columns:
        if column == STUDY_FILE_COLUMN or is_item_suffixed(column):
            continue
        if level == "names":
            if column.startswith(NAME_PREFIX):
                groups.setdefault(column, []).append(column)
            continue
        dv = _matrix_dv(column)
        if dv is None:
            continue
        groups.setdefault(dv, []).append(column)
    return groups


def dv_matrix(frame: pd.DataFrame, level: str, groups: Mapping[str, list[str]] | None = None) -> pd.DataFrame:
    """Numeric DV columns, one per DV: columns mapping to the same DV are
    averaged per row (wide repeated measures, items of one construct)."""
    data = {}
    for dv, columns in (groups if groups is not None else _dv_groups(frame, level)).items():
        values = frame[columns].apply(pd.to_numeric, errors="coerce")
        if values.notna().sum().sum() == 0:
            continue
        data[dv] = values.mean(axis=1, skipna=True)
    return pd.DataFrame(data, index=frame.index)


def construct_level_dvs(dvs: Iterable[str], level: str) -> list[str]:
    if level == "names":
        return sorted(dvs)
    items = item_level_dvs()
    return sorted(dv for dv in dvs if dv not in items and not msa._SUBITEM_ID_PATTERN.match(dv))


# ── Correlations per study ───────────────────────────────────────────────────

def _fisher(r: float, n_eff: float) -> tuple[float, float]:
    r = float(np.clip(r, -0.9999, 0.9999))
    return float(np.arctanh(r)), 1.0 / (n_eff - 3.0)


def between_person(means: pd.DataFrame, x: str, y: str, min_n: int = MIN_PARTICIPANTS) -> dict | None:
    pair = means[[x, y]].dropna()
    n = len(pair)
    if n < min_n or pair[x].std() <= 0 or pair[y].std() <= 0:
        return None
    res = stats.pearsonr(pair[x], pair[y])
    ci = res.confidence_interval()
    z, vi = _fisher(res.statistic, n)
    return {"n": n, "n_participants": n, "r": float(res.statistic), "p_value": float(res.pvalue),
            "ci95_low": float(ci.low), "ci95_high": float(ci.high), "z": z, "vi": vi}


def within_person(
    rows: pd.DataFrame, participant: pd.Series, x: str, y: str, min_df: int = MIN_WITHIN_DF
) -> dict | None:
    """Repeated-measures correlation (Bakdash & Marusich 2017)."""
    frame = pd.DataFrame({"p": participant, "x": rows[x], "y": rows[y]}).dropna()
    if frame.empty:
        return None
    counts = frame.groupby("p")["x"].transform("size")
    frame = frame[counts >= 2]
    n_obs, n_part = len(frame), frame["p"].nunique()
    df = n_obs - n_part - 1
    if n_part < 3 or df < min_df:
        return None
    xc = frame["x"] - frame.groupby("p")["x"].transform("mean")
    yc = frame["y"] - frame.groupby("p")["y"].transform("mean")
    if xc.std() <= 0 or yc.std() <= 0:
        return None
    r = float(np.corrcoef(xc, yc)[0, 1])
    t = r * np.sqrt(df / max(1e-12, 1.0 - r**2))
    p = float(2 * stats.t.sf(abs(t), df))
    z, vi = _fisher(r, df + 2)
    half = 1.96 * np.sqrt(vi)
    return {"n": n_obs, "n_participants": n_part, "r": r, "p_value": p,
            "ci95_low": float(np.tanh(z - half)), "ci95_high": float(np.tanh(z + half)),
            "z": z, "vi": vi}


def study_relations(
    frames: Mapping[str, pd.DataFrame],
    registry: cma.DesignRegistry,
    level: str,
    domains: Mapping[str, str] | None = None,
    provenance_levels: Mapping[tuple[str, str], int] | None = None,
) -> tuple[pd.DataFrame, list[str]]:
    """Correlations of every construct pair in every study with a declared participant column.

    ``max_level_x`` and ``max_level_y`` are the highest level of the columns
    that stand for each DV in the study at *level*: from the frames'
    ``column_levels`` (:class:`LevelFrames`) where they are known, else from
    *provenance_levels* ``{(study, DV): level}``.
    """
    domains = domains or {}
    provenance_levels = provenance_levels or {}
    column_levels = getattr(frames, "column_levels", {})
    rows: list[dict] = []
    skipped: list[str] = []
    for study, frame in sorted(frames.items()):
        design = registry.studies.get(study)
        participant = design.participant_series(frame) if design else None
        if participant is None or participant.notna().sum() == 0:
            skipped.append(study)
            continue
        groups = _dv_groups(frame, level)
        matrix = dv_matrix(frame, level, groups)
        dvs = construct_level_dvs(matrix.columns, level)
        if len(dvs) < 2:
            continue
        matrix = matrix[dvs]
        if study in column_levels:
            levels = column_levels[study]
            dv_level = {dv: max((levels[c] for c in groups[dv] if c in levels), default=np.nan) for dv in dvs}
        else:
            dv_level = {dv: provenance_levels.get((study, dv), np.nan) for dv in dvs}
        keep = participant.notna()
        means = matrix[keep].groupby(participant[keep]).mean()
        repeated = bool((participant[keep].value_counts() > 1).any())
        for i, x in enumerate(dvs):
            for y in dvs[i + 1:]:
                results = {"between_person": between_person(means, x, y)}
                if repeated:
                    results["within_person"] = within_person(matrix[keep], participant[keep], x, y)
                for association, res in results.items():
                    if res is None:
                        continue
                    rows.append({
                        "level": level, "association": association, "dv_x": x, "dv_y": y,
                        "study": study, "domain": domains.get(study, "unknown"), **res,
                        "max_level_x": dv_level[x],
                        "max_level_y": dv_level[y],
                    })
    return pd.DataFrame(rows, columns=STUDY_RELATION_COLUMNS), skipped


# ── Pooling ──────────────────────────────────────────────────────────────────

def pair_type(x: str, y: str) -> str:
    """``shared_items`` (scored from shared items), ``same_instrument`` or ``cross_construct``."""
    x, y = _dv_of(x), _dv_of(y)
    items_x = set(msa.CONSTRUCT_SUBITEMS.get(x, [])) | {x}
    items_y = set(msa.CONSTRUCT_SUBITEMS.get(y, [])) | {y}
    if items_x & items_y:
        return "shared_items"
    instruments = _instrument_of()
    if instruments.get(x) and instruments.get(x) == instruments.get(y):
        return "same_instrument"
    return "cross_construct"


def _pool(group: pd.DataFrame, adhoc: bool = True) -> dict:
    return msa.pool_effects(group["z"].to_numpy(), group["vi"].to_numpy(), "REML", adhoc)


def _p_hksj(pooled: Mapping[str, float], k: int) -> float:
    se = pooled["hksj_se"]
    if not np.isfinite(se) or se <= 0:
        return np.nan
    return float(2 * stats.t.sf(abs(pooled["random_effects_mean"] / se), k - 1))


def pool_relations(study_rows: pd.DataFrame, llm_pairs: set[tuple[str, str, str]] | None = None,
                   adhoc: bool = True) -> pd.DataFrame:
    """Pool every pair measured in >= 2 studies; flag findings per level and association.

    *adhoc* is the option of :func:`opendv.analysis.multi_study_analysis.pool_effects`."""
    if study_rows.empty:
        return pd.DataFrame(columns=POOLED_RELATION_COLUMNS)
    llm_pairs = llm_pairs or set()
    out: list[dict] = []
    keys = ["level", "association", "dv_x", "dv_y"]
    for (level, association, x, y), group in study_rows.groupby(keys, sort=True):
        k = len(group)
        if k < 2:
            continue
        pooled = _pool(group, adhoc)
        tanh = np.tanh
        row = {
            "level": level, "association": association, "dv_x": x, "dv_y": y,
            "pair_type": pair_type(x, y), "k_studies": k,
            "studies": "; ".join(group["study"]), "domains": "; ".join(sorted(set(group["domain"]))),
            "n_total": int(group["n_participants"].sum()), "n_largest_study": int(group["n_participants"].max()),
            "pooled_r": float(tanh(pooled["random_effects_mean"])),
            "ci95_low": float(tanh(pooled["ci95_low"])), "ci95_high": float(tanh(pooled["ci95_high"])),
            "hksj_ci95_low": float(tanh(pooled["hksj_ci95_low"])),
            "hksj_ci95_high": float(tanh(pooled["hksj_ci95_high"])),
            "prediction_interval_low": float(tanh(pooled["prediction_interval_low"])),
            "prediction_interval_high": float(tanh(pooled["prediction_interval_high"])),
            "p_hksj": _p_hksj(pooled, k), "tau": pooled["tau"],
            "heterogeneity_i2_pct": pooled["heterogeneity_i2_pct"], "q_pvalue": pooled["q_pvalue"],
            "pooling_method": pooled["pooling_method"],
            "k_significant_alone": int((group["p_value"] < ALPHA).sum()),
            "k_same_sign": int((np.sign(group["r"]) == np.sign(pooled["random_effects_mean"])).sum()),
        }
        best_width = float((group["ci95_high"] - group["ci95_low"]).min())
        pooled_width = row["hksj_ci95_high"] - row["hksj_ci95_low"]
        row["ci_width_ratio_vs_best_study"] = pooled_width / best_width if best_width > 0 else np.nan
        for name, mask in (("automotive", group["domain"] == "automotive"),
                           ("other_domains", group["domain"] != "automotive")):
            sub = group[mask]
            row[f"k_{name}"] = int(len(sub))
            row[f"pooled_r_{name}"] = (
                float(np.tanh(_pool(sub)["random_effects_mean"])) if len(sub) >= 2 else np.nan
            )
        row["includes_llm_columns"] = bool(
            (group["max_level_x"] == LEVEL_RANK["llm"]).any() or (group["max_level_y"] == LEVEL_RANK["llm"]).any()
        )
        out.append(row)
    pooled = pd.DataFrame(out)
    # The false discovery rate is controlled over the pairs that can be
    # findings (k >= 3, not scored from shared items), per level and
    # association; pairs of two or of shared items are reported, not tested.
    pooled["q_bh"] = np.nan
    eligible = (pooled["k_studies"] >= FINDING_MIN_K) & (pooled["pair_type"] != "shared_items")
    for _, idx in pooled[eligible].groupby(["level", "association"]).groups.items():
        p = pooled.loc[idx, "p_hksj"]
        valid = p.notna()
        if valid.any():
            pooled.loc[p[valid].index, "q_bh"] = multipletests(p[valid], method="fdr_bh")[1]
    excludes_zero = (pooled["hksj_ci95_low"] > 0) | (pooled["hksj_ci95_high"] < 0)
    pooled["finding"] = (
        (pooled["k_studies"] >= FINDING_MIN_K)
        & (pooled["pair_type"] != "shared_items")
        & excludes_zero
        & (pooled["q_bh"] < ALPHA)
    )
    pi_excludes = (pooled["prediction_interval_low"] > 0) | (pooled["prediction_interval_high"] < 0)
    pooled["generalizes"] = pooled["finding"] & pi_excludes
    return pooled[POOLED_RELATION_COLUMNS].sort_values(
        ["level", "association", "finding", "k_studies"], ascending=[True, True, False, False]
    ).reset_index(drop=True)


# ── Ledger: what each harmonization step adds ────────────────────────────────

def _names_to_dvs(provenance: Mapping[tuple[str, str], Mapping[str, ColumnInfo]]) -> dict[tuple[str, str], set[str]]:
    """(study, name:<raw>) -> canonical DVs that raw name was mapped to."""
    out: dict[tuple[str, str], set[str]] = {}
    for (study, _), infos in provenance.items():
        for info in infos.values():
            out.setdefault((study, _name_column(info)), set()).add(info.dv)
    return out


def ladder(pooled: pd.DataFrame, study_rows: pd.DataFrame) -> pd.DataFrame:
    """Counts per harmonization level: DVs shared, pairs pooled, findings."""
    rows = []
    for level in LEVELS:
        for association in ASSOCIATIONS:
            sub = pooled[(pooled["level"] == level) & (pooled["association"] == association)]
            st = study_rows[(study_rows["level"] == level) & (study_rows["association"] == association)]
            cross = sub[sub["pair_type"] == "cross_construct"]
            rows.append({
                "level": level,
                "level_label": LEVEL_LABELS[level],
                "association": association,
                "studies_with_relations": int(st["study"].nunique()),
                "pairs_pooled_k2": int(len(sub)),
                "pairs_pooled_k3": int((sub["k_studies"] >= FINDING_MIN_K).sum()),
                "cross_construct_pairs_k3": int((cross["k_studies"] >= FINDING_MIN_K).sum()),
                # Participants of the studies with relations (largest n per study).
                "participants": int(st.groupby("study")["n_participants"].max().sum()) if not st.empty else 0,
                "findings": int(sub["finding"].sum()),
                "cross_construct_findings": int(cross["finding"].sum()),
                "generalizing_findings": int(sub["generalizes"].sum()),
            })
    return pd.DataFrame(rows)


def attribute_findings(
    pooled: pd.DataFrame,
    provenance: Mapping[tuple[str, str], Mapping[str, ColumnInfo]],
) -> pd.DataFrame:
    """For every pair pooled at the highest level analysed: k at each level and
    the first level at which it is pooled (k >= 2) and becomes a finding."""
    names_map = _names_to_dvs(provenance)
    names = pooled[pooled["level"] == "names"]
    k_names: dict[tuple[str, str, str], int] = {}
    finding_names: dict[tuple[str, str, str], bool] = {}
    for _, row in names.iterrows():
        studies = row["studies"].split("; ")
        xs = set.intersection(*(names_map.get((s, row["dv_x"]), set()) for s in studies)) if studies else set()
        ys = set.intersection(*(names_map.get((s, row["dv_y"]), set()) for s in studies)) if studies else set()
        for x in xs:
            for y in ys:
                key = (row["association"], *sorted((x, y)))
                if row["k_studies"] > k_names.get(key, 0):
                    k_names[key] = int(row["k_studies"])
                    finding_names[key] = bool(row["finding"])
    present = [lvl for lvl in LEVELS if (pooled["level"] == lvl).any()]
    if not present:
        return pd.DataFrame()
    top = pooled[pooled["level"] == present[-1]].copy()
    by_level = {
        level: pooled[pooled["level"] == level].set_index(["association", "dv_x", "dv_y"])
        for level in LEVELS[1:]
    }
    records = []
    for _, row in top.iterrows():
        key = (row["association"], row["dv_x"], row["dv_y"])
        rec = {"association": row["association"], "dv_x": row["dv_x"], "dv_y": row["dv_y"],
               "pair_type": row["pair_type"]}
        rec["k_names"] = k_names.get((row["association"], *sorted((row["dv_x"], row["dv_y"]))), 0)
        rec["finding_names"] = finding_names.get((row["association"], *sorted((row["dv_x"], row["dv_y"]))), False)
        for level in LEVELS[1:]:
            table = by_level[level]
            hit = table.loc[key] if key in table.index else None
            rec[f"k_{level}"] = int(hit["k_studies"]) if hit is not None else 0
            rec[f"finding_{level}"] = bool(hit["finding"]) if hit is not None else False
            rec[f"pooled_r_{level}"] = float(hit["pooled_r"]) if hit is not None else np.nan
        pooled_at = next((lvl for lvl in LEVELS if rec[f"k_{lvl}"] >= 2), None)
        finding_at = next((lvl for lvl in LEVELS if rec[f"finding_{lvl}"]), None)
        rec["first_pooled_at"] = pooled_at
        rec["first_finding_at"] = finding_at
        records.append(rec)
    return pd.DataFrame(records)


# ── Figures ──────────────────────────────────────────────────────────────────

def _label(dv: str) -> str:
    return _dv_of(dv).replace("_", " ")


# Reference palette of the data-viz guidance (categorical slots 1-3, ink, surface).
_INK, _INK_2, _MUTED, _GRID = "#0b0b0b", "#52514e", "#a9a8a2", "#e4e3df"
_SLOTS = ("#2a78d6", "#eb6834", "#1baf7a")
_SURFACE = "#fcfcfb"


def _style(ax) -> None:
    ax.set_facecolor(_SURFACE)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(_MUTED)
    ax.tick_params(colors=_INK_2, labelsize=8)
    ax.grid(axis="x", color=_GRID, lw=0.8)
    ax.set_axisbelow(True)


def plot_findings(pooled: pd.DataFrame, study_rows: pd.DataFrame, path: Path, level: str = "curated") -> None:
    """Cross-construct relations pooled over >= 3 studies at *level*: study r
    (dots), pooled r with its HKSJ interval and the prediction interval, one
    panel per association; findings in blue."""
    sub = pooled[(pooled["level"] == level) & (pooled["pair_type"] == "cross_construct")
                 & (pooled["k_studies"] >= FINDING_MIN_K)]
    if sub.empty:
        return
    panels = [a for a in ASSOCIATIONS if (sub["association"] == a).any()]
    heights = [max(1, int((sub["association"] == a).sum())) for a in panels]
    fig, axes = plt.subplots(len(panels), 1, figsize=(7.2, 0.5 * sum(heights) + 1.6), sharex=True,
                             gridspec_kw={"height_ratios": heights}, squeeze=False)
    fig.patch.set_facecolor(_SURFACE)
    titles = {"between_person": "Between participants (participant means)",
              "within_person": "Within participants (repeated-measures r)"}
    for ax, association in zip(axes[:, 0], panels, strict=True):
        rows = sub[sub["association"] == association].sort_values("pooled_r")
        _style(ax)
        for i, (_, row) in enumerate(rows.iterrows()):
            color = _SLOTS[0] if row["finding"] else _INK_2
            st = study_rows[(study_rows["level"] == level) & (study_rows["association"] == association)
                            & (study_rows["dv_x"] == row["dv_x"]) & (study_rows["dv_y"] == row["dv_y"])]
            ax.scatter(st["r"], np.full(len(st), i), s=24, facecolor="none", edgecolor=_MUTED, lw=1, zorder=2)
            if np.isfinite(row["prediction_interval_low"]):
                ax.plot([row["prediction_interval_low"], row["prediction_interval_high"]], [i, i],
                        color=_GRID, lw=7, solid_capstyle="butt", zorder=1)
            ax.plot([row["hksj_ci95_low"], row["hksj_ci95_high"]], [i, i], color=color, lw=2, zorder=3)
            ax.scatter([row["pooled_r"]], [i], marker="D", s=42, color=color,
                       edgecolor=_SURFACE, linewidth=1.5, zorder=4)
        ax.axvline(0, color=_INK_2, lw=0.8)
        ax.set_yticks(range(len(rows)))
        ax.set_yticklabels([f"{_label(x)} × {_label(y)} (k = {k})" for x, y, k in
                            zip(rows["dv_x"], rows["dv_y"], rows["k_studies"], strict=True)], color=_INK)
        ax.set_ylim(-0.7, len(rows) - 0.3)
        ax.set_title(titles[association], loc="left", fontsize=9, color=_INK)
    axes[-1, 0].set_xlim(-1, 1)
    axes[-1, 0].set_xlabel("correlation r", color=_INK_2, fontsize=8)
    from matplotlib.lines import Line2D
    handles = [
        Line2D([], [], marker="D", color=_SLOTS[0], lw=2, label="pooled r, HKSJ 95% CI: finding (FDR 5%)"),
        Line2D([], [], marker="D", color=_INK_2, lw=2, label="pooled r, HKSJ 95% CI: not a finding"),
        Line2D([], [], color=_GRID, lw=7, label="95% prediction interval"),
        Line2D([], [], marker="o", ls="", markerfacecolor="none", markeredgecolor=_MUTED, label="single study"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=2, fontsize=7, frameon=False,
               labelcolor=_INK_2, bbox_to_anchor=(0.5, 0.0))
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(path, dpi=200, facecolor=_SURFACE)
    plt.close(fig)


# Diverging pair of the same guidance: blue and red around a neutral grey.
_DIVERGING = ("#a3261f", "#d9756c", "#efefef", "#6aabf1", "#0f4a96")


def matrix_dvs(pooled: pd.DataFrame, level: str = "curated", min_k: int = FINDING_MIN_K,
               min_pairs: int = 4) -> list[str]:
    """DVs related to at least *min_pairs* others in at least *min_k* studies each, by schema cluster."""
    sub = pooled[(pooled["level"] == level) & (pooled["association"] == "between_person")
                 & (pooled["k_studies"] >= min_k) & (pooled["pair_type"] != "shared_items")]
    counts = pd.concat([sub["dv_x"], sub["dv_y"]]).value_counts()
    metadata = msa._load_dv_measurement_metadata()
    clusters = list(dict.fromkeys(m.get("cluster", "") for m in metadata.values()))
    kept = [dv for dv in counts.index if counts[dv] >= min_pairs]

    def position(dv: str):
        cluster = metadata.get(dv, {}).get("cluster", "")
        return clusters.index(cluster) if cluster in clusters else len(clusters), -counts[dv], dv

    return sorted(kept, key=position)


def plot_matrix(pooled: pd.DataFrame, path: Path | None = None, ax=None, level: str = "curated",
                min_k: int = FINDING_MIN_K, dvs: list[str] | None = None, labels: Mapping[str, str] | None = None,
                text_size: float = 6.2):
    """Correlations between constructs pooled over studies, as a lower-triangle matrix.

    A cell holds the pooled between-person r and, below it, the number of studies. Bold: a
    finding (module docstring). Frame: the prediction interval excludes 0. Hatched: one
    measure contains the other's items. Empty: fewer than *min_k* studies measured both."""
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.patches import Rectangle

    dvs = dvs or matrix_dvs(pooled, level, min_k)
    n = len(dvs)
    if n < 3:
        return None
    cmap = LinearSegmentedColormap.from_list("r", _DIVERGING)
    if ax is None:
        fig, ax = plt.subplots(figsize=(0.36 * n + 1.6, 0.33 * n + 1.5))
        fig.patch.set_facecolor(_SURFACE)
    sub = pooled[(pooled["level"] == level) & (pooled["association"] == "between_person")
                 & (pooled["k_studies"] >= min_k)]
    cells = {frozenset((r.dv_x, r.dv_y)): r for r in sub.itertuples()}
    for i, row_dv in enumerate(dvs):
        for j, column_dv in enumerate(dvs[:i]):
            r = cells.get(frozenset((row_dv, column_dv)))
            if r is None:
                ax.add_patch(Rectangle((j + 0.04, i + 0.04), 0.92, 0.92, facecolor="none", edgecolor=_GRID, lw=0.6))
                continue
            if r.pair_type == "shared_items":
                ax.add_patch(Rectangle((j + 0.04, i + 0.04), 0.92, 0.92, facecolor=_SURFACE, edgecolor=_MUTED,
                                       hatch="////", lw=0))
                continue
            ax.add_patch(Rectangle((j + 0.04, i + 0.04), 0.92, 0.92, facecolor=cmap((r.pooled_r + 1) / 2),
                                   edgecolor=_INK if r.generalizes else "none", lw=1.3,
                                   zorder=3 if r.generalizes else 2))
            ink = "#ffffff" if abs(r.pooled_r) > 0.62 else _INK
            text = f"{r.pooled_r:z.2f}".replace("0.", ".").replace("-", "−")
            ax.text(j + 0.5, i + 0.4, text, ha="center", va="center", fontsize=text_size, color=ink, zorder=4,
                    fontweight="bold" if r.finding else "normal")
            ax.text(j + 0.5, i + 0.76, str(r.k_studies), ha="center", va="center", fontsize=0.75 * text_size, color=ink,
                    zorder=4)
    names = [(labels or {}).get(dv, _label(dv)) for dv in dvs]
    ax.set_xlim(0, n - 1)
    ax.set_ylim(n, 1)
    ax.set_yticks(np.arange(1, n) + 0.5, names[1:], fontsize=7, color=_INK)
    ax.set_xticks(np.arange(n - 1) + 0.5, names[:-1], fontsize=7, color=_INK, rotation=45, ha="right",
                  rotation_mode="anchor")
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    ax.set_facecolor("none")
    if path is not None:
        ax.figure.tight_layout()
        ax.figure.savefig(path, dpi=200, facecolor=_SURFACE)
        plt.close(ax.figure)
    return ax


def plot_ladder(table: pd.DataFrame, path: Path) -> None:
    """Relations measured in >= 2 and >= 3 studies, and findings, per level."""
    fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.2), sharey=True)
    fig.patch.set_facecolor(_SURFACE)
    series = [("pairs_pooled_k2", "in ≥ 2 studies"), ("pairs_pooled_k3", "in ≥ 3 studies"),
              ("findings", "findings (FDR 5%)")]
    titles = {"between_person": "Between participants", "within_person": "Within participants"}
    for ax, association in zip(axes, ASSOCIATIONS, strict=True):
        sub = table[table["association"] == association]
        _style(ax)
        ax.grid(axis="x", visible=False)
        ax.grid(axis="y", color=_GRID, lw=0.8)
        x = np.arange(len(sub))
        width = 0.26
        for j, (column, label) in enumerate(series):
            values = sub[column].to_numpy()
            bars = ax.bar(x + (j - 1) * width, values, width - 0.03, color=_SLOTS[j], label=label)
            for bar, value in zip(bars, values, strict=True):
                ax.text(bar.get_x() + bar.get_width() / 2, value, f"{int(value)}", ha="center",
                        va="bottom", fontsize=7, color=_INK_2)
        ax.set_xticks(x)
        ax.set_xticklabels([LEVEL_SHORT[lvl] for lvl in sub["level"]], fontsize=7, color=_INK)
        ax.set_title(titles[association], loc="left", fontsize=9, color=_INK)
    axes[0].set_ylabel("pairs of constructs", color=_INK_2, fontsize=8)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper right", ncol=3, fontsize=7, frameon=False, labelcolor=_INK_2)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(path, dpi=200, facecolor=_SURFACE)
    plt.close(fig)


# ── Orchestration ────────────────────────────────────────────────────────────

def run(
    input_dir: Path,
    output_dir: Path,
    meta_view_path: Path | None = None,
    designs_path: Path = cma.DEFAULT_DESIGNS_PATH,
    levels: Iterable[str] = LEVELS,
    llm_replay_items: Path | Sequence[Path] | None = None,
    adhoc: bool = True,
) -> dict:
    """Relations per study and pooled, per harmonization level.

    *llm_replay_items* are one or more llm_mapping_evaluation_items.csv
    files of evaluate_llm_mapping; several files (e.g. benchmark runs on
    disjoint sets of studies) are concatenated.
    """
    replay_files = [llm_replay_items] if isinstance(llm_replay_items, (str, Path)) else list(llm_replay_items or [])
    meta_view_path = meta_view_path or input_dir.parent / "meta_view.csv"
    meta_view = pd.read_csv(meta_view_path, low_memory=False)
    provenance = column_provenance(input_dir, meta_view)
    registry = cma.load_study_designs(designs_path)
    domains = {study: design.domain for study, design in registry.studies.items()}

    all_rows, skipped_by_level, set_aside = [], {}, []
    for level in levels:
        frames = level_frames(input_dir, provenance, level)
        rows, skipped = study_relations(frames, registry, level, domains)
        all_rows.append(rows)
        skipped_by_level[level] = skipped
        set_aside += frames.set_aside
        logger.info("%s: %d study correlations; no participant column: %s; %d LLM columns set aside",
                    level, len(rows), skipped, len(frames.set_aside))
    replay_counts = None
    if replay_files:
        e1_items = pd.concat([pd.read_csv(path) for path in replay_files], ignore_index=True)
        replay, replay_counts = replay_map(input_dir, meta_view, provenance, e1_items)
        frames = level_frames(input_dir, provenance, REPLAY_LEVEL, replay)
        rows, _ = study_relations(frames, registry, REPLAY_LEVEL, domains)
        all_rows.append(rows)
        set_aside += frames.set_aside
        logger.info("%s: %d study correlations (%s); %d LLM columns set aside",
                    REPLAY_LEVEL, len(rows), replay_counts, len(frames.set_aside))
    study_rows = pd.concat(all_rows, ignore_index=True)
    set_aside_table = pd.DataFrame(set_aside, columns=SET_ASIDE_COLUMNS)
    pooled = pool_relations(study_rows, adhoc=adhoc)
    table = ladder(pooled, study_rows)
    attribution = attribute_findings(pooled, provenance)

    output_dir.mkdir(parents=True, exist_ok=True)
    study_rows.to_csv(output_dir / "relations_by_study.csv", index=False)
    pooled.to_csv(output_dir / "relations_pooled.csv", index=False)
    table.to_csv(output_dir / "harmonization_ladder.csv", index=False)
    attribution.to_csv(output_dir / "relations_attribution.csv", index=False)
    set_aside_table.to_csv(output_dir / "relations_llm_columns_set_aside.csv", index=False)
    plot_findings(pooled, study_rows, output_dir / "relations_findings.png", level="curated")
    plot_matrix(pooled, output_dir / "relations_matrix.png")
    plot_ladder(table, output_dir / "harmonization_ladder.png")
    conclusions = None
    if replay_counts is not None:
        conclusions = compare_conclusions(pooled)
        conclusions.to_csv(output_dir / "llm_replay_conclusions.csv", index=False)
    summary = {
        "levels": {lvl: LEVEL_LABELS[lvl] for lvl in levels},
        "studies_without_participant_column": skipped_by_level,
        "finding_rule": (
            f"k >= {FINDING_MIN_K} studies, pair not scored from shared items, HKSJ 95% CI "
            f"({'factor of at least 1' if adhoc else 'factor without a lower limit'}) excludes 0, "
            f"Benjamini-Hochberg q < {ALPHA} over these eligible pairs within level and association"
        ),
        "ladder": table.to_dict(orient="records"),
        "llm_columns_set_aside": {
            "rule": (
                "a study's LLM-mapped column of a DV is set aside when the study has a column of that DV "
                "mapped without the LLM (a study mapping, the shared schema or a header match; in the replay "
                "the study mappings are hidden), or a registry score computed from such columns"
            ),
            **{
                level: {"columns": int(len(group)), "studies": int(group["study"].nunique())}
                for level, group in set_aside_table.groupby("level", sort=False)
            },
        },
    }
    if replay_counts is not None:
        summary["llm_replay"] = {
            "e1_items": str(replay_files[0]) if len(replay_files) == 1 else [str(p) for p in replay_files],
            "columns": replay_counts,
            "conclusions_vs_curated": conclusions.to_dict(orient="records"),
        }
    (output_dir / "relations_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--input-dir", required=True, help="Standardized study directory of a batch run")
    parser.add_argument("--output-dir", default="analyses/output_relations")
    parser.add_argument("--meta-view", default=None, help="meta_view.csv (default: <input-dir>/../meta_view.csv)")
    parser.add_argument("--designs", default=str(cma.DEFAULT_DESIGNS_PATH))
    parser.add_argument(
        "--llm-replay-items", default=None, nargs="+",
        help="llm_mapping_evaluation_items.csv of evaluate_llm_mapping (several files, e.g. runs on disjoint "
             "sets of studies, are concatenated): also analyse the pipeline with the LLM's leave-alias-out "
             "answers in place of the study mappings and compare the findings",
    )
    parser.add_argument(
        "--no-adhoc", dest="adhoc", action="store_false",
        help="let the HKSJ factor fall below 1, as in the pre-registered tests; the intervals can then be too narrow",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    summary = run(
        Path(args.input_dir), Path(args.output_dir),
        Path(args.meta_view) if args.meta_view else None, Path(args.designs),
        llm_replay_items=[Path(p) for p in args.llm_replay_items] if args.llm_replay_items else None,
        adhoc=args.adhoc,
    )
    print(json.dumps(summary["ladder"], indent=2))


if __name__ == "__main__":
    main()
