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
                          "n": 30, "min": lo, "max": hi} for f, lo, hi in rows])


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
