"""The decision mapper and its benchmark, with a stand-in for the model."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest
import yaml

from opendv import decision_mapping as dm
from opendv.analysis import decision_benchmark as bench


def _asker(right: dict[str, str], p: float = 0.9, log: list | None = None):
    """A model that gives *p* to the right option and shares the rest."""

    def ask(model, state, questions):
        options = list(questions["measure"]["criteria"])
        if log is not None:
            log.append((model, state, options))
        answer = right.get(state["column"], dm.NONE_OPTION)
        rest = (1 - p) / (len(options) - 1)
        return {"measure": {o: p if o == answer else rest for o in options}}

    return ask


# ── evidence and request ─────────────────────────────────────────────────────

def test_values_are_described_without_dumping_them():
    assert dm.describe_values(pd.Series([1, 2, 2, None])) == "whole numbers: 1, 2"
    assert dm.describe_values(pd.Series(["1,5", "2,5"])) == "decimal numbers: 1.5, 2.5"
    assert dm.describe_values(pd.Series(range(50))) == "whole numbers from 0 to 49, 50 different values"
    assert dm.describe_values(pd.Series([None, None])) == "no values"
    names = pd.Series(["Ann", "Bob", "Cy"] + ["yes"] * 4)
    assert "Ann" in dm.describe_values(names)
    assert dm.describe_values(names, min_count=3) == "text, 4 different values, for example yes"


def test_evidence_holds_the_neighbours_and_the_file():
    df = pd.DataFrame([[1, 2, 3, 4]], columns=["id", "MD", "PD", "TD"])
    settings = dm.DecisionSettings(neighbours=1)
    (evidence,) = dm.column_evidence(df, ["PD"], settings, "tlx.csv")
    assert (evidence.before, evidence.after, evidence.file) == (("MD",), ("TD",), "tlx.csv")


def test_the_request_offers_none_and_hides_the_name_under_test():
    evidence = dm.ColumnEvidence("mental demand", "whole numbers: 1, 2", file="a.csv")
    settings = dm.DecisionSettings()
    state, questions = dm.build_request(evidence, ["mental_demand"], settings)
    criteria = questions["measure"]["criteria"]
    assert list(criteria) == ["mental_demand", dm.NONE_OPTION]
    assert state["file"] == "a.csv"
    definition = dm._definitions()["mental_demand"]
    alias = definition.aliases[0]
    assert alias in dm.candidate_text(definition, 3)
    assert alias not in dm.candidate_text(definition, 3, alias).split("Column names:")[1].split(", ")


# ── combination and decision ─────────────────────────────────────────────────

def test_combine_is_the_model_alone_with_unit_weights():
    answers = {"effort": 0.6, "frustration": 0.1, dm.NONE_OPTION: 0.3}
    combined = dm.combine({"effort": 0.2, "frustration": 0.9}, answers, dm.Weights())
    assert combined == pytest.approx(answers)


def test_combine_without_a_model_uses_the_name_match():
    combined = dm.combine({"effort": 0.8, "frustration": 0.1}, None, dm.Weights(match=10, none=5))
    assert max(combined, key=combined.get) == "effort"
    assert sum(combined.values()) == pytest.approx(1)
    combined = dm.combine({"effort": 0.2, "frustration": 0.1}, None, dm.Weights(match=10, none=5))
    assert max(combined, key=combined.get) == dm.NONE_OPTION


def test_a_dv_needs_the_threshold():
    p = {"effort": 0.45, "frustration": 0.3, dm.NONE_OPTION: 0.25}
    assert dm.decide(p, "x", 0.5).dv is None
    assert dm.decide(p, "x", 0.4).dv == "effort"
    assert dm.decide({"effort": 0.4, dm.NONE_OPTION: 0.6}, "x", 0.3).dv is None


def test_a_table_is_mapped_and_drafted_as_a_mapping():
    df = pd.DataFrame({"mental demand of the task": [1, 5, 9], "zzz": [4, 5, 6]})
    mapper = dm.DecisionMapper("m", asker=_asker({"mental demand of the task": "mental_demand"}), weights=dm.Weights())
    decisions = mapper.map_table(df, file="tlx.csv")
    assert [d.dv for d in decisions] == ["mental_demand", None]
    text = dm.draft_mapping(decisions)
    assert yaml.safe_load(text) == {"mental demand of the task": "mental_demand"}
    assert "# zzz: undecided" in text


def test_a_draft_takes_over_the_names_of_the_schema():
    df = pd.DataFrame({"SUS_total": [70, 82.5, 65], "mental demand of the task": [1, 5, 9]})
    mapper = dm.DecisionMapper("m", asker=_asker({"mental demand of the task": "mental_demand"}), weights=dm.Weights())
    decisions = dm.suggest(df, mapper)
    assert [(d.column, d.dv) for d in decisions] == [("SUS_total", "usability"),
                                                     ("mental demand of the task", "mental_demand")]
    assert "SUS_total: usability  # name in the schema" in dm.draft_mapping(decisions)


def test_the_plausibility_rules_apply_and_are_named():
    df = pd.DataFrame({"participant_id": [1, 2, 3], "remarks": ["a", "b", "c"], "effort (ms)": [900, 1200, 4000]})
    asked = []

    def ask(model, state, questions):
        asked.append(state["column"])
        return _asker({"effort (ms)": "effort"})(model, state, questions)

    decisions = dm.DecisionMapper("m", asker=ask, weights=dm.Weights()).map_table(df)
    assert asked == ["effort (ms)"]
    assert [d.dv for d in decisions] == [None, None, None]
    assert [d.note for d in decisions] == ["identifier", "non_numeric", "out_of_range"]
    text = dm.draft_mapping(decisions)
    assert "# participant_id: skipped (identifier)" in text
    assert "# effort (ms): undecided (out_of_range); effort" in text


def test_the_command_works_without_a_server(tmp_path, capsys):
    path = tmp_path / "answers.csv"
    pd.DataFrame({"Mental demand (0-20)": [1, 2, 3], "zzz": [1, 2, 3]}).to_csv(path, index=False)
    assert dm.main([str(path), "--model", "none", "--json"]) == 0
    decisions = {d["column"]: d for d in json.loads(capsys.readouterr().out)}
    assert decisions["Mental demand (0-20)"]["best"] == "mental_demand"
    assert decisions["zzz"]["dv"] is None


def test_a_missing_server_is_named(tmp_path, capsys, monkeypatch):
    def refuse(*_):
        raise dm.DecisionBackendError("No Ollama server answers.")

    monkeypatch.setattr(dm, "ollama_asker", lambda: refuse)
    path = tmp_path / "answers.csv"
    pd.DataFrame({"Effort (0-20)": [1, 2]}).to_csv(path, index=False)
    assert dm.main([str(path)]) == 1
    assert "--model none" in capsys.readouterr().err


# ── batch ────────────────────────────────────────────────────────────────────

@pytest.fixture
def batch(tmp_path, monkeypatch):
    """Run the batch on two tables whose columns no mapping covers."""
    from opendv import run_batch_standardization as rb

    source = tmp_path / "input"
    source.mkdir()
    for name in ("a.csv", "b.csv"):
        pd.DataFrame({"participant_id": range(1, 7), "How demanding was it mentally": [1, 5, 9, 12, 4, 7],
                      "Colour shown": ["red", "blue"] * 3}).to_csv(source / name, index=False)
    manifest = tmp_path / "manifest.yaml"
    manifest.write_text(yaml.safe_dump({"sources": [{
        "source_id": "study", "source_type": "local_path", "location": str(source), "include_globs": ["*.csv"],
    }]}), encoding="utf-8")
    log = []
    monkeypatch.setattr(dm, "ollama_asker", lambda: _asker({"How demanding was it mentally": "mental_demand"}, log=log))
    monkeypatch.setattr(rb, "require_model", lambda model: None)
    monkeypatch.setattr(dm, "fitted_weights", lambda: {dm.NAMES_ONLY: dm.Weights(0, 10, 3)})

    def run(backend, **kwargs):
        out = tmp_path / f"out_{backend}_{kwargs.get('workers', 1)}"
        if backend:
            kwargs["llm_backend"] = backend
        summary = rb.run_batch(manifest, out, dm.SCHEMAS_DIR / "standard_dv_mapping.yaml",
                               fair_export=False, header_matching=False, **kwargs)
        return summary, out, log

    return run


@pytest.mark.parametrize("workers", [1, 2])
def test_the_batch_maps_with_the_decision_model(batch, workers):
    summary, out, log = batch("decision", workers=workers)
    for table in ("a_csv", "b_csv"):
        columns = pd.read_csv(out / "standardized" / "study" / f"{table}-standardized.csv").columns
        assert "mental_demand" in columns
    # One request per column name and source, although two tables have the column.
    assert [state["column"] for _, state, _ in log] == ["How demanding was it mentally"]
    assert log[0][1]["columns_after"] == ["Colour shown"]
    suggestions = pd.read_csv(out / "column_suggestions.csv")
    assert suggestions["accepted_dv"].tolist() == ["mental_demand"]
    assert suggestions["dv_1"].tolist() == ["mental_demand"]
    assert suggestions["probability_1"].iat[0] > 0.5
    assert (summary["llm_backend"], summary["llm_models_used"]) == ("decision", [dm.DEFAULT_MODEL])


def test_the_batch_maps_with_the_names_alone_by_default(batch):
    summary, out, log = batch(None)
    assert (log, summary["llm_backend"], summary["llm_models_used"]) == ([], "names", [])
    assert (out / "column_suggestions.csv").is_file()


@pytest.mark.parametrize(("backend", "message"), [("names", "uses no model"), ("other", "must be one of")])
def test_the_batch_refuses_a_model_it_would_ignore(batch, backend, message):
    with pytest.raises(ValueError, match=message):
        batch(backend, preferred_models=["m"])


def test_the_batch_stops_early_without_a_model(batch, monkeypatch):
    from opendv import run_batch_standardization as rb

    def missing(model):
        raise dm.DecisionBackendError(f"{model}: not found. Run `ollama pull {model}`.")

    monkeypatch.setattr(rb, "require_model", missing)
    with pytest.raises(dm.DecisionBackendError, match="ollama pull"):
        batch("decision")


# ── benchmark ────────────────────────────────────────────────────────────────

NAMES = {"dv": "mental_demand", "curated_non_dv": None}


def _items(studies: int = 12, per_study: int = 6) -> list[dict]:
    rows = []
    for s in range(studies):
        for i in range(per_study):
            kind = "dv" if i % 2 else "curated_non_dv"
            rows.append({"source_id": f"s{s}", "dataset_id": "a.csv", "alias": f"mental demand {i}" if i % 2 else f"q{i}",
                         "label_kind": kind, "gold": NAMES[kind],
                         "evidence": {"name": f"mental demand {i}" if i % 2 else f"q{i}", "values": "", "before": [],
                                      "after": [], "file": ""},
                         "profile": {"n_values": 9, "n_numeric": 9, "minimum": 0.0, "maximum": 20.0, "binary": False},
                         "pre_rejection": "identifier" if i == 0 else None})
    return rows


def _answers(rows: list[dict], p: float = 0.9, output=None) -> list[dict]:
    right = {r["alias"]: r["gold"] for r in rows if r["gold"]}
    return bench.ask(rows, "m", dm.DecisionSettings(), output, _asker(right, p))


def test_ask_skips_rejected_columns_and_resumes(tmp_path):
    rows, log, output = _items(2), [], tmp_path / "answers.jsonl"
    first = bench.ask(rows[:6], "m", dm.DecisionSettings(), output, _asker({}, log=log))
    assert (len(first), len(log)) == (5, 5)
    both = bench.ask(rows, "m", dm.DecisionSettings(), output, _asker({}, log=log))
    assert (len(both), len(log)) == (10, 10)
    assert len(output.read_text(encoding="utf-8").splitlines()) == 10
    assert set(both[0]["match"]) | {dm.NONE_OPTION} == set(both[0]["probabilities"])


def test_fitted_weights_recover_the_generating_model():
    rng = np.random.default_rng(1)
    truth = dm.Weights(model=0.7, match=4.0, none=1.5)
    answers = []
    for i in range(4000):
        match = {f"dv{j}": float(v) for j, v in enumerate(rng.uniform(0, 1, 5))}
        p = dict(zip([*match, dm.NONE_OPTION], rng.dirichlet(np.ones(6)).tolist(), strict=True))
        combined = dm.combine(match, p, truth)
        gold = rng.choice(list(combined), p=list(combined.values()))
        answers.append({"source_id": f"s{i % 20}", "label_kind": "other" if gold == dm.NONE_OPTION else "dv",
                        "gold": gold, "match": match, "probabilities": p})
    fitted = bench.fit_weights(answers)
    assert (fitted.model, fitted.match, fitted.none) == pytest.approx((0.7, 4.0, 1.5), abs=0.35)
    assert bench.fit_weights(answers, use_model=False).model == 0


def test_a_dv_that_was_not_offered_counts_as_none():
    answer = {"label_kind": "dv", "gold": "effort", "match": {"frustration": 0.1}, "probabilities": {}}
    assert bench.right_option(answer) == dm.NONE_OPTION


def test_evaluate_compares_with_the_baseline():
    rows = _items()
    items = pd.DataFrame([{**{k: r[k] for k in bench.KEY}, "final_checked": "effort"} for r in rows])
    report, frame, bins = bench.evaluate(rows, _answers(rows), items, "m", cross_validate=True)
    assert report["mappers"]["model"]["dv_correct_share"] == 1
    assert report["mappers"]["model"]["other_mapped_share"] == 0
    assert report["mappers"]["model"]["first_choice_right"] == 1
    assert report["mappers"]["model"]["net_benefit"] == 0.5  # half of the columns are DVs and all are right
    assert report["mappers"]["baseline"]["dv_correct_share"] == 0
    assert report["mappers"]["baseline"]["net_benefit"] == -1
    first_choice = report["tests"]["A_first_choice_model_vs_baseline"]
    assert first_choice["p"] < 0.01
    assert first_choice["p_holm"] >= first_choice["p"]
    assert report["tests"]["B_net_benefit_model_vs_baseline"]["difference"] == 1.5
    assert frame.loc[frame["alias"] == "q0", "predicted"].isna().all()
    assert set(bins["mapper"]) == {"model", "names"}
    json.dumps(bench._plain(report))


def test_a_dv_outside_the_value_range_is_not_accepted():
    rows = _items(2)
    for r in rows:
        r["profile"] = {**r["profile"], "maximum": 5000.0}
    answers = _answers(rows)
    combined = [dm.combine(a["match"], a["probabilities"], dm.Weights()) for a in answers]
    assert bench.predictions(rows, answers, combined)["predicted"].isna().all()
    assert bench.predictions(rows, answers, combined, checks=False)["predicted"].notna().any()
