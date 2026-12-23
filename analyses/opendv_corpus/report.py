"""Fills the result tables of the documentation from the committed outputs of the analyses.

A page marks each table with a pair of comments::

    <!-- table: poolability -->
    ...
    <!-- /table -->

Everything between the comments is replaced, so no number in these tables is typed by hand.
``--check`` changes nothing and fails when a page is out of date (used by the tests).

    python -m analyses.opendv_corpus.report [--check]
"""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Callable, Iterable
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PAGES = ("README.md", "docs/opendv_corpus.md", "docs/contribution.md", "docs/llm_use.md",
         "analyses/human_reference/README.md", "analyses/simulated_participants/README.md")
MINUS = "\N{MINUS SIGN}"
BLOCK = re.compile(r"(<!-- table: (\w+) -->\n).*?(<!-- /table -->)", re.DOTALL)


def _read(name: str) -> pd.DataFrame:
    return pd.read_csv(HERE / name)


def number(value: float, digits: int = 2) -> str:
    return f"{value:.{digits}f}".replace("-", MINUS)


def percent(value: float, digits: int = 0) -> str:
    return f"{100 * value:.{digits}f}%"


def interval(low: float, high: float, digits: int = 2) -> str:
    return f"[{number(low, digits)}, {number(high, digits)}]"


def table(header: Iterable[str], rows: Iterable[Iterable[object]]) -> str:
    header = list(header)
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(str(cell) for cell in line) + " |" for line in lines)


# ── Tables ───────────────────────────────────────────────────────────────────

NAMED = {
    "mental_demand": "NASA-TLX mental demand",
    "effort": "NASA-TLX effort",
    "frustration": "NASA-TLX frustration",
    "task_completion_time": "Task completion time",
    "SUS1": "SUS item 1",
}
PLANTED = {
    "shorter scale to 5, 7, 10 or 20": "An undeclared shorter scale that ends at 5, 7, 10 or 20",
    "shorter scale to 4, 6 or 8": "An undeclared shorter scale that ends at 4, 6 or 8",
    "shorter scale to 5, 7, 10 or 20 in one part": "A scale that ends at 5, 7, 10 or 20 in one file or column",
    "shorter scale to 4, 6 or 8 in one part": "A scale that ends at 4, 6 or 8 in one file or column",
    "reversed item": "A questionnaire item in the opposite direction (without the next two)",
    "reversed performance item": "The performance item of the NASA-TLX in the opposite direction",
    "reversed SUS item": "An item of the SUS in the opposite direction",
    "summary rows, two decimals": "Means and standard deviations below the participants, with two decimals",
    "summary rows, one decimal": "The same with one decimal",
    "summary rows, whole numbers": "The same as whole numbers",
    "wrong time unit": "Milliseconds instead of seconds or the reverse, and the header names no unit",
    "swapped measures": "The columns of two measures on the same scale exchanged",
}
IDENTIFIERS = {
    "raw_label": "Raw column name",
    "normalized_label": "Normalized name",
    "schema_aliases": "Shared schema aliases",
    "opendv": "**OpenDV mapping**",
}
POOLED = {
    "mental_demand": "NASA-TLX mental demand (0 to 20)",
    "effort": "NASA-TLX effort (0 to 20)",
    "frustration": "NASA-TLX frustration (0 to 20)",
    "TLX_SCORE": "NASA-TLX total (0 to 100)",
    "usability": "SUS usability (0 to 100)",
    "perceived_safety": "Perceived safety, Faas (\N{MINUS SIGN}3 to 3)",
    "ueq_pragmatic": "UEQ pragmatic quality (\N{MINUS SIGN}3 to 3)",
    "ueq_hedonic": "UEQ hedonic quality (\N{MINUS SIGN}3 to 3)",
    "trust_rating": "Trust rating (1 to 5)",
}
LEVELS = {
    "names": "Identical raw column names",
    "automatic": "Shared schema, header matching, instrument scoring",
    "curated": "**Study mappings (OpenDV)**",
}
RELATIONS = {
    ("TLX_SCORE", "usability", "between_person"): "NASA-TLX total and SUS usability",
    ("frustration", "usability", "between_person"): "NASA-TLX frustration and SUS usability",
    ("temporal_demand", "usability", "between_person"): "NASA-TLX temporal demand and SUS usability",
    ("AOA_SATISFYING", "usability", "between_person"): "Van der Laan satisfying and SUS usability",
    ("TLX_SCORE", "usability", "within_person"): "NASA-TLX total and SUS usability",
    ("perceived_risk", "trust_rating", "within_person"): "Perceived risk and trust",
    ("mental_demand", "perceived_safety", "within_person"): "NASA-TLX mental demand and perceived safety",
}
AUDIT = {
    "in_range": "in the canonical range",
    "rescaled": "on a common scale outside it, rescaled by the analysis",
    "not_pooled": "on no known scale, left out",
    "review_narrower_scale": "in the bottom half of the range or up to the end of a shorter scale, such as 5 of 7: "
                             "compared with the documentation of the study",
}
VENUES = {
    "sigchi": "SIGCHI conferences and journals",
    "acm_other": "Other ACM venues",
    "ieee": "IEEE venues",
    "journal_other": "Other journals and conferences",
    "no_paper": "Data repository without a paper",
}
MULTIVERSE = {**POOLED, "understanding_rating": "Understanding rating (1 to 5)"}
FACTORS = {
    "task_demand": "Higher task demand",
    "ehmi_presence": "Display on the outside of the vehicle (eHMI)",
    "situation_criticality": "More critical situation",
}
MAPPERS = {
    "names": "Word match (default)",
    "model": "Decision model `tev1:0.8b`",
    "baseline": "Generative model that must choose (old default)",
}
CHECKED = {
    "mean": "Mean",
    "spread": "Spread of the answers",
    "retest correlation": "Correlation between two answers of a person",
    "correlation": "Correlation between two measures",
    "all checks": "**All checks**",
}
PLANNED = {
    "Corpus, cautious values": "**Corpus, cautious values**",
    "Corpus, typical values": "Corpus, typical values",
    "Rule of thumb (SD a quarter of the scale, r = .5)": "Rule of thumb (SD a quarter of the scale, r = .5)",
    "One earlier study": "One earlier study",
}


