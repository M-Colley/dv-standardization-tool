"""Map dataset columns to canonical DVs with a local decision model.

The generative backend (:mod:`opendv.llm_utils`) asks a model to name one of eight candidate
DVs and offers no way to decline. Most columns of a study file are no dependent variable, so
that forced choice sends conditions, demographics and logs to a wrong DV. A decision model
scores every option of a multiple-choice question in one pass and returns their probabilities
(Ollama's ``/v1/systemone``, https://docs.ollama.com/capabilities/decision). This module

* adds the option ``none_of_these``;
* shows the model what a curator looks at first: the definition of every candidate, the
  column's values, the columns around it and the file name;
* combines the model's probabilities with the similarity between the column name and the DV
  (:class:`Weights`, fitted on the development studies), so that a probability states how often
  such an answer is right;
* accepts a DV only above a probability threshold and returns all probabilities, so that a
  person can review the uncertain columns.

The model runs in a local Ollama server, so no data leaves the machine. ``--model none`` uses
the names alone and needs no server::

    ollama pull tev1:0.8b
    opendv suggest study.csv --yaml > study_mapping.yaml
    opendv check-mapping study_mapping.yaml

How the settings were chosen and how well they do on unseen studies:
``analyses/decision_mapping/``.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, field, replace
from functools import lru_cache
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pandas as pd
import yaml
from scipy.special import softmax

from opendv._extras import install_hint
from opendv._paths import SCHEMAS_DIR
from opendv.dv_retrieval import DvDefinition, get_retriever, load_dv_definitions
from opendv.llm_plausibility import (
    canonical_ranges_from_schema,
    check_llm_suggestion,
    data_rejection_reason,
    name_rejection_reason,
    normalize_name,
    profile_columns,
    rating_scale_dvs_from_schema,
)
from opendv.schema_utils import load_schema

DEFAULT_MODEL = "tev1:0.8b"
QUESTION = "Which outcome measure does `column` contain?"
NONE_OPTION = "none_of_these"
NONE_TEXT = "Something else."
WEIGHTS_PATH = SCHEMAS_DIR / "decision_weights.yaml"
#: Key of the weights that use the column names alone.
NAMES_ONLY = "none"
#: Smallest probability that enters a logarithm.
FLOOR = 1e-6
#: ``{question: {option: probability}}`` for one request.
Answers = dict[str, dict[str, float]]
#: ``(model, state, questions) -> Answers``.
Asker = Callable[[str, Any, Mapping[str, Any]], Answers]


class DecisionBackendError(RuntimeError):
    """The Ollama server or the requested model cannot answer."""


@dataclass(frozen=True)
class DecisionSettings:
    """What the model is shown and when its answer is accepted."""

    candidates: int = 15  # canonical DVs offered next to none_of_these
    example_names: int = 3  # column names of other studies per candidate
    neighbours: int = 4  # columns shown on each side
    show_file: bool = True
    threshold: float = 0.5  # smallest probability of an accepted DV


@dataclass(frozen=True)
class Weights:
    """Conditional logit over the options of one column.

    The utility of a DV is ``model * log(p) + match * similarity`` and that of ``none_of_these``
    is ``model * log(p) + none``, where ``p`` is the model's probability of the option."""

    model: float = 1.0
    match: float = 0.0
    none: float = 0.0


@lru_cache(maxsize=1)
def fitted_weights() -> dict[str, Weights]:
    """Weights per model, fitted by ``python -m opendv.analysis.decision_benchmark fit``."""
    if not WEIGHTS_PATH.exists():
        return {}
    return {name: Weights(**row) for name, row in yaml.safe_load(WEIGHTS_PATH.read_text(encoding="utf-8")).items()}


@dataclass(frozen=True)
class ColumnEvidence:
    """What is known about one column before anybody maps it."""

    name: str
    values: str = ""
    before: tuple[str, ...] = ()
    after: tuple[str, ...] = ()
    file: str = ""


@dataclass(frozen=True)
class Decision:
    """The answer for one column. ``dv`` is None when no candidate passes the threshold or a rule of
    ``schemas/llm_plausibility_rules.yaml`` speaks against it (``note`` names the rule)."""

    column: str
    dv: str | None
    probability: float
    best: str
    probabilities: dict[str, float] = field(default_factory=dict)
    note: str = ""


