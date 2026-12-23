"""Corrected copies of held-out mappings, for the corpus analysis only.

The held-out mappings are frozen with their pre-registered tests and are not revised
(``docs/preregistration_heldout_relations*.md``). A scale audit of the corpus (2026-11-15) found
NASA-TLX columns that the frozen mappings send to schema DVs on another scale than the DV's: the
mappings' own notes give the scale (1-10, 1-9, 1-7, 0-1) but no ``scale_conversions``, and the
analysis cannot see a narrower scale that lies inside the DV's range. Pooled as they are, they pull
the corpus's NASA-TLX means down.

A second audit (2026-12-22) compared every study with the reference values of the others and looked for
summary rows and mixed scales (``opendv check-data``). It found five more: a shared alias took a
NASA-TLX item in two studies, one study recorded the NASA-TLX on two scales, the NASA-TLX performance
item ran against the schema's direction in two studies, and two tables hold column means below their
participants. It also found undeclared scales that the first audit had missed: ratings from 1 to 5 fill
the upper half of a scale from 1 to 7, and ratings from 1 to 9 or 1 to 10 were read as starting at 0.
A comparison of the units named in the column headers with the units of the DVs found three studies with
milliseconds or meters where the DV is in seconds, or seconds where it is in milliseconds.
A comparison with the values that whole answers can give found simulator-sickness scores in percent.

This script writes ``mappings/<source_id>_mapping.yaml``: the frozen file, unchanged, plus the
corrections below, each with its reason. ``build_manifest.py`` points the corpus manifest at these
copies. The held-out results are not affected.

    python -m analyses.opendv_corpus.corrections
"""

from __future__ import annotations

from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
OUT_DIR = Path(__file__).resolve().parent / "mappings"
TLX_SUBSCALES = ("mental_demand", "physical_demand", "temporal_demand", "performance", "effort", "frustration")

_TLX_PE = {
    "relock": {"PE": "meta_tlx_performance_direction_unknown"},
    "relock_reason": ("the NASA-TLX performance rating (1-20) whose direction is not documented (mapping notes); "
                      "the shared alias PE -> utaut_performance_expectancy matched it"),
}

_DEV_CREATIVITY_PERFORMANCE = (
    "18. Performance Demand : How successful do you think you were in accomplishing the goals of the mission? "
    "How satisfied were you with your performance in accomplishing these goals? \n "
    "(0 = Very Low \u2013  100 = Very High)"
)

