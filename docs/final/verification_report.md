# Verification performed for the final-code PR

Verified locally on **2026-12-09**, Windows, CPython 3.12.4 / CPU. Scientific baseline:
`experiments/1123` at `1bf356f1a520c73323945067a75109cfb3afd997`, plus the integration's
documented UTF-8/checkout fixes and wrapper. The original 1123 scientific runner,
protocol and result bytes were preserved.

| Check | Observed result |
| --- | --- |
| Existing regression tests plus new workspace-safety tests | **26 passed** |
| Frozen taxonomy verification | **14 hashes, 4,724 unique labels**; hierarchy valid |
| Full original-workbook processing | **1,067,371 rows**, 2,684 Profile customers; completed |
| Rebuilt A snapshot comparison | Decompressed `baskets`, `orders`, `clean_transactions`, `baskets_long` bytes **identical** to the published snapshot |
| Frozen-list Test replay | **6 / 6 tables matched**, including all 304 libraries |
| Full Profile → Discovery → Validation → freeze → Test | **16 / 16 tables matched**; Validation again selected **P5/120**; approximately 318 seconds |
| RQ1 Discovery/Validation review recomputation | **14 / 14 tables matched**; approximately 358 seconds |
| Recommendation, future B2 and future distinctness supplements | **8 / 8 tables matched**; approximately 319 seconds |

The full/review/supplement checks cover **38 distinct published CSV tables**. The
six-table fast replay repeats the main Test tables, so it is not counted as six
additional unique scientific tables. Comparisons include labels, shape, row order
and numeric values (rtol `1e-10`, atol `1e-12`), not just the rounded headline metrics.

Detailed machine-readable evidence:

- [Table-by-table checks and elapsed times](reproduction_checks.json)
- [Raw snapshot hashes](raw_data_verification.json)
- [Audited remote branch tips](branch_snapshot.json)

The timings above are measurements on this machine during concurrent work, not
speed guarantees. The raw reconstruction compares decompressed bytes because gzip
headers can include run-dependent metadata. Source data content was not adjusted
to make the comparison pass.

## Independent clean-install check

A second full main reproduction used a **new virtual environment installed from
`requirements-final.txt` and a clean Git worktree**. Installation completed,
`pip check` found no broken requirements, all 26 tests passed, and all 16 full-main
tables again matched. See [clean environment evidence](clean_environment_check.json)
for installed versions, source commit and elapsed time. This repeats the main
experiment; it does not increase the count of distinct scientific tables.

## Fixes discovered during clean staging

1. Windows Git converted several frozen taxonomy CSVs to CRLF. Added explicit
   `-text` entries for these files and restored their original Git blob bytes.
   Data values and recorded hashes were not changed.
2. Taxonomy validation used the platform default encoding. It now reads JSON/CSV
   explicitly as UTF-8 and passes without requiring a UTF-8 locale.
3. Historical 1123 runners assume sibling `repository`, `1122`, `1123` directories.
   The wrapper builds this layout in a new workspace and restores saved dependency
   bytes instead of weakening the original code/input hash checks.

4. The historical Conda environment used dependencies that did not transfer directly
   to a pip-installed Windows environment. Pinned `kiwisolver` to a version with a
   Python 3.12 Windows wheel, and upgraded `threadpoolctl` for current OpenBLAS
   wheels. A KMeans/thread-pool startup regression check now covers this failure.

## Limits of this verification

- Tests were run locally; the PR's GitHub Actions status must be checked separately.
  Adding a CI workflow is not a claim that remote CI has already passed.
- Raw annotation/LLM taxonomy creation was not rerun; the final pipeline validates
  and uses frozen manually reviewed taxonomy labels.
- Historical C source and branch-only future-work studies are preserved
  or linked, but are not certified as part of the 1123 end-to-end reproduction.
- No teammate approval or merge is implied. Review the checklist in [REVIEW.md](review_checklist.md).

## Cross-dataset module integration — 2026-12-10

Report §5.3.4 source and results are now included in `experiments/external_validation`. All 22 imported files are checked against source commit `0f8f43b9178cbb46997875e4095e09b25f171976`; the four Python scripts receive syntax checks and all result/freeze JSON files receive parse checks. See the [source manifest](cross_dataset_source_manifest.json). No external-data full rerun was performed, and the original Python 3.14 dependency environment was not newly certified. This is separate from the Online Retail II numerical verification above.
