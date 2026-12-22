# Reproducing the results

The repository contains the code, the mappings and all result tables. The data of the studies are downloaded from their original repositories.

| Result | Folder | Run | Environment |
|---|---|---|---|
| 88-study corpus, figures | `analyses/opendv_corpus/`, `analyses/figures_chi/` | 2026-12-22, schema 3.5 | the current lockfiles |
| Local decision models, free naming, simulated participants | `analyses/decision_mapping/`, `analyses/free_naming/`, `analyses/simulated_participants/` | 2026-12-22 | the current lockfiles, Ollama 0.40.24 |
| Validation of the reference values | `analyses/human_reference/` | 2026-12-22 | the current lockfiles |
| Pre-registered tests | `analyses/heldout/`, `analyses/heldout_2/` | 2026-11-05 and 2026-11-14, frozen | the lockfiles at commit `58a91dc` |
| Relations of the 39 development studies | `analyses/output_relations/` | 2026-11-16, targets of the second test | the lockfiles at commit `58a91dc` |
| Benchmark of the generative models | `analyses/output_llm_evaluation/` | 2026-11-15 to 2026-11-17 | the lockfiles at commit `58a91dc` |

The means and figures of the 39 development studies alone (`analyses/output_python_full/`, `analyses/output_multiverse/`) were removed in version 4.0. The corpus contains these studies, and the old pools counted answers as participants. Commit `58a91dc` has the old files, and its version of this page describes every earlier run.

## Python

`uv.lock` pins every package for all platforms and Python 3.12 or newer.

```bash
uv sync --frozen --all-extras          # with uv
pip install -r requirements-lock.txt   # with pip (the same pins, exported from uv.lock)
pip install --no-deps -e .
```

The benchmark of the generative models needs PyTorch. PyPI has the CPU build for Windows. For a GPU, install the CUDA wheel of the pinned version first.

After a change of the dependencies in `pyproject.toml`, run `uv lock` and `uv export --frozen --all-extras --no-default-groups --no-hashes --no-emit-project --format requirements-txt -o requirements-lock.txt`. CI checks that both files match.

## R

The measurement-invariance step calls `Rscript` with lavaan (`opendv/analysis/measurement_invariance.R`). `renv.lock` pins the versions of R, lavaan, jsonlite and their dependencies. The analysis logs a warning if another version of lavaan runs, because versions can give slightly different estimates:

```r
install.packages("renv")
renv::restore(lockfile = "renv.lock")
```

Without R the analysis still runs and reports invariance as `not_tested`, and the lavaan simulation tests are skipped. The effect-size and estimator checks in `tests/test_meta_analysis_reference.py` compare against a stored metafor 5.2.1 fixture, so they do not need R.

## Models

