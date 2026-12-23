"""The survey parsers give numeric columns, and the text of mixed columns stays."""
from __future__ import annotations

from datetime import datetime, timedelta

import openpyxl
import pandas as pd
import pytest

from opendv.survey_parsers import LimeSurveyParser, QualtricsParser, REDCapParser, _to_numbers


@pytest.mark.parametrize(("cells", "expected"), [
    (["1", "2"], [1, 2]),
    (["1", None, "3"], [1.0, None, 3.0]),
    (["1.5", "often", None], [1.5, "often", None]),
])
@pytest.mark.parametrize("dtype", ["str", object])
def test_numbers_and_text_of_a_column(cells, expected, dtype):
    result = _to_numbers(pd.Series(cells, dtype=dtype))
    assert result.astype(object).where(result.notna(), None).tolist() == expected
    assert pd.api.types.is_numeric_dtype(result) == ("often" not in cells)


def test_qualtrics_without_metadata(tmp_path):
    (tmp_path / "q.csv").write_text(
        'StartDate,Q1,Q2\nStart Date,Mental demand,Comment\n{"ImportId":"startDate"},{"ImportId":"QID1"},{"ImportId":"QID2"}\n'
        "2024-01-01,4,good\n2024-01-02,3,2\n", encoding="utf-8")
    table = QualtricsParser().parse(tmp_path / "q.csv", use_descriptions=False, keep_metadata=False)
    assert table.to_dict("list") == {"Q1": [4, 3], "Q2": ["good", 2.0]}


def test_an_unanswered_qualtrics_item_is_missing(tmp_path):
    (tmp_path / "q.csv").write_text(
        'Q1,Q2\nMental demand,Comment\n{"ImportId":"QID1"},{"ImportId":"QID2"}\n4,good\n,\n6,\n', encoding="utf-8")
    table = QualtricsParser().parse(tmp_path / "q.csv", use_descriptions=False)
    assert table["Q1"].mean() == 5 and table["Q1"].dtype == float
    assert table["Q2"].isna().tolist() == [False, True, True]


def test_dates_and_durations_of_an_excel_export_stay_as_they_are(tmp_path):
    date, duration = datetime(2024, 1, 1, 10), timedelta(minutes=5)
    workbook = openpyxl.Workbook()
    for row in (["id", "submitdate", "duration"], [1, date, duration], [2, None, duration]):
        workbook.active.append(row)
    workbook.save(tmp_path / "l.xlsx")
    table = LimeSurveyParser().parse(tmp_path / "l.xlsx")
    assert table["submitdate"][0] == date and table["submitdate"].isna().tolist() == [False, True]
    assert table["duration"].tolist() == [duration, duration]


def test_limesurvey_codes_are_shortened(tmp_path):
    (tmp_path / "l.csv").write_text("id;12X3X45SQ1\n1;4\n2;\n", encoding="utf-8")
    table = LimeSurveyParser().parse(tmp_path / "l.csv")
    assert list(table) == ["id", "q45_SQ1"]
    assert table["q45_SQ1"].mean() == 4 and table["q45_SQ1"].dtype == float


def test_redcap_columns_get_the_labels_of_the_dictionary(tmp_path):
    (tmp_path / "r.csv").write_text("record_id,md\n1,15\n2,18\n", encoding="utf-8")
    (tmp_path / "d.csv").write_text(
        "Variable / Field Name,Form Name,Field Type,Field Label\nrecord_id,main,text,Record\nmd,main,text,Mental demand\n",
        encoding="utf-8")
    table = REDCapParser().parse(tmp_path / "r.csv", data_dictionary=tmp_path / "d.csv")
    assert len(table.columns) == 2 and any("mental" in c.lower() for c in table.columns)
    assert table.iloc[:, 1].tolist() == [15, 18]
