#!/usr/bin/env python3
"""Publication-quality figures for the OpenDV-HCI cross-study analysis (CHI format).

Reads the outputs of the 88-study corpus (``analyses/opendv_corpus``): the analysis
(``multi_study_analysis.py``), the cross-study relations (``construct_relations.py``), the
harmonization shares (``value.py``) and the batch run behind them, which the analysis names in
its ``analysis_results.json``. Another run is drawn by setting OPENDV_ANALYSIS_DIR,
OPENDV_RELATIONS_DIR, OPENDV_VALUE_DIR and OPENDV_BATCH_DIR. The figures fit the ACM CHI
two-column template, each as a vector PDF for LaTeX and a 300-dpi PNG.

Run:
    python -m opendv.analysis.make_chi_figures
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml
from matplotlib.collections import PatchCollection
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

from opendv._paths import REPO_ROOT as REPO
from opendv.analysis import construct_relations as relations
from opendv.analysis.multi_study_analysis import _load_dv_measurement_metadata, participant_level

# Overridable so alternative runs can be rendered without touching the
# committed figure set.
CORPUS = REPO / "analyses" / "opendv_corpus"
ANALYSIS_DIR = Path(os.environ.get("OPENDV_ANALYSIS_DIR", CORPUS / "analysis"))
RELATIONS_DIR = Path(os.environ.get("OPENDV_RELATIONS_DIR", CORPUS / "relations"))
VALUE_DIR = Path(os.environ.get("OPENDV_VALUE_DIR", CORPUS / "value"))


def _analysed_batch_dir(analysis_dir: Path) -> Path | None:
    """The batch run the analysis read: the folder above the ``input_dir`` that
    ``analysis_results.json`` records (``<run>/standardized``), if it still has
    its ``run_summary.json``.

    Fig. 1 takes its counts from that run.
    """
    try:
        results = json.loads((analysis_dir / "analysis_results.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    recorded = results.get("input_dir") if isinstance(results, dict) else None
    if not isinstance(recorded, str) or not recorded:
        return None
    run = Path(recorded.replace("\\", "/")).parent
    if not run.is_absolute():
        run = REPO / run
    return run if (run / "run_summary.json").is_file() else None


BATCH_DIR = Path(
    os.environ.get("OPENDV_BATCH_DIR")
    or _analysed_batch_dir(ANALYSIS_DIR)
    or REPO / "data" / "processed" / "catalog_meta_analysis"
)
OUT = Path(os.environ.get("OPENDV_FIGURES_DIR", REPO / "analyses" / "figures_chi"))
OUT.mkdir(parents=True, exist_ok=True)

# ── ACM column geometry (inches) ─────────────────────────────────────────────
COL2 = 7.00   # full text width

# ── Style ────────────────────────────────────────────────────────────────────
mpl.rcParams.update({
    "figure.dpi": 150,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 8,
    "axes.titlesize": 9,
    "axes.titleweight": "bold",
    "axes.labelsize": 8,
    "axes.linewidth": 0.7,
    "axes.edgecolor": "#333333",
    "axes.grid": False,
    "xtick.labelsize": 7,
    "ytick.labelsize": 7,
    "xtick.major.width": 0.7,
    "ytick.major.width": 0.7,
    "legend.fontsize": 6.5,
    "legend.frameon": False,
    "pdf.fonttype": 42,   # editable text in PDF
    "ps.fonttype": 42,
})

INK = "#222222"
BLUE = "#2166ac"
RED = "#b2182b"
GREY = "#9aa0a6"

# ── Cluster palette (from schemas/thematic_clusters.yaml) ─────────────────────
_clusters = yaml.safe_load((REPO / "schemas" / "thematic_clusters.yaml").read_text(encoding="utf-8"))
CLUSTER_LABEL = {c["id"]: c["label"] for c in _clusters["clusters"]}
CLUSTER_LABEL["unknown"] = "Unclassified"

DV_META = _load_dv_measurement_metadata()


def dv_cluster(dv: str) -> str:
    return DV_META.get(dv, {}).get("cluster", "") or "unknown"


# ── Friendly labels ──────────────────────────────────────────────────────────
STUDY_LABEL = {
    "roads_chi25": "ROADS",
    "ehmi_for_all_chi26": "eHMI-for-All",
    "ehmi_optimization_chi25": "eHMI-Opt",
    "fact_av": "FACT-AV",
    "longitudinal_usa_germany_ehmi": "Longit. US/DE",
    "3d_display_comp_vehicle": "3D-Display",
    "fourtu_critical_ehmi": "4TU-Critical",
    "osf_cwd6h": "OSF-cwd6h",
    "road_bumps_touch": "Road-Bumps",
    "psych_conflict_handling": "Psych-Conflict",
    "running_into_traffic_chi26": "Running-Traffic",
    "scrolling_in_the_deep_chi25": "Scrolling-Deep",
}
# Short forms. Every other measure has the label of the schema.
DV_LABEL = {
    "TLX_SCORE": "NASA-TLX (overall)", "trust_rating": "Trust", "understanding_rating": "Understanding",
    "acceptance_rating": "Acceptance", "usability": "Usability (SUS)", "situational_awareness": "Situational Aware.",
    "AOA_USEFULNESS": "AOA Usefulness", "AOA_SATISFYING": "AOA Satisfying",
    "ueq_hedonic": "UEQ Hedonic", "ueq_pragmatic": "UEQ Pragmatic", "ueq_dependability": "UEQ Dependab.",
    "sts_ad_trust": "STS-AD Trust", "jian_trust": "Jian Trust",
    "sart_understanding": "SART Underst.", "sart_total": "SART Total", "sart_demand": "SART Demand",
    "sart_supply": "SART Supply",
    "tia_understanding_predictability": "TiA Underst./Pred.", "tia_trust_in_automation": "TiA Trust",
    "tia_intention_of_developers": "TiA Intention Dev.", "tia_reliability_competence": "TiA Reliab./Comp.",
    "task_completion_time": "Completion Time", "task_success": "Task Success", "hrv_rmssd": "HRV (RMSSD)",
    "aesthetics_rating": "Aesthetics", "ssq_total": "SSQ Total",
}
SCHEMA_LABEL = pd.read_csv(REPO / "schemas" / "export" / "opendv_dvs.csv").set_index("id")["label"].to_dict()


def dv_label(dv: str) -> str:
    return DV_LABEL.get(dv) or SCHEMA_LABEL.get(dv, dv).replace(" \N{EM DASH} ", " ")


def study_label(s: str) -> str:
    return STUDY_LABEL.get(s, s)


def save(fig, name: str):
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"{name}.{ext}")
    plt.close(fig)
    print(f"  wrote {name}.pdf / .png")


# ── Load artifacts ───────────────────────────────────────────────────────────
presence = pd.read_csv(ANALYSIS_DIR / "dv_presence_matrix.csv", index_col=0)
# Fig. 4 shows the primary pool, which leaves out LLM-mapped columns (written by
# `opendv analyze --exclude-llm-deduced`). There is no fallback to the
# all-mappings pool: that would put LLM-mapped rows back into the figure unnoticed.
_PRIMARY = {
    "summary": ANALYSIS_DIR / "harmonized_dv_summary_llm_excluded.csv",
    "meta": ANALYSIS_DIR / "meta_analysis_summary_llm_excluded.csv",
}
_missing = [p.name for p in _PRIMARY.values() if not p.is_file()]
if _missing:
    raise FileNotFoundError(
        f"{', '.join(_missing)} not found in {ANALYSIS_DIR}; Fig. 4 is drawn from the analysis "
        "without LLM-mapped columns. Run `opendv analyze ... --exclude-llm-deduced` first."
    )
summary_primary = participant_level(pd.read_csv(_PRIMARY["summary"]))
meta_primary = pd.read_csv(_PRIMARY["meta"])
freq = pd.read_csv(ANALYSIS_DIR / "dv_frequency.csv")
run_summary = json.loads((BATCH_DIR / "run_summary.json").read_text(encoding="utf-8"))
results = pd.DataFrame(run_summary["results"])
pooled_relations = pd.read_csv(RELATIONS_DIR / "relations_pooled.csv")
study_relations = pd.read_csv(RELATIONS_DIR / "relations_by_study.csv")

RETRIEVED = results[results["status"].isin(["completed", "partial"])]
N_WITH_DVS = int((presence.sum(axis=1) > 0).sum())
# ══════════════════════════════════════════════════════════════════════════════
# FIGURE 1 — From the files of the studies to pooled results
# ══════════════════════════════════════════════════════════════════════════════
def fig_pipeline():
    known = freq[freq["dv"].isin(DV_META)]
    stages = [
        ("studies\nwith open data", len(RETRIEVED)),
        ("tables", int(results["processed_files"].sum())),
        ("columns", int(results["total_columns"].sum())),
        ("measures\nof the schema", len(known)),
        ("of them in 2 or\nmore studies", int((known["n_studies"] >= 2).sum())),
        ("of them in 5 or\nmore studies", int((known["n_studies"] >= 5).sum())),
    ]
    fig, ax = plt.subplots(figsize=(COL2, 1.15))
    ax.set_xlim(0, len(stages))
    ax.set_ylim(0, 1)
    ax.axis("off")
    width = 0.8
    for i, (label, count) in enumerate(stages):
        color = GREY if i < 3 else BLUE
        ax.add_patch(FancyBboxPatch((i + (1 - width) / 2, 0.06), width, 0.88, facecolor="white", edgecolor=color,
                                    linewidth=1.1, boxstyle="round,pad=0,rounding_size=0.05"))
        ax.text(i + 0.5, 0.66, f"{count:,}", ha="center", va="center", fontsize=13, fontweight="bold", color=INK)
        ax.text(i + 0.5, 0.30, label, ha="center", va="center", fontsize=6.8, color=INK, linespacing=1.1)
        if i:
            ax.add_patch(FancyArrowPatch((i - 0.09, 0.5), (i + 0.09, 0.5), arrowstyle="-|>", mutation_scale=8,
                                         linewidth=1, color="#777777"))
    save(fig, "fig1_pipeline")


# ══════════════════════════════════════════════════════════════════════════════
# FIGURE 2 — Which study has which measure
# ══════════════════════════════════════════════════════════════════════════════
def fig_presence(min_studies=3):
    """Studies by measures, without questionnaire items and with measures of *min_studies* or more studies."""
    rows = freq[(freq["n_studies"] >= min_studies) & ~freq["dv"].isin(relations.item_level_dvs())]
    clusters = list(dict.fromkeys(dv_cluster(d) for d in rows["dv"]))
    order = sorted(rows["dv"], key=lambda d: (clusters.index(dv_cluster(d)), -int(presence[d].sum()), d))
    grid = presence[order].astype(bool)
    grid = grid[grid.any(axis=1)]
    grid = grid.loc[grid.sum(axis=1).sort_values(ascending=False, kind="stable").index]
    n_studies, n_dvs = grid.shape

    cell = 0.1
    fig, ax = plt.subplots(figsize=(COL2, cell * n_studies + 1.6))
    y, x = np.nonzero(grid.to_numpy())
    ax.add_collection(PatchCollection([Rectangle((j + 0.1, i + 0.12), 0.8, 0.76) for i, j in zip(y, x, strict=True)],
                                      facecolor=BLUE, edgecolor="none"))
    ax.set_xlim(0, n_dvs)
    ax.set_ylim(n_studies, 0)
    ax.set_xticks(np.arange(n_dvs) + 0.5, [f"{dv_label(d)} ({int(presence[d].sum())})" for d in order],
                  rotation=90, fontsize=6)
    ax.set_yticks(np.arange(n_studies) + 0.5, [study_label(s).replace("_", " ") for s in grid.index], fontsize=5.5)
    ax.tick_params(length=0)
    ax.hlines(np.arange(n_studies + 1), 0, n_dvs, color="#e6e6e6", linewidth=0.4, zorder=0)
    ax.vlines(np.arange(n_dvs + 1), 0, n_studies, color="#e6e6e6", linewidth=0.4, zorder=0)
    start = 0
    for cluster in clusters:
        size = sum(dv_cluster(d) == cluster for d in order)
        if start:
            ax.vlines(start, -0.5, n_studies, color="#555555", linewidth=0.8, clip_on=False)
        label = CLUSTER_LABEL[cluster] if size >= 7 else CLUSTER_LABEL[cluster].split(" ")[0]
        ax.text(start + size / 2 * (size > 1), -0.8, label,
                ha="center" if size > 1 else "left", va="bottom", fontsize=6, fontweight="bold", color=INK)
        start += size
    for side in ax.spines.values():
        side.set_visible(False)
    save(fig, "fig2_presence_matrix")


# ══════════════════════════════════════════════════════════════════════════════
# FIGURE 4 — Forest plot: NASA-TLX Mental Demand, without LLM-mapped columns
# ══════════════════════════════════════════════════════════════════════════════
def _forest_rows(dv, summary, meta):
    """Per-study rows (participants' mean answers) and the pooled estimate with its HKSJ interval."""
    sub = summary[(summary["dv"] == dv) & (summary["n"] > 1) & (summary["sd"] > 0)].copy()
    sub = sub.sort_values("mean").reset_index(drop=True)
    mrow = meta[meta["dv"] == dv].iloc[0]
    means = sub["mean"].values
    ses = sub["sd"].values / np.sqrt(sub["n"].values)
    w = 1.0 / (ses ** 2 + mrow["tau2"])
    return {
        "dv": dv, "sub": sub, "mrow": mrow, "k": len(sub), "means": means,
        "lo": means - 1.96 * ses, "hi": means + 1.96 * ses, "wpct": 100 * w / w.sum(),
        "pm": mrow["random_effects_mean"], "plo": mrow["hksj_ci95_low"], "phi": mrow["hksj_ci95_high"],
        "pi_lo": mrow.get("prediction_interval_low"), "pi_hi": mrow.get("prediction_interval_high"),
    }


def _draw_forest(axf, d, *, label_size=7.0, xlabel_size=7.5, line_width=1.3, pi_width=1.0,
                 marker_base=4.0, marker_per_pct=0.18, pooled_label="Random-effects pooled",
                 xlabel=None):
    """Study squares with 95% CIs, the pooled diamond and the prediction interval."""
    k, means, lo, hi, wpct = d["k"], d["means"], d["lo"], d["hi"], d["wpct"]
    pm, plo, phi = d["pm"], d["plo"], d["phi"]
    ys = np.arange(k, 0, -1)
    for i, y in enumerate(ys):
        axf.hlines(y, lo[i], hi[i], color=BLUE, linewidth=line_width, zorder=2)
        axf.plot(means[i], y, "s", color=BLUE, markersize=marker_base + wpct[i] * marker_per_pct, zorder=3)
    # pooled diamond
    dy = 0.0
    axf.fill([plo, pm, phi, pm], [dy, dy + 0.32, dy, dy - 0.32], color=RED, alpha=0.85, zorder=4)
    if pd.notna(d["pi_lo"]) and pd.notna(d["pi_hi"]):
        axf.hlines(dy, d["pi_lo"], d["pi_hi"], color=RED, linewidth=pi_width,
                   linestyle=(0, (4, 2)), alpha=0.6, zorder=3)
    axf.axvline(pm, color=RED, linewidth=0.7, linestyle="--", alpha=0.45)

    axf.set_yticks(list(ys) + [0])
    axf.set_yticklabels([study_label(s) for s in d["sub"]["study"]] + [pooled_label], fontsize=label_size)
    axf.get_yticklabels()[-1].set_fontweight("bold")
    axf.set_ylim(-0.7, k + 0.7)
    if xlabel is None:
        low, high = DV_META[d["dv"]]["canonical_range"]
        xlabel = f"mean answer on a scale from {low:g} to {high:g}"
    axf.set_xlabel(xlabel, fontsize=xlabel_size)
    for sp in ("top", "right"):
        axf.spines[sp].set_visible(False)
    axf.tick_params(length=2)


def fig_forest(dv="mental_demand", fname="fig4_forest_mental_demand", summary=None, meta=None):
    summary = summary_primary if summary is None else summary
    meta = meta_primary if meta is None else meta
    d = _forest_rows(dv, summary, meta)
    sub, mrow, k = d["sub"], d["mrow"], d["k"]
    means, lo, hi, wpct = d["means"], d["lo"], d["hi"], d["wpct"]
    pm, plo, phi = d["pm"], d["plo"], d["phi"]

    fig, (axf, axt) = plt.subplots(
        1, 2, figsize=(COL2, 0.165 * k + 1.1),
        gridspec_kw={"width_ratios": [3.1, 2.0], "wspace": 0.02})
    _draw_forest(axf, d, label_size=6.2, marker_base=2.4, marker_per_pct=0.5)
    ys = np.arange(k, 0, -1)

    # annotation table
    axt.axis("off")
    axt.set_xlim(0, 1)
    axt.set_ylim(-0.7, k + 0.7)
    cx = {"n": 0.02, "mean": 0.30, "w": 0.55, "ci": 0.74}
    hf = {"family": "monospace", "size": 6.6, "weight": "bold"}
    mf = {"family": "monospace", "size": 6.6}
    axt.text(cx["n"], k + 0.95, "People", fontdict=hf)
    axt.text(cx["mean"], k + 0.95, "Mean", fontdict=hf)
    axt.text(cx["w"], k + 0.95, "Weight", fontdict=hf)
    axt.text(cx["ci"], k + 0.95, "95% CI", fontdict=hf)
    axt.axhline(k + 0.65, color="#999", linewidth=0.5)
    for i, y in enumerate(ys):
        axt.text(cx["n"], y, f"{int(sub['n'].iloc[i]):>6,}", fontdict=mf, va="center")
        axt.text(cx["mean"], y, f"{means[i]:>5.2f}", fontdict=mf, va="center")
        axt.text(cx["w"], y, f"{wpct[i]:>4.1f}%", fontdict=mf, va="center")
        axt.text(cx["ci"], y, f"[{lo[i]:.1f}, {hi[i]:.1f}]", fontdict=mf, va="center")
    axt.axhline(0.45, color="#999", linewidth=0.5)
    axt.text(cx["n"], 0, f"{int(sub['n'].sum()):>6,}", fontdict={**mf, "weight": "bold"}, va="center")
    axt.text(cx["mean"], 0, f"{pm:>5.2f}", fontdict={**mf, "weight": "bold"}, va="center")
    axt.text(cx["w"], 0, "100%", fontdict={**mf, "weight": "bold"}, va="center")
    axt.text(cx["ci"], 0, f"[{plo:.1f}, {phi:.1f}]", fontdict={**mf, "weight": "bold"}, va="center")

    i2, tau2, q, qp = mrow["heterogeneity_i2_pct"], mrow["tau2"], mrow["heterogeneity_q"], mrow["q_pvalue"]
    pstr = "p < 0.001" if qp < 0.001 else f"p = {qp:.3f}"
    het = (f"Random effects ({mrow['estimator']}, HKSJ interval), k = {k} studies. "
           f"I² = {i2:.1f}%, τ² = {tau2:.2f}, Q({k - 1}) = {q:,.0f}, {pstr}. Dashed: 95% prediction interval.")
    axf.set_title(dv_label(dv), loc="left", fontsize=8.5, fontweight="bold")
    fig.text(0.5, axf.get_position().y0 - 0.48 / fig.get_figheight(), het, ha="center", va="top", fontsize=6.4,
             color="#444444")
    save(fig, fname)


# ══════════════════════════════════════════════════════════════════════════════
# FIGURE 5 — Correlations between constructs, pooled over studies
# ══════════════════════════════════════════════════════════════════════════════
def _matrix_labels(dvs):
    return {dv: dv_label(dv) for dv in dvs}


def _covered_by_one_study(pairs) -> int:
    """Most of these pairs that any single study measured."""
    wanted = {frozenset(pair) for pair in pairs}
    rows = study_relations[(study_relations["level"] == "curated")
                           & (study_relations["association"] == "between_person")]
    covered = [frozenset(pair) in wanted for pair in zip(rows["dv_x"], rows["dv_y"], strict=True)]
    return int(rows[covered].groupby("study").size().max())


def fig_relations():
    dvs = relations.matrix_dvs(pooled_relations)
    fig, ax = plt.subplots(figsize=(COL2, 0.27 * len(dvs) + 0.95))
    relations.plot_matrix(pooled_relations, ax=ax, dvs=dvs, labels=_matrix_labels(dvs))
    shown = pooled_relations[
        (pooled_relations["level"] == "curated") & (pooled_relations["association"] == "between_person")
        & (pooled_relations["k_studies"] >= relations.FINDING_MIN_K) & (pooled_relations["pair_type"] != "shared_items")
        & pooled_relations["dv_x"].isin(dvs) & pooled_relations["dv_y"].isin(dvs)]
    best = _covered_by_one_study(zip(shown["dv_x"], shown["dv_y"], strict=True))
    ax.text(1.0, 1.0, "\n".join([
        "Pooled correlation of participant means (upper number)",
        "and number of studies (lower number), 3 or more studies.",
        "Bold: false-discovery rate below 5%.",
        "Frame: 95% prediction interval excludes 0.",
        "Hatched: the total contains the item.",
        f"{len(shown)} pairs of measures; no single study has more than {best}.",
    ]), transform=ax.transAxes, ha="right", va="top", fontsize=7, color="#444444", linespacing=1.5)
    fig.tight_layout()
    save(fig, "fig5_construct_relations")


# ══════════════════════════════════════════════════════════════════════════════
# TEASER — what a shared vocabulary makes comparable
# ══════════════════════════════════════════════════════════════════════════════
def _teaser_shares(ax) -> None:
    """Study pairs that have a measure in common, by how the columns are identified."""
    table = pd.read_csv(VALUE_DIR / "poolability.csv")
    table = table[table["subset"] == "all"].set_index("strategy")
    rows = [("raw_label", "column name"), ("normalized_label", "name, case and\npunctuation ignored"),
            ("opendv", "OpenDV mapping")]
    for i, (strategy, _) in enumerate(rows):
        share = 100 * table.loc[strategy, "share_of_pairs_sharing"]
        ax.barh(i, share, height=0.55, color=BLUE if strategy == "opendv" else GREY)
        ax.text(share + 0.8, i, f"{share:.1f}%", va="center", ha="left", fontsize=6.5, color=INK)
    ax.set_yticks(range(len(rows)), [label for _, label in rows], fontsize=6.5)
    ax.set_ylim(len(rows) - 0.5, -0.5)
    ax.set_xlim(0, 42)
    ax.set_xticks([])
    ax.tick_params(length=0)
    for side in ("top", "right", "bottom"):
        ax.spines[side].set_visible(False)


def _teaser_forest(ax, dv_x: str, dv_y: str) -> str:
    """Study correlations of one pair with the pooled value; returns its statistics as text."""
    def rows(frame):
        return frame[(frame["level"] == "curated") & (frame["association"] == "between_person")
                     & (frame["dv_x"] == dv_x) & (frame["dv_y"] == dv_y)]
    studies = rows(study_relations).sort_values("r", ascending=False)
    pooled = rows(pooled_relations).iloc[0]
    y = np.arange(len(studies))
    ax.hlines(y, studies["ci95_low"], studies["ci95_high"], color=GREY, lw=1.2)
    ax.scatter(studies["r"], y, s=14, color=GREY, zorder=3)
    bottom = len(studies) + 0.2
    ax.hlines(bottom, pooled["hksj_ci95_low"], pooled["hksj_ci95_high"], color=BLUE, lw=2.2)
    ax.scatter([pooled["pooled_r"]], [bottom], marker="D", s=26, color=BLUE, zorder=3)
    ax.axvline(0, color="#777777", lw=0.7)
    names = [f"{study_label(s).replace('_', ' ')} (n = {n})" for s, n in
             zip(studies["study"], studies["n_participants"], strict=True)]
    ax.set_yticks([*y, bottom], [*names, "pooled"], fontsize=6)
    ax.set_ylim(bottom + 0.7, -0.7)
    ax.set_xlim(-1, 0.6)
    ax.set_xlabel("correlation r", fontsize=6.5)
    ax.tick_params(axis="x", labelsize=6)
    ax.tick_params(axis="y", length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    return (f"r = {pooled['pooled_r']:.2f} [{pooled['hksj_ci95_low']:.2f}, {pooled['hksj_ci95_high']:.2f}], "
            f"{int(pooled['k_studies'])} studies, I² = {pooled['heterogeneity_i2_pct']:.0f}%").replace("-", "−")


def fig_teaser():
    """Page-1 overview: (a) shared measures, (b) one relation study by study, (c) all relations."""
    dvs = relations.matrix_dvs(pooled_relations, min_pairs=8)
    fig = plt.figure(figsize=(COL2, 3.75))
    captions = dict(fontsize=7.5, fontweight="bold", color=INK, ha="left", va="top")
    fig.text(0.0, 1.0, f"(a) Pairs of the {N_WITH_DVS} studies with a\ncommon measure, matched by", **captions)
    _teaser_shares(fig.add_axes([0.155, 0.70, 0.225, 0.20]))
    fig.text(0.0, 0.64, "(b) Workload (NASA-TLX) and usability (SUS)", **captions)
    text = _teaser_forest(fig.add_axes([0.205, 0.09, 0.175, 0.47]), "TLX_SCORE", "usability")
    fig.text(0.0, 0.602, text, fontsize=6.3, color="#444444", ha="left", va="top")
    fig.text(0.43, 1.0, "(c) Correlations between measures, pooled over 3 or more studies", **captions)
    fig.text(0.43, 0.962, "Lower number: studies. Bold: false-discovery rate < 5%. "
             "Frame: prediction interval excludes 0.", fontsize=5.6, color="#444444", ha="left", va="top")
    ax = fig.add_axes([0.555, 0.175, 0.445, 0.765])
    relations.plot_matrix(pooled_relations, ax=ax, dvs=dvs, labels=_matrix_labels(dvs), text_size=5.2)
    ax.tick_params(labelsize=6)
    save(fig, "fig0_teaser")


if __name__ == "__main__":
    print(f"Output -> {OUT}")
    fig_pipeline()
    fig_presence()
    fig_forest()
    fig_relations()
    fig_teaser()
    print("Done.")
