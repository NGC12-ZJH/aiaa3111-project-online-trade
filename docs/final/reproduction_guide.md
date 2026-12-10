# Final-code reproduction guide

The canonical submission is the 1123 experiment: P5, 120 distinct combinations,
Shared libraries, RFM / RFM+Purchase / Purchase, with A1 and B2 controls.
Use the root README and this guide in preference to historical run instructions.

## 1. Environment and checkout

Use Git and CPython 3.12. The reviewed environment is Windows / Python 3.12.4;
other operating systems have not been empirically certified. No CUDA, LLM key,
office application, or GitHub token is needed to reproduce public data.

Clone the full repository, switch to `submission/final-code-review` before merge
(or `main` after the reviewed PR is merged), create a virtual environment, and run:

```bash
python -m pip install -r requirements-final.txt
python -X utf8 scripts/run_taxonomy.py validate
```

Do not install `requirements-validation.txt` or `experiments/1122/requirements.txt`
on top of this environment: those files record historical environments. The final
requirements list records the clean virtual environment tested for this submission integration.
Original C development scripts have additional dependencies such as `mlxtend` and
`psutil`; they are not part of the canonical final runner.

Allow several GB of free disk space for Git history, processed snapshots and
separate workspaces. Each mode deliberately copies the tracked source and original
artifacts; do not place a work directory inside a tracked experiment directory.
Workspaces borrow the source clone's Git object store, so keep the clone available.

## 2. Data access and provenance

The final numerical pipeline uses **full-data processed snapshots**, not a sample.
`prepare_validation_inputs.py` reads pinned Git blobs and checks the A basket hash:

| Input | Frozen source |
| --- | --- |
| A orders, clean transaction lines, baskets and manifest | `2ae672b7ea6edb7f5e1561b6a64823004dea833e` |
| C handoff zip, labels, A1 inputs and P1–P5 settings | `ac2b8a3338198c24c7cf6203aa623be11a02d2f8` |
| Taxonomy | `data/taxonomy/item_taxonomy_v1.csv`, checked against the handoff and freeze manifests |

The input-preparation command exports Discovery and Validation locally. Test is
loaded by the evaluation stage from the pinned snapshot. Prepared customer-level
inputs live under the ignored `data/processed/local/` directory of the staged copy.

A source ZIP, `--depth 1`, or `--single-branch` clone may omit needed Git objects.
Use a normal full clone. If necessary, fetch the data/handoff histories:

```bash
git fetch origin a/online-retail-ii-data-snapshot c/pattern-mining-taxonomy
```

For a shallow clone, first run `git fetch --unshallow origin`. Do not run this on
an already complete clone. No absolute path to a teammate's computer is required.

### Optional reconstruction from the original workbook

