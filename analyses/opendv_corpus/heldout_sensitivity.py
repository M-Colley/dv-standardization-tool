"""Do the data corrections or a stricter interval change the decisions of the two pre-registered held-out tests?

The tests ran on frozen mappings, and their committed results stay as they are. This script repeats
their decisions on the same studies in the corrected corpus (``corrections.py``) and reports what
differs. The registered Hartung-Knapp interval can be too narrow when studies agree by chance, so
``corrected_adhoc`` repeats the decisions with a factor of at least 1
(``multi_study_analysis.pool_effects``). Run it after the corpus batch::

    python -m analyses.opendv_corpus.heldout_sensitivity --batch-dir data/processed/corpus88

The relations are computed once per batch and test (about four minutes) and reused from ``--work-dir``.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from opendv._paths import REPO_ROOT
from opendv.analysis import construct_relations, heldout, heldout_replication

OUTPUT = Path(__file__).resolve().parent / "heldout_sensitivity.json"
KEY = ["level", "association", "dv_x", "dv_y"]


def _corrected_relations(test_dir: Path, batch_dir: Path, work_dir: Path) -> Path:
    """Relations of the test's studies, computed from the corpus batch."""
    target = work_dir / test_dir.name
    pooled, batch = target / "relations_pooled.csv", batch_dir / "meta_view.csv"
    if not pooled.exists() or pooled.stat().st_mtime < batch.stat().st_mtime:
        target.mkdir(parents=True, exist_ok=True)
        manifest = yaml.safe_load((test_dir / "sources_manifest.yaml").read_text(encoding="utf-8"))
        meta_view = pd.read_csv(batch_dir / "meta_view.csv", low_memory=False)
        meta_view[meta_view["source_id"].isin([s["source_id"] for s in manifest["sources"]])].to_csv(
            target / "meta_view.csv", index=False)
        construct_relations.run(batch_dir / "standardized", target, target / "meta_view.csv", adhoc=False)
    return target


def _curated(relations: Path) -> tuple[pd.DataFrame, set[tuple[str, ...]]]:
    by_study = pd.read_csv(relations / "relations_by_study.csv")
    pooled = pd.read_csv(relations / "relations_pooled.csv")
    pooled = pooled[(pooled["level"] == "curated") & pooled["finding"].astype(bool)]
    return (by_study[by_study["level"] == "curated"].set_index([*KEY, "study"])["r"],
            {tuple(row) for row in pooled[KEY[1:]].itertuples(index=False)})


def _with_adhoc_interval(relations: Path) -> Path:
    """The same correlations per study, pooled with a Hartung-Knapp factor of at least 1."""
    target = relations / "adhoc"
    target.mkdir(exist_ok=True)
    by_study = pd.read_csv(relations / "relations_by_study.csv")
    by_study.to_csv(target / "relations_by_study.csv", index=False)
    construct_relations.pool_relations(by_study).to_csv(target / "relations_pooled.csv", index=False)
    return target


def _decide(name: str, relations: Path) -> dict[str, Any]:
    if name == "heldout":
        return heldout.run(relations, None)
    return heldout_replication.decide(relations, heldout_replication.OUT_DIR / "targets.csv")


def compare(name: str, frozen: Path, corrected: Path) -> dict[str, Any]:
    """Decisions, changed study correlations and changed findings of one test."""
    before = json.loads((REPO_ROOT / "analyses" / name / "results.json").read_text(encoding="utf-8"))
    after, adhoc = _decide(name, corrected), _decide(name, _with_adhoc_interval(corrected))
    (r_before, found_before), (r_after, found_after) = _curated(frozen), _curated(corrected)
    r = pd.concat([r_before.rename("before"), r_after.rename("after")], axis=1)
    changed = r[(r["before"] - r["after"]).abs().fillna(1) > 1e-9].reset_index()
    return {
        "decisions": {h: {"frozen": before[h]["decision"], "corrected": after[h]["decision"],
                          "corrected_adhoc": adhoc[h]["decision"]}
                      for h in ("H1", "H2", "H2b", "H4") if h in before},
        "studies_with_changed_correlations": {
            study: {"changed": int((g["before"].notna() & g["after"].notna()).sum()),
                    "removed": int(g["after"].isna().sum()), "added": int(g["before"].isna().sum())}
            for study, g in changed.groupby("study")},
        "study_correlations": len(r_before), "findings": {"frozen": len(found_before), "corrected": len(found_after)},
        "findings_lost": sorted(map(list, found_before - found_after)),
        "findings_gained": sorted(map(list, found_after - found_before)),
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--batch-dir", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, help="default: <batch-dir>/heldout_relations")
    args = parser.parse_args(argv)
    report = {}
    for name in ("heldout", "heldout_2"):
        test_dir = REPO_ROOT / "analyses" / name
        work_dir = args.work_dir or args.batch_dir / "heldout_relations"
        corrected = _corrected_relations(test_dir, args.batch_dir, work_dir)
        report[name] = compare(name, test_dir / "relations", corrected)
    OUTPUT.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(OUTPUT.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