def corpus() -> str:
    studies = _read("corpus_studies.csv")
    counts = pd.crosstab(studies["venue_group"], studies["study_set"])
    sets = ["development", "heldout_1", "heldout_2"]
    rows = [[label, *counts.loc[key, sets], counts.loc[key].sum()] for key, label in VENUES.items()]
    return table(["Venue", "Development", "Held-out 1", "Held-out 2", "All"],
                 [*rows, ["**All**", *counts[sets].sum(), len(studies)]])


def names() -> str:
    dvs = _read("value/harmonization_by_dv.csv").set_index("dv")
    return table(
        ["DV", "Studies", "Columns", "Distinct names", "Examples"],
        ([label, dvs.loc[dv, "studies"], dvs.loc[dv, "columns"], dvs.loc[dv, "distinct_raw_labels"],
          ", ".join(f"`{name}`" for name in str(dvs.loc[dv, "example_labels"]).split("; "))]
         for dv, label in NAMED.items()),
    )


def poolability() -> str:
    pool = _read("value/poolability.csv")
    rows = pool[pool["subset"] == "all"].set_index("strategy")
    return table(
        ["Identifier", "Measures in 3 or more studies", "in 10 or more", "Study pairs that share a measure",
         "Mean Jaccard overlap"],
        ([label, rows.loc[key, "measures_in_3plus_studies"], rows.loc[key, "measures_in_10plus_studies"],
          f"{100 * rows.loc[key, 'share_of_pairs_sharing']:.1f}%", f"{rows.loc[key, 'mean_jaccard']:.3f}"]
         for key, label in IDENTIFIERS.items()),
    )


def pooled_values() -> str:
    ref = _read("value/reference_values.csv").set_index("dv")
    return table(
        ["DV", "k (development)", "Pooled mean", "HKSJ 95% CI", "95% prediction interval", "I²"],
        ([label, f"{r.k:.0f} ({r.k_development:.0f})", number(r.random_effects_mean),
          interval(r.hksj_ci95_low, r.hksj_ci95_high),
          interval(r.prediction_interval_low, r.prediction_interval_high), f"{r.heterogeneity_i2_pct:.1f}%"]
         for dv, label in POOLED.items() for r in [ref.loc[dv]]),
    )


def multiverse() -> str:
    specs = _read("multiverse/multiverse_specifications.csv")
    default = _read("multiverse/multiverse_summary.csv").set_index("dv")
    ranges = specs.groupby(["dv", "scales"])["estimate"].agg(["min", "max"])
    return table(
        ["Measure", "k", "Default analysis", "Range, scales converted", "Range, scales as recorded"],
        ([label, default.loc[dv, "k_max"], number(default.loc[dv, "estimate_default"]),
          *(" to ".join(number(v) for v in ranges.loc[(dv, scales)]) for scales in ("harmonized", "raw"))]
         for dv, label in MULTIVERSE.items()),
    )


