"""opendv check-data: summary rows, mixed scales, item directions and unusual values of a batch."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from opendv import data_checks as dc
from opendv import human_reference as hr
from opendv.instruments import load_instruments, total_check
from opendv.value_labels import find_summary_rows, highest_answers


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


def test_a_long_table_can_end_with_a_summary_row():
    answers = pd.concat([_answers()] * 200, ignore_index=True)
    table = pd.concat([answers, answers.mean().to_frame().T], ignore_index=True)
    assert [hit["row"] for hit in find_summary_rows(table)] == [len(answers)]
    assert find_summary_rows(answers) == []


def test_a_summary_block_with_a_count_and_rounded_means_is_found():
    answers = _answers()
    block = pd.DataFrame([answers.count(), answers.mean().round(1), answers.median(), answers.std().round(1),
                          answers.min(), answers.max()])
    found = find_summary_rows(pd.concat([answers, block], ignore_index=True))
    assert [hit["row"] for hit in found] == list(range(24, 30))
    assert [hit["statistic"] for hit in found] == ["count", "mean", "median", "standard deviation", "minimum", "maximum"]


@pytest.mark.parametrize("table", [
    _answers(),
    pd.concat([_answers(), pd.DataFrame([[0.0] * 5, [20.0] * 5], columns=[f"q{i}" for i in range(5)])]),  # participants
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


def _column(dv, values, file="a.csv", alias="x"):
    """The row of meta_view.csv for one column."""
    values = pd.Series(values, dtype=float)
    return {"source_id": "s", "dataset_id": file, "canonical_dv": dv, "original_alias": alias, "n": values.count(),
            "min": values.min(), "max": values.max(), "mean": values.mean(), "sd": values.std(),
            "highest_answers": highest_answers(values)}


def test_the_highest_answers_are_counted():
    assert highest_answers(pd.Series([1, 2, 3, 3, 3, 4, 5, 5, None])) == "5:2 4:1 3:3 2:1 1:1"
    assert highest_answers(pd.Series([-3, 0.5, 0.5]), shown=1) == "0.5:2"
    assert highest_answers(pd.Series([], dtype=float)) is None


def test_a_scale_that_ends_where_many_participants_answered_is_found():
    # Nobody chose 5 of 1 to 5, but ten participants chose 4. On a scale to 7 some would have gone on.
    assert dc.short_scales(pd.DataFrame([_column("aesthetics_rating", [1, 2, 3, 4] * 10)]))
    assert not dc.short_scales(pd.DataFrame([_column("aesthetics_rating", [1, 1, 2, 2, 2, 3, 3, 3, 3, 4] * 2)]))
    # A total on 0 to 20 stays far below 100.
    assert dc.short_scales(pd.DataFrame([_column("TLX_SCORE", np.linspace(2, 18.5, 40))]))
    # The items of one questionnaire share their scale: nobody was frustrated, but mental demand reaches 20.
    items = [_column("frustration", [1, 2, 3, 4] * 10), _column("mental_demand", [5, 12, 18, 20] * 10)]
    assert dc.short_scales(pd.DataFrame(items)) == []


def test_a_file_that_stops_at_the_end_of_a_shorter_scale_is_found():
    long, short = _column("trust_rating", [2, 4, 5, 6, 7] * 8), _column("trust_rating", [1, 2, 3, 4, 5] * 8, "b.csv")
    found = dc.mixed_scales(pd.DataFrame([long, short]))
    assert [(hit["where"], "b.csv" in hit["finding"]) for hit in found] == [("trust_rating", True)]
    few = _column("trust_rating", [1, 2, 2, 3, 3, 3, 4, 4, 5], "b.csv")
    assert dc.mixed_scales(pd.DataFrame([long, few])) == []
    # The end of the shorter scale does not matter, and one of several columns can have it.
    columns = [_column("trust_rating", [2, 4, 5, 6, 7] * 16), _column("trust_rating", [1, 2, 3, 4, 6] * 16, alias="y")]
    assert "'y'" in dc.mixed_scales(pd.DataFrame(columns))[0]["finding"]
    # Two items differ by nature.
    items = [_column("AOA1", [1, 2, 3, 4, 5] * 8), _column("AOA2", [1, 2, 3, 3, 3] * 8)]
    assert dc.mixed_scales(pd.DataFrame(items)) == []
    # One file per participant: a participant can stay in a part of the scale.
    participants = [_column("trust_rating", [1, 2, 3, 4, 5] * 8, f"p{i}.csv") for i in range(11)]
    assert dc.mixed_scales(pd.DataFrame([long, *participants])) == []


def test_answers_that_fit_no_common_scale_are_found():
    parts = [_column("perceived_safety", [-3, 0, 1, 3] * 8), _column("perceived_safety", [1, 2, 4, 5] * 8, "b.csv")]
    assert "no common scale" in dc.mixed_scales(pd.DataFrame(parts))[0]["finding"]


def test_a_measure_from_minus_3_to_3_can_be_asked_on_a_shorter_scale():
    # The analysis reads answers from 1 to 6 on a scale from 1 to 7.
    found = dc.short_scales(pd.DataFrame([_column("perceived_safety", [1, 2, 3, 4, 5, 6] * 20)]))
    assert "no answer above 6 on a scale from 1 to 7" in found[0]["finding"]


def test_a_total_in_another_file_than_its_items_is_found():
    items = _questionnaire("nasa_tlx_raw", 100)
    file = dc.msa.SOURCE_FILE_COLUMN
    raw = items.assign(participant_id=[f"P{i:03}" for i in range(30)], **{file: "items.csv"})
    for total, findings in ((items.mean(axis=1), 0), (items["effort"], 1)):
        own = pd.DataFrame({"TLX_SCORE": total, "participant_id": [f"p-{i}" for i in range(30)], file: "totals.csv"})
        found = dc.totals_across_files({"s": pd.concat([raw, own], ignore_index=True)})
        assert len(found) == findings
    assert "30 participants" in found[0]["finding"]


def _questionnaire(instrument, high, rows=30, seed=3):
    items = next(i for i in load_instruments() if i.id == instrument).items
    return pd.DataFrame(np.random.default_rng(seed).integers(0 if high != 5 else 1, high + 1, (rows, len(items))),
                        columns=list(items)).astype(float)


def test_a_total_that_differs_from_its_items_is_found():
    items = _questionnaire("nasa_tlx_raw", 100)
    raw = items.mean(axis=1)
    weighted = items.to_numpy() @ np.array([5, 0, 3, 4, 2, 1]) / 15
    assert total_check(items.assign(TLX_SCORE=raw.round(1))) == []
    found = total_check(items.assign(TLX_SCORE=weighted))
    assert [(hit["score"], hit["problem"]) for hit in found] == [("TLX_SCORE", "other formula")]


def test_totals_that_whole_answers_cannot_give_are_found():
    steps = pd.Series(np.random.default_rng(4).integers(1, 21, 30))
    assert total_check(pd.DataFrame({"ssq_nausea": steps * 9.54, "usability": steps * 2.5})) == []
    found = total_check(pd.DataFrame({"ssq_nausea": steps * 100 / 21, "usability": steps * 2.5}))
    assert [(hit["score"], hit["problem"], hit["step"]) for hit in found] == [("ssq_nausea", "impossible values", 9.54)]
    # The mean over two conditions lies between the steps, and its columns do not.
    columns = pd.DataFrame({"usability__item_1": steps * 2.5, "usability__item_2": steps[::-1].to_numpy() * 2.5})
    assert total_check(columns.assign(usability=columns.mean(axis=1))) == []


def test_check_batch_collects_the_findings_of_every_check(tmp_path, monkeypatch):
    folder = tmp_path / "standardized" / "s"
    folder.mkdir(parents=True)
    (folder / "exp1_csv-quality.json").write_text(json.dumps({
        "possible_summary_rows": [{"row": 24, "statistic": "mean", "cells": 5, "of": 5}],
        "instrument_keying_warnings": [{"instrument": "nasa_tlx_raw", "item": "performance", "loading": -0.94, "n": 54,
                                        "original_column": "perf"}],
        "questionnaire_total_warnings": [
            {"instrument": "nasa_tlx_raw", "score": "TLX_SCORE", "problem": "other formula", "n": 9, "own_mean": 50.0,
             "items_mean": 45.0, "r": 0.9},
            {"instrument": "ssq", "score": "ssq_nausea", "problem": "impossible values", "n": 9, "step": 9.54,
             "example": 14.29}],
    }), encoding="utf-8")
    _meta([("exp1.csv", 2, 100), ("exp3.csv", 0.5, 10)]).to_csv(tmp_path / "meta_view.csv", index=False)
    measures = pd.DataFrame([["s", "effort", 30, 60, 10.0, 0.0, 0.0, np.nan, 0.0, 0.0, ""]], columns=hr.MEASURE_COLUMNS)
    others = pd.DataFrame([[f"o{i}", "effort", 30, 60, 9.0 + i / 5, 4.0, 4.5 + i / 9, 0.4, 0, 0, ""] for i in range(8)],
                          columns=hr.MEASURE_COLUMNS)
    pairs = pd.DataFrame(columns=hr.RELATION_COLUMNS)
    monkeypatch.setattr(hr, "load_batch", lambda _: {"s": pd.DataFrame({"effort": [1.0]})})
    monkeypatch.setattr(hr, "study_tables", lambda studies: (measures[measures["study"].isin(list(studies))], pairs))
    monkeypatch.setattr(hr, "load_reference", lambda: (others, pairs))
    table = dc.check_batch(tmp_path)
    assert set(table["check"]) == {"summary rows", "item direction", "questionnaire totals", "mixed scales",
                                   "unusual values"}
    assert dc.check_batch(tmp_path, ["another"]).empty
    assert dc.main([str(tmp_path)]) == 1


# ── units ────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("header", "unit"), [
    ("min_THW (s)", "s"), ("VisitDuration_ms", "ms"), ("DurationMS", "ms"), ("SelectionTimeSeconds", "s"),
    ("M1. Headway (m)", "m"), ("time [min]", "min"), ("Error in mm", "mm"), ("RT.ms", "ms"), ("RT..ms.", "ms"),
    ("RT-ms", "ms"), ("RtMs", "ms"), ("time/s", "s"),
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


def test_the_smallest_time_gap_is_no_time_in_minutes():
    assert dc.units(pd.DataFrame([_timed("ttc", "TTC.min", 4), _timed("headway", "THW_min", 4)]), {}) == []
    assert len(dc.units(pd.DataFrame([_timed("task_completion_time", "Duration_min", 4)]), {})) == 1


def test_a_time_of_more_than_four_hours_is_found():
    found = dc.units(pd.DataFrame([_timed("brake_reaction_time", "RT", 30_357), _timed("brake_reaction_time", "RT2", 3)]), {})
    assert [hit["finding"] for hit in found] == ["values up to 30357 s, which is more than four hours: 'RT'"]


def test_a_time_of_a_few_milliseconds_is_found():
    fixations = [_timed("fixation_duration", "fixation", highest) for highest in (0.9, 900)]
    assert [len(dc.units(pd.DataFrame([row]), {})) for row in fixations] == [1, 0]


def test_standardized_values_are_found():
    rows = [_timed("brake_reaction_time", "RT z", 2.5) | {"mean": 0.0001, "sd": 1.0004},
            _timed("brake_reaction_time", "RT", 2.5, study="t")]
    found = dc.standardized_values(pd.DataFrame(rows))
    assert [(hit["study"], hit["where"]) for hit in found] == [("s", "brake_reaction_time")]
    values = np.random.default_rng(5).normal(3, 2, 24)
    z_scores = _column("trust_rating", (values - values.mean()) / values.std())  # the SD divided by n
    assert len(dc.standardized_values(pd.DataFrame([z_scores]))) == 1


def test_converted_columns_are_read_from_the_quality_reports(tmp_path):
    folder = tmp_path / "standardized" / "s"
    folder.mkdir(parents=True)
    (folder / "a_csv-quality.json").write_text(json.dumps({
        "unit_conversions": {"RT": {"factor": 0.001}}, "scale_conversions": {"trust": {"from": [1, 5]}}}))
    (folder / "b_csv-quality.json").write_text(json.dumps({"unit_conversions": None}))
    assert dc.converted_units(tmp_path) == {"s": {"RT", "trust"}}
