# Integration scope and teammate review

This PR targets `main` but does not merge it. It starts from the latest `experiments/1123` commit, which contains current `main` as an ancestor. It preserves the frozen scientific files and adds reproducible packaging and clearly identified historical C source. No original branch is deleted, force-pushed or renamed.

## Branch inventory (2026-12-09)

Commit-pinned links remain valid even when branch tips later move. Machine-readable inventory: [branch_snapshot.json](branch_snapshot.json). Being absent from the ancestry does not mean a contribution was discarded: pinned handoffs and saved dependency bytes are explicit dependencies.

| Branch | Audited tip | Integration decision |
| --- | --- | --- |
| `a/online-retail-ii-data-preparation` | [4d335e34f8](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/4d335e34f86a7addb8cc86c806dab789af901646) | A cleaning code included through the main/1123 ancestry. |
| `a/online-retail-ii-data-snapshot` | [2ae672b7ea](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/2ae672b7ea6edb7f5e1561b6a64823004dea833e) | Pinned full-data blobs fetched by SHA; do not copy bulky inputs into the final source tree. |
| `b/activity-random-groups` | [f700b1ad41](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/f700b1ad41dbba6be9c1606ca411d3a1f7385b50) | A1 handoff reused via the pinned C package; final 1123 also reconstructs A1. A2 remains an earlier sensitivity study. |
| `b/business-extension` | [7f52e97c56](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/7f52e97c56460f36f890af9ec453975c70f656a6) | Additional business diagnostics retained on original branch; not required to reproduce final 1123 claims. |
| `b/customer-clustering` | [92b8f969be](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/92b8f969beafa770f2e501059aafb8b12e5f1013) | B implementation included through ancestry; final three-feature-set extension is in 1123. |
| `b/extra-evaluation` | [b7fc472cee](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/b7fc472cee8d8384b288399c69706d2c9f1cbf96) | Earlier E5/E9/E10 diagnostics retained on original branch; not silently substituted for final results. |
| `b/future-work-a` | [a071db94a6](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/a071db94a69eb8ecfbb48658737b929df80bf60a) | Exploratory future-work branch retained separately for review. |
| `b/future-work-b` | [2e2853cc3f](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/2e2853cc3f8bd66f1eee88555ca3bd8f32385f4a) | Exploratory future-work branch retained separately for review. |
| `b/taxonomy` | [c89430d4cb](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/c89430d4cb894154d6084b3eae7f70ba18a04069) | Frozen taxonomy and code included through ancestry. |
| `c/pattern-mining` | [fb734c4a65](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/fb734c4a654d9d473a57fca33f7e1266b4bc3260) | Historical SKU exploration retained on its branch; later C source imported from taxonomy branch. |
| `c/pattern-mining-taxonomy` | [656b6d4323](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/656b6d432320d731c3ced7835326da513679100a) | 40 historical source files imported with provenance; pinned handoff consumed; large historical outputs remain on this branch. |
| `d/evaluation` | [38555788cd](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/38555788cd732ed6d4706d5dbc73115b655a79a2) | Included through ancestry; retain original Restricted/100 protocol as historical, not final. |
| `docs/readme-progress-2026-11-08` | [d72ee1f7b6](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/d72ee1f7b68ed4b171dd5a3e02ce3cff61e944c9) | Historical progress already in ancestry; root navigation replaced by final submission guide. |
| `experiments/1122` | [8bc5b0e052](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/8bc5b0e052ed1869c91bdd630590bc02207a1875) | Required versioned dependencies included in 1123/replay_inputs; restore those exact bytes for final replay. |
| `experiments/1123` | [1bf356f1a5](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/1bf356f1a520c73323945067a75109cfb3afd997) | Canonical final integration baseline, including latest B2 Test and future-distinctness updates. |
| `experiments/cross-dataset-replication` | [0f8f43b917](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/0f8f43b9178cbb46997875e4095e09b25f171976) | Imported unchanged into `experiments/external_validation` for report §5.3.4; separate environment and reproduction. |
| `experiments/external-validation` | [0f8f43b917](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/0f8f43b9178cbb46997875e4095e09b25f171976) | Same source as cross-dataset-replication; included once. Outside the Online Retail II runner, but inside this PR. |
| `main` | [684d8bed0a](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/684d8bed0af54e6da067972d7a137d643dd68842) | Base branch; already an ancestor of 1123. Remains unchanged until PR approval. |

## What changed in the final integration

- Root README and final guides identify one canonical P5/120 Shared experiment and map RQ1–RQ3 to the actual code/tables.
- A portable runner stages the required sibling layout and restores original dependency bytes without modifying published files.
- A table comparator reports numeric reproduction; both fast frozen-list and full reconstruction routes are explicit.
- Frozen taxonomy CSVs now retain their Git bytes on Windows; taxonomy reads explicitly use UTF-8. Hash assertions remain enabled.
- Historical C scripts are visible with a source manifest; large old outputs stay linked to their original snapshot.
- A CPU requirements file and small CI unit/taxonomy check are provided. Full-data runs are documented separately from CI.
- `scripts/run_all.py` is labelled accurately as A data processing. Original evaluation paths remain stable to preserve freeze hashes.

## Required review before merging

| Reviewer role | Verify |
| --- | --- |
| A | Workbook provenance, cleaning policies, four-period boundaries; raw reconstruction evidence; final submission packaging. |
| B | Frozen taxonomy, three clustering definitions, A1/B2 semantics and any branch-only extension claimed in the final report. |
| C | SKU/category distinction, P1–P5, three-category increment checks, combination deduplication and Shared library interpretation. |
| D | P5/120 selection, freeze provenance, quality/BY denominators, Test coverage, recommendation and supplemental result map. |

- [ ] A teammate runs the clean-checkout setup and either full or frozen-list reproduction, then checks `comparison.json`.
- [ ] Main paper/poster numbers point to the listed 1123 tables rather than older P5/100 or Restricted tables.
- [ ] Teammates confirm whether any branch-only future-work or external-data result is actually required by the final report. If yes, add its dedicated protocol and reproduction before approval; do not replace the canonical data silently.
- [ ] Check reported CI status (a local pass is not a remote CI pass).
- [ ] Confirm final report/poster submission files separately; this PR organizes code and existing results, not a newly supplied PDF/PPTX.
- [ ] Approve the PR; only then merge into `main`. No automatic merge is enabled by this work.

Use PR review comments to request corrections. This preparation does not claim teammate approval or merge completion.

## Cross-dataset integration follow-up

Review [§5.3.4 source mapping and verification limits](cross_dataset_validation.md). Confirm the report distinguishes one-year pilot, two-year reselected/fixed configurations and Ta-Feng category granularity. Source bytes and frozen artifacts are preserved; independent environment installation and full-data numerical reproduction remain reviewer checks.
