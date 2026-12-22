# Sharing a dataset that others can pool

These rules make a study easy to reuse, with or without OpenDV. They come from mapping 88 open HCI studies.

## Tables

- **One row per participant and condition**, or per trial. Name the participant column and one column per factor.
- **Open formats:** CSV, TSV, Parquet or Excel. The pipeline also reads SPSS, Stata and JSON.
- **Only participants in the rows.** Put means, counts and question texts in another file. Two of the 88 studies had column means below their participants, and the pipeline first read these rows as people.
- **Item answers, not only scores.** The analysis then scores every study in the same way.
- **Numbers in number columns.** Leave a missing answer empty.

## Codebook

A codebook answers five questions for every measure:

1. Which questionnaire and which version is it?
2. What is the wording of each item?
3. What are the lowest and the highest answer, and what are their labels?
4. Which items are reversed, and are they already reversed in the file?
5. How were scores computed?

The third and fourth question matter most. Undeclared answer scales and undocumented directions caused most of the errors that the corpus audits found ([corpus](opendv_corpus.md)). The direction of the NASA-TLX performance item was undocumented in several studies.

## Mapping

Add a mapping file next to the data. It lists `raw column: measure` pairs and declares reversed items, recorded scales and missing-value codes ([mapping guide](sigchi_mapping_guide.md)). `opendv suggest <table> --yaml` drafts it, and `opendv check-mapping` checks it.

Then add the participant and condition columns of the study to `schemas/study_designs.yaml`. The analysis needs them to count participants and to compare conditions. If the conditions of a measure are columns of one row, list the measure under `conditions_as_columns`. The human reference values then count each column as one answer. Without the entry, they count the mean of the columns, as for the items of a scale.

## Repository

Deposit the data on Zenodo, figshare, 4TU.ResearchData, OSF or a Dataverse, with a DOI and an open license. A manifest can read all of these directly ([batch runner](batch_runner.md#source-types)).

## Privacy

OpenDV does not anonymize data. Before you deposit a table, remove names, e-mail addresses, IP addresses, survey access codes, exact dates of birth and free-text answers that can identify a person. Replace participant identifiers with numbers. Survey exports from Qualtrics and LimeSurvey contain IP addresses and locations by default.
