"""The MCP server, called through an in-process client as an agent would."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("mcp")

from mcp import Client, StdioServerParameters

from opendv.mcp_server import server


def _call(tool, **arguments):
    async def run():
        async with Client(server) as client:
            return await client.call_tool(tool, arguments)

    result = asyncio.run(run())
    if result.is_error:
        raise AssertionError(result.content[0].text)
    content = result.structured_content
    return content["result"] if set(content) == {"result"} else content


def test_tools_are_read_only_and_documented():
    async def run():
        async with Client(server) as client:
            return (await client.list_tools()).tools, (await client.read_resource("opendv://measures")).contents[0].text

    tools, measures = asyncio.run(run())
    assert {t.name for t in tools} == {"find_measures", "describe_measure", "inspect_table", "check_study_mapping",
                                       "plan_sample", "compare_with_human_studies"}
    assert all(t.description and t.annotations.read_only_hint for t in tools)
    assert "mental_demand" in measures


def test_design_a_study():
    assert "mental_demand" in [hit["measure"] for hit in _call("find_measures", text="mental demand of the task")]
    usability = _call("describe_measure", measure="usability")
    sus = usability["instruments"][0]
    assert len(sus["items"]) == 10
    assert [i["reversed"] for i in sus["items"]] == [False, True] * 5
    assert usability["human_studies"]["studies"] >= 5
    small, large = (_call("plan_sample", measure="usability", difference=d) for d in (5, 15))
    assert small["participants"] > large["participants"]


def test_errors_in_the_input_reach_the_agent(tmp_path):
    with pytest.raises(AssertionError, match="mental_demand"):
        _call("describe_measure", measure="mental_demnd")
    with pytest.raises(AssertionError, match="missing.csv"):
        _call("inspect_table", path=str(tmp_path / "missing.csv"))


def test_inspect_table_keeps_names_and_free_text_out(tmp_path):
    rng = np.random.default_rng(0)
    path = tmp_path / "answers.csv"
    pd.DataFrame({"Name": [f"Person {i}" for i in range(12)], "Condition": ["A", "B"] * 6,
                  "Mental Demand": rng.integers(0, 21, 12)}).to_csv(path, index=False)
    columns = {c["column"]: c for c in _call("inspect_table", path=str(path))["columns"]}
    assert "Person" not in columns["Name"]["values"]
    assert "A, B" in columns["Condition"]["values"]
    assert columns["Mental Demand"]["candidates"][0] == "mental_demand"


def test_check_a_mapping_and_compare_a_data_set(tmp_path):
    report = _call("check_study_mapping", mapping_yaml="MD: mental_demnd\nage: meta_demographic_age\n")
    assert "mental_demand" in report["warnings"][0]["message"]
    path = tmp_path / "simulated.csv"
    pd.DataFrame({"id": range(40), "md": [10, 11] * 20}).to_csv(path, index=False)
    result = _call("compare_with_human_studies", path=str(path), participant_column="id",
                   mapping={"md": "mental_demand"})
    assert result["measures"] == ["mental_demand"]
    assert "spread" in [f["check"] for f in result["flagged"]]


def test_the_command_speaks_the_protocol_over_stdio(tmp_path):
    """Printed progress of the analysis code must not reach stdout."""
    path = tmp_path / "answers.csv"
    pd.DataFrame({"id": range(20), "mental_demand": range(20)}).to_csv(path, index=False)
    command = StdioServerParameters(command=sys.executable, args=["-m", "opendv.cli", "mcp"],
                                    cwd=Path(__file__).resolve().parents[1])

    async def run():
        async with Client(command, read_timeout_seconds=120) as client:
            return await client.call_tool("compare_with_human_studies",
                                          {"path": str(path), "participant_column": "id"})

    result = asyncio.run(run())
    assert not result.is_error
    assert result.structured_content["measures"] == ["mental_demand"]
