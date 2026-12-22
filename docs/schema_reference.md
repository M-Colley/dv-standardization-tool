# DV schema reference

Generated from `schemas/standard_dv_mapping.yaml` (version 3.5) by `python -m opendv.schema_export`; do not edit by hand. 206 DVs in 9 clusters. The same records are in `schemas/export/opendv_dvs.csv` and `.json`.

Map a column to the **id**. *Range* is the canonical range the batch checks values against (blank: unbounded); *direction* says which end is better. Items of a scale name their scale under *item of*. How to write a study mapping: [Mapping a study for OpenDV](sigchi_mapping_guide.md).

## Task Performance (`performance`, 14)

| id | label | definition | range | unit | direction | instruments | item of |
|---|---|---|---|---|---|---|---|
| `task_completion_time` | Task Completion Time | Time a participant took to complete a task or trial, or to respond to a stimulus. |  | seconds | lower_is_better |  |  |
| `task_success` | Task Success Rate | Whether a task was completed correctly, or the share of tasks completed correctly. | 0 to 1 | proportion | higher_is_better |  |  |
| `error_rate` | Error Rate | Number or share of errors a participant made in a task. | 0 to 100 | percentage | lower_is_better |  |  |
| `efficiency` | Efficiency | Output per unit of time or effort, for example tasks per minute or targets per second. |  | ratio | higher_is_better |  |  |
| `touch_offset` | Touch Offset | Distance between the touch point and the target centre on a screen. |  | millimeters | lower_is_better |  |  |
| `sdlp` | Standard Deviation of Lateral Position | Standard deviation of lateral position: how much a vehicle weaves within its lane. |  | meters | lower_is_better |  |  |
| `brake_reaction_time` | Brake Reaction Time | Time from an event to the driver pressing the brake. |  | seconds | lower_is_better |  |  |
| `takeover_time` | Takeover Time | Time from the takeover request of an automated vehicle to the driver's first input. |  | seconds | lower_is_better |  |  |
| `max_lateral_acceleration` | Maximum Lateral Acceleration | Highest sideways acceleration of the vehicle in a trial or curve. |  | m/s² | lower_is_better |  |  |
| `words_per_minute` | Text Entry Rate (WPM) | Text entry speed in words per minute, with five characters counted as one word. |  | words per minute | higher_is_better |  |  |
| `kspc` | Keystrokes per Character (KSPC) | Keystrokes per character: key presses divided by the length of the entered text. |  | keystrokes per character | lower_is_better |  |  |
| `msd_error_rate` | Uncorrected Error Rate (MSD) | Uncorrected text entry errors: minimum string distance between the presented and the transcribed text, in percent. | 0 to 100 | percent | lower_is_better |  |  |
| `total_error_rate` | Total Error Rate (TER) | Text entry errors, corrected and uncorrected, in percent. | 0 to 100 | percent | lower_is_better |  |  |
| `fitts_throughput` | Throughput (Fitts' law, bits/s) | Pointing throughput in bits per second: effective index of difficulty divided by movement time. |  | bits/s | higher_is_better |  |  |

## Behavioral Interaction (`behavioral_interaction`, 9)

| id | label | definition | range | unit | direction | instruments | item of |
|---|---|---|---|---|---|---|---|
| `click_through_rate` | Click-Through Rate | Share of shown links or items that were clicked. | 0 to 100 | percentage | neutral |  |  |
| `interaction_events` | Interaction Events | Count of interface actions such as clicks, taps, gestures or key presses. |  | integer | neutral |  |  |
| `retention_time` | Retention / Dwell Time | Time a user stays on a page, in an app or in a session. |  | seconds | higher_is_better |  |  |
| `gaze_on_road` | Gaze on Road Percentage | Share of time the driver looks at the road ahead. | 0 to 100 | percentage | higher_is_better |  |  |
| `pedestrian_crossing_time` | Pedestrian Crossing Time | Time a pedestrian needs to cross, from stepping onto the road to leaving it. |  | seconds | neutral |  |  |
| `crossing_initiation_time` | Crossing Initiation Time | Time until a pedestrian starts to cross the road. |  | seconds | neutral |  |  |
| `time_after_crossing` | Time After Crossing | Time from the end of a pedestrian's crossing to the end of the trial. |  | seconds | neutral |  |  |
| `perceived_vehicle_influence` | Perceived Vehicle Influence on Decision | How strongly the behaviour of a vehicle influenced the participant's decision. | 1 to 5 | 5-point (1–5) | neutral |  |  |
| `intervention_responsiveness` | Intervention Responsiveness (latency) | Time until the participant responded to a prompt or intervention during use. |  | seconds | neutral |  |  |

## Cognitive Load (`cognitive_load`, 22)

| id | label | definition | range | unit | direction | instruments | item of |
|---|---|---|---|---|---|---|---|
| `TLX_SCORE` | NASA-TLX Composite Score | NASA-TLX total workload: the mean of the six subscales, raw or weighted. | 0 to 100 | weighted composite | lower_is_better | NASA-TLX |  |
| `mental_demand` | Mental Demand | NASA-TLX mental demand: how much mental activity was required, such as thinking, deciding, remembering and searching. | 0 to 20 | 21-point (0-20) | lower_is_better | NASA-TLX (Global or Subscales) |  |
| `paas_mental_effort` | Mental Effort (Paas scale) | Paas scale: one 9-point rating of the mental effort invested in a task. | 1 to 9 | 9-point (1-9) | lower_is_better | Paas Scale |  |
| `rsme` | Rating Scale Mental Effort (RSME) | Rating Scale Mental Effort: one mark on a line from 0 to 150 for the effort a task took. | 0 to 150 | 0-150 | lower_is_better | RSME |  |
| `physical_demand` | Physical Demand | NASA-TLX physical demand: how much physical activity was required, such as pushing, pulling, turning and controlling. | 0 to 20 | 21-point (0–20) | lower_is_better | NASA-TLX |  |
| `temporal_demand` | Temporal Demand | NASA-TLX temporal demand: how much time pressure the participant felt, how hurried or rushed the pace was. | 0 to 20 | 21-point (0–20) | lower_is_better | NASA-TLX |  |
| `performance` | Performance (TLX) | NASA-TLX performance: how successful the participant felt in accomplishing the task, and how satisfied with the result. | 0 to 20 | 21-point (0–20) | lower_is_better | NASA-TLX |  |
| `effort` | Effort | NASA-TLX effort: how hard the participant had to work to accomplish their level of performance. | 0 to 20 | 21-point (0–20) | lower_is_better | NASA-TLX |  |
| `frustration` | Frustration | NASA-TLX frustration: how insecure, discouraged, irritated, stressed and annoyed the participant felt. | 0 to 20 | 21-point (0–20) | lower_is_better | NASA-TLX |  |
| `dali_total` | DALI Total Score | Driving Activity Load Index: workload while driving, the mean of the six DALI subscales. | 0 to 5 | 6-point (0–5) | lower_is_better | DALI |  |
| `dali_effort_of_attention` | DALI — Effort of Attention | DALI effort of attention: how much attention the driving activity required. | 0 to 5 | 6-point (0–5) | lower_is_better | DALI |  |
| `dali_visual_demand` | DALI — Visual Demand | DALI visual demand: how much looking the driving activity required. | 0 to 5 | 6-point (0–5) | lower_is_better | DALI |  |
| `dali_auditory_demand` | DALI — Auditory Demand | DALI auditory demand: how much listening the driving activity required. | 0 to 5 | 6-point (0–5) | lower_is_better | DALI |  |
| `dali_temporal_demand` | DALI — Temporal Demand | DALI temporal demand: time pressure during the driving activity. | 0 to 5 | 6-point (0–5) | lower_is_better | DALI |  |
| `dali_interference` | DALI — Interference | DALI interference: how much a second activity, such as a phone call, disturbed driving. | 0 to 5 | 6-point (0–5) | lower_is_better | DALI |  |
| `dali_situational_stress` | DALI — Situational Stress | DALI situational stress: stress, fatigue, insecurity and irritation while driving. | 0 to 5 | 6-point (0–5) | lower_is_better | DALI |  |
| `sart_total` | sART Total Score | Situation Awareness Rating Technique total: understanding minus the difference between demand and supply. |  | composite | higher_is_better | SART |  |
| `sart_understanding` | sART Understanding Subscale | SART understanding: how much good and familiar information the participant had about the situation. | 0 to 20 | 21-point (0–20) | higher_is_better | SART |  |
| `sart_demand` | sART Demand Subscale | SART demand: how unstable, complex and variable the situation was. | 0 to 20 | 21-point (0–20) | lower_is_better | SART |  |
| `sart_supply` | sART Supply Subscale | SART supply: the attention the participant had available, such as arousal, concentration and spare capacity. | 0 to 20 | 21-point (0–20) | higher_is_better | SART |  |
| `situational_awareness` | Situational Awareness (generic) | Situation awareness from probe questions or one generic rating, such as correct SAGAT or SPAM answers. |  | score | higher_is_better | SAGAT; SPAM |  |
| `understanding_rating` | Understanding / Comprehension (eHMI) | How well the participant understood a message or signal, for example of an external vehicle display (eHMI). | 1 to 5 | 5-point (1–5) | higher_is_better |  |  |

## Safety & Trust (`safety_trust`, 37)

| id | label | definition | range | unit | direction | instruments | item of |
|---|---|---|---|---|---|---|---|
| `perceived_safety` | Perceived Safety | How safe the participant felt in a situation, from very unsafe to very safe. | -3 to 3 | 7-point (-3–3) | higher_is_better |  |  |
| `perceived_risk` | Perceived Risk | How risky or dangerous a situation felt to the participant. | 1 to 100 | VAS (1–100) | lower_is_better |  |  |
| `trust_rating` | Trust in Automation / eHMI | One generic rating of how much the participant trusts a system, an automated vehicle or a display. | 1 to 5 | 5-point (1–5) | higher_is_better |  |  |
| `tia_reliability_competence` | TiA — Reliability/Competence | Trust in Automation questionnaire (Körber): the system works reliably, judges situations correctly and can take over complicated tasks. | 1 to 5 | 5-point (1–5) | higher_is_better | Körber TiA |  |
| `tia_understanding_predictability` | TiA — Understanding/Predictability | Trust in Automation questionnaire (Körber): the state of the system is clear and its reactions can be understood and predicted. | 1 to 5 | 5-point (1–5) | higher_is_better | Körber TiA |  |
| `tia_familiarity` | TiA — Familiarity | Trust in Automation questionnaire (Körber): the participant already knows or has used similar systems. | 1 to 5 | 5-point (1–5) | higher_is_better | Körber TiA |  |
| `tia_intention_of_developers` | TiA — Intention of Developers | Trust in Automation questionnaire (Körber): the developers are trustworthy and care about the user's well-being. | 1 to 5 | 5-point (1–5) | higher_is_better | Körber TiA |  |
| `tia_propensity_to_trust` | TiA — Propensity to Trust | Trust in Automation questionnaire (Körber): general tendency to trust an unknown automated system. | 1 to 5 | 5-point (1–5) | higher_is_better | Körber TiA |  |
| `tia_trust_in_automation` | TiA — Trust in Automation | Trust in Automation questionnaire (Körber), trust subscale: the participant trusts the system and can rely on it. | 1 to 5 | 5-point (1–5) | higher_is_better | Körber TiA |  |
| `jian_trust` | Jian Trust Scale | Checklist for Trust between People and Automation (Jian): mean of 12 items on trust in and distrust of a system. | 1 to 7 | 7-point (1–7) | higher_is_better | Jian et al. Trust Scale |  |
| `godspeed_perceived_safety` | Godspeed — Perceived Safety | Godspeed perceived safety: how relaxed or anxious, calm or agitated the participant felt near a robot. | 1 to 5 | 5-point (1–5) | higher_is_better | Godspeed |  |
| `ttc` | Time to Collision | Time to collision with a vehicle or obstacle ahead at the current speed, usually the minimum. |  | seconds | higher_is_better |  |  |
| `headway` | Headway / Following Distance | Time or distance to the vehicle ahead. |  | seconds | higher_is_better |  |  |
| `number_of_collisions` | Number of Collisions | Number of collisions between the participant and a vehicle in a trial. |  | count | lower_is_better |  |  |
| `perceived_safety_item_01` | Perceived Safety (item 1) | Item 1 of 4 on how safe the participant felt in a situation. | -3 to 3 | 7-point (-3-3) | higher_is_better |  |  |
| `perceived_safety_item_02` | Perceived Safety (item 2) | Item 2 of 4 on how safe the participant felt in a situation. | -3 to 3 | 7-point (-3-3) | higher_is_better |  |  |
| `perceived_safety_item_03` | Perceived Safety (item 3) | Item 3 of 4 on how safe the participant felt in a situation. | -3 to 3 | 7-point (-3-3) | higher_is_better |  |  |
| `perceived_safety_item_04` | Perceived Safety (item 4) | Item 4 of 4 on how safe the participant felt in a situation. | -3 to 3 | 7-point (-3-3) | higher_is_better |  |  |
| `tia_item_01` | TiA trust item 1 | Item 1 of a study's set of six Trust in Automation (Körber) items. | 1 to 5 | 5-point (1-5) | higher_is_better |  |  |
| `tia_item_02` | TiA trust item 2 | Item 2 of a study's set of six Trust in Automation (Körber) items. | 1 to 5 | 5-point (1-5) | higher_is_better |  |  |
| `tia_item_03` | TiA trust item 3 | Item 3 of a study's set of six Trust in Automation (Körber) items. | 1 to 5 | 5-point (1-5) | higher_is_better |  |  |
| `tia_item_04` | TiA trust item 4 | Item 4 of a study's set of six Trust in Automation (Körber) items. | 1 to 5 | 5-point (1-5) | higher_is_better |  |  |
| `tia_item_05` | TiA trust item 5 | Item 5 of a study's set of six Trust in Automation (Körber) items. | 1 to 5 | 5-point (1-5) | higher_is_better |  |  |
| `tia_item_06` | TiA trust item 6 | Item 6 of a study's set of six Trust in Automation (Körber) items. | 1 to 5 | 5-point (1-5) | higher_is_better |  |  |
| `perceived_conflict` | Perceived User–Vehicle Conflict | How much the participant felt in conflict or disagreement with the decision of an automated vehicle. | 1 to 5 | 5-point (1–5) | lower_is_better |  |  |
| `conflict_item_01` | Perceived Conflict (item 1) | Item 1 of 5 on feeling in conflict with the decision of an automated vehicle. | 1 to 5 | 5-point (1–5) | lower_is_better |  | perceived_conflict |
| `conflict_item_02` | Perceived Conflict (item 2) | Item 2 of 5 on feeling in conflict with the decision of an automated vehicle. | 1 to 5 | 5-point (1–5) | lower_is_better |  | perceived_conflict |
| `conflict_item_03` | Perceived Conflict (item 3) | Item 3 of 5 on feeling in conflict with the decision of an automated vehicle. | 1 to 5 | 5-point (1–5) | lower_is_better |  | perceived_conflict |
| `conflict_item_04` | Perceived Conflict (item 4) | Item 4 of 5 on feeling in conflict with the decision of an automated vehicle. | 1 to 5 | 5-point (1–5) | lower_is_better |  | perceived_conflict |
| `conflict_item_05` | Perceived Conflict (item 5) | Item 5 of 5 on feeling in conflict with the decision of an automated vehicle. | 1 to 5 | 5-point (1–5) | lower_is_better |  | perceived_conflict |
| `sts_ad_trust` | STS-AD Situational Trust (composite) | Situational Trust Scale for Automated Driving: trust in the automation in one driving situation, mean of six items. | 1 to 7 | 7-point (1–7) | higher_is_better | STS-AD (Holthausen, Wintersberger & Walker 2020) |  |
| `sts_ad_item_01` | STS-AD trust item 1 | STS-AD item 1: the participant trusts the automation in this situation. | 1 to 7 | 7-point (1–7) | higher_is_better |  | sts_ad_trust |
| `sts_ad_item_02` | STS-AD trust item 2 | STS-AD item 2: the participant would have performed better than the automated vehicle in this situation. | 1 to 7 | 7-point (1–7) | higher_is_better |  | sts_ad_trust |
| `sts_ad_item_03` | STS-AD trust item 3 | STS-AD item 3: the automated vehicle performs well enough to do other activities, such as reading. | 1 to 7 | 7-point (1–7) | higher_is_better |  | sts_ad_trust |
| `sts_ad_item_04` | STS-AD trust item 4 | STS-AD item 4: the situation was risky. | 1 to 7 | 7-point (1–7) | higher_is_better |  | sts_ad_trust |
| `sts_ad_item_05` | STS-AD trust item 5 | STS-AD item 5: the automated vehicle made an unsafe judgement in this situation. | 1 to 7 | 7-point (1–7) | higher_is_better |  | sts_ad_trust |
| `sts_ad_item_06` | STS-AD trust item 6 | STS-AD item 6: the automated vehicle reacted appropriately to the environment. | 1 to 7 | 7-point (1–7) | higher_is_better |  | sts_ad_trust |

## UX & Satisfaction (`ux_satisfaction`, 90)

| id | label | definition | range | unit | direction | instruments | item of |
|---|---|---|---|---|---|---|---|
| `aesthetics_rating` | Aesthetic Evaluation | How beautiful or visually appealing the participant found a design. | 1 to 7 | 7-point (1–7) | higher_is_better |  |  |
| `acceptance_rating` | Acceptance (generic) | One generic rating of how much the participant accepts a system. | 1 to 7 | 7-point (1–7) | higher_is_better |  |  |
| `user_satisfaction` | User Satisfaction | How satisfied the participant was with a system, a product or an experience. | 1 to 7 | 7-point | higher_is_better | UEQ; UMUX / UMUX-Lite; CSAT; NPS |  |
| `usability` | Usability (SUS Total) | System Usability Scale total score from 0 to 100, computed from its ten items. | 0 to 100 | SUS (0–100) | higher_is_better | SUS |  |
| `SUS1` | SUS Item 1 | SUS item 1: would like to use the system frequently. | 1 to 5 | 5-point | higher_is_better | SUS |  |
| `SUS2` | SUS Item 2 | SUS item 2: the system is unnecessarily complex. | 1 to 5 | 5-point | lower_is_better | SUS |  |
| `SUS3` | SUS Item 3 | SUS item 3: the system is easy to use. | 1 to 5 | 5-point | higher_is_better | SUS |  |
| `SUS4` | SUS Item 4 | SUS item 4: would need the support of a technical person to use the system. | 1 to 5 | 5-point | lower_is_better | SUS |  |
| `SUS5` | SUS Item 5 | SUS item 5: the functions of the system are well integrated. | 1 to 5 | 5-point | higher_is_better | SUS |  |
| `SUS6` | SUS Item 6 | SUS item 6: there is too much inconsistency in the system. | 1 to 5 | 5-point | lower_is_better | SUS |  |
| `SUS7` | SUS Item 7 | SUS item 7: most people would learn to use the system very quickly. | 1 to 5 | 5-point | higher_is_better | SUS |  |
| `SUS8` | SUS Item 8 | SUS item 8: the system is cumbersome or awkward to use. | 1 to 5 | 5-point | lower_is_better | SUS |  |
| `SUS9` | SUS Item 9 | SUS item 9: felt confident using the system. | 1 to 5 | 5-point | higher_is_better | SUS |  |
| `SUS10` | SUS Item 10 | SUS item 10: needed to learn a lot of things before using the system. | 1 to 5 | 5-point | lower_is_better | SUS |  |
| `ueq_attractiveness` | UEQ — Attractiveness | User Experience Questionnaire, attractiveness: overall impression, whether users like or dislike the product. | -3 to 3 | 7-point (-3–3) | higher_is_better | UEQ; UEQ+ |  |
| `ueq_perspicuity` | UEQ — Perspicuity | User Experience Questionnaire, perspicuity: the product is clear, easy to learn and easy to get familiar with. | -3 to 3 | 7-point (-3–3) | higher_is_better | UEQ; UEQ+ |  |
| `ueq_efficiency` | UEQ — Efficiency | User Experience Questionnaire, efficiency: the product is fast, practical and organized, tasks need no unnecessary effort. | -3 to 3 | 7-point (-3–3) | higher_is_better | UEQ; UEQ+ |  |
| `ueq_dependability` | UEQ — Dependability | User Experience Questionnaire, dependability: the product is predictable, secure and supportive, the user feels in control. | -3 to 3 | 7-point (-3–3) | higher_is_better | UEQ; UEQ+ |  |
| `ueq_stimulation` | UEQ — Stimulation | User Experience Questionnaire, stimulation: the product is exciting, interesting, valuable and motivating. | -3 to 3 | 7-point (-3–3) | higher_is_better | UEQ; UEQ+ |  |
| `ueq_novelty` | UEQ — Novelty | User Experience Questionnaire, novelty: the product is creative, inventive, innovative and leading edge. | -3 to 3 | 7-point (-3–3) | higher_is_better | UEQ; UEQ+ |  |
| `ueq_pragmatic` | UEQ — Pragmatic Quality (PQ) | User Experience Questionnaire, pragmatic quality: the product is supportive, easy, efficient and clear. | -3 to 3 | 7-point (-3–3) | higher_is_better | UEQ-S; UEQ |  |
| `ueq_hedonic` | UEQ — Hedonic Quality (HQ) | User Experience Questionnaire, hedonic quality: the product is exciting, interesting, inventive and leading edge. | -3 to 3 | 7-point (-3–3) | higher_is_better | UEQ-S; UEQ |  |
| `attrakdiff_pq` | AttrakDiff — Pragmatic Quality | AttrakDiff pragmatic quality: how simple, practical, predictable and clearly structured the product is. | -3 to 3 | 7-point (-3–3) | higher_is_better | AttrakDiff |  |
| `attrakdiff_hqs` | AttrakDiff — Hedonic Quality (Stimulation) | AttrakDiff hedonic quality, stimulation: how inventive, creative, bold and captivating the product is. | -3 to 3 | 7-point (-3–3) | higher_is_better | AttrakDiff |  |
| `attrakdiff_hqi` | AttrakDiff — Hedonic Quality (Identity) | AttrakDiff hedonic quality, identity: how professional, stylish, premium and presentable the product is. | -3 to 3 | 7-point (-3–3) | higher_is_better | AttrakDiff |  |
| `attrakdiff_att` | AttrakDiff — Attractiveness | AttrakDiff attractiveness: how pleasant, attractive, likeable and inviting the product is overall. | -3 to 3 | 7-point (-3–3) | higher_is_better | AttrakDiff |  |
| `utaut_performance_expectancy` | UTAUT — Performance Expectancy | UTAUT performance expectancy: belief that the system helps to get things done. | 1 to 7 | 7-point (1–7) | higher_is_better | UTAUT; UTAUT2 |  |
| `utaut_effort_expectancy` | UTAUT — Effort Expectancy | UTAUT effort expectancy: belief that the system is easy to learn and use. | 1 to 7 | 7-point (1–7) | higher_is_better | UTAUT; UTAUT2 |  |
| `utaut_social_influence` | UTAUT — Social Influence | UTAUT social influence: people important to the participant think they should use the system. | 1 to 7 | 7-point (1–7) | higher_is_better | UTAUT; UTAUT2 |  |
| `utaut_facilitating_conditions` | UTAUT — Facilitating Conditions | UTAUT facilitating conditions: resources, knowledge and help to use the system are available. | 1 to 7 | 7-point (1–7) | higher_is_better | UTAUT; UTAUT2 |  |
| `utaut_behavioral_intention` | UTAUT — Behavioral Intention | UTAUT or TAM behavioral intention: the participant intends to use the system in the future. | 1 to 7 | 7-point (1–7) | higher_is_better | UTAUT; UTAUT2; TAM |  |
| `utaut_hedonic_motivation` | UTAUT2 — Hedonic Motivation | UTAUT2 hedonic motivation: using the system is fun, enjoyable and entertaining. | 1 to 7 | 7-point (1–7) | higher_is_better | UTAUT2 |  |
| `tam_perceived_usefulness` | TAM — Perceived Usefulness | Technology Acceptance Model, perceived usefulness: the system improves performance and productivity. | 1 to 7 | 7-point (1–7) | higher_is_better | TAM; TAM2; TAM3 |  |
| `tam_perceived_ease_of_use` | TAM — Perceived Ease of Use | Technology Acceptance Model, perceived ease of use: using the system is free of effort. | 1 to 7 | 7-point (1–7) | higher_is_better | TAM; TAM2; TAM3 |  |
| `AOA_USEFULNESS` | van der Laan Acceptance — Usefulness Subscale | Van der Laan acceptance scale, usefulness: mean of the items useful, good, effective, assisting and raising alertness. | -2 to 2 | 5-point (-2 to +2) | higher_is_better | van der Laan Acceptance Scale |  |
| `AOA_SATISFYING` | van der Laan Acceptance — Satisfying Subscale | Van der Laan acceptance scale, satisfying: mean of the items pleasant, nice, likeable and desirable. | -2 to 2 | 5-point (-2 to +2) | higher_is_better | van der Laan Acceptance Scale |  |
| `AOA1` | van der Laan — Item 1 | Van der Laan acceptance item 1: useful or useless. | -2 to 2 | 5-point (-2 to +2) | lower_is_better | van der Laan Acceptance Scale |  |
| `AOA2` | van der Laan — Item 2 | Van der Laan acceptance item 2: pleasant or unpleasant. | -2 to 2 | 5-point (-2 to +2) | lower_is_better | van der Laan Acceptance Scale |  |
| `AOA3` | van der Laan — Item 3 | Van der Laan acceptance item 3: bad or good. | -2 to 2 | 5-point (-2 to +2) | higher_is_better | van der Laan Acceptance Scale |  |
| `AOA4` | van der Laan — Item 4 | Van der Laan acceptance item 4: nice or annoying. | -2 to 2 | 5-point (-2 to +2) | lower_is_better | van der Laan Acceptance Scale |  |
| `AOA5` | van der Laan — Item 5 | Van der Laan acceptance item 5: effective or superfluous. | -2 to 2 | 5-point (-2 to +2) | lower_is_better | van der Laan Acceptance Scale |  |
| `AOA6` | van der Laan — Item 6 | Van der Laan acceptance item 6: irritating or likeable. | -2 to 2 | 5-point (-2 to +2) | higher_is_better | van der Laan Acceptance Scale |  |
| `AOA7` | van der Laan — Item 7 | Van der Laan acceptance item 7: assisting or worthless. | -2 to 2 | 5-point (-2 to +2) | lower_is_better | van der Laan Acceptance Scale |  |
| `AOA8` | van der Laan — Item 8 | Van der Laan acceptance item 8: undesirable or desirable. | -2 to 2 | 5-point (-2 to +2) | higher_is_better | van der Laan Acceptance Scale |  |
| `AOA9` | van der Laan — Item 9 | Van der Laan acceptance item 9: raising alertness or sleep-inducing. | -2 to 2 | 5-point (-2 to +2) | lower_is_better | van der Laan Acceptance Scale |  |
| `ipq_general_presence` | IPQ — General Presence | Igroup Presence Questionnaire, general presence: the sense of being there in the virtual world. | 0 to 6 | 7-point (0–6) | higher_is_better | IPQ |  |
| `ipq_spatial_presence` | IPQ — Spatial Presence | Igroup Presence Questionnaire, spatial presence: the feeling of being and acting in the virtual space. | 0 to 6 | 7-point (0–6) | higher_is_better | IPQ |  |
| `ipq_involvement` | IPQ — Involvement | Igroup Presence Questionnaire, involvement: attention on the virtual world and unawareness of the real surroundings. | 0 to 6 | 7-point (0–6) | higher_is_better | IPQ |  |
| `ipq_experienced_realism` | IPQ — Experienced Realism | Igroup Presence Questionnaire, experienced realism: how real the virtual world seemed. | 0 to 6 | 7-point (0–6) | higher_is_better | IPQ |  |
| `godspeed_anthropomorphism` | Godspeed — Anthropomorphism | Godspeed anthropomorphism: how humanlike, natural and conscious a robot or agent appears. | 1 to 5 | 5-point (1–5) | higher_is_better | Godspeed (Bartneck et al. 2009) |  |
| `godspeed_animacy` | Godspeed — Animacy | Godspeed animacy: how alive, lively and responsive a robot or agent appears. | 1 to 5 | 5-point (1–5) | higher_is_better | Godspeed |  |
| `godspeed_likeability` | Godspeed — Likeability | Godspeed likeability: how friendly, kind, pleasant and nice a robot or agent appears. | 1 to 5 | 5-point (1–5) | higher_is_better | Godspeed |  |
| `godspeed_perceived_intelligence` | Godspeed — Perceived Intelligence | Godspeed perceived intelligence: how competent, knowledgeable, responsible and sensible a robot or agent appears. | 1 to 5 | 5-point (1–5) | higher_is_better | Godspeed |  |
| `usability_problems` | Usability Problems | Number of usability problems observed or reported. |  | integer | lower_is_better |  |  |
| `task_feasibility` | Perceived Task Feasibility | How feasible the participant judged a requested task to be. | 1 to 5 | 5-point (1–5) | higher_is_better |  |  |
| `task_feasibility_item_01` | Task Feasibility (item 1) | Item 1 of 2 on how feasible a requested task was. | 1 to 5 | 5-point (1–5) | higher_is_better |  |  |
| `task_feasibility_item_02` | Task Feasibility (item 2) | Item 2 of 2 on how feasible a requested task was. | 1 to 5 | 5-point (1–5) | higher_is_better |  |  |
| `umux_score` | UMUX (Usability Metric for User Experience) | Usability Metric for User Experience: four items on requirements met, frustration, ease of use and time spent on corrections, scored 0 to 100. | 0 to 100 | 0–100 | higher_is_better | UMUX (Finstad 2010) |  |
| `umux_lite_score` | UMUX-Lite | UMUX-Lite: two items, the system meets the requirements and is easy to use, scored 0 to 100. | 0 to 100 | 0–100 | higher_is_better | UMUX-Lite (Lewis, Utesch & Maher 2013) |  |
| `seq_rating` | Single Ease Question (SEQ) | Single Ease Question: how easy or difficult a task was, asked right after the task. | 1 to 7 | 7-point (1–7) | higher_is_better | SEQ (Sauro & Dumas 2009) |  |
| `ues_focused_attention` | UES-SF – Focused Attention | User Engagement Scale, focused attention: absorbed in the experience and losing track of time. | 1 to 5 | 5-point (1–5) | higher_is_better | UES-SF (O'Brien, Cairns & Hall 2018) | engagement_level |
| `ues_perceived_usability` | UES-SF – Perceived Usability | User Engagement Scale, perceived usability: frustrating, confusing or taxing to use, reverse-scored. | 1 to 5 | 5-point (1–5) | higher_is_better | UES-SF (O'Brien, Cairns & Hall 2018) | engagement_level |
| `ues_aesthetic_appeal` | UES-SF – Aesthetic Appeal | User Engagement Scale, aesthetic appeal: the product is attractive and appeals to the senses. | 1 to 5 | 5-point (1–5) | higher_is_better | UES-SF (O'Brien, Cairns & Hall 2018) | engagement_level |
| `ues_reward` | UES-SF – Reward | User Engagement Scale, reward: the experience was worthwhile, rewarding and interesting. | 1 to 5 | 5-point (1–5) | higher_is_better | UES-SF (O'Brien, Cairns & Hall 2018) | engagement_level |
| `csi_score` | Creativity Support Index (CSI) | Creativity Support Index: how well a tool supports creative work, scored 0 to 100. | 0 to 100 | 0–100 | higher_is_better | CSI (Cherry & Latulipe 2014) |  |
| `pxi_ease_of_control` | PXI – Ease of Control | Player Experience Inventory, ease of control: the actions to control the game are clear and easy. | -3 to 3 | 7-point (−3–3) | higher_is_better | PXI (Vanden Abeele et al. 2020) |  |
| `pxi_progress_feedback` | PXI – Progress Feedback | Player Experience Inventory, progress feedback: the game informs the player about their progress. | -3 to 3 | 7-point (−3–3) | higher_is_better | PXI (Vanden Abeele et al. 2020) |  |
| `pxi_audiovisual_appeal` | PXI – Audiovisual Appeal | Player Experience Inventory, audiovisual appeal: the player liked the look and sound of the game. | -3 to 3 | 7-point (−3–3) | higher_is_better | PXI (Vanden Abeele et al. 2020) |  |
| `pxi_clarity_of_goals` | PXI – Goals and Rules | Player Experience Inventory, goals and rules: the goals and rules of the game are clear. | -3 to 3 | 7-point (−3–3) | higher_is_better | PXI (Vanden Abeele et al. 2020) |  |
| `pxi_challenge` | PXI – Challenge | Player Experience Inventory, challenge: the game was neither too easy nor too hard for the player. | -3 to 3 | 7-point (−3–3) | higher_is_better | PXI (Vanden Abeele et al. 2020) |  |
| `pxi_mastery` | PXI – Mastery | Player Experience Inventory, mastery: the player felt capable and skilled while playing. | -3 to 3 | 7-point (−3–3) | higher_is_better | PXI (Vanden Abeele et al. 2020) |  |
| `pxi_curiosity` | PXI – Curiosity | Player Experience Inventory, curiosity: the player wanted to explore how the game evolves. | -3 to 3 | 7-point (−3–3) | higher_is_better | PXI (Vanden Abeele et al. 2020) |  |
| `pxi_immersion` | PXI – Immersion | Player Experience Inventory, immersion: the player was absorbed and no longer aware of the surroundings. | -3 to 3 | 7-point (−3–3) | higher_is_better | PXI (Vanden Abeele et al. 2020) |  |
| `pxi_autonomy` | PXI – Autonomy | Player Experience Inventory, autonomy: the player felt free to play the game their own way. | -3 to 3 | 7-point (−3–3) | higher_is_better | PXI (Vanden Abeele et al. 2020) |  |
| `pxi_meaning` | PXI – Meaning | Player Experience Inventory, meaning: playing was meaningful and relevant to the player. | -3 to 3 | 7-point (−3–3) | higher_is_better | PXI (Vanden Abeele et al. 2020) |  |
| `pxi_enjoyment` | PXI – Enjoyment | Player Experience Inventory, enjoyment: the player had a good time playing. | -3 to 3 | 7-point (−3–3) | higher_is_better | PXI (Vanden Abeele et al. 2020) |  |
| `geq_competence` | GEQ – Competence | Game Experience Questionnaire, competence: the player felt skilful and successful. | 0 to 4 | 5-point (0–4) | higher_is_better | GEQ core module (IJsselsteijn, de Kort & Poels 2013) |  |
| `geq_immersion` | GEQ – Sensory and Imaginative Immersion | Game Experience Questionnaire, sensory and imaginative immersion: the game was impressive, imaginative and rich, with an interesting story. | 0 to 4 | 5-point (0–4) | higher_is_better | GEQ core module (IJsselsteijn, de Kort & Poels 2013) |  |
| `geq_flow` | GEQ – Flow | Game Experience Questionnaire, flow: fully occupied with the game, losing track of time and of the outside world. | 0 to 4 | 5-point (0–4) | higher_is_better | GEQ core module (IJsselsteijn, de Kort & Poels 2013) |  |
| `geq_challenge` | GEQ – Challenge | Game Experience Questionnaire, challenge: the game was hard, put pressure on the player and needed much effort. | 0 to 4 | 5-point (0–4) | neutral | GEQ core module (IJsselsteijn, de Kort & Poels 2013) |  |
| `imi_interest_enjoyment` | IMI – Interest/Enjoyment | Intrinsic Motivation Inventory, interest/enjoyment: the activity was fun and interesting to do. | 1 to 7 | 7-point (1–7) | higher_is_better | IMI (Ryan 1982; McAuley, Duncan & Tammen 1989) |  |
| `imi_perceived_competence` | IMI – Perceived Competence | Intrinsic Motivation Inventory, perceived competence: the participant felt skilled at the activity. | 1 to 7 | 7-point (1–7) | higher_is_better | IMI (Ryan 1982; McAuley, Duncan & Tammen 1989) |  |
| `imi_effort_importance` | IMI – Effort/Importance | Intrinsic Motivation Inventory, effort/importance: the participant tried hard and found it important to do well. | 1 to 7 | 7-point (1–7) | neutral | IMI (Ryan 1982; McAuley, Duncan & Tammen 1989) |  |
| `imi_perceived_choice` | IMI – Perceived Choice | Intrinsic Motivation Inventory, perceived choice: the participant did the activity by their own choice. | 1 to 7 | 7-point (1–7) | higher_is_better | IMI (Ryan 1982; McAuley, Duncan & Tammen 1989) |  |
| `imi_value_usefulness` | IMI – Value/Usefulness | Intrinsic Motivation Inventory, value/usefulness: the activity has value and is useful for the participant. | 1 to 7 | 7-point (1–7) | higher_is_better | IMI (Ryan 1982; McAuley, Duncan & Tammen 1989) |  |
| `slater_usoh_steed_presence` | Presence (Slater–Usoh–Steed questionnaire) | Slater-Usoh-Steed questionnaire: the sense of being in the virtual place as if it were a real place visited. | 1 to 7 | 7-point (1–7) | higher_is_better | SUS presence questionnaire (Slater, Usoh & Steed 1994; Usoh et al. 2000) |  |
| `flow_fks_total` | Flow Short Scale (FKS) – Flow | Flow Short Scale total: mean of ten items on fluency of performance and absorption by the activity. | 1 to 7 | 7-point (1–7) | higher_is_better | FKS (Rheinberg, Vollmeyer & Engeser 2003) |  |
| `flow_fks_fluency` | Flow Short Scale – Fluency of Performance | Flow Short Scale, fluency: thoughts and actions run smoothly and the participant knows what to do. | 1 to 7 | 7-point (1–7) | higher_is_better | FKS (Rheinberg, Vollmeyer & Engeser 2003) | flow_fks_total |
| `flow_fks_absorption` | Flow Short Scale – Absorption by Activity | Flow Short Scale, absorption: the participant is absorbed in the activity and does not notice time passing. | 1 to 7 | 7-point (1–7) | higher_is_better | FKS (Rheinberg, Vollmeyer & Engeser 2003) | flow_fks_total |
| `embodiment_score` | Avatar Embodiment | Avatar Embodiment Questionnaire: the virtual body felt like the participant's own body and under their control. | 1 to 7 | 7-point (1–7) | higher_is_better | Avatar Embodiment Questionnaire (Peck & Gonzalez-Franco 2021) |  |

## Physiological & Biometric (`physiological_biometric`, 18)

| id | label | definition | range | unit | direction | instruments | item of |
|---|---|---|---|---|---|---|---|
| `ssq_total` | SSQ Total Score | Simulator Sickness Questionnaire total: weighted sum of 16 symptoms such as nausea, headache and dizziness. | 0 to 235.62 | SSQ weighted | lower_is_better | SSQ (Kennedy et al. 1993) |  |
| `ssq_nausea` | SSQ — Nausea | Simulator Sickness Questionnaire, nausea: weighted symptoms such as nausea, sweating, salivation, stomach awareness and burping. | 0 to 200.34 | SSQ weighted | lower_is_better | SSQ |  |
| `ssq_oculomotor` | SSQ — Oculomotor | Simulator Sickness Questionnaire, oculomotor: weighted symptoms such as eyestrain, headache, fatigue and difficulty focusing. | 0 to 159.18 | SSQ weighted | lower_is_better | SSQ |  |
| `ssq_disorientation` | SSQ — Disorientation | Simulator Sickness Questionnaire, disorientation: weighted symptoms such as dizziness, vertigo, fullness of head and blurred vision. | 0 to 292.32 | SSQ weighted | lower_is_better | SSQ |  |
| `vrsq_score` | VRSQ Score | Virtual Reality Sickness Questionnaire: nine symptoms such as eyestrain, headache and dizziness, in percent. | 0 to 100 | percentage (0–100) | lower_is_better | VRSQ (Kim et al. 2018) |  |
| `fms_score` | Fast Motion Sickness Score | Fast Motion Sickness scale: one rating of sickness from 0 (none) to 20 (severe), often every minute. | 0 to 20 | VAS (0–20) | lower_is_better | FMS (Keshavarz & Hecht 2011) |  |
| `eda_gsr` | Electrodermal Activity (EDA/GSR) | Electrodermal activity: skin conductance, which rises with arousal. |  | microsiemens | neutral | Shimmer GSR; Empatica E4 |  |
| `hr_bpm` | Heart Rate | Heart rate in beats per minute. |  | bpm | neutral | Polar H10; Empatica E4 |  |
| `hrv_rmssd` | Heart Rate Variability (RMSSD) | Heart rate variability: variation of the time between heartbeats, as RMSSD or SDNN. |  | milliseconds | neutral | Polar H10; Empatica E4 |  |
| `emg` | Electromyography | Electromyography: electrical activity of a muscle. |  | microvolts | neutral |  |  |
| `pupil_dilation` | Pupil Dilation | Pupil size, or its change from a baseline. |  | millimeters | neutral | Tobii Pro; Pupil Labs |  |
| `fixation_duration` | Fixation Duration | Duration of eye fixations, usually the mean of a trial. |  | milliseconds | neutral | Tobii Pro; EyeLink |  |
| `fixation_count` | Fixation Count | Number of eye fixations in a trial or on an area. |  | integer | neutral | Tobii Pro; EyeLink |  |
| `saccade_rate` | Saccade Rate | Number of saccades, the rapid eye movements between fixations, per second. |  | saccades/s | neutral | Tobii Pro; EyeLink |  |
| `dwell_time` | Dwell Time (AOI) | Total time the gaze stayed on an area of interest. |  | milliseconds | neutral | Tobii Pro; EyeLink |  |
| `scanpath_length` | Scanpath Length | Total length of the path the gaze travelled. |  | pixels | neutral | Tobii Pro |  |
| `eye_tracking` | Eye-Tracking Metrics (generic) | Generic eye-tracking measure of old mappings, replaced by the specific gaze measures. |  | milliseconds | neutral | Tobii Pro; EyeLink |  |
| `misc_rating` | Misery Scale (MISC) motion-sickness rating | Misery Scale: one rating of motion sickness from 0 (no problems) to 10 (vomiting). | 0 to 10 | 11-point (0–10) | lower_is_better | MISC (Bos, MacKinnon & Patterson 2005) |  |

## Affective & Emotional Response (`affective_emotion`, 13)

| id | label | definition | range | unit | direction | instruments | item of |
|---|---|---|---|---|---|---|---|
| `valence` | Valence | How pleasant or unpleasant the participant felt, for example on the Self-Assessment Manikin. | 1 to 9 | 9-point (SAM) | higher_is_better | SAM (valence); PANAS |  |
| `arousal` | Arousal | How excited or calm the participant felt, for example on the Self-Assessment Manikin. | 1 to 9 | 9-point (SAM) | neutral | SAM (arousal) |  |
| `dominance` | Dominance | How much in control or controlled the participant felt, for example on the Self-Assessment Manikin. | 1 to 9 | 9-point (SAM) | higher_is_better | SAM (dominance) |  |
| `panas_positive` | PANAS — Positive Affect | PANAS positive affect: mean of ten items such as interested, excited, alert and determined. | 1 to 5 | 5-point (1–5) | higher_is_better | PANAS |  |
| `panas_negative` | PANAS — Negative Affect | PANAS negative affect: mean of ten items such as distressed, upset, nervous and afraid. | 1 to 5 | 5-point (1–5) | lower_is_better | PANAS |  |
| `engagement_level` | Engagement | How engaged or involved the participant was, as one rating or the User Engagement Scale total. | 1 to 5 | 5-point (1–5) | higher_is_better | UES; SAM (arousal) |  |
| `stress` | Stress | How stressed or strained the participant felt. | 1 to 5 | 5-point (1–5) | lower_is_better | PSS |  |
| `psychological_reactance` | Psychological Reactance | How much the participant resists a message or intervention that threatens their freedom to choose. | 1 to 5 | 5-point (1–5) | lower_is_better | Hong Psychological Reactance Scale |  |
| `sleepiness` | Sleepiness (KSS) | Karolinska Sleepiness Scale: one rating from extremely alert to very sleepy. | 1 to 9 | 9-point (1–9) | neutral | KSS (Karolinska Sleepiness Scale) |  |
| `geq_tension` | GEQ – Tension/Annoyance | Game Experience Questionnaire, tension/annoyance: the player felt annoyed, irritable and frustrated. | 0 to 4 | 5-point (0–4) | lower_is_better | GEQ core module (IJsselsteijn, de Kort & Poels 2013) |  |
| `geq_negative_affect` | GEQ – Negative Affect | Game Experience Questionnaire, negative affect: the game was tiresome or boring and put the player in a bad mood. | 0 to 4 | 5-point (0–4) | lower_is_better | GEQ core module (IJsselsteijn, de Kort & Poels 2013) |  |
| `geq_positive_affect` | GEQ – Positive Affect | Game Experience Questionnaire, positive affect: the player felt content and happy and enjoyed the game. | 0 to 4 | 5-point (0–4) | higher_is_better | GEQ core module (IJsselsteijn, de Kort & Poels 2013) |  |
| `imi_pressure_tension` | IMI – Pressure/Tension | Intrinsic Motivation Inventory, pressure/tension: the participant felt tense, nervous or pressured during the activity. | 1 to 7 | 7-point (1–7) | lower_is_better | IMI (Ryan 1982; McAuley, Duncan & Tammen 1989) |  |

## Social & Collaboration (`social_collaboration`, 2)

| id | label | definition | range | unit | direction | instruments | item of |
|---|---|---|---|---|---|---|---|
| `social_presence` | Social Presence | How strongly the participant felt the presence and attention of another person or agent (Networked Minds). | 1 to 7 | 7-point (1–7) | higher_is_better | Networked Minds Social Presence |  |
| `collaboration_quality` | Collaboration Quality | How well a pair or team worked together and coordinated. | 1 to 7 | 7-point (1–7) | higher_is_better |  |  |

## Accessibility & Inclusion (`accessibility_inclusion`, 1)

| id | label | definition | range | unit | direction | instruments | item of |
|---|---|---|---|---|---|---|---|
| `accessibility_outcome` | Accessibility Outcome | Whether people with disabilities could use a system, or the number of barriers they met. | 0 to 1 | success_failure | higher_is_better |  |  |