# ── Evidence ─────────────────────────────────────────────────────────────────

def _short(text: object, limit: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 3].rstrip() + "..."


def describe_values(series: pd.Series, max_listed: int = 8, min_count: int = 1) -> str:
    """One line on the values of a column: range or examples, and how many differ.

    Text values are quoted only when at least *min_count* rows share them, so a summary that
    leaves the machine can keep names and free-text answers out."""
    values = series.dropna()
    if values.empty:
        return "no values"
    numeric = pd.to_numeric(values.astype(str).str.strip().str.replace(",", ".", regex=False), errors="coerce")
    distinct = int(values.nunique())
    if numeric.notna().mean() >= 0.9:
        numbers = numeric.dropna()
        whole = "whole numbers" if (numbers % 1 == 0).all() else "decimal numbers"
        if distinct <= max_listed:
            return f"{whole}: " + ", ".join(f"{v:g}" for v in sorted(numbers.unique()))
        return f"{whole} from {numbers.min():g} to {numbers.max():g}, {distinct} different values"
    counts = values.astype(str).value_counts()
    examples = ", ".join(_short(v, 30) for v in counts.index[counts >= min_count][:4])
    return f"text, {distinct} different values" + (f", for example {examples}" if examples else "")


def column_evidence(df: pd.DataFrame, columns: Iterable[str], settings: DecisionSettings | None = None,
                    file: str = "") -> list[ColumnEvidence]:
    """Evidence for the named columns of *df* (the first of duplicated names)."""
    settings = settings or DecisionSettings()
    names = [str(c) for c in df.columns]
    evidence = []
    for column in columns:
        i = names.index(str(column))
        evidence.append(ColumnEvidence(
            name=names[i],
            values=describe_values(df.iloc[:, i]),
            before=tuple(names[max(0, i - settings.neighbours): i]),
            after=tuple(names[i + 1: i + 1 + settings.neighbours]),
            file=file,
        ))
    return evidence


# ── Questions ────────────────────────────────────────────────────────────────

@lru_cache(maxsize=4)
def _definitions(schema_path: str | None = None) -> dict[str, DvDefinition]:
    definitions = load_dv_definitions(Path(schema_path)) if schema_path else load_dv_definitions()
    return {d.dv_id: d for d in definitions}


def candidate_text(definition: DvDefinition, example_names: int, exclude_alias: str | None = None) -> str:
    """Definition of a DV plus column names other studies used for it."""
    held_out = normalize_name(exclude_alias) if exclude_alias else None
    names = [a for a in definition.aliases if normalize_name(a) != held_out][:example_names]
    text = definition.definition or definition.names
    return f"{text} Column names: {', '.join(_short(n, 40) for n in names)}." if names else text


