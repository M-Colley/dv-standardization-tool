"""Human reference values: variance components, sample-size planning and the comparison with human studies."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
import yaml

from opendv import human_reference as hr
from opendv._paths import SCHEMAS_DIR
from opendv.analysis.contrast_meta_analysis import FactorSpec, StudyDesign, load_study_designs


def _answers(rng, participants=4000, answers=3, sd_between=3.0, sd_within=4.0, mean=10.0):
    person = rng.normal(0, sd_between, participants)
    return pd.DataFrame({
        "participant": np.repeat(np.arange(participants), answers),
        "value": mean + np.repeat(person, answers) + rng.normal(0, sd_within, participants * answers),
    })


def test_variance_components_recover_the_simulated_values():
    sd_participants, sd_answer, r = hr.variance_components(_answers(np.random.default_rng(1)))
    assert sd_answer == pytest.approx(5.0, rel=0.03)
    assert r == pytest.approx(9 / 25, abs=0.03)
    assert sd_participants == pytest.approx(np.sqrt(9 + 16 / 3), rel=0.03)


def test_one_answer_per_participant_has_no_retest_correlation():
    data = _answers(np.random.default_rng(2), answers=1)
    sd_participants, sd_answer, r = hr.variance_components(data)
    assert sd_participants == sd_answer == pytest.approx(data["value"].std(ddof=1))
    assert np.isnan(r)


def test_required_participants_match_published_power_tables():
    # Cohen (1988): d = 0.5, 80% power, two-sided 5%: 64 per group, 34 pairs.
    assert hr.required_participants(5, 10, None) == 128
    assert hr.required_participants(5, 10, 0.5) == 34
    assert hr.required_participants(100, 1, 0.5) == 3


def _measures(n_studies=12, sd=5.0, seed=3):
    rng = np.random.default_rng(seed)
    return pd.DataFrame([{
        "study": f"s{i}", "dv": "mental_demand", "participants": 30, "answers": 90,
        "mean": rng.normal(9, 1.5), "sd_participants": sd * 0.8, "sd_answer": sd * np.exp(rng.normal(0, 0.1)),
        "retest_r": rng.uniform(0.4, 0.6), "share_lowest": 0.0, "share_highest": 0.0, "scale_note": "",
    } for i in range(n_studies)])


def test_plan_uses_the_spread_of_earlier_studies():
    reference = _measures()
    small, large = (hr.plan("mental_demand", d, reference=reference) for d in (1.0, 3.0))
    assert small.participants > large.participants
    assert small.participants_cautious > small.participants
    assert small.sd == pytest.approx(5.0, rel=0.1)
    assert hr.plan("mental_demand", 3.0, "between", reference=reference).participants > large.participants
    with pytest.raises(ValueError, match="no participant-level data"):
        hr.plan("not_a_measure", 1.0, reference=reference)
    with pytest.raises(ValueError, match="Fewer than 3"):
        hr.plan("mental_demand", 1.0, reference=reference.head(2))


def test_prediction_allows_for_the_sampling_error_of_the_new_study():
    found = hr.predict([0.1, 0.3, 0.2, 0.4, 0.25, 0.15], [0.01] * 6)
    assert found.p_value(0.8, 0.5) > found.p_value(0.8, 0.001)
    assert found.quantile(0.5) == pytest.approx(found.centre)
    assert hr.predict([0.1, 0.2], [0.01, 0.01]) is None


def _table(rng, sd_scale=1.0, participants=40):
    """Two answers per participant on the 0-20 scale, in wide format."""
    person = rng.normal(0, 3 * sd_scale, participants)
    first, second = (np.clip(9 + person + rng.normal(0, 4 * sd_scale, participants), 0, 20) for _ in range(2))
    return pd.DataFrame({"pid": np.arange(participants), "mental_demand": first, "mental_demand__dup_2": second})


def test_wide_columns_are_further_answers_and_other_scales_are_converted():
    frame = _table(np.random.default_rng(4))
    row = hr.study_measures("new", frame, frame["pid"])[0]
    assert (row["participants"], row["answers"]) == (40, 80)
    assert 0.1 < row["retest_r"] < 0.7
    percent = frame.assign(**{c: frame[c] * 5 for c in frame if c != "pid"})
    converted = hr.study_measures("new", percent, percent["pid"])[0]
    assert converted["mean"] == pytest.approx(row["mean"])
    assert "0-100" in converted["scale_note"]


def _tlx(rng, participants=30, conditions=3):
    """A long table: NASA-TLX subscales and one trust rating per participant and condition."""
    person = np.repeat(rng.normal(0, 3, participants), conditions)
    rows = participants * conditions
    subscales = ("mental_demand", "physical_demand", "temporal_demand", "performance", "effort", "frustration")
    return pd.DataFrame({
        "pid": np.repeat(np.arange(participants), conditions), "condition": np.tile(np.arange(conditions), participants),
        **{s: np.clip(9 + person + rng.normal(0, 4, rows), 0, 20).round() for s in subscales},
        "trust_rating": np.clip(3 + person / 4 + rng.normal(0, 1, rows), 1, 5).round()})


def _side_by_side(long, averaged):
    """The same answers with one row per participant. *averaged*: as the batch writes them."""
    wide = {}
    for measure in long.columns.drop(["pid", "condition"]):
        columns = long.pivot(index="pid", columns="condition", values=measure)
        names = [f"{measure}__item_{n + 1}" if averaged else measure if n == 0 else f"{measure}__dup_{n + 1}"
                 for n in columns.columns]
        wide |= dict(zip(names, columns.to_numpy().T, strict=True))
        if averaged:
            wide[measure] = columns.mean(axis=1).to_numpy()
    return pd.DataFrame(wide).assign(pid=long["pid"].unique())


def _rows(frame, design=None):
    scored = hr.msa.add_derived_scale_scores(frame)
    return pd.DataFrame(hr.study_measures("s", scored, scored["pid"], design)).set_index("dv")


def test_conditions_side_by_side_count_like_a_long_table():
    long = _tlx(np.random.default_rng(7))
    expected = _rows(long)
    assert {"TLX_SCORE", "mental_demand", "trust_rating"} <= set(expected.index)
    design = StudyDesign("s", ("pid",), conditions_as_columns=("trust_rating",))
    pd.testing.assert_frame_equal(_rows(_side_by_side(long, averaged=False)), expected)
    pd.testing.assert_frame_equal(_rows(_side_by_side(long, averaged=False), design), expected)
    pd.testing.assert_frame_equal(_rows(_side_by_side(long, averaged=True), design), expected)


def test_items_of_a_scale_count_as_one_answer():
    long = _tlx(np.random.default_rng(8))
    for averaged in (False, True):
        found = _rows(_side_by_side(long, averaged), StudyDesign("s", ("pid",)))
        assert found.loc["trust_rating", "answers"] == 30
        assert found.loc["mental_demand", "answers"] == found.loc["TLX_SCORE", "answers"] == 90


def test_answers_without_a_condition_level_are_kept():
    long = _tlx(np.random.default_rng(9))
    # Two files of one study name their time point differently; a third file has no condition column.
    late = long["pid"] >= 20
    frame = long.assign(day=long["condition"].where(~late), session=long["condition"].where(late))
    design = StudyDesign("s", ("pid",), timepoint=("day", "session"))
    pd.testing.assert_frame_equal(_rows(frame, design), _rows(long))
    factor = FactorSpec("day", "within", {"day": None})
    found = _rows(frame.assign(day=frame["day"].astype("string")), StudyDesign("s", ("pid",), (factor,)))
    assert (found["participants"] == 30).all()


def test_compare_names_measures_whose_columns_count_as_separate_answers():
    frame = _side_by_side(_tlx(np.random.default_rng(10)), averaged=False)
    table = hr.compare(frame, "pid")
    assert table.attrs["separate_answers"] == ["trust_rating"]  # an item of the NASA-TLX has no items


def test_compare_flags_answers_that_vary_too_little():
    reference = _measures(), pd.DataFrame(columns=hr.RELATION_COLUMNS)

    def spread(frame):
        rows = pd.DataFrame(hr.study_measures("new", frame, frame["pid"]), columns=hr.MEASURE_COLUMNS)
        table = hr.compare_tables(rows, pd.DataFrame(columns=hr.RELATION_COLUMNS), reference)
        return table.set_index("check").loc["spread"]

    rng = np.random.default_rng(5)
    assert not spread(_table(rng))["flag"]
    assert spread(_table(rng, sd_scale=0.2))["flag"]
    constant = _table(rng).assign(mental_demand=10.0, mental_demand__dup_2=10.0)
    assert spread(constant)["flag"]
    assert spread(constant)["p"] == pytest.approx(1 / 13)  # none of the 12 human studies has constant answers


def test_compare_reads_raw_names_and_scores_questionnaires():
    rng = np.random.default_rng(6)
    frame = pd.DataFrame({"pid": np.arange(30), **{f"SUS{i}": rng.integers(1, 6, 30) for i in range(1, 11)},
                          "Mental Demand": rng.integers(0, 21, 30)})
    assert {"usability", "mental_demand"} <= set(hr.compare(frame, "pid")["measure"])


def test_compare_names_the_columns_that_it_leaves_out(tmp_path, capsys):
    rng = np.random.default_rng(6)
    frame = pd.DataFrame({"pid": np.arange(30), **{f"SUS{i}": rng.integers(1, 6, 30) for i in range(1, 11)},
                          "effort": rng.integers(0, 21, 30), "How demanding?": rng.integers(0, 21, 30),
                          "Alter": rng.integers(20, 60, 30)})
    assert hr.compare(frame, "pid").attrs["not_compared"] == ["How demanding?", "Alter"]
    table, mapping = tmp_path / "answers.csv", tmp_path / "mapping.yaml"
    frame.to_csv(table, index=False)
    mapping.write_text('"How demanding?": mental_demand\nmissing_values: []\n', encoding="utf-8")
    assert hr.main(["compare", str(table), "--participant", "pid", "--mapping", str(mapping)]) == 0
    out, err = capsys.readouterr()
    assert all(measure in out for measure in ("mental_demand", "effort", "usability"))
    assert "also applies: missing_values" in err and "Not compared: Alter." in err


def test_conditions_as_columns_name_measures_with_a_scale():
    declared = {dv for design in load_study_designs().studies.values() for dv in design.conditions_as_columns}
    assert declared and declared <= hr._scales().keys()


def test_shipped_reference_names_only_schema_measures():
    measures, pairs = hr.load_reference()
    schema = yaml.safe_load((SCHEMAS_DIR / "standard_dv_mapping.yaml").read_text(encoding="utf-8"))
    dvs = {d["id"] for d in schema["dvs"]}
    assert list(measures.columns) == hr.MEASURE_COLUMNS
    assert list(pairs.columns) == hr.RELATION_COLUMNS
    assert set(measures["dv"]) | set(pairs["dv_x"]) | set(pairs["dv_y"]) <= dvs
    assert not measures.duplicated(["study", "dv"]).any()
    assert measures["participants"].min() >= hr.MIN_PARTICIPANTS
    assert hr.describe("mental_demand")["studies"] >= 20
