"""Model Context Protocol server: the schema, the mapping check and the human reference for LLM agents.

    pip install "opendv-hci[mcp] @ git+https://github.com/M-Colley/dv-standardization-tool"
    claude mcp add opendv -- opendv mcp

An agent that plans a study, writes its questionnaire or analyses its data otherwise invents names
and scales for the dependent variables, differently in every session. With these tools it uses the
shared measures, checks its mapping against the schema, plans the sample from the spread earlier
studies found and compares a data set with them.

The server runs on the user's machine and only reads. ``inspect_table`` returns column names and
value summaries; text is quoted only when at least three rows share it. Rows never leave the machine.
"""

from __future__ import annotations

import contextlib
import functools
import sys
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from opendv import __version__

INSTRUCTIONS = """\
OpenDV holds a schema of dependent variables (DVs) in human-computer interaction research and reference
values from open data sets of human studies.
To design a study: find_measures, then describe_measure (scale, direction, items, scoring), then plan_sample.
To map a data file: inspect_table, choose a DV only when the definition fits the column, map everything that is
no DV to a meta_* name, then check_study_mapping and fix its warnings.
To check collected or simulated answers: compare_with_human_studies. A flag is a reason to look at the scale,
the item direction and the mapping. It is no proof of an error."""

MAX_COLUMNS = 200
#: Rows that must share a text value before it is quoted.
MIN_SHARED = 3

server = MCPServer("opendv", title="OpenDV", version=__version__, instructions=INSTRUCTIONS, log_level="WARNING")


def _tool(function: Callable[..., Any]) -> Callable[..., Any]:
    """Register a read-only tool. Printed progress goes to stderr, because stdout carries the protocol.
    Errors in the input reach the agent as text, so it can correct the call."""

    @functools.wraps(function)
    def run(*args: Any, **kwargs: Any) -> Any:
        try:
            with contextlib.redirect_stdout(sys.stderr):
                return function(*args, **kwargs)
        except (ValueError, KeyError, OSError) as exc:
            raise ToolError(f"{type(exc).__name__}: {exc}") from exc

    return server.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))(run)


@functools.lru_cache(maxsize=1)
def _vocabulary() -> dict[str, Any]:
    from opendv.mapping_check import load_vocabulary

    return load_vocabulary()


def _entry(measure: str) -> dict[str, Any]:
    dvs = _vocabulary()["dvs"]
    if measure not in dvs:
        closest = ", ".join(hit["measure"] for hit in find_measures(measure, 3))
        raise ValueError(f"{measure!r} is no measure of the schema. Closest: {closest}")
    return dvs[measure]


@_tool
def find_measures(text: str, limit: int = 5) -> list[dict[str, Any]]:
    """Measures of the schema closest to a construct, a question text or a column name.

    The search compares words, so describe the construct in English."""
    from opendv.dv_retrieval import get_retriever

    dvs = _vocabulary()["dvs"]
    return [{"measure": dv, "definition": dvs[dv].get("definition"),
             "scale": (dvs[dv].get("measurement") or {}).get("canonical_range"), "match": round(score, 2)}
            for dv, score in get_retriever().rank(text, k=max(1, min(limit, 20))) if score > 0]


@_tool
def describe_measure(measure: str) -> dict[str, Any]:
    """Definition, scale, direction, column names, items and scoring of a measure, and what human studies found."""
    from opendv import human_reference
    from opendv.instruments import load_instruments

    entry = _entry(measure)
    measurement = entry.get("measurement") or {}
    instruments = []
    for instrument in load_instruments():
        scores = [s for s in instrument.scores if s.dv == measure]
        if not scores and measure not in instrument.items:
            continue
        instruments.append({
            "name": instrument.label, "citation": instrument.citation,
            "answer_scales": [list(coding) for coding in instrument.codings],
            "items": [{"id": i.id, "reversed": i.key < 0, "wording": i.wording[0] if i.wording else None}
                      for i in instrument.items.values()],
            "scoring": [{"items": list(s.items), "aggregate": s.aggregate, "centering": s.centering,
                         "multiplier": s.multiplier} for s in scores],
        })
    try:
        reference = human_reference.describe(measure)
    except ValueError:
        reference = None
    return {
        "measure": measure, "label": entry.get("label"), "definition": entry.get("definition"),
        "cluster": entry.get("cluster"), "scale": measurement.get("canonical_range"),
        "unit": measurement.get("primary_unit"), "direction": measurement.get("direction"),
        "column_names": [str(a) for a in entry.get("aliases") or []][:12],
        "instruments": instruments, "human_studies": reference,
    }


