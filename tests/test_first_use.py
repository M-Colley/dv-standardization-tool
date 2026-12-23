"""The first commands of a new user: messages, mapping files and the example in the README."""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path
from types import ModuleType

import pandas as pd
import pytest
import yaml

from opendv import cli
from opendv import header_matching as hm
from opendv import run_batch_standardization as rb
from opendv.data_loaders import load_input_file, spreadsheet_engine
from opendv.mapping_check import read_mapping

REPO = Path(__file__).resolve().parents[1]
SCHEMA = REPO / "schemas" / "standard_dv_mapping.yaml"


@pytest.fixture
def folder(tmp_path, monkeypatch):
    """A folder outside the repository with a table, its mapping and a manifest."""
    (tmp_path / "data").mkdir()
    pd.DataFrame({"participant_id": range(1, 7), "Größe": [1, 5, 9, 12, 4, 7]}).to_csv(
        tmp_path / "data" / "answers.csv", index=False)
    (tmp_path / "mapping.yaml").write_text("Größe: mental_demand\n", encoding="utf-8")
    source = {"source_id": "study", "source_type": "local_path", "location": "data", "mapping_path": "mapping.yaml"}
    (tmp_path / "studies.yaml").write_text(yaml.safe_dump({"sources": [source]}), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def opendv(monkeypatch, *argv: str) -> object:
    """The exit code of a command, or the message that it stops with."""
    monkeypatch.setattr(sys, "argv", ["opendv", *argv])
    with pytest.raises(SystemExit) as stop:
        cli.main()
    return stop.value.code


# ── packages of the extras ───────────────────────────────────────────────────

@pytest.mark.parametrize(("package", "extra", "argv"), [
    ("ollama", "llm", ["suggest", "data/answers.csv"]),
    ("mcp", "mcp", ["mcp"]),
    ("streamlit", "ui", ["ui"]),
    ("ollama", "llm", ["batch", "--manifest", "studies.yaml", "--output-dir", "out", "--llm-backend", "decision"]),
    ("transformers", "transformers",
     ["batch", "--manifest", "studies.yaml", "--output-dir", "out", "--llm-backend", "generative"]),
])
def test_a_command_names_the_extra_that_it_needs(folder, monkeypatch, capsys, package, extra, argv):
    for name in [package, *(m for m in sys.modules if m.startswith(f"{package}."))]:
        monkeypatch.setitem(sys.modules, name, None)
    monkeypatch.delitem(sys.modules, "opendv.mcp_server", raising=False)
    message = f"{opendv(monkeypatch, *argv)}{capsys.readouterr().err}"
    assert f"The extra {extra} installs it" in message and f"opendv-hci[{extra}] @ git+https://" in message
    assert not (folder / "out" / "run_summary.json").exists()


def test_an_old_version_of_a_package_is_named(monkeypatch):
    monkeypatch.setitem(sys.modules, "mcp.server", ModuleType("mcp.server"))  # without MCPServer, as in mcp 1.x
    monkeypatch.delitem(sys.modules, "opendv.mcp_server", raising=False)
    message = opendv(monkeypatch, "mcp")
    assert "MCPServer" in message and "The package mcp is missing or too old." in message


def test_question_texts_without_the_sentence_model_name_the_extra_and_the_option(monkeypatch):
    monkeypatch.setitem(sys.modules, "sentence_transformers", None)
    hm._encoder.cache_clear()
    questions = [f"How much did you like part {i} of it?" for i in range(6)]
    with pytest.raises(ModuleNotFoundError, match=r"opendv-hci\[transformers\].*--no-header-matching"):
        hm.match_headers(questions, questions, {})


# ── file types ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("name", ["table.xls", "table.ods"])
def test_the_installation_reads_older_excel_and_opendocument_tables(name):
    table = load_input_file(str(REPO / "tests" / "fixtures" / name))
    assert table.to_dict("list") == {
        "participant_id": [1, 2, 3], "Größe": [4.5, 5.0, 6.0], "condition": ["A", "B", "A"]}
    assert len(load_input_file(str(REPO / "tests" / "fixtures" / name), options={"sheet": 0, "skip_rows": [0]})) == 2


def test_the_content_of_a_spreadsheet_decides_how_it_is_read(tmp_path):
    pd.DataFrame({"participant_id": [1, 2]}).to_excel(tmp_path / "new.xlsx", index=False)
    new = (tmp_path / "new.xlsx").rename(tmp_path / "new.xls")
    old = Path(shutil.copy(REPO / "tests" / "fixtures" / "table.xls", tmp_path / "old.xlsx"))
    assert [spreadsheet_engine(new), spreadsheet_engine(old)] == ["openpyxl", "calamine"]
    assert [len(load_input_file(str(new))), len(load_input_file(str(old)))] == [2, 3]


@pytest.mark.parametrize("options", [None, {"sheet": 0}])
def test_a_file_that_is_no_spreadsheet_is_named(tmp_path, options):
    (tmp_path / "export.xls").write_text("a\tb\n1\t2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="export.xls.*Cannot detect file format"):
        load_input_file(str(tmp_path / "export.xls"), options=options)


# ── the study mapping ────────────────────────────────────────────────────────

def test_a_relative_mapping_path_starts_at_the_source_the_folder_or_the_package(folder):
    def find(name: str) -> Path:
        return rb._resolve_repository_mapping_path(folder / "data", [], name)

    assert find("mapping.yaml") == (folder / "mapping.yaml").resolve()
    assert find("schemas/roads_chi25_mapping.yaml") == (rb.SCHEMAS_DIR / "roads_chi25_mapping.yaml").resolve()
    (folder / "data" / "mapping.yaml").write_text("a: mental_demand\n", encoding="utf-8")
    assert find("mapping.yaml") == (folder / "data" / "mapping.yaml").resolve()
    with pytest.raises(FileNotFoundError, match="other.yaml"):
        find("other.yaml")


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16"])  # Windows PowerShell 5.1 writes `>` as UTF-16
def test_the_mapping_can_have_either_encoding(folder, encoding):
    path = folder / "mapping.yaml"
    path.write_text("Größe: mental_demand\n", encoding=encoding)
    assert read_mapping(path) == [("Größe", "mental_demand")]
    summary = rb.run_batch(folder / "studies.yaml", folder / "out", SCHEMA, fair_export=False)
    assert summary["results"][0]["mapped_dv_columns"] == 1


def test_a_study_fails_if_its_mapping_cannot_be_read(folder, monkeypatch, capsys, caplog):
    (folder / "mapping.yaml").write_text("Größe: [mental_demand\n", encoding="utf-8")
    assert opendv(monkeypatch, "batch", "--manifest", "studies.yaml", "--output-dir", "out") == 1
    result = json.loads((folder / "out" / "run_summary.json").read_text(encoding="utf-8"))["results"][0]
    assert result["status"] == "failed" and "mapping.yaml" in result["message"]
    # Nothing was standardized, so there is nothing to export and no second error.
    assert "FAIR export failed" not in caplog.text


def test_suggest_writes_a_file_that_the_other_commands_read(folder, monkeypatch, capsys):
    pd.DataFrame({"Körpergröße": [1, 2], "trust_rating": [3, 4]}).to_csv(folder / "a.csv", index=False)
    argv = ["suggest", "a.csv", "--model", "none", "--yaml", "--output", "draft.yaml"]
    assert opendv(monkeypatch, *argv) == 0
    assert "Körpergröße" in (folder / "draft.yaml").read_text(encoding="utf-8")
    assert read_mapping(folder / "draft.yaml") == [("trust_rating", "trust_rating")]
    assert opendv(monkeypatch, *argv) == 2  # the draft may hold corrections
    assert "exists already" in capsys.readouterr().err


# ── the manifest and the README ──────────────────────────────────────────────

def test_a_missing_manifest_is_named(folder, monkeypatch):
    assert "other.yaml does not exist" in opendv(monkeypatch, "batch", "--manifest", "other.yaml")


def test_the_example_of_the_readme_needs_no_file_of_the_repository(folder):
    text = (REPO / "README.md").read_text(encoding="utf-8")
    (folder / "studies.yaml").write_text(re.search(r"```yaml\n(sources:.*?)```", text, re.DOTALL)[1], encoding="utf-8")
    sources = rb.load_manifest(folder / "studies.yaml")
    assert sources == rb.load_manifest(REPO / "sources_manifest_example.yaml")
    for source in sources:
        assert source["location"].startswith("https://")
        assert rb._resolve_repository_mapping_path(folder, [], source["mapping_path"]).parent == rb.SCHEMAS_DIR.resolve()


def test_a_comparison_without_common_measures_prints_no_empty_table(folder, monkeypatch, capsys):
    assert opendv(monkeypatch, "reference", "compare", "data/answers.csv", "--participant", "participant_id") == 0
    out = capsys.readouterr()
    assert "Not compared: Größe" in f"{out.out}{out.err}" and "Empty DataFrame" not in out.out
