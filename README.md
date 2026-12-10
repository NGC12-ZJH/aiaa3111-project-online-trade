# Do Customer Segments Make Better Basket Rules?

A temporal evaluation of customer segmentation, association rules, and recommendation utility on Online Retail II — AIAA3111 final code submission candidate.

**Review status:** this integration is proposed through a pull request. Teammates must review it before merging into `main`. The canonical reported experiment is **1123: P5 / 120 distinct category combinations, Shared libraries**. Older P5/100 Restricted and intermediate budget experiments are historical results, not the final headline comparison.

## Reading paths

| Your goal | Start here | Scope |
| --- | --- | --- |
| **1. Reproduce the final experiment** | [Setup and commands](#1-final-reproduction-entry) → [full guide](docs/final/reproduction_guide.md) | Environment, pinned full data, main workflow and checks |
| **2. Verify the final report** | [Report results](#2-final-report-results) → [result-to-code map](docs/final/results_index.md) | Main RQ1–RQ3 evidence and separately identified recommendation additions |
| **3. Understand other experiments** | [Supplement/history map](#3-supplementary-and-historical-experiments) → [experiment status guide](docs/final/experiment_status.md) | Purpose, version, execution dependencies and superseded outputs |

For PR review, use the [review checklist](docs/final/review_checklist.md) and [verification record](docs/final/verification_report.md). Review status does not imply that every optional supplement runs in the main command.

## Research workflow

1. **Data preparation (A):** clean the UCI transaction workbook, retain auditable exclusions, build orders/baskets and four chronological periods.
2. **Profile and taxonomy (B):** fit RFM, Purchase, and RFM+Purchase clusters using Profile only; map SKUs to the frozen category taxonomy.
3. **Discovery (C and final integration):** count two-/three-category patterns; apply P1–P5; compare global, segment-derived and matched-random libraries. Pool segment rules, remove duplicate combinations, and refill the common budget.
4. **Validation (D):** choose the shared configuration and capacity; freeze lists and data/code hashes.
5. **Test (D):** evaluate co-purchase coverage, rule-quality evidence, and masked-category recommendation; run declared R1/R2 and recommendation sensitivity analyses.

The final 1123 runner uses exact bitset counting over a bounded category candidate space. C's original SKU/category FP-Growth and Apriori experiments are retained separately. Their algorithms and historical budgets should not be conflated.

| Period | Start (inclusive) | End (exclusive) | Role |
| --- | --- | --- | --- |
| Profile | 2009-12-01 | 2010-06-01 | Features, clusters and control strata |
| Discovery | 2010-06-01 | 2010-12-01 | Candidate rules and ranking |
| Validation | 2010-12-01 | 2011-06-01 | Configuration and budget selection |
| Test | 2011-06-01 | 2011-12-01 | Frozen future evaluation |

The 1123 analyses are explicitly documented as historical Test supplementary evaluation. This packaging work does not turn retrospective analyses into a new preregistered test.

## 1. Final reproduction entry

Use Git (including history), Python **3.12**, and a CPU; no GPU or LLM account is needed for the final numerical workflow. Do not use GitHub's source ZIP or a shallow single-branch clone: the data loader reads pinned Git snapshots.

```bash
git clone https://github.com/NGC12-ZJH/aiaa3111-project-online-trade.git
cd aiaa3111-project-online-trade
# Before this PR is merged:
git switch submission/final-code-review
python -m venv .venv
```

Activate `.venv` using `.venv\Scripts\Activate.ps1` on PowerShell, or `source .venv/bin/activate` on macOS/Linux. Then:

```bash
python -m pip install -r requirements-final.txt
python -X utf8 scripts/reproduce_final.py full --work ../retail-final-full
python -X utf8 scripts/check_final_reproduction.py --work ../retail-final-full
```

The command rebuilds Profile labels, 300 R1 controls (historical code ID: A1), Discovery lists, Validation selection, freeze and Test from the pinned full-data snapshots. It creates a new isolated workspace and refuses an existing destination. Published outputs are not overwritten. See the guide for raw-workbook reconstruction, faster frozen-list replay, RQ1/B2 recomputation and recommendation supplements.

## 2. Final report results

Use the [result-to-code map](docs/final/results_index.md) to trace reported results to code and evidence. Report labels **R1/R2** correspond to historical computational IDs **A1/B2**; frozen files retain their original names.

| Report content | Authoritative entry | Reproduction route |
| --- | --- | --- |
| RQ1: category-mix differences and matched controls | [1123 result index](experiments/1123/INDEX.md), [RQ1 sources](docs/final/results_index.md#rq1--are-the-patterns-distinct) | `discovery-review`; future distinctness in `supplements` |
| RQ2: P5/120 Shared coverage and future quality | [Validation selection](experiments/1123/results/validation_ranking.csv), [frozen libraries](experiments/1123/results/freeze.json), [Test systems](experiments/1123/results/test/systems.csv) | `full`, or `replay` for frozen-list Test only |
| RQ3: original masked-category recommendation | [Test recommendation](experiments/1123/results/test/recommendation.csv), [utility diagnostics](experiments/1123/test_utility/README.md) | `full` / `replay`; diagnostics in `supplements` |
| §5.3.4: cross-dataset external validation | [Module guide and result sources](docs/final/cross_dataset_validation.md) | Separate environment and dataset-specific commands; not part of `full` |
| Added recommendation comparisons and capacity curves | [Unified summary](docs/final/recommendation_supplement_summary.md), [report-aligned tables and Figures 8/11](experiments/segment_rule_capacity/report_aligned/recommendation_capacity_report.md) | Separate experiment commands; see the summary and status guide |

The main budget is **120 distinct unordered category combinations**. Expanded recommendation experiments also examine **directional rules and ALL-qualified pools**; their budgets and selection procedures must not be substituted for the main protocol. Supplementary analyses reuse historical Test data and are not a new prospective blind test.

## 3. Supplementary and historical experiments

| Location / version | Purpose | Participation in final reproduction |
| --- | --- | --- |
| `experiments/1123` | Canonical P5/120 Shared workflow, frozen evidence and follow-up diagnostics | Main `full` / `replay`; follow-ups have separate modes |
| `experiments/shared_full_store` | Shared-library evaluation implementation and earlier outputs | Implementation dependency; earlier outputs are not the final 1123 headline tables |
| `experiments/1122`, `experiments/1123/replay_inputs` | Historical feature code and exact replay dependencies | Required by staged reproduction; keep original paths |
| `experiments/validation_budget_redesign`, `validation_four_metrics`, `discovery_residual_refill` | Earlier budget, mask and candidate-building implementations | Referenced/imported by later workflows; not standalone final-result entry points |
| `experiments/item_knn_ease` | Initial Popularity / rules / Item-KNN / EASE comparison | Separate supplement; completed outputs are `results_v2`, not the initial `results` |
| `experiments/item_knn_ease_capacity` | Expanded global rules and sparse model capacity | Separate supplement; updates the initial limited-rule-budget comparison |
| `experiments/segment_rule_capacity` | Expanded G/L/R1/R2 selection, scoring diagnostics and capacity curves | Separate supplement; `results` is frozen evidence, `report_aligned` is the report display layer |
| `experiments/external_validation` | Report §5.3.4: Complete Journey and Ta-Feng external checks | Separate reproduction; original source and frozen results imported unchanged |
| `experiments/c_pattern`, other older experiments and `results/tables/validation*` | Earlier mining, ranking and evaluation provenance | Historical references, not the primary final-result entry; dependencies must be checked before removal |

See the [experiment status guide](docs/final/experiment_status.md) for version boundaries and retained compatibility files. Historical directories are preserved rather than deleted or renamed: frozen manifests and imports depend on their bytes and locations.

### Supporting code and data

- `src/online_trade/data`, `scripts/process_online_retail_ii.py`: raw-data cleaning. `scripts/run_all.py` is **data-only**, not the full research workflow.
- `src/online_trade/clustering`, `src/online_trade/taxonomy`, `data/taxonomy`, `configs/taxonomy`: feature/taxonomy implementation and frozen labels.
- `src/online_trade/evaluation`, `tests`: reusable evaluation logic and regression tests.
- `scripts/reproduce_final.py`, `scripts/check_final_reproduction.py`: final orchestration and numerical checks.

## Data and interpretation

Dataset: [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii), [DOI](https://doi.org/10.24432/C5CG6D). See [raw-data provenance](data/raw/README.md) and the reproduction guide for the workbook SHA-256 and pinned snapshot commits. Taxonomy is reused as a frozen research artifact; rerunning its original LLM-assisted/manual annotation is not required and would not guarantee identical labels.

Final budgets count **distinct unordered combinations**, with a retained direction for recommendation. All orders can match rules from any segment in a Shared library. Thus differences measure rule-library construction, not segment-restricted personalization. Co-purchase coverage, future rule quality, and Hit@5 answer different questions; neither offline metric proves revenue or causal uplift.

The previous branch README is preserved in [history](docs/history/README_before_final_integration.md); its internal relative links refer to its original location and should be followed through the pinned source branch in the review guide.

File names and compatibility entries follow the [final-report naming map](docs/final/file_naming_conventions.md).
