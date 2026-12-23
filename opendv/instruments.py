"""Instrument registry: declarative scoring of standard questionnaires.

``schemas/instruments.yaml`` records, per instrument, its items (with keying
and the raw column names they appear under), the candidate response codings
and the scoring rule of each score, with a citation. This module loads and
validates that registry and scores a data frame: every score whose items are
all present is added as a column.

Scoring an item depends on the score's ``centering`` and the item's ``key``
(+1: a higher answer means a higher score; -1: reverse-keyed):

=========  ======================  =======================
centering  key +1                  key -1
=========  ======================  =======================
none       x                       (not allowed)
reflect    x                       min + max - x
min        x - min                 max - x
midpoint   x - (min + max) / 2     (min + max) / 2 - x
=========  ======================  =======================

Item scores are then summed or averaged (missing items make the score
missing) and multiplied by ``multiplier``. ``min``/``max`` come from the
first response coding of the instrument that contains every observed answer.

A table can hold the conditions of a study side by side: ``SUS1`` and
``SUS1__dup_2``, or ``SUS1`` as the mean of ``SUS1__item_1`` and
``SUS1__item_2`` when the batch averaged them. The score of a row is then the
mean over its conditions.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from opendv._paths import SCHEMAS_DIR

logger = logging.getLogger(__name__)

DEFAULT_INSTRUMENTS_PATH = SCHEMAS_DIR / "instruments.yaml"
CENTERINGS = ("none", "reflect", "min", "midpoint", "proportion")
AGGREGATES = ("mean", "sum")


def normalize_column_name(name: str) -> str:
    """Case- and punctuation-insensitive form used to match column names."""
    return "".join(ch for ch in str(name).lower() if ch.isalnum())


@dataclass(frozen=True)
class Item:
    id: str
    aliases: tuple[str, ...]
    key: int
    wording: tuple[str, ...] = ()  # the item's question text, for matching question-text headers

    @property
    def candidates(self) -> tuple[str, ...]:
        """Column names tried in order: the aliases, then the item id."""
        return (*self.aliases, self.id)


@dataclass(frozen=True)
class Score:
    name: str
    dv: str
    items: tuple[str, ...]
    centering: str
    aggregate: str
    multiplier: float = 1.0
    output_column: str | None = None

    @property
    def column(self) -> str:
        """Column the score is written to (``column`` in the YAML, else the score name)."""
        return self.output_column or self.name


@dataclass(frozen=True)
class Instrument:
    id: str
    label: str
    citation: str
    codings: tuple[tuple[float, float], ...]
    items: Mapping[str, Item]
    scores: tuple[Score, ...]
    doi: str = ""


def _parse_instrument(iid: str, raw: Mapping[str, Any]) -> Instrument:
    codings = tuple((float(lo), float(hi)) for lo, hi in raw.get("response_codings") or [])
    if not codings or any(lo >= hi for lo, hi in codings):
        raise ValueError(f"{iid}: response_codings must be a non-empty list of [min, max] with min < max")
    items: dict[str, Item] = {}
    for entry in raw.get("items") or []:
        key = int(entry.get("key", 1))
        if key not in (1, -1):
            raise ValueError(f"{iid}/{entry.get('id')}: key must be +1 or -1")
        wording = entry.get("wording") or ()
        item = Item(
            id=str(entry["id"]),
            aliases=tuple(str(a) for a in entry.get("aliases") or []),
            key=key,
            wording=(str(wording),) if isinstance(wording, str) else tuple(str(w) for w in wording),
        )
        if item.id in items:
            raise ValueError(f"{iid}: duplicate item {item.id}")
        items[item.id] = item
    scores = []
    for name, spec in (raw.get("scores") or {}).items():
        score = Score(
            name=str(name),
            dv=str(spec["dv"]),
            items=tuple(str(i) for i in spec["items"]),
            centering=str(spec.get("centering", "none")),
            aggregate=str(spec.get("aggregate", "mean")),
            multiplier=float(spec.get("multiplier", 1.0)),
            output_column=str(spec["column"]) if spec.get("column") else None,
        )
        if score.centering not in CENTERINGS:
            raise ValueError(f"{iid}/{name}: centering must be one of {CENTERINGS}")
        if score.aggregate not in AGGREGATES:
            raise ValueError(f"{iid}/{name}: aggregate must be one of {AGGREGATES}")
        unknown = sorted(set(score.items) - set(items))
        if unknown:
            raise ValueError(f"{iid}/{name}: unknown items {unknown}")
        if score.centering == "none" and any(items[i].key == -1 for i in score.items):
            raise ValueError(f"{iid}/{name}: reverse-keyed items need a centering other than 'none'")
        scores.append(score)
    if not scores:
        raise ValueError(f"{iid}: no scores defined")
    return Instrument(
        id=iid,
        label=str(raw.get("label", iid)),
        citation=str(raw.get("citation", "")).strip(),
        codings=codings,
        items=items,
        scores=tuple(scores),
        doi=str(raw.get("doi", "") or ""),
    )


@lru_cache(maxsize=4)
def _load_cached(path_str: str, mtime_ns: int) -> tuple[Instrument, ...]:
    with open(path_str, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    instruments = tuple(_parse_instrument(str(iid), raw) for iid, raw in (data.get("instruments") or {}).items())
    columns = [s.column for inst in instruments for s in inst.scores]
    duplicates = sorted({c for c in columns if columns.count(c) > 1})
    if duplicates:
        raise ValueError(f"score columns defined twice: {duplicates}")
    for inst in instruments:
        if not inst.citation:
            raise ValueError(f"{inst.id}: a citation is required")
    return instruments


def load_instruments(path: Path = DEFAULT_INSTRUMENTS_PATH) -> tuple[Instrument, ...]:
    """Parse and validate the registry (cached per file modification time).

    The default registry also includes instruments contributed by installed
    plugins (entry-point group ``opendv.instruments``, see :mod:`opendv.plugins`).
    """
    path = Path(path)
    instruments = _load_cached(str(path), path.stat().st_mtime_ns)
    if path.resolve() != Path(DEFAULT_INSTRUMENTS_PATH).resolve():
        return instruments
    from opendv.plugins import instrument_registry_paths

    extra = tuple(
        inst for extra_path in instrument_registry_paths()
        for inst in _load_cached(str(extra_path), extra_path.stat().st_mtime_ns)
    )
    if not extra:
        return instruments
    combined = instruments + extra
    ids = [inst.id for inst in combined]
    columns = [s.column for inst in combined for s in inst.scores]
    clashes = sorted({x for x in ids if ids.count(x) > 1} | {c for c in columns if columns.count(c) > 1})
    if clashes:
        raise ValueError(f"plugin instruments redefine existing instruments or score columns: {clashes}")
    return combined


def schema_errors(instruments: Iterable[Instrument], dv_ids: Iterable[str]) -> list[str]:
    """Problems linking the registry to the DV schema (each score must map to a DV)."""
    known = set(dv_ids)
    return [
        f"{inst.id}/{score.name}: dv {score.dv!r} is not in the DV schema"
        for inst in instruments
        for score in inst.scores
        if score.dv not in known
    ]


def item_column_names(instruments: Iterable[Instrument]) -> frozenset[str]:
    """Normalized raw column names of every registered item."""
    return frozenset(
        normalize_column_name(candidate)
        for inst in instruments
        for item in inst.items.values()
        for candidate in item.candidates
    )


def construct_subitems(instruments: Iterable[Instrument]) -> dict[str, list[str]]:
    """Score DV -> the item ids it is computed from (for excluding tautological edges)."""
    mapping: dict[str, list[str]] = {}
    for inst in instruments:
        for score in inst.scores:
            merged = mapping.setdefault(score.dv, [])
            merged.extend(i for i in dict.fromkeys(score.items) if i not in merged)
    return mapping


def _resolve_item_columns(df: pd.DataFrame, instrument: Instrument) -> dict[str, str]:
    lookup = {normalize_column_name(col): col for col in df.columns}
    resolved: dict[str, str] = {}
    for item in instrument.items.values():
        for candidate in item.candidates:
            col = lookup.get(normalize_column_name(candidate))
            if col is not None:
                resolved[item.id] = col
                break
    return resolved


_REPEATED = re.compile(r"(?P<column>.+)__(?P<kind>dup|item)_\d+")


def _repeated_columns(df: pd.DataFrame, kind: str) -> dict[str, list[str]]:
    """``{x: [x__dup_2, ...]}``, or ``{x: [x__item_1, ...]}`` for *kind* ``item``."""
    out: dict[str, list[str]] = {}
    for column in map(str, df.columns):
        match = _REPEATED.fullmatch(column)
        if match and match["kind"] == kind:
            out.setdefault(match["column"], []).append(column)
    return out


def resolve_items(df: pd.DataFrame, instrument: Instrument) -> dict[str, pd.Series]:
    """The answers per item of *instrument*, averaged over conditions that stand side by side."""
    further = _repeated_columns(df, "dup")
    out = {}
    for item_id, col in _resolve_item_columns(df, instrument).items():
        answers = pd.to_numeric(df[col], errors="coerce")
        if col in further:
            answers = pd.concat([answers, *(pd.to_numeric(df[c], errors="coerce") for c in further[col])],
                                axis=1).mean(axis=1)
        out[item_id] = answers
    return out


def observed_coding(df: pd.DataFrame, instrument: Instrument, items: Iterable[str] | None = None,
                    label: str = "") -> tuple[float, float] | None:
    """The response coding that contains every recorded answer on *items* (default: all).

    It is read from the recorded answers, because averages over conditions rarely reach the ends of a scale."""
    columns = _resolve_item_columns(df, instrument)
    dup, averaged = _repeated_columns(df, "dup"), _repeated_columns(df, "item")
    wanted = [columns[i] for i in (columns if items is None else items)]
    recorded = [c for col in wanted for c in (col, *dup.get(col, []), *averaged.get(col, []))]
    return choose_coding((pd.to_numeric(df[c], errors="coerce") for c in recorded), instrument.codings,
                         label=label or instrument.id)


def score_item_columns(
    df: pd.DataFrame, instruments: Iterable[Instrument] | None = None
) -> dict[str, list[str]]:
    """``{score column: [the columns of df it is computed from]}`` for every
    score whose items are all present, resolved as :func:`score_frame` does."""
    if instruments is None:
        instruments = load_instruments()
    further = _repeated_columns(df, "dup")
    out: dict[str, list[str]] = {}
    for inst in instruments:
        resolved = _resolve_item_columns(df, inst)
        for score in inst.scores:
            if all(i in resolved for i in score.items):
                out[score.column] = [c for i in score.items for c in (resolved[i], *further.get(resolved[i], []))]
    return out


KEYING_MIN_ITEMS = 3
KEYING_MIN_ROWS = 20
KEYING_MIN_LOADING = 0.3


def keying_check(
    df: pd.DataFrame,
    instruments: Iterable[Instrument] | None = None,
    min_rows: int = KEYING_MIN_ROWS,
    min_loading: float = KEYING_MIN_LOADING,
) -> list[dict[str, Any]]:
    """Items whose answers run against the registry's keying.

    As in R's ``psych::check.keys``, the direction of each item is read off its
    loading on the first principal component of the item correlations (for
    every instrument with at least three items and ``min_rows`` complete rows).
    The positively keyed items define the construct's direction (a higher
    answer means a higher score), so the component is oriented to make their
    loadings positive. An item whose loading has at least
    ``min_loading`` against its ``key`` runs the other way: keyed opposite to
    the standard (e.g. a NASA-TLX performance item anchored "failure" to
    "success") or already reverse-scored in the data, as when all
    negatively worded SUS items were reversed before export. Scores would then
    be wrong, so each finding names the column and its observed range for a
    ``reverse_items`` entry. In small samples an item can also load against
    its key by chance, so ``n`` is reported for the reviewer.
    """
    if instruments is None:
        instruments = load_instruments()
    findings: list[dict[str, Any]] = []
    for inst in instruments:
        columns = _resolve_item_columns(df, inst)
        if len(columns) < KEYING_MIN_ITEMS:
            continue
        values = pd.DataFrame({item_id: pd.to_numeric(df[col], errors="coerce") for item_id, col in columns.items()})
        values = values.dropna()
        values = values.loc[:, values.std(ddof=1) > 0]
        if len(values) < min_rows or values.shape[1] < KEYING_MIN_ITEMS:
            continue
        eigenvalues, eigenvectors = np.linalg.eigh(values.corr().to_numpy())
        loadings = eigenvectors[:, -1] * np.sqrt(max(eigenvalues[-1], 0.0))
        keys = np.array([inst.items[i].key for i in values.columns])
        direction = loadings[keys == 1].sum() if (keys == 1).any() else -loadings.sum()
        if direction < 0:
            loadings = -loadings
        for item_id, key, loading in zip(values.columns, keys, loadings, strict=True):
            if key * loading <= -min_loading:
                findings.append({
                    "instrument": inst.id,
                    "item": item_id,
                    "column": columns[item_id],
                    "registry_key": int(key),
                    "loading": round(float(loading), 3),
                    "n": int(len(values)),
                    "observed_range": [float(values[item_id].min()), float(values[item_id].max())],
                })
    return findings


def total_check(df: pd.DataFrame, instruments: Iterable[Instrument] | None = None,
                min_rows: int = 5) -> list[dict[str, Any]]:
    """A study's own questionnaire totals that cannot be the standard score.

    ``other formula``: the table also holds the items, and most totals differ from the score of these items by
    more than 5% of its standard deviation. The study used weights or another formula, or an item runs in the
    opposite direction. ``impossible values``: whole answers give the scores of the SUS and the SSQ in fixed steps
    (2.5, 9.54, ...), and most totals lie between these steps. The column holds percentages, averages
    or another formula."""
    if instruments is None:
        instruments = load_instruments()
    lookup = {normalize_column_name(c): c for c in map(str, df.columns)}
    findings: list[dict[str, Any]] = []
    for inst in instruments:
        for score in inst.scores:
            column = lookup.get(normalize_column_name(score.dv))
            if column is None:
                continue
            own = pd.to_numeric(df[column], errors="coerce")
            record = {"instrument": inst.id, "score": score.dv, "column": column}
            items = _resolve_item_columns(df, inst)
            if all(i in items for i in score.items):
                computed = score_frame(df, [inst])[0].get(score.column, pd.Series(np.nan, index=df.index))
                both = pd.DataFrame({"own": own, "items": computed}).dropna()
                differs = (both["own"] - both["items"]).abs() > 0.05 * both["items"].std()
                if len(both) >= min_rows and differs.mean() > 0.5:
                    findings.append({**record, "problem": "other formula", "n": len(both),
                                     "own_mean": float(both["own"].mean()), "items_mean": float(both["items"].mean()),
                                     "r": float(both["own"].corr(both["items"]))})
            if score.aggregate == "sum" and column not in _repeated_columns(df, "item"):  # no average of columns
                values = own[own.notna() & (own != 0)]
                between = (values - (values / score.multiplier).round() * score.multiplier).abs() > 0.06
                if len(values) >= min_rows and between.mean() > 0.5:
                    findings.append({**record, "problem": "impossible values", "n": len(values),
                                     "step": score.multiplier, "example": float(values[between].iloc[0])})
    return findings


def choose_coding(
    values: Iterable[pd.Series], codings: tuple[tuple[float, float], ...], label: str = ""
) -> tuple[float, float] | None:
    """First candidate coding that contains every observed answer.

    Answers that miss a narrow coding by one scale point (0..21 against 0-20 and 1-21) are not
    read on a coding four or more times as wide (0-100): that would shrink the score about
    fivefold (Running into Traffic's NASA-TLX until 2026-11-15). They are read on the narrow
    coding widened by that point (0-21), which moves the score by at most one scale step.
    """
    observed = pd.concat(list(values), ignore_index=True).dropna()
    if observed.empty:
        return codings[0]
    lo, hi = float(observed.min()), float(observed.max())
    fitting = [c for c in codings if c[0] <= lo and hi <= c[1]]
    near = [c for c in codings if c not in fitting and c[0] - 1 <= lo and hi <= c[1] + 1]
    if fitting and near:
        base = min(near, key=lambda c: c[1] - c[0])
        if all(c[1] - c[0] >= 4 * (base[1] - base[0]) for c in fitting):
            widened = (min(base[0], lo), max(base[1], hi))
            logger.warning(
                "%s: answers span %g..%g, one point outside %s and far inside %s; read on %s",
                label, lo, hi, base, fitting, widened,
            )
            return widened
    if not fitting:
        logger.warning("%s: answers span %g..%g, outside every coding %s; not scored", label, lo, hi, codings)
        return None
    if len(fitting) > 1:
        logger.warning(
            "%s: answers span %g..%g, which fits codings %s; assuming %s", label, lo, hi, fitting, fitting[0]
        )
    return fitting[0]


def _item_score(x: pd.Series, key: int, centering: str, lo: float, hi: float) -> pd.Series:
    if centering == "none":
        return x
    if centering == "reflect":
        return x if key == 1 else (lo + hi) - x
    if centering == "min":
        return x - lo if key == 1 else hi - x
    if centering == "proportion":
        return (x - lo) / (hi - lo) if key == 1 else (hi - x) / (hi - lo)
    mid = (lo + hi) / 2.0
    return x - mid if key == 1 else mid - x


def score_frame(
    df: pd.DataFrame, instruments: Iterable[Instrument] | None = None
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Add every score whose items are all present; return the frame and a record per score."""
    if instruments is None:
        instruments = load_instruments()
    out = df.copy()
    records: list[dict[str, Any]] = []
    for inst in instruments:
        resolved = resolve_items(out, inst)
        ready = [s for s in inst.scores if all(i in resolved for i in s.items)]
        if not ready:
            continue
        coding = observed_coding(out, inst)
        for score in ready:
            record = {"instrument": inst.id, "score": score.column, "dv": score.dv}
            if coding is None:
                records.append({**record, "decision": "skipped_out_of_range"})
                continue
            lo, hi = coding
            parts = [_item_score(resolved[i], inst.items[i].key, score.centering, lo, hi) for i in score.items]
            stacked = pd.concat(parts, axis=1)
            if score.aggregate == "sum":
                value = stacked.sum(axis=1, skipna=False)
            else:
                value = stacked.mean(axis=1, skipna=False)
            out[score.column] = value * score.multiplier
            records.append({
                **record,
                "decision": "scored",
                "coding": [lo, hi],
                "n_scored": int(out[score.column].notna().sum()),
            })
    return out, records


__all__ = [
    "DEFAULT_INSTRUMENTS_PATH",
    "Instrument",
    "Item",
    "Score",
    "choose_coding",
    "construct_subitems",
    "item_column_names",
    "keying_check",
    "load_instruments",
    "normalize_column_name",
    "observed_coding",
    "resolve_items",
    "schema_errors",
    "score_frame",
    "score_item_columns",
    "total_check",
]