def effects() -> str:
    pooled = _read("analysis/contrast_meta_analysis.csv")
    labels = _labels()
    pooled["order"] = pooled["canonical_factor"].map(list(FACTORS).index)
    return table(
        ["Manipulation", "Measure", "k", "Pooled difference in SD [HKSJ 95% CI]", "I²"],
        ([FACTORS[r.canonical_factor], labels[r.dv], r.k_studies,
          f"{number(r.random_effects_mean)} {interval(r.hksj_ci95_low, r.hksj_ci95_high)}",
          f"{r.heterogeneity_i2_pct:.0f}%"]
         for r in pooled.sort_values(["order", "dv"]).itertuples()),
    )


def _labels() -> dict[str, str]:
    schema = pd.read_csv(REPO / "schemas/export/opendv_dvs.csv").set_index("id")
    return schema["label"].str.replace(" \N{EM DASH} ", ": ").to_dict()


def ladder() -> str:
    steps = _read("relations/harmonization_ladder.csv")
    steps = steps[steps["association"] == "between_person"].set_index("level")
    return table(
        ["Harmonization level", "Studies with relations", "Measure pairs in 2 or more studies", "in 3 or more",
         "Pairs of different constructs in 3 or more", "Findings", "Findings on different constructs"],
        ([label, *steps.loc[level, ["studies_with_relations", "pairs_pooled_k2", "pairs_pooled_k3",
                                    "cross_construct_pairs_k3", "findings", "cross_construct_findings"]]]
         for level, label in LEVELS.items()),
    )


def relations() -> str:
    pooled = _read("relations/relations_pooled.csv")
    pooled = pooled[pooled["level"] == "curated"]
    rows = []
    for (x, y, association), label in RELATIONS.items():
        pair = pooled[(pooled["association"] == association) & (pooled["dv_x"].isin([x, y]))
                      & (pooled["dv_y"].isin([x, y]))]
        if len(pair) != 1:
            raise ValueError(f"{len(pair)} pooled {association} relations of {x} and {y}")
        r = pair.iloc[0]
        rows.append([label, association.replace("_person", " persons"), r.k_studies,
                     f"{number(r.pooled_r)} {interval(r.hksj_ci95_low, r.hksj_ci95_high)}",
                     f"{r.heterogeneity_i2_pct:.0f}%", "yes" if r.finding else "no",
                     "yes" if r.generalizes else "no"])
    return table(["Relation", "Level", "k", "Pooled r [HKSJ 95% CI]", "I²", "Finding", "Generalizes"], rows)


def scale_audit() -> str:
    counts = _read("value/scale_audit.csv")["status"].value_counts()
    return table(["Status", "Pairs"], ([label, counts.get(key, 0)] for key, label in AUDIT.items()))


def evidence() -> str:
    pool = _read("value/poolability.csv")
    pool = pool[pool["subset"] == "all"].set_index("strategy")
    steps = _read("relations/harmonization_ladder.csv")
    steps = steps[steps["association"] == "between_person"].set_index("level")
    return table(
        ["In 88 studies with open data", "Column names", "OpenDV mapping"],
        [
            ["Names or measures behind the same dependent-variable columns",
             f"{pool.loc['normalized_label', 'distinct_measures']:,}", pool.loc["opendv", "distinct_measures"]],
            ["Pairs of studies that share a measure",
             percent(pool.loc["normalized_label", "share_of_pairs_sharing"], 1),
             percent(pool.loc["opendv", "share_of_pairs_sharing"], 1)],
            ["Measures found in 10 or more studies", pool.loc["normalized_label", "measures_in_10plus_studies"],
             pool.loc["opendv", "measures_in_10plus_studies"]],
            ["Correlations of two different constructs that can be pooled over 3 or more studies",
             steps.loc["names", "cross_construct_pairs_k3"], steps.loc["curated", "cross_construct_pairs_k3"]],
        ],
    )


