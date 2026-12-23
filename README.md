# OpenDV-HCI

OpenDV-HCI maps the dependent variables of human-computer interaction (HCI) studies to one shared vocabulary. The columns `TLX1`, `MentalLoad` and `Q3_md` all become `mental_demand`, with a definition, a scale, a direction and a source instrument. Data from different studies can then be checked, compared and pooled.

![Shared measures, one relation study by study, and all pooled relations](analyses/figures_chi/fig0_teaser.png)

## What a shared vocabulary adds

Many HCI papers publish their data. The files rarely fit together, because every study names its measures differently. We mapped 88 studies with open data and compared what can be combined before and after the mapping.

<!-- table: evidence -->
| In 88 studies with open data | Column names | OpenDV mapping |
| --- | --- | --- |
| Names or measures behind the same dependent-variable columns | 1,155 | 155 |
| Pairs of studies that share a measure | 3.1% | 31.0% |
| Measures found in 10 or more studies | 1 | 20 |
| Correlations of two different constructs that can be pooled over 3 or more studies | 3 | 102 |
<!-- /table -->

- **It carries over to new files.** The schema was built on 39 studies. The 49 later studies use other column names and layouts, and the same schema maps them. We chose these studies because they hold at least two of its measures. In the second search, 30 of 84 data sets held fewer ([coverage](docs/contribution.md)).
- **Pooled relations replicate.** Two pre-registered tests used the 49 later studies. The first test narrowly missed its criterion (p = .052). In the second and larger test, 27 of the 32 testable relations from the earlier studies appeared again ([results](docs/heldout_results_2.md)).
- **It finds errors.** Comparing the studies revealed undeclared scales, wrong units, summary rows and reversed items in 23 of the 88 studies ([corrections](docs/opendv_corpus.md#errors-that-the-comparison-found)).
- **It gives human reference values.** They show what participants usually answer, how much people differ, and how many participants a new study needs.

[The contribution page](docs/contribution.md) lists every claim with its evidence and limits.

## Install

Python 3.12 or newer is required.

```bash
pip install "opendv-hci[llm,mcp] @ git+https://github.com/M-Colley/dv-standardization-tool"
```

The extras are optional: `llm` suggests mappings with a local model, `mcp` serves the tool to agents, `transformers` recognizes questionnaire items by their question texts, and `ui` adds a Streamlit app.

## Use

**Map your study.** The command proposes a mapping, you correct it, and the second command checks it against the schema.

```bash
opendv suggest answers.csv --yaml --output my_study_mapping.yaml
opendv check-mapping my_study_mapping.yaml
```

`suggest` asks a local model through [Ollama](https://ollama.com) (`ollama pull tev1:0.8b`). With `--model none`, it compares the names only and needs no model.

**Plan a study or check a data set** against the human studies of the corpus. `compare` also works on answers that a language model simulated.

```bash
opendv reference describe mental_demand
opendv reference plan mental_demand --difference 2 --design within
opendv reference compare answers.csv --participant participant_id --mapping my_study_mapping.yaml
```

**Combine studies.** A manifest lists the studies, which can be local folders, GitHub, OSF, Zenodo, figshare, 4TU or Dataverse. Save this one as `studies.yaml`:

```yaml
sources:
  - source_id: 3d_display_comp_vehicle
    source_type: github_repo
    location: https://github.com/M-Colley/3d-display-comp-vehicle
    mapping_path: schemas/3d_display_comp_vehicle_mapping.yaml
  - source_id: longitudinal_usa_germany_ehmi
    source_type: github_repo
    location: https://github.com/M-Colley/longitudinal_usa_germany_eHMI_comparison
    include_globs: ["**/data-main.xlsx", "**/QuestionnaireResult_*.xlsx"]
    mapping_path: schemas/longitudinal_usa_germany_ehmi_mapping.yaml
  - source_id: running_into_traffic_chi26
    source_type: zenodo_record
    location: https://zenodo.org/records/18344381
    include_globs: ["**/running_questionnaire.csv"]
    mapping_path: schemas/running_into_traffic_mapping.yaml
```

```bash
opendv batch --manifest studies.yaml --output-dir out
opendv check-data out
opendv analyze --input-dir out/standardized --output-dir results
```

The batch downloads 20 MB and takes about a minute. `check-data` reports three findings and ends with exit code 1, because the answers to two items of the trust questionnaire run against their scoring key. The package contains the mappings of these three studies. Your own study is another entry with `source_type: local_path`, its folder as `location`, and `mapping_path: my_study_mapping.yaml`.

The analysis writes pooled means, condition contrasts, correlations between measures, tests of measurement invariance, and a multiverse of the analysis choices. Every pooled number can be traced to its columns and to the step that mapped them.

**Use it from an agent.** The MCP server offers the vocabulary, the checks and the reference values as tools.

```bash
claude mcp add opendv -- opendv mcp
```

## Language models

A language model can name a column, and it chooses another name next time. In our experiment, a small model gave 509 columns 389 different names. People and models therefore need the same list of measures, and somebody has to check the result.

- `opendv suggest` drafts a mapping on your own computer. In 49 studies that the method had not seen, 86% of the accepted suggestions were right, and 77% in the harder of the two sets. Check every line before you use it.
- `opendv mcp` gives agents the vocabulary, the checks and the reference values.
- `opendv reference compare` tests whether simulated participants answer like people. The answers of a small model failed half of the checks, and human studies fail 6%.

[Working with language models](docs/llm_use.md) describes the experiments. The results above rest on curated mapping files, and none of these automatic suggestions enters them.

## Limits

- 36 of the 88 studies are about driving, and 21 come from SIGCHI venues.
- The team that built the schema also mapped the studies. Claude drafted the definitions and wrote the mappings of the 49 later studies from each study's documentation. No independent person has mapped the same studies yet.
- No shared scale reaches measurement invariance. Pooled means therefore describe where studies lie, and the relations are the stronger evidence.
- Only 11 effects of a manipulation could be pooled, over two or three studies each. Studies share measures more often than they share manipulations.

## Documentation

- [Map a study](docs/sigchi_mapping_guide.md) and [look up a measure](docs/schema_reference.md)
- [Batch runner](docs/batch_runner.md), [analyses](docs/multi_study_analysis_guide.md) and [Python API](docs/api.md)
- [Results on 88 studies](docs/opendv_corpus.md) and [language models](docs/llm_use.md)
- [Reproduce the results](docs/reproducibility.md), [research agenda](docs/research_agenda.md) and [changelog](docs/changelog.md)

New measures and study mappings are welcome as [issues](https://github.com/M-Colley/dv-standardization-tool/issues) or pull requests.

## Citation and origin

Please cite the software with [CITATION.cff](CITATION.cff). The code is available under the [MIT licence](LICENSE). The data of the studies stay under the licences of their authors, and the repository contains only mappings and summary statistics.

The project started as the MSc project P09 of Meriem Mehri, "Standardizing Reporting of Dependent Variables in HCI Research: A Naming Scheme and Conversion Tool for Open Data".