def build_request(evidence: ColumnEvidence, candidates: Sequence[str], settings: DecisionSettings,
                  exclude_alias: str | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """State and question for one column. The question names the fields of the state in backticks,
    as in the API's documentation."""
    before = evidence.before[-settings.neighbours:] if settings.neighbours else ()
    state: dict[str, Any] = {
        "column": _short(evidence.name, 300),
        "values": evidence.values,
        "columns_before": [_short(n, 80) for n in before],
        "columns_after": [_short(n, 80) for n in evidence.after[: settings.neighbours]],
    }
    if settings.show_file and evidence.file:
        state["file"] = _short(evidence.file, 100)
    definitions = _definitions()
    criteria = {dv: candidate_text(definitions[dv], settings.example_names, exclude_alias) for dv in candidates}
    return state, {"measure": {"type": "choice", "instructions": QUESTION,
                               "criteria": {**criteria, NONE_OPTION: NONE_TEXT}}}


def shortlist(column: str, k: int, exclude_alias: str | None = None) -> dict[str, float]:
    """The *k* canonical DVs whose definitions are closest to a column name, with their similarity."""
    return dict(get_retriever().rank(column, k=k, exclude_alias=exclude_alias))


def combine(similarity: Mapping[str, float], answers: Mapping[str, float] | None,
            weights: Weights) -> dict[str, float]:
    """Probability of every option from the name match and, if given, the model's *answers*."""
    options = [*similarity, NONE_OPTION]
    utility = np.array([weights.match * value for value in similarity.values()] + [weights.none])
    if answers is not None:
        utility += weights.model * np.log([max(answers.get(option, 0.0), FLOOR) for option in options])
    return dict(zip(options, softmax(utility).tolist(), strict=True))


# ── Asking ───────────────────────────────────────────────────────────────────

def _ollama() -> ModuleType:
    """The client of the local server, which the extra ``llm`` installs."""
    try:
        import ollama
    except ModuleNotFoundError as exc:
        raise DecisionBackendError(install_hint("ollama", "llm")) from exc
    return ollama


def require_model(model: str, host: str | None = None) -> None:
    """Raise :class:`DecisionBackendError` unless a local Ollama server has *model*."""
    ollama = _ollama()
    try:
        ollama.Client(host=host).show(model)
    except ollama.ResponseError as exc:
        raise DecisionBackendError(f"{model}: {exc.error}. Run `ollama pull {model}`.") from exc
    except (ConnectionError, OSError) as exc:
        raise DecisionBackendError(f"No Ollama server answers ({exc}). Start Ollama and try again.") from exc


def ollama_asker(host: str | None = None, keep_alive: str = "10m", timeout: float = 600.0) -> Asker:
    """Ask a local Ollama server (``OLLAMA_HOST``, default http://127.0.0.1:11434)."""
    ollama = _ollama()
    client = ollama.Client(host=host, timeout=timeout)

    def ask(model: str, state: Any, questions: Mapping[str, Any]) -> Answers:
        try:
            response = client.systemone(model, state, questions, keep_alive=keep_alive)
        except ollama.ResponseError as exc:
            hint = f" Run `ollama pull {model}`." if exc.status_code == 404 else ""
            raise DecisionBackendError(f"{model}: {exc.error}{hint}") from exc
        except (ConnectionError, OSError) as exc:
            raise DecisionBackendError(f"No Ollama server answers ({exc}). Start Ollama and try again.") from exc
        return {name: dict(answer.probabilities) for name, answer in response.answers.items()}

    return ask


def decide(probabilities: Mapping[str, float], column: str, threshold: float) -> Decision:
    """Accept the likeliest option when it is a DV and reaches *threshold*."""
    best = max(probabilities, key=lambda option: probabilities[option])
    accepted = best != NONE_OPTION and probabilities[best] >= threshold
    return Decision(column=column, dv=best if accepted else None, probability=float(probabilities[best]),
                    best=best, probabilities=dict(probabilities))


@lru_cache(maxsize=1)
def _plausible_values() -> tuple[dict[str, tuple[float, float]], frozenset[str]]:
    """Canonical range per DV and the DVs that are rating scales."""
    schema = load_schema(SCHEMAS_DIR / "standard_dv_mapping.yaml")
    return canonical_ranges_from_schema(schema), rating_scale_dvs_from_schema(schema)


class DecisionMapper:
    """Maps columns with a decision model and the name match, one request per column.

    ``model=None`` uses the name match alone."""

    def __init__(self, model: str | None = DEFAULT_MODEL, settings: DecisionSettings | None = None,
                 asker: Asker | None = None, weights: Weights | None = None) -> None:
        self.model = model
        self.settings = settings or DecisionSettings()
        self.weights = weights or fitted_weights().get(model or NAMES_ONLY, Weights())
        self._ask = asker or (ollama_asker() if model else None)

    def ask(self, evidence: ColumnEvidence,
            exclude_alias: bool = False) -> tuple[dict[str, float], dict[str, float] | None]:
        """Name match of every candidate and the model's probabilities, before they are combined.

        With *exclude_alias* the column's own name is removed from every definition first
        (leave-alias-out evaluation)."""
        held_out = evidence.name if exclude_alias else None
        similarity = shortlist(evidence.name, self.settings.candidates, held_out)
        if self.model is None or self._ask is None:
            return similarity, None
        state, questions = build_request(evidence, list(similarity), self.settings, held_out)
        return similarity, self._ask(self.model, state, questions)["measure"]

    def map_column(self, evidence: ColumnEvidence) -> Decision:
        return decide(combine(*self.ask(evidence), self.weights), evidence.name, self.settings.threshold)

    def map_table(self, df: pd.DataFrame, columns: Iterable[str] | None = None, file: str = "") -> list[Decision]:
        """One decision per named column (default: every column).

        The batch's plausibility rules apply: identifiers, demographics, conditions and text are not
        asked about, and a DV whose range does not fit the values is not accepted."""
        names = [str(c) for c in (df.columns if columns is None else columns)]
        profiles = profile_columns(df, names)
        ranges, rating_scales = _plausible_values()
        decisions = []
        for evidence in column_evidence(df, names, self.settings, file):
            profile = profiles[evidence.name]
            reason = name_rejection_reason(evidence.name, map(str, df.columns)) or data_rejection_reason(profile)
            if reason:
                decisions.append(Decision(evidence.name, None, 0.0, NONE_OPTION, note=reason))
                continue
            decision = self.map_column(evidence)
            if decision.dv:
                hit = check_llm_suggestion(evidence.name, decision.dv, profile, ranges, rating_scales=rating_scales)
                decision = replace(decision, dv=None, note=hit["reason"]) if hit else decision
            decisions.append(decision)
        return decisions


def suggest(df: pd.DataFrame, mapper: DecisionMapper, file: str = "") -> list[Decision]:
    """One decision per column of a table without a mapping. Names that the schema lists are taken
    over, as in the batch, and *mapper* decides about the others."""
    from opendv.convert_dv import load_schema as load_names

    known = load_names(str(SCHEMAS_DIR / "standard_dv_mapping.yaml"))["mapping"]
    listed = {c: known.get(c) or known.get(c.lower()) for c in map(str, df.columns)}
    asked = {d.column: d for d in mapper.map_table(df, [c for c, dv in listed.items() if not dv], file)}
    return [asked.get(c) or Decision(c, dv, 1.0, dv, {dv: 1.0}, "name in the schema") for c, dv in listed.items()]


def draft_mapping(decisions: Iterable[Decision], shown: int = 3) -> str:
    """A study mapping (YAML) with the accepted DVs. The other columns are comments that name
    their likeliest measures, for a person to decide."""
    lines = ["# Draft by `opendv suggest`. Check every line, then run `opendv check-mapping`."]
    for d in decisions:
        if d.dv:
            entry = yaml.safe_dump({d.column: d.dv}, allow_unicode=True, width=float("inf")).strip()
            lines.append(f"{entry}  # {d.note or format(d.probability, '.2f')}")
            continue
        ranked = sorted(((p, dv) for dv, p in d.probabilities.items() if dv != NONE_OPTION), reverse=True)[:shown]
        guesses = ", ".join(f"{dv} {p:.2f}" for p, dv in ranked)
        lines.append(f"# {_short(d.column, 100)}: " + "; ".join(filter(None, [
            f"skipped ({d.note})" if d.note and not ranked else f"undecided ({d.note})" if d.note else "undecided",
            guesses])))
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("table", type=Path, help="CSV, TSV, Excel, SPSS or Parquet file")
    parser.add_argument("--model", default=DEFAULT_MODEL,
                        help="Ollama decision model, or 'none' for the column names alone (default: %(default)s)")
    parser.add_argument("--threshold", type=float, default=DecisionSettings.threshold,
                        help="smallest probability of an accepted DV (default: %(default)s)")
    form = parser.add_mutually_exclusive_group()
    form.add_argument("--yaml", action="store_true", help="give a draft study mapping")
    form.add_argument("--json", action="store_true", help="give every probability as JSON")
    parser.add_argument("--output", type=Path, metavar="FILE", help="write to a new file (UTF-8) instead of the screen")
    args = parser.parse_args(argv)
    if args.output and args.output.exists():
        parser.error(f"{args.output} exists already")
    from opendv.convert_dv import load_input_file

    try:
        mapper = DecisionMapper(None if args.model == NAMES_ONLY else args.model,
                                DecisionSettings(threshold=args.threshold))
        decisions = suggest(load_input_file(args.table), mapper, args.table.name)
    except DecisionBackendError as exc:
        print(f"{exc}\nThe option --model none uses the column names alone.", file=sys.stderr)
        return 1
    if args.json:
        text = json.dumps([asdict(d) for d in decisions], indent=1, ensure_ascii=False) + "\n"
    elif args.yaml:
        text = draft_mapping(decisions)
    else:
        text = "".join(f"{_short(d.column, 50):50}  {d.dv or '-':32}  {d.probability:.2f}  "
                       f"({d.note or 'best: ' + d.best})\n" for d in decisions)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
