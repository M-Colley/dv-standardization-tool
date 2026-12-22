"""The sheet for a second person and its comparison with the curated mappings."""

import pytest

from analyses.mapping_agreement import agreement as ag


@pytest.fixture(scope="module")
def tables():
    return ag.read_table(ag.HERE / "sheet.csv"), ag.read_table(ag.CURATED)


def test_the_sheet_hides_the_curated_answers(tables):
    sheet, _ = tables
    assert (sheet[["measure", "comment"]] == "").all(axis=None)
    assert "gold" not in sheet and sheet["source_id"].value_counts().max() == 4


def test_equal_answers_agree_and_a_different_one_is_listed(tables, tmp_path):
    sheet, curated = tables
    gold = sheet.merge(curated, on=ag.KEY)["gold"]
    filled = sheet.assign(measure=[g or "None" for g in gold], alias="changed by the spreadsheet")
    filled.to_excel(tmp_path / "filled.xlsx", index=False)
    results, differ = ag.score(ag.read_table(tmp_path / "filled.xlsx"), sheet, curated, resamples=20)
    assert results["columns"] == len(sheet) and results["kappa"]["value"] == 1 and differ.empty

    filled.loc[0, "measure"], filled.loc[1, "measure"] = "usability", ""
    results, differ = ag.score(filled, sheet, curated, resamples=20)
    assert results["without_answer"] == 1
    assert differ[["id", "second"]].to_numpy().tolist() == [["1", "usability"]]


def test_an_item_stands_for_its_questionnaire():
    assert ag.measure_of("SUS1") == ag.measure_of(" Usability ") == "usability"
    assert ag.measure_of("None") == ag.NO_MEASURE
    with pytest.raises(ValueError, match="mental_demand"):
        ag.measure_of("mental demand")