CORRECTIONS: dict[str, dict] = {
    "ar_pedestrian_outdoor_2024": {
        "frozen": "analyses/heldout/mappings/ar_pedestrian_outdoor_2024_mapping.yaml",
        "exclude_rows": [
            {"column": "ResponseId", "values": [None, "Antwoord-ID"],
             "reason": "question texts above, and column means and standard deviations below the 28 participants"},
        ],
    },
    "build_3d_mr_2025": {
        "frozen": "analyses/heldout_2/mappings/build_3d_mr_2025_mapping.yaml", **_TLX_PE,
        "exclude_rows": [
            {"column": "Unnamed: 0", "values": [None],
             "reason": "column means and counts below the 60 participants (no participant number)"},
        ],
    },
    "build_pc_mar_2026": {"frozen": "analyses/heldout_2/mappings/build_pc_mar_2026_mapping.yaml", **_TLX_PE},
    "chatgpt_roleplay_2025": {
        "frozen": "analyses/heldout_2/mappings/chatgpt_roleplay_2025_mapping.yaml",
        "scale_conversions": [
            {"columns": ["I am satisfied with it", "I would recommend it to a friend", "It is fun to use",
                         "It works the way I want it to work", "It is wonderful", "I feel I need to have it",
                         "It is pleasant to use"],
             "from": [1, 5], "to": [1, 7],
             "reason": "satisfaction items on 1-5 (README, mapping notes); user_satisfaction is 1-7"},
        ],
    },
    "driving_style_takeover_2024": {
        "frozen": "analyses/heldout/mappings/driving_style_takeover_2024_mapping.yaml",
        "relock": {"M1. Headway (m)": "meta_headway_distance", "M2. Headway (m)": "meta_headway_distance"},
        "relock_reason": "a distance in meters (header); headway is a time gap in seconds",
    },
    "ehmi_infrastructure_2024": {
        "frozen": "analyses/heldout/mappings/ehmi_infrastructure_2024_mapping.yaml",
        "scale_conversions": [
            {"columns": ["Mental demand (1 to 10)", "Physical demand (1 to 10)", "Temporal demand (1 to 10)",
                         "Performance (1 to 10)", "Effort (1 to 10)", "Frustration (1 to 10)"],
             "from": [1, 10], "to": [0, 20],
             "reason": "NASA-TLX subscales on 1-10 (mapping notes, column headers)"},
            {"columns": ["Total workload (1 to 10)"], "from": [1, 10], "to": [0, 100],
             "reason": "NASA-TLX total on 1-10 (column header); TLX_SCORE is 0-100"},
            {"columns": ["Trust in the interacting vehicle, from 1 (no trust) to 10 (extremely)"],
             "from": [1, 10], "to": [1, 5], "reason": "trust on 1-10 (column header); trust_rating is 1-5"},
            {"columns": ["Perceived criticality of the interaction, from 1 (harmless) to 10 (uncontrollable)"],
             "from": [0, 10], "to": [1, 100],
             "reason": "criticality up to 10 (column header, which starts at 1; six answers are 0); "
                       "perceived_risk is 1-100"},
        ],
    },
    "human_swarm_pfm_2025": {
        "frozen": "analyses/heldout_2/mappings/human_swarm_pfm_2025_mapping.yaml",
        "scale_conversions": [
            {"columns": ["md", "pd", "td", "pf", "ef", "fr"], "from": [1, 10], "to": [0, 20],
             "reason": "NASA-TLX items on 1-10 (Readme.txt, mapping notes); pf is reversed first on 1-10"},
        ],
    },
    "mr_airplane_layouts_2021": {
        "frozen": "analyses/heldout_2/mappings/mr_airplane_layouts_2021_mapping.yaml",
        "scale_conversions": [
            {"columns": ["mentaldemand", "physicaldemand", "effort"], "from": [1, 9], "to": [0, 20],
             "reason": "NASA-TLX subscales on 1-9 (paper, mapping notes)"},
            {"columns": ["copresence", "planeusage"], "from": [1, 9], "to": [1, 7],
             "reason": "all items on 1-9 (paper, mapping notes); both DVs are 1-7"},
        ],
        # left unlabelled in the frozen mapping, but the shared alias tlxscore -> TLX_SCORE matched it
        "relock": {"tlxscore": "meta_derived_partial_tlx"},
        "relock_reason": "a partial TLX of three subscales on 1-9 (mapping notes), not the NASA-TLX total",
        "override_standard_aliases": True,
    },
    "music_intensity_driving_2021": {
        "frozen": "analyses/heldout/mappings/music_intensity_driving_2021_mapping.yaml",
        "relock": {**{f"{drive}NASAScore": "meta_derived_tlx_total_unstated"
                      for drive in ("ConTalk", "ConUrb", "LyrLou", "LyrSof", "NonLyrLou", "NonLyrSof")},
                   "SSQTotalScore": "meta_derived_ssq_plain_sum"},
        "relock_reason": {
            "": ("total of 40-1720 whose formula the data do not state (mapping notes); the analysis "
                 "computes TLX_SCORE from the six 0-20 subscales instead"),
            "SSQTotalScore": "plain sum of the items SSQ1 to SSQ27 (verified); an SSQ total is a weighted score",
        },
    },
    "navigable_wim_2026": {
        "frozen": "analyses/heldout_2/mappings/navigable_wim_2026_mapping.yaml",
        "scale_conversions": [
            {"columns": ["ipq03", "ipq06", "ipq07", "ipq08", "ipq09", "ipq10", "ipq11", "ipq13", "ipq14"],
             "from": [1, 7], "to": [0, 6],
             "reason": "IPQ items coded 1-7 (codebook, mapping notes); the IPQ scales are 0-6"},
        ],
    },
    "simulst_subtitles_2026": {
        "frozen": "analyses/heldout_2/mappings/simulst_subtitles_2026_mapping.yaml",
        "scale_conversions": [
            {"columns": ["satisfaction"], "from": [1, 5], "to": [1, 7],
             "reason": "overall satisfaction on 1-5 (questionnaire, mapping notes); user_satisfaction is 1-7"},
        ],
    },
    "dev_creativity_eyetracking_2026": {
        "frozen": "analyses/heldout/mappings/dev_creativity_eyetracking_2026_mapping.yaml",
        "reverse_items": [
            {"columns": [_DEV_CREATIVITY_PERFORMANCE], "scale_range": [0, 100],
             "reason": "success from 0 = Very Low to 100 = Very High (question text); the schema has 0 = perfect"},
        ],
        "relock": {"avg_fixation_duration_s": "meta_ide_fixation_duration", "n_fixations": "meta_ide_fixation_count"},
        "relock_reason": ("the IDE plug-in's averages reach 158 s, and 8 of 78 recordings of two minutes or more have "
                          "fewer than 20 fixations; the eye tracker's own export holds both measures"),
    },
    "physio_hrc_2025": {
        "frozen": "analyses/heldout/mappings/physio_hrc_2025_mapping.yaml",
        "scale_conversions": [
            {"columns": [t for t in TLX_SUBSCALES if t != "performance"], "files": ["*Experiment3*"],
             "from": [0, 10], "to": [0, 100],
             "reason": "experiment 3 holds the subscales on 0-10, the other four experiments on 0-100"},
            {"columns": ["trust_index"], "from": [0, 1], "to": [1, 7],
             "reason": "trust index of experiment 3 on 0-1; the other experiments rate trust on 1-7 (README)"},
        ],
        "relock": {"performance": "meta_tlx_performance_direction_unknown",
                   "overall_score": "meta_derived_tlx_total_mixed_direction"},
        "relock_reason": ("performance correlates between -0.83 and -0.90 with mental demand inside each of the four "
                          "experiments, against the schema's direction, and the README gives no anchors; the total "
                          "averages it unreversed with the other five subscales"),
        "override_standard_aliases": True,
    },
    "shared_autonomy_2026": {
        "frozen": "analyses/heldout/mappings/shared_autonomy_2026_mapping.yaml",
        "scale_conversions": [
            {"columns": [f"NASA_TLX_RAW_C_{i}" for i in range(1, 7)], "from": [0, 1], "to": [0, 20],
             "reason": "raw NASA-TLX subscales rescaled to 0-1 (mapping notes)"},
        ],
        "relock": {"NASA_TLX_SCORE": "meta_derived_tlx_weighted_total"},
        "relock_reason": ("the weighted total on 0-1 (mapping notes); the analysis computes the raw TLX_SCORE "
                          "from the converted subscales, as for every other study"),
    },
    "vr_spirit_ataxia_2023": {
        "frozen": "analyses/heldout_2/mappings/vr_spirit_ataxia_2023_mapping.yaml",
        "scale_conversions": [
            {"columns": [column], "from": [0, 100], "to": [0, highest],
             "reason": ("percent of the maximum: every value is a multiple of 100/21, and each subscale sums seven "
                        f"items from 0 to 3; the SSQ multiplies this sum by {weight}")}
            for column, weight, highest in (("nausea", 9.54, 200.34), ("oculomotor disturbancies", 7.58, 159.18),
                                            ("disorientation", 13.92, 292.32))
        ],
    },
    "vr_classroom_asa_2022": {
        "frozen": "analyses/heldout_2/mappings/vr_classroom_asa_2022_mapping.yaml",
        "unit_conversions": [
            {"columns": ["RT"], "from": "ms", "to": "s",
             "reason": "reaction times in milliseconds (mapping notes); the schema has seconds"},
        ],
    },
    "vr_classroom_noise_2025": {
        "frozen": "analyses/heldout_2/mappings/vr_classroom_noise_2025_mapping.yaml",
        "scale_conversions": [
            {"columns": ["q1", "q2", "q4", "q5"], "from": [1, 7], "to": [0, 20],
             "reason": "TLX-type items on 1-7 (paper, mapping notes); q4 is reversed first on 1-7"},
        ],
    },
}