The decision models and the generative model of the newer experiments run in [Ollama](https://ollama.com). A tag can move to other weights, so compare the digest (`ollama show --verbose`, or `GET /api/tags`):

| Model | Use | Digest |
|---|---|---|
| `tev1:0.8b` | decision mapping | `abc31fdb0bf52506cc47091145ac19c4cfb509b73a6841789324f9e32200c099` |
| `gemma4:e2b` | free naming, simulated participants | `b37049369adfe3d2b653af0ab301a062ca5cbe96ace6aa0d3f2559ee9b563fc2` |

The older benchmark loads these Hugging Face snapshots:

| Model | Use | Revision |
|---|---|---|
| `google/gemma-4-E2B-it` | generative mapping | `3e22461f65e89153144f8adb70e3b8c2cc9845a7` |
| `google/gemma-4-E4B-it` | comparison with E2B (tokenizer and template; the weights are from snapshot `fee6332c1abaafb77f6f9624236c63aa2f1d0187` with the same configuration) | `ee0ef6023621cff504d758262d4e04895a5af4a2` |
| `BAAI/bge-small-en-v1.5` | dense retrieval | `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a` |
| `intfloat/multilingual-e5-small` | question-text headers, dense retrieval of German labels | `614241f622f53c4eeff9890bdc4f31cfecc418b3` |

Answers are generated greedily, so the same snapshot and inputs give the same answers. `HF_HUB_OFFLINE=1` prevents a download of newer files.

## Data

`analyses/opendv_corpus/sources_manifest.yaml` lists all 88 studies, and `sources_manifest_no4tu.yaml` the 39 development studies. The batch downloads 11 studies itself. The other files are pinned by checksum and downloaded with:

```bash
for s in development_sources/sources.yaml:development development_sources/sources_search.yaml:development \
         heldout/sources.yaml:heldout heldout_2/sources.yaml:heldout_2; do
  python -m opendv.analysis.confirmatory fetch --sources "analyses/${s%%:*}" --data-dir "data/raw/${s##*:}"
done
```

Every run records the version of each source (a Git commit, or the version and checksums of a repository record) in `meta_view.csv`. Some links will break over time. Three data sets on Dryad need an access token and are not part of the corpus.

## Pickled data files

Downloaded data is untrusted, and unpickling runs code: a pickle names functions that `pickle.load` imports and calls, so loading a `.pkl` from a repository runs whatever its author put there. The pipeline therefore never unpickles by default.

- **Batch.** `.pkl` and `.pickle` files are discovered but not loaded. The run logs a warning naming them and lists them under `refused_pickle_files` in `run_summary.json`; a source whose files are all pickles is reported as `not_available`. This holds for every source type, local folders included.
- **Opt-in.** `allow_pickle: true` on a manifest source unpickles its pickles (`opendv convert --allow-pickle` for one file, `opendv.standardize(..., allow_pickle=True)` in Python). Set it only for files you created yourself. No shipped manifest sets it, and a test checks that none does.
- **Outputs.** The standardized table of a pickle input is written as Parquet (it keeps the column types), so nothing downstream needs to unpickle. The analysis skips pickles left in an output folder from older runs, with a warning.

When a study's tables exist only as pickles, convert them once and pin the result:

1. Record the checksum of each pickle as published (the git blob hash at a pinned commit, or the repository's SHA-256 or MD5).
2. Optionally list what the file would import: `python -m pickletools file.pkl` disassembles it without running it. Globals other than pandas, NumPy and builtins constructors are a reason to stop.
3. Convert in a disposable environment with no network, no credentials and none of your files (a fresh container or VM with pandas installed): `python -I -c "import sys, pandas as pd; pd.read_pickle(sys.argv[1]).to_parquet(sys.argv[2])" file.pkl file.parquet`. Pickled DataFrames depend on the pandas version that wrote them, so note the version that read them.
4. Deposit the Parquet files where they can be fetched by checksum (an OSF or Zenodo record, or a commit in a repository you control), list them with their SHA-256 in `analyses/development_sources/sources.yaml`, fetch them with the `confirmatory fetch` command above, and read them as a `local_path` source. Keep the input checksums from step 1 next to them so the conversion can be traced.

`road_bumps_touch` needs none of this. Its `data/` folder holds the four tables the paper's ANOVAs read (`R_Count_Down.csv`, `R_Count_Move.csv`, `R_Offset.csv`, `R_TCT.csv`: touch counts and touch offset per participant and condition, task completion time also per stimulus, computed by the authors from the pickles) and four pickles with the raw touch and accelerometer logs. The manifest reads the CSV tables only, mapped by `schemas/road_bumps_touch_mapping.yaml`.

## Rerunning

| Result | Commands |
|---|---|
| 88-study corpus and figures | [`analyses/opendv_corpus/README.md`](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/opendv_corpus) |
| Decision models | `bash analyses/decision_mapping/run.sh development`, `bash analyses/decision_mapping/run.sh heldout` |
| Free naming | `bash analyses/free_naming/run.sh` |
| Simulated participants | the commands in [`analyses/simulated_participants/README.md`](https://github.com/M-Colley/dv-standardization-tool/tree/main/analyses/simulated_participants) |
| Validation of the reference values | `python -m analyses.human_reference.validate` |
| Pre-registered tests | `bash analyses/heldout/run.sh`, `bash analyses/heldout_2/run.sh` |
| Generative models | `bash analyses/model_comparison/run.sh`, `bash analyses/schema_stability/run.sh`, `bash analyses/schema_stability_followup/run.sh` |

The number of batch workers does not change the results. A worker needs about 4 GB of memory. If a worker runs out of memory, the file that it was reading is missing. The batch then ends with exit code 1, and `run.sh` stops. Start it again with fewer workers, such as `WORKERS=2`.

The output path does not change the results either. The batch shortens long file names with a hash, and the analyses identify a file by its path in the source.
