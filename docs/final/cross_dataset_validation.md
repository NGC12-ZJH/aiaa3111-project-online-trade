# Cross-dataset external validation — report §5.3.4

This is a separate external-validation module, included alongside the Online Retail II final workflow. It is not run by `scripts/reproduce_final.py full`, and its results must not be pooled with Online Retail II orders.

## Source and scope

Imported unchanged from `experiments/cross-dataset-replication` at commit `0f8f43b9178cbb46997875e4095e09b25f171976`. The alias branch `experiments/external-validation` pointed to the same commit at the original audit. The [source manifest](cross_dataset_source_manifest.json) records all 22 imported files and SHA-256 checksums.

Read the [original experiment documentation](../../experiments/external_validation/README.md) for data access, protocols, exact commands and all outputs. Historical computational labels A1/B2 are displayed as R1/R2 in the final report; historical S/A2 sensitivities are different controls and are not renamed.

## Report evidence and version boundaries

| Dataset / version | Role and protocol | Evidence |
| --- | --- | --- |
| Complete Journey one-year | Exploratory pilot; independent pair-rule thresholds, quarterly split; not the complete final protocol | [Pilot results](../../experiments/external_validation/results/dunnhumby_one_year/complete_journey_results.json) |
| Complete Journey two-year | External replication; separately selected Restricted P5/100 and Shared P1/130 must be distinguished | [Results](../../experiments/external_validation/results/dunnhumby_two_year/results.json), [freeze](../../experiments/external_validation/results/dunnhumby_two_year/freeze.json) |
| Complete Journey fixed configuration | Shared P5/120 check, distinct from the reselected P1/130 comparison | [Test results](../../experiments/external_validation/results/dunnhumby_two_year/fixed_p5_120_test.json), [freeze](../../experiments/external_validation/results/dunnhumby_two_year/fixed_p5_120_freeze.json) |
| Ta-Feng | Purchase-based Shared replication; original subclass and four-digit-prefix sensitivity; main feasible comparison P1/120 | [Results](../../experiments/external_validation/results/ta_feng/results.json), [prefix freeze](../../experiments/external_validation/results/ta_feng/prefix4_freeze.json) |

For interpretation, compare methods **within the same dataset, representation, configuration and Test sample**. Category granularity, time windows and basket construction differ. Ta-Feng cannot fill P5/120 from its eligible global pool; its feasible P1/120 selection is not an exact fixed-P5 replication. The original module also includes structure and activity-control diagnostics, indexed in its README.

## Independent environment and execution

The source module records Python **3.14** and its own pinned [requirements](../../experiments/external_validation/requirements.txt). Do not install them into the Online Retail II Python 3.12 environment. These pins are preserved as source provenance, not newly certified by this integration.

From the repository root, create and activate a separate Python 3.14 environment (on Windows, `py -3.14 -m venv .venv-external`; activate `.venv-external/Scripts/Activate.ps1`). Then:

```bash
python -m pip install -r experiments/external_validation/requirements.txt
cd experiments/external_validation
python run_dunnhumby_two_year.py /path/dunnhumby_The-Complete-Journey.zip replay/two-year
python dunnhumby_diagnostics.py /path/dunnhumby_The-Complete-Journey.zip replay/two-year --fixed-shared
python run_ta_feng.py /path/ta_feng.csv.zip replay/ta-feng
```

Replace placeholders with downloaded input paths, quoted if they contain spaces. Use new output directories and follow the original README for pilot, structure, SKU and activity-control runs. The original scripts may write into existing destinations; do not target checked-in `results/` directories. Input sources and recorded data hashes are documented in the original module and result JSON files. Raw external transactions are not included in this import.

## Verification status

Integration checks verify all imported bytes against the source commit, parse all JSON artifacts and compile all four Python scripts without executing them. This confirms faithful packaging and basic file integrity, not numerical reproduction.

The current main-workflow environment lacks `pyreadr`, required even by the external shared helpers. No external full-data run or fresh installation of the recorded Python 3.14 environment was performed in this integration. External-data reproducibility therefore remains a separate reviewer check; the certified Online Retail II checks do not certify this module. Do not describe the imported results as newly rerun.
