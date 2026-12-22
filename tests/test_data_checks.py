"""opendv check-data: summary rows, mixed scales, item directions and unusual values of a batch."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from opendv import data_checks as dc
from opendv import human_reference as hr
from opendv.value_labels import find_summary_rows


def _answers(rows=24, columns=5, seed=0):
    return pd.DataFrame(np.random.default_rng(seed).integers(0, 21, (rows, columns)).astype(float),
                        columns=[f"q{i}" for i in range(columns)])


def test_mean_and_sd_rows_below_the_participants_are_found():
    answers = _answers()
    blank = pd.DataFrame([[np.nan] * 5], columns=answers.columns)
    table = pd.concat([answers, blank, answers.mean().to_frame().T, answers.std().to_frame().T], ignore_index=True)
    table.insert(0, "id", [f"P{i}" for i in range(24)] + [None] * 3)
    found = find_summary_rows(table)
    assert [(hit["row"], hit["statistic"]) for hit in found] == [(25, "mean"), (26, "standard deviation")]


def test_a_mean_row_above_further_tables_is_found():
    answers = _answers()
    below = pd.DataFrame({"note": range(20), "count": range(20)})
    table = pd.concat([answers, answers.mean().to_frame().T, below], ignore_index=True)
    assert [(hit["row"], hit["statistic"]) for hit in find_summary_rows(table)] == [(24, "mean")]


@pytest.mark.parametrize("table", [
    _answers(),
    pd.DataFrame({"a": [1.0] * 5 + [2.5] * 400, "b": [3.0] * 5 + [7.5] * 400}),  # a log that stays constant
    pd.DataFrame(np.random.default_rng(1).normal([107, 0.77], [0.01, 0.001], (300, 2))),  # small spread
    pd.DataFrame({"a": [1, 2]}),
    pd.DataFrame({"text": list("abcdefghij")}),
])
def test_ordinary_tables_have_no_summary_rows(table):
    assert find_summary_rows(table) == []


def _meta(rows):
    return pd.DataFrame([{"source_id": "s", "dataset_id": f, "canonical_dv": "effort", "original_alias": "effort",
                          "n": 30, "min": lo, "max": hi, "mean": (lo + hi) / 2, "sd": (hi - lo) / 4} for f, lo, hi in rows])


def test_files_on_different_scales_are_found():
    found = dc.mixed_scales(_meta([("exp1.csv", 2, 100), ("exp2.csv", 5, 96), ("exp3.csv", 0.5, 10)]))
    assert [(hit["study"], hit["where"]) for hit in found] == [("s", "effort")]
    assert "exp3.csv" in found[0]["finding"]
    # Two files that both use the 0-20 scale, one of them only in part, are fine.
    assert dc.mixed_scales(_meta([("exp1.csv", 0, 20), ("exp2.csv", 1, 14)])) == []


def test_answers_that_end_at_a_shorter_scale_are_found():
    def rating(dv, highest, n=40):
        return {"source_id": "s", "dataset_id": "a.csv", "canonical_dv": dv, "original_alias": dv, "n": n, "min": 1,
                "max": highest}

    found = dc.short_scales(pd.DataFrame([rating("aesthetics_rating", 5), rating("acceptance_rating", 5)]))
    assert [(hit["where"], hit["study"]) for hit in found] == [("acceptance_rating, aesthetics_rating", "s")]
    assert "no answer above 5 on a scale from 1 to 7" in found[0]["finding"]
    # 6 is no end of a common scale, 7 is the end of this one, and four answers say nothing.
    for highest, n in ((6, 40), (7, 40), (5, 4)):
        assert dc.short_scales(pd.DataFrame([rating("aesthetics_rating", highest, n)])) == []


def test_check_batch_collects_the_findings_of_every_check(tmp_path, monkeypatch):
    folder = tmp_path / "standardized" / "s"
    folder.mkdir(parents=True)
    (folder / "exp1_csv-quality.json").write_text(json.dumps({
        "possible_summary_rows": [{"row": 24, "statistic": "mean", "cells": 5, "of": 5}],
        "instrument_keying_warnings": [{"instrument": "nasa_tlx_raw", "item": "performance", "loading": -0.94, "n": 54,
                                        "original_column": "perf"}],
    }), encoding="utf-8")
    _meta([("exp1.csv", 2, 100), ("exp3.csv", 0.5, 10)]).to_csv(tmp_path / "meta_view.csv", index=False)
    measures = pd.DataFrame([["s", "effort", 30, 60, 10.0, 0.0, 0.0, np.nan, 0.0, 0.0, ""]], columns=hr.MEASURE_COLUMNS)
    others = pd.DataFrame([[f"o{i}", "effort", 30, 60, 9.0 + i / 5, 4.0, 4.5 + i / 9, 0.4, 0, 0, ""] for i in range(8)],
                          columns=hr.MEASURE_COLUMNS)
    pairs = pd.DataFrame(columns=hr.RELATION_COLUMNS)
    monkeypatch.setattr(hr, "batch_tables", lambda *_: (measures, pairs))
    monkeypatch.setattr(hr, "load_reference", lambda: (others, pairs))
    table = dc.check_batch(tmp_path)
    assert set(table["check"]) == {"summary rows", "item direction", "mixed scales", "unusual values"}
    assert dc.check_batch(tmp_path, ["another"]).empty
    assert dc.main([str(tmp_path)]) == 1


# ── units ────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("header", "unit"), [
    ("min_THW (s)", "s"), ("VisitDuration_ms", "ms"), ("DurationMS", "ms"), ("SelectionTimeSeconds", "s"),
    ("M1. Headway (m)", "m"), ("time [min]", "min"), ("Error in mm", "mm"),
    ("tasks", None), ("Durations", None), ("programs", None), ("time", None), ("FORMS", None),
])
def test_the_unit_at_the_end_of_a_header_is_read(header, unit):
    assert dc.header_unit(header) == unit


def _timed(dv, header, highest, study="s"):
    return {"source_id": study, "dataset_id": "a.csv", "canonical_dv": dv, "original_alias": header, "n": 30,
            "min": 1, "max": highest, "mean": highest / 2, "sd": 1.0}


def test_a_header_that_names_another_unit_is_found_unless_the_mapping_converts_it():
    table = pd.DataFrame([_timed("task_completion_time", "Duration (ms)", 900),
                          _timed("task_completion_time__dup_2", "Duration (s)", 900)])
    found = dc.units(table, {})
    assert [(hit["where"], hit["finding"]) for hit in found] == [
        ("task_completion_time", "the header names ms, the measure is in s: 'Duration (ms)'")]
    assert dc.units(table, {"s": {"Duration (ms)"}}) == []


def test_a_time_of_more_than_four_hours_is_found():
    found = dc.units(pd.DataFrame([_timed("brake_reaction_time", "RT", 30_357), _timed("brake_reaction_time", "RT2", 3)]), {})
    assert [hit["finding"] for hit in found] == ["values up to 30357 s, which is more than four hours: 'RT'"]


def test_standardized_values_are_found():
    rows = [_timed("brake_reaction_time", "RT z", 2.5) | {"mean": 0.0001, "sd": 1.0004},
            _timed("brake_reaction_time", "RT", 2.5, study="t")]
    found = dc.standardized_values(pd.DataFrame(rows))
    assert [(hit["study"], hit["where"]) for hit in found] == [("s", "brake_reaction_time")]


def test_converted_columns_are_read_from_the_quality_reports(tmp_path):
    folder = tmp_path / "standardized" / "s"
    folder.mkdir(parents=True)
    (folder / "a_csv-quality.json").write_text(json.dumps({
        "unit_conversions": {"RT": {"factor": 0.001}}, "scale_conversions": {"trust": {"from": [1, 5]}}}))
    (folder / "b_csv-quality.json").write_text(json.dumps({"unit_conversions": None}))
    assert dc.converted_units(tmp_path) == {"s": {"RT", "trust"}}
