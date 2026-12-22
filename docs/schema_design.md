# Schema design

OpenDV describes what a study measured in three files. Each file answers one question.

| File | Question |
|---|---|
| `schemas/standard_dv_mapping.yaml` | Which outcome does a column hold? |
| `schemas/instruments.yaml` | How is a questionnaire scored from its items? |
| `schemas/study_designs.yaml` | Which columns of a study hold participants and conditions? |

## Dependent variables

The [schema reference](schema_reference.md) lists all 206 dependent variables. One entry looks like this:

```yaml
- id: mental_demand
  label: Mental Demand
  definition: "NASA-TLX mental demand: how much mental activity was required, such as thinking, deciding, remembering and searching."
  cluster: cognitive_load
  measurement:
    category: Likert
    primary_unit: "21-point (0-20)"
    allowed_units: ["21-point", "Likert", "VAS"]
    scale_type: ordinal
    direction: lower_is_better
    canonical_range: [0, 20]
  aliases: [tlx_mental_demand, nasa_tlx_mental, TLX1]
  instruments: ["NASA-TLX (Global or Subscales)"]
```

| Field | Rule |
|---|---|
| `id` | `lower_snake_case`; never renamed, because mappings and results refer to it |
| `definition` | one or two sentences that decide whether a column belongs here |
| `canonical_range` | the scale on which studies are pooled; empty for times and counts |
| `direction` | what a higher value means |
| `aliases` | names that several studies use for exactly this measure |
| `subitem_of` | the construct that a subscale belongs to |
| `notes` | scoring rules and confusions to avoid |

**One entry, one scale.** An entry names the scale of one instrument, or a construct whose instruments share a range. Single ratings of mental effort are therefore separate from `mental_demand`: `paas_mental_effort` runs from 1 to 9, and `rsme` from 0 to 150.

**Definitions decide.** A person or a model maps a column by comparing it with the definitions. An entry without a clear definition gets wrong columns.

**Few aliases.** A shared alias applies to every study. The alias `PE` stood for performance expectancy (UTAUT) and took the NASA-TLX performance item of two studies. Short names belong in the mapping of a study.

The [mapping guide](sigchi_mapping_guide.md#7-proposing-a-new-dv) lists the steps to add an entry.

## Questionnaires

The registry lists the items of a questionnaire with their wording and key, the possible answer codings, and the scoring rule with its citation:

```yaml
instruments:
  sus:
    citation: "Brooke, J. (1996). SUS: A 'quick and dirty' usability scale. ..."
    response_codings: [[1, 5]]
    items:
      - {id: SUS1, aliases: [sus1, sus_1], key: 1, wording: "I think that I would like to use this system frequently."}
      - {id: SUS2, aliases: [sus2, sus_2], key: -1, wording: "I found the system unnecessarily complex."}
    scores:
      sus_score: {dv: usability, items: [SUS1, SUS2, ...], centering: min, aggregate: sum, multiplier: 2.5}
```

The registry holds the SUS, the raw NASA-TLX, the acceptance scale of Van der Laan et al., perceived safety, the UEQ-S, the SSQ and the TiA of Körber. The analysis computes every score whose items are all present. A new questionnaire needs an entry and no Python code. [Plugins](api.md#plugins) can add registries from other packages.

- **Coding.** Some questionnaires are exported in several codings, such as 1 to 5 and −2 to +2. The analysis takes the first coding that contains every recorded answer. It does not score answers outside every coding.
- **Conditions side by side.** Some tables hold one column per condition. The score of a row is then the mean over its conditions.
- **Tests.** `tests/test_instruments.py` checks each score against worked examples, and checks that its possible range equals the `canonical_range` of its dependent variable.

A scale that only one study uses belongs in the `scales` block of the study's mapping, with its items, its reversed items and its range. Without such a block, several columns of a study that map to the same measure are averaged per row. The batch reports Cronbach's α for them, and names the items that correlate negatively. It never reverses an item on the evidence of the data.

## Study designs

`schemas/study_designs.yaml` names the participant column and the condition columns of a study. The analysis uses them to count participants, to average the rows of one participant, and to compare conditions ([guide](multi_study_analysis_guide.md)).

## Validation

`opendv validate <file>` checks a schema file. The tests validate all schema files, and `python -m opendv.schema_export` writes the reference page and the CSV and JSON exports.