@_tool
def inspect_table(path: str, columns: list[str] | None = None, candidates: int = 5) -> dict[str, Any]:
    """Columns of a local data file with a summary of their values and the closest measures of the schema.

    The candidates are matches on the name only. Many columns contain no measure (conditions, ids, demographics)."""
    from opendv.convert_dv import load_input_file
    from opendv.decision_mapping import column_evidence, describe_values
    from opendv.dv_retrieval import get_retriever

    table = load_input_file(path)
    table.columns = [str(c) for c in table.columns]
    names = list(dict.fromkeys(columns or table.columns))
    unknown = [n for n in names if n not in table.columns]
    if unknown:
        raise ValueError(f"The file has no column {', '.join(unknown[:5])}")
    retriever, dvs, rows, seen = get_retriever(), _vocabulary()["dvs"], [], {}
    for evidence in column_evidence(table, names[:MAX_COLUMNS]):
        series = table.loc[:, evidence.name]
        series = series.iloc[:, 0] if series.ndim > 1 else series
        found = [dv for dv, score in retriever.rank(evidence.name, k=max(1, min(candidates, 15))) if score > 0]
        seen.update({dv: dvs[dv].get("definition") for dv in found})
        rows.append({"column": evidence.name, "values": describe_values(series, min_count=MIN_SHARED),
                     "candidates": found})
    out: dict[str, Any] = {"rows": len(table), "columns": rows, "definitions": seen}
    if len(names) > MAX_COLUMNS:
        out["note"] = f"{len(names) - MAX_COLUMNS} further columns are not shown; ask for them with `columns`"
    return out


@_tool
def check_study_mapping(mapping_yaml: str, override_standard_aliases: bool = False) -> dict[str, Any]:
    """Check a study mapping (YAML text, `column name: measure`) against the schema before it is used.

    Set override_standard_aliases when the manifest entry sets it."""
    from opendv.mapping_check import check_mapping

    report = check_mapping(Path("mapping.yaml"), text=mapping_yaml, vocabulary=_vocabulary(),
                           override_standard_aliases=override_standard_aliases)
    report.pop("mapping")
    return report


@_tool
def plan_sample(measure: str, difference: float, design: Literal["within", "between"] = "within",
                power: float = 0.8, alpha: float = 0.05) -> dict[str, Any]:
    """Participants needed to find a raw difference between two conditions, from the spread human studies found.

    `difference` is the smallest difference of interest in points of the measure's scale. `participants` uses the
    typical study, `participants_cautious` a spread that 80% of new studies stay below."""
    from opendv.human_reference import plan

    _entry(measure)
    return asdict(plan(measure, difference, design, power, alpha))


@_tool
def compare_with_human_studies(path: str, participant_column: str,
                               mapping: dict[str, str] | None = None) -> dict[str, Any]:
    """Compare the answers in a local file with human studies: means, spread, retest and between-measure correlations.

    For answers that a language model simulated, and for finding mis-scaled or wrongly mapped columns in real data.
    `mapping` gives raw column names and their measures, in addition to the names of the schema.
    `not_compared` lists the columns that no check covers. `separate_answers` lists the measures with several
    columns, which count as conditions. Average them first if they are the items of one scale."""
    from opendv.convert_dv import load_input_file
    from opendv.human_reference import compare

    table = compare(load_input_file(path), participant_column, mapping)
    flagged = table[table["flag"]].drop(columns="flag").round(3)
    return {"checks": len(table), "measures": sorted(set(table.loc[table["check"] == "spread", "measure"])),
            "flagged": flagged.to_dict(orient="records"), "not_compared": table.attrs["not_compared"],
            "separate_answers": table.attrs["separate_answers"]}


@server.resource("opendv://measures", mime_type="text/csv")
def measures() -> str:
    """Every measure of the schema with its definition, scale, direction and column names."""
    from opendv.schema_export import records, to_csv

    return to_csv(records()[1])


def main(argv: list[str] | None = None) -> int:
    if argv:
        print(__doc__, file=sys.stderr)
        return 0 if argv[0] in ("-h", "--help") else 2
    server.run()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
