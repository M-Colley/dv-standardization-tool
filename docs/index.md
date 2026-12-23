# OpenDV-HCI

OpenDV-HCI maps the dependent variables of human-computer interaction (HCI) studies to one shared vocabulary. The columns `TLX1`, `MentalLoad` and `Q3_md` all become `mental_demand`, with a definition, a scale, a direction and a source instrument. Data from different studies can then be checked, compared and pooled. Every mapping records where it came from, so each pooled number can be traced to its columns.

## Install

```bash
pip install "opendv-hci[llm,mcp] @ git+https://github.com/M-Colley/dv-standardization-tool"
```

[Reproducing the results](reproducibility.md) describes the exact environment of the published results.

## Quick start

```bash
opendv suggest answers.csv --yaml --output my_study_mapping.yaml   # draft a mapping, then correct it
opendv check-mapping my_study_mapping.yaml                         # check it against the schema
opendv reference compare answers.csv --participant participant_id --mapping my_study_mapping.yaml
opendv reference plan mental_demand --difference 2                 # plan the sample of a new study
```

[Usage workflows](usage_workflows.md) continues with many studies, and the [Python API](api.md) covers the same ground.

## Where to go next

- [What this project contributes](contribution.md): claims, evidence, limits and related work.
- [Results on 88 studies](opendv_corpus.md): what the mapping makes comparable, and where mapped values still go wrong.
- [Mapping a study](sigchi_mapping_guide.md) and the [DV schema reference](schema_reference.md).
- [Working with language models](llm_use.md): suggestions from a local model, tools for agents, and checks of simulated participants.
- [Batch runner](batch_runner.md) and [analysing several studies](multi_study_analysis_guide.md).
- [Schema design](schema_design.md) and [architecture](architecture.md).
- [Research agenda](research_agenda.md): experiments so far and open questions.