def mappers() -> str:
    results = json.loads((HERE / "../decision_mapping/heldout/results.json").read_text(encoding="utf-8"))["mappers"]
    rows = []
    for key, label in MAPPERS.items():
        r = results[key]
        first = r.get("first_choice_right", r["dv_correct_share"])  # the forced choice maps its first choice
        rows.append([label, percent(first), r["mapped"], " ".join([
            percent(r["precision"]), "[" + ", ".join(percent(v) for v in r["precision_interval"]) + "]"]),
            percent(r["dv_correct_share"]), percent(r["other_mapped_share"])])
    return table(["Mapper", "First choice right", "Columns mapped, of 934", "of these right [95% CI]",
                  "Measures mapped correctly", "Other columns mapped by mistake"], rows)


def free_names() -> str:
    results = _read("../free_naming/results.csv")
    return table(
        ["Names", "Different names for 509 columns", f"Links found, of {results['shared'].iat[0]:,}", "Wrong links",
         "F1 [95% CI]"],
        ([r.names[0].upper() + r.names[1:], r.distinct_names, r.found, f"{r.wrong:,}",
          f"{number(r.f1)} {interval(r.f1_low, r.f1_high)}"] for r in results.itertuples()),
    )


def _shares(result: str, groups: Iterable[str]) -> Iterable[list[str]]:
    rows = _read("../human_reference/summary.csv").set_index(["result", "group"]).loc[result]
    for group in groups:
        r = rows.loc[group]
        yield [f"{percent(r.share, 1)} [{percent(r.low, 1)}, {percent(r.high, 1)}]", f"{r.cases:,.0f}",
               f"{r.studies:.0f}"]


def reference_checks() -> str:
    return table(["Check", "Human studies with p < .05 [95% CI]", "Checks", "Studies"],
                 ([label, *row] for label, row in zip(CHECKED.values(), _shares("p < .05", CHECKED), strict=True)))


def reference_plans() -> str:
    enough, close = _shares("planned enough", PLANNED), _shares("planned within a factor of 2", PLANNED)
    return table(["Sample planned from", "Large enough [95% CI]", "Within a factor of 2 [95% CI]"],
                 ([label, a[0], b[0]] for label, a, b in zip(PLANNED.values(), enough, close, strict=True)))


def simulated() -> str:
    human = _read("../human_reference/summary.csv").set_index(["result", "group"]).loc["p < .05", "share"]
    checks = _read("../simulated_participants/checks.csv")
    checks["low_p"] = checks["p"] < 0.05
    groups = {**{name: part for name, part in checks.groupby("check")}, "all checks": checks}
    return table(["Check", "Human studies, share with p < .05", "Simulated studies, share with p < .05", "Checks"],
                 ([label, percent(human[key]), percent(groups[key]["low_p"].mean()), len(groups[key])]
                  for key, label in CHECKED.items()))


def detectable() -> str:
    found, labels = _read("../human_reference/detectable.csv"), _labels()
    return table(
        ["Measure", "Studies", "Median participants", "Detectable difference", "in SD"],
        ([labels[r.dv], r.studies, r.median_participants,
          number(r.detectable_difference, 2 if r.detectable_difference < 2 else 1), number(r.detectable_in_sd)]
         for r in found.itertuples()),
    )


def planted_errors() -> str:
    found = _read("planted_errors.csv").set_index("error").loc[list(PLANTED)]
    return table(["Planted error", "Cases", "Studies", "Found [95% CI]"],
                 ([PLANTED[error], r.cases, r.studies, f"{percent(r.share)} [{percent(r.low)}, {percent(r.high)}]"]
                  for error, r in found.iterrows()))


TABLES: dict[str, Callable[[], str]] = {f.__name__: f for f in (
    corpus, names, poolability, pooled_values, multiverse, ladder, relations, effects, scale_audit, planted_errors,
    evidence, mappers, free_names, reference_checks, reference_plans, detectable, simulated)}


def fill(text: str) -> str:
    return BLOCK.sub(lambda m: f"{m.group(1)}{TABLES[m.group(2)]()}\n{m.group(3)}", text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--check", action="store_true", help="fail when a page is out of date")
    args = parser.parse_args(argv)
    stale = []
    for page in (REPO / name for name in PAGES):
        if not page.is_file():
            continue
        old = page.read_text(encoding="utf-8")
        new = fill(old)
        if new != old:
            stale.append(page.relative_to(REPO).as_posix())
            if not args.check:
                page.write_text(new, encoding="utf-8", newline="\n")
    print(("Out of date: " if args.check else "Updated: ") + (", ".join(stale) or "none"))
    return int(args.check and bool(stale))


if __name__ == "__main__":
    raise SystemExit(main())