Download [Online Retail II from UCI](https://archive.ics.uci.edu/dataset/502/online+retail+ii)
and extract `online_retail_II.xlsx`. Expected SHA-256:
`bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`.
The workbook has 1,067,371 physical transaction rows across its two worksheets.
Do not save it again in Excel before processing, because the byte hash will change.

```bash
python -X utf8 scripts/process_online_retail_ii.py --input /path/to/online_retail_II.xlsx --output-dir ../retail-raw-rebuild
```

On Windows substitute a quoted path such as `"C:/data/online_retail_II.xlsx"`.
This runs A's full cleaning and writes a fresh manifest, transaction, order and
basket outputs. The canonical research replay still uses the pinned snapshot;
replacing it with newly generated data is a new input version, not an invisible
update to the old freeze. See [A's guide](../data_processing_guide.md) for policies.

Taxonomy annotation originally included LLM assistance and human review. Final
numeric reproduction reuses its audited labels; rerunning annotation would require
separate resources and would not guarantee identical output.

## 3. Run the final workflow

All commands run from the repository root. Every `--work` path must be new.
The wrapper creates the historical `repository / 1122 / 1123` sibling layout and
restores the exact saved 1122 dependency bytes automatically. Original scripts,
protocols and checked-in result files are not rewritten.

### Full main experiment

```bash
python -X utf8 scripts/reproduce_final.py full --work ../retail-final-full
python -X utf8 scripts/check_final_reproduction.py --work ../retail-final-full
```

Rebuilds Profile features and three partitions; reconstructs 100 activity-matched
A1 controls per partition; counts and ranks Discovery candidates for P1–P5;
evaluates the Validation budget grid; selects and freezes P5/120; evaluates Test.
Expected: 304 libraries, 456,000 Discovery path entries, 45,600 Validation system
rows, and 36,480 frozen library positions. The comparator checks 16 published tables.

### Faster frozen-list Test replay

```bash
python -X utf8 scripts/reproduce_final.py replay --work ../retail-final-replay
python -X utf8 scripts/check_final_reproduction.py --work ../retail-final-replay
```

This recomputes all 304 libraries' Test metrics from the published freeze and
full Test data. It is useful for a quick reviewer check, but **does not rebuild
Discovery or reselect parameters**. All six Test tables are compared numerically.

### RQ1 and Discovery/Validation diagnostics

```bash
python -X utf8 scripts/reproduce_final.py discovery-review --work ../retail-final-rq1
python -X utf8 scripts/check_final_reproduction.py --work ../retail-final-rq1
```

Rebuilds the original review-followup analyses, including category-mix differences,
100 B2 controls per partition, greedy global lists, scaling sensitivity and
resampling stability. These diagnostics reuse the published main freeze. They do
not select a new Test configuration. Outputs are in `1123/review_followup/results_replay`.

### Recommendation and future B2 supplements

```bash
python -X utf8 scripts/reproduce_final.py supplements --work ../retail-final-supplements
python -X utf8 scripts/check_final_reproduction.py --work ../retail-final-supplements
```

Replays the cart-context fallback, G100-to-G200 comparison and SKU-history comparisons;
evaluates the saved 305 G/L/B2/greedy libraries on Test; recomputes Validation-to-Test
Bray–Curtis and 600 B2 draws. Each supplement uses the published main freeze and
its documented evaluation denominator, not an assumed common denominator.

## 4. Outputs, metrics and verification

Each successful run writes `run_summary.json`. The comparison command writes
`comparison.json` and fails on a missing table, different row order/shape, label or
numerical mismatch (rtol `1e-10`, atol `1e-12`). Timestamp, machine path and new
freeze timestamp differences are not scientific discrepancies; original runners
independently check input, code and frozen artifact hashes.

| Final Test quantity | Expected |
| --- | ---: |
| Full-store valid orders | 10,890 |
| Identified-customer orders | 10,262 |
| Maskable category-recommendation orders | 9,728 |
| G / RFM / RFM+Purchase / Purchase covered orders | 8,475 / 8,455 / 8,492 / 8,571 |
| G / RFM / RFM+Purchase / Purchase Hit@5 | 29.88% / 29.30% / 29.65% / 29.95% |

Use the underlying CSV values rather than rounded README percentages for comparison.
See [result map](results_index.md) for files and [verification](verification_report.md) for
the measured run status and duration. These commands are CPU-only; run times depend
on hardware and concurrent work.

To run unit tests on PowerShell:

```powershell
$env:PYTHONPATH = 'src'
python -m unittest discover -s tests -v
```

On macOS/Linux use `PYTHONPATH=src python -m unittest discover -s tests -v`.

## 5. Troubleshooting and scope

- Existing work directory: choose a different path; the runner never deletes it.
- Hash mismatch: use a clean Git checkout with this branch's `.gitattributes`.
  Do not disable assertions or replace a saved hash with the current file's hash.
- Windows decoding errors in legacy commands: use `python -X utf8`; the taxonomy
  verifier now explicitly reads UTF-8. Frozen evaluator files remain byte-identical.
- Unknown physical core count warning from joblib: this environment falls back to
  logical cores; the numerical results are still checked. It is not an experiment failure.
- These are offline historical analyses. Newly created freeze timestamps during
  reproduction do not constitute a new prospective registration.
- External-dataset and other exploratory branch experiments are indexed separately
  in the review guide and are not silently mixed into the final 1123 headline results.

## Cross-dataset external validation (report §5.3.4)

Use the [separate module guide](cross_dataset_validation.md) for Complete Journey and Ta-Feng inputs, environment and commands. This module is included in the PR but is not executed by any `reproduce_final.py` mode. Do not mix its Python 3.14 dependency pins with the main Python 3.12 environment. Imported results have been checked for source fidelity and file integrity; full external-data numerical reproduction has not been performed during this integration.
