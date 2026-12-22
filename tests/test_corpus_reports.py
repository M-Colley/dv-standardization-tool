"""The scripts behind the documentation's tables and the two language-model experiments."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import pytest

from analyses.free_naming import free_naming
from analyses.human_reference.validate import share
from analyses.opendv_corpus import report
from analyses.simulated_participants import simulate
from opendv.analysis import construct_relations as relations


def test_the_tables_of_the_documentation_are_up_to_date(capsys):
    assert report.main(["--check"]) == 0, capsys.readouterr().out + "Run `python -m analyses.opendv_corpus.report`."


def test_only_the_marked_tables_are_replaced():
    text = "before\n<!-- table: scale_audit -->\nold\n<!-- /table -->\nafter\n"
    new = report.fill(text)
    assert new.startswith("before\n<!-- table: scale_audit -->\n| Status | Pairs |")
    assert new.endswith("\n<!-- /table -->\nafter\n")
    assert report.fill(new) == new


def test_a_share_has_an_interval_even_if_every_case_is_a_hit():
    study = pd.Series([1, 1, 2, 3, 4, 4])
    # Four studies: the lower limit of the exact interval is the fourth root of 0.025.
    assert share(pd.Series([True] * 6), study)["low"] == pytest.approx(0.025 ** (1 / 4))
    assert share(pd.Series([False] * 6), study)["high"] == pytest.approx(1 - 0.025 ** (1 / 4))
    mixed = share(pd.Series([True, False, True, True, False, True]), study)
    assert mixed["share"] == pytest.approx(4 / 6)
    assert mixed["low"] < mixed["share"] < mixed["high"]


def test_shared_names_count_as_links_only_for_the_same_measure():
    columns = pd.DataFrame({"study": list("aabbcc"), "dv": ["x", "y", "x", "z", "x", "y"],
                            "name": ["p", "q", "p", "q", "r", "q"]})
    links = free_naming.links(columns, "name")
    # a and b share x (found) and call y and z alike (wrong); a and c share x (missed) and y (found);
    # b and c share x (missed) and call z and y alike (wrong).
    assert links[["shared", "found", "wrong"]].sum().tolist() == [4, 2, 2]
    assert free_naming.scores(links) == pytest.approx({"recall": 0.5, "precision": 0.5, "f1": 0.5})


def test_a_missing_name_is_a_missed_link():
    columns = pd.DataFrame({"study": ["a", "b"], "dv": ["x", "x"], "name": ["", ""]})
    assert free_naming.scores(free_naming.links(columns, "name"))["recall"] == 0


def test_similar_names_are_merged_only_if_that_helps():
    columns = pd.DataFrame({"study": list("aabbcc"), "dv": ["x", "y"] * 3,
                            "name": ["mentaldemand", "trust", "mentaldemands", "trust", "mentaldemand", "usability"]})
    merged = columns.assign(merged=free_naming.merged_names(columns, "name"))
    assert merged.loc[merged["dv"] == "x", "merged"].nunique() == 1
    assert free_naming.scores(free_naming.links(merged, "merged"))["f1"] > free_naming.scores(
        free_naming.links(columns, "name"))["f1"]


def test_the_gain_compares_with_free_names_on_the_same_studies():
    columns = pd.DataFrame({"study": list("aabbcc"), "dv": ["x", "y"] * 3, "free": list("pqrspt"), "best": list("xyxyxy")})
    table = free_naming.evaluate(columns, {"free": "free", "best": "best"}, draws=50).set_index("names")
    assert table.loc["best", "f1"] == 1
    assert table.loc["free", "f1_gain"] == 0
    assert table.loc["best", "f1_gain"] == pytest.approx(1 - table.loc["free", "f1"])
    assert table.loc["best", "f1_gain_low"] > 0


def test_every_simulated_person_answers_both_conditions_of_every_task():
    prompts = pd.DataFrame(simulate.prompts())
    assert len(prompts) == 6 * 24 * 2
    assert not prompts.duplicated(["study", "participant_id", "condition"]).any()
    assert prompts["prompt"].is_unique


def test_the_matrix_shows_the_pooled_correlation_of_every_pair():
    pooled = pd.DataFrame({
        "level": "curated", "association": "between_person", "dv_x": ["effort", "effort", "frustration"],
        "dv_y": ["frustration", "usability", "usability"], "k_studies": [5, 4, 3], "pooled_r": [0.5, -0.3, -0.4],
        "pair_type": ["same_instrument", "cross_construct", "cross_construct"], "finding": [True, False, True],
        "generalizes": [True, False, False],
    })
    dvs = relations.matrix_dvs(pooled, min_pairs=1)
    assert sorted(dvs) == ["effort", "frustration", "usability"]
    fig, ax = plt.subplots()
    relations.plot_matrix(pooled, ax=ax, dvs=dvs, labels={dv: dv for dv in dvs})
    shown = " ".join(t.get_text() for t in ax.texts).replace("\N{MINUS SIGN}", "-")
    plt.close(fig)
    for value in (".50", "-.30", "-.40"):
        assert value in shown.replace("0.", ".")
