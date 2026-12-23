"""Measures whose column holds a few text cells must stay in the analysis, visibly."""

import numpy as np
import pandas as pd
import pytest

from opendv import data_checks
from opendv.analysis import multi_study_analysis as msa


def _numbers(values, dv="trust_rating"):
    return msa._canonical_numeric_frame(pd.DataFrame({dv: values}))


def test_an_average_of_answers_keeps_the_scale_of_the_answers():
    # The averages reach 5.5, which fits the 1-5 scale of trust_rating within its tolerance.
    answers = pd.DataFrame({"trust_rating": [1, 7, 4, 3], "trust_rating__dup_2": [2, 4, 4, 3]})
    summary = msa.harmonized_summary({"s": answers}, harmonize_scales=True).iloc[0]
    assert summary["scale_note"] == "rescaled 1.0-7.0 -> 1.0-5.0"
    assert summary["mean"] == pytest.approx(1 + (3.5 - 1) * 4 / 6)
    items = pd.DataFrame({"trust_rating": [1.5, 5.5], "trust_rating__item_1": [1, 7], "trust_rating__item_2": [2, 4]})
    assert msa.harmonized_summary({"s": items}, harmonize_scales=True).iloc[0]["scale_note"].startswith("rescaled 1.0-7")


def test_items_of_a_questionnaire_share_their_scale():
    answers = pd.DataFrame({"mental_demand": [10.0, 80, 55], "physical_demand": [0.0, 20, 10]})
    summary = msa.harmonized_summary({"s": answers}, harmonize_scales=True).set_index("dv")
    assert summary.loc["physical_demand", "mean"] == pytest.approx(2.0)  # 10 of 100, on the scale to 20
    alone = msa.harmonized_summary({"s": answers[["physical_demand"]]}, harmonize_scales=True)
    assert alone.iloc[0]["mean"] == pytest.approx(10.0)


def test_a_total_computed_from_the_items_stands_before_a_weighted_one():
    items = ["mental_demand", "physical_demand", "temporal_demand", "performance", "effort", "frustration"]
    answers = pd.DataFrame(np.arange(24.0).reshape(4, 6) * 4, columns=items)
    raw = answers.mean(axis=1)
    scored = msa.add_derived_scale_scores(answers.assign(TLX_SCORE=raw + 9))
    assert msa._canonical_numeric_frame(scored)["TLX_SCORE"].tolist() == pytest.approx(raw.tolist())
    # A study's own total with more values is kept, because the items lack some participants.
    scored.loc[0, ["mental_demand", "nasa_tlx_score"]] = np.nan
    assert msa._canonical_numeric_frame(scored)["TLX_SCORE"].tolist() == pytest.approx((raw + 9).tolist())


def test_a_nine_point_scale_starts_at_one():
    assert msa._detect_scale_range(pd.Series([1, 9]), (1.0, 7.0)) == (1.0, 9.0)
    assert msa._detect_scale_range(pd.Series([0, 9]), (1.0, 5.0)) == (0.0, 9.0)


def test_counts_and_shares_are_not_pooled():
    summary = msa.harmonized_summary({"s": pd.DataFrame({"error_rate": [0.0, 3.0, 1.0]})}, harmonize_scales=True)
    assert summary.iloc[0]["n"] == 0
    assert summary.iloc[0]["scale_note"].startswith("not pooled")


def test_standardized_values_are_not_pooled():
    seconds = pd.Series([2.1, 3.4, 5.9, 4.2, 2.8])
    z_scores = (seconds - seconds.mean()) / seconds.std()
    assert msa.is_standardized(z_scores)
    assert msa.is_standardized((seconds - seconds.mean()) / seconds.std(ddof=0))
    assert not msa.is_standardized(seconds)
    assert not msa.is_standardized(pd.Series([-1.0, 1.0]))  # two values say nothing
    studies = {"z": pd.DataFrame({"takeover_time": z_scores}), "s": pd.DataFrame({"takeover_time": seconds})}
    summary = msa.harmonized_summary(studies, harmonize_scales=True).set_index("study")
    assert summary["n"].to_dict() == {"z": 0, "s": 5}
    assert summary.loc["z", "scale_note"].startswith("not pooled: standardized values")


def test_the_pooled_table_says_whether_the_studies_share_a_scale():
    rows = [{"study": study, "dv": dv, "n": 20, "mean": mean, "sd": 1.0, "scale_note": ""}
            for dv in ("trust_rating", "task_completion_time") for study, mean in (("a", 3.0), ("b", 4.0))]
    pooled = msa.meta_analysis_summary(pd.DataFrame(rows)).set_index("dv")
    assert pooled["fixed_scale"].to_dict() == {"trust_rating": True, "task_completion_time": False}


def test_single_text_cells_become_missing():
    out = _numbers(["How much do you trust the system?", *[1, 5, 3] * 9])
    assert out["trust_rating"].notna().sum() == 27
    assert np.isnan(out["trust_rating"].iloc[0])


@pytest.mark.parametrize("values", [["low", "high", 3] * 9, ["yes"] * 27, [None] * 27])
def test_text_columns_are_no_measures(values):
    assert _numbers(values).empty


def test_true_and_false_count_only_on_a_scale_from_0_to_1():
    values = [True, False, None] * 9
    assert _numbers(values, "task_success")["task_success"].mean() == 0.5
    assert _numbers(values).empty


def test_dates_are_no_numbers():
    assert _numbers(pd.date_range("2026-01-01", periods=9), "task_completion_time").empty


def test_the_data_check_names_text_cells():
    columns = ["source_id", "dataset_id", "original_alias", "canonical_dv", "n", "n_text"]
    table = pd.DataFrame([["a", "t.csv", "Trust", "trust_rating", 27, 1], ["b", "t.csv", "Trust", "trust_rating", 9, 9],
                          ["b", "t.csv", "Age", "meta_demographic_age", 9, 9]], columns=columns)
    few, many = data_checks.text_cells(table)
    assert "they count as missing" in few["finding"]
    assert "can be missing from the analysis" in many["finding"]
    assert data_checks.text_cells(table.drop(columns="n_text")) == []