#: Declarations that a correction can add to a mapping, with their title in the copy.
BLOCKS = {
    "exclude_rows": "rows that are not participants",
    "reverse_items": "items in the opposite direction",
    "unit_conversions": "units",
    "scale_conversions": "recording scales",
}


def corrected_text(source_id: str) -> str:
    spec = CORRECTIONS[source_id]
    frozen_path = REPO / spec["frozen"]
    text = frozen_path.read_text(encoding="utf-8")
    original = yaml.safe_load(text) or {}
    lines = text.splitlines()
    notes = []
    for alias, target in (spec.get("relock") or {}).items():
        reason = spec["relock_reason"]
        if isinstance(reason, dict):
            reason = reason.get(alias, reason[""])
        for i, line in enumerate(lines):
            if line.split(":", 1)[0].strip() == alias and not line.lstrip().startswith("#"):
                lines[i] = f"{alias}: {target}   # corpus correction (was {original.get(alias)}): {reason}"
                break
        else:
            lines.append(f"{alias}: {target}   # corpus correction (was unmapped): {reason}")
        notes.append(f"{alias} -> {target}")
    body = "\n".join(lines).rstrip() + "\n"
    for key, title in BLOCKS.items():
        if not spec.get(key):
            continue
        if key in original:
            raise SystemExit(f"{source_id}: the frozen mapping has {key}; merge them by hand")
        body += f"\n# --- corpus correction: {title} ---\n" + yaml.safe_dump(
            {key: spec[key]}, sort_keys=False, allow_unicode=True, width=110)
        for block in spec[key]:
            if "from" in block:
                first = f"{block['columns'][0]}{' ...' if len(block['columns']) > 1 else ''}"
                notes.append(f"{first}: {block['from']} -> {block['to']}")
            else:
                notes.append(f"{title}: {block['reason']}")
    header = (
        f"# CORPUS COPY of {spec['frozen']} (frozen with its pre-registered test; not revised).\n"
        "# Written by python -m analyses.opendv_corpus.corrections; the corrections found by the corpus audits\n"
        "# of 2026-11-15 and 2026-12-22 are marked 'corpus correction'. Used only by analyses/opendv_corpus/.\n"
        f"# Corrections: {'; '.join(notes)}\n"
        + ("# The corpus manifest sets override_standard_aliases: true for this study.\n"
           if spec.get("override_standard_aliases") else "")
        + "#\n"
    )
    return header + body


def corrected_path(source_id: str) -> Path:
    return OUT_DIR / f"{source_id}_mapping.yaml"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for source_id in CORRECTIONS:
        path = corrected_path(source_id)
        path.write_text(corrected_text(source_id), encoding="utf-8", newline="\n")
        print(f"wrote {path.relative_to(REPO)}")


if __name__ == "__main__":
    main()
