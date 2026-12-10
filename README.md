# Do Customer Segments Make Better Basket Rules?

A temporal evaluation of customer segmentation, association rules, and recommendation utility on Online Retail II — AIAA3111 final code submission candidate.

**Review status:** this integration is proposed through a pull request. Teammates must review it before merging into `main`. The canonical reported experiment is **1123: P5 / 120 distinct category combinations, Shared libraries**. Older P5/100 Restricted and intermediate budget experiments are historical results, not the final headline comparison.

## Start here

- [Reproduction and data access](docs/final/reproduction_guide.md): environment, full-data commands, expected outputs, troubleshooting.
- [Result-to-code map](docs/final/results_index.md): where each research question is implemented and reported.
- [Branch integration and review checklist](docs/final/review_checklist.md): what was included, retained as history, and requires teammate approval.
- [Verification record](docs/final/verification_report.md): checks actually performed for this PR.
- [1123 result index](experiments/1123/INDEX.md): original protocols, frozen rule libraries, evidence tables and supplementary experiments.

## Research workflow

1. **Data preparation (A):** clean the UCI transaction workbook, retain auditable exclusions, build orders/baskets and four chronological periods.
2. **Profile and taxonomy (B):** fit RFM, Purchase, and RFM+Purchase clusters using Profile only; map SKUs to the frozen category taxonomy.
3. **Discovery (C and final integration):** count two-/three-category patterns; apply P1–P5; compare global, segment-derived and matched-random libraries. Pool segment rules, remove duplicate combinations, and refill the common budget.
4. **Validation (D):** choose the shared configuration and capacity; freeze lists and data/code hashes.
5. **Test (D):** evaluate co-purchase coverage, rule-quality evidence, and masked-category recommendation; run declared A1/B2 and recommendation sensitivity analyses.

The final 1123 runner uses exact bitset counting over a bounded category candidate space. C's original SKU/category FP-Growth and Apriori experiments are retained separately. Their algorithms and historical budgets should not be conflated.

| Period | Start (inclusive) | End (exclusive) | Role |
| --- | --- | --- | --- |
| Profile | 2009-12-01 | 2010-06-01 | Features, clusters and control strata |
| Discovery | 2010-06-01 | 2010-12-01 | Candidate rules and ranking |
| Validation | 2010-12-01 | 2011-06-01 | Configuration and budget selection |
| Test | 2011-06-01 | 2011-12-01 | Frozen future evaluation |

The 1123 analyses are explicitly documented as historical Test supplementary evaluation. This packaging work does not turn retrospective analyses into a new preregistered test.

## Quick reproduction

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

The command rebuilds Profile labels, 300 A1 controls, Discovery lists, Validation selection, freeze and Test from the pinned full-data snapshots. It creates a new isolated workspace and refuses an existing destination. Published outputs are not overwritten. See the guide for raw-workbook reconstruction, faster frozen-list replay, RQ1/B2 recomputation and recommendation supplements.

## Repository map

| Location | Purpose |
| --- | --- |
| `src/online_trade/data`, `scripts/process_online_retail_ii.py` | Raw-data cleaning and basket construction |
| `src/online_trade/clustering`, `src/online_trade/taxonomy` | Original B feature/clustering/taxonomy implementation |
| `data/taxonomy`, `configs/taxonomy` | Frozen mapping, gold labels and audit provenance |
| `experiments/c_pattern` | Historical C source, with pinned links to original run artifacts |
| `experiments/1123`, `experiments/shared_full_store` | Canonical final workflow and published outputs |
| `src/online_trade/evaluation`, `tests` | Reusable quality/counting logic and regression tests |
| `scripts/reproduce_final.py`, `scripts/check_final_reproduction.py` | Portable orchestration and numerical verification |
| `docs/final` | Final submission instructions and review evidence |
| Other `experiments/`, `results/tables/validation*` | Preserved earlier protocols and experiments |

`python scripts/run_all.py` is A's **data-only** pipeline, not the final research workflow. Historical modules stay in their original paths because freeze manifests depend on their bytes and locations.

## Data and interpretation

Dataset: [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii), [DOI](https://doi.org/10.24432/C5CG6D). See [raw-data provenance](data/raw/README.md) and the reproduction guide for the workbook SHA-256 and pinned snapshot commits. Taxonomy is reused as a frozen research artifact; rerunning its original LLM-assisted/manual annotation is not required and would not guarantee identical labels.

Final budgets count **distinct unordered combinations**, with a retained direction for recommendation. All orders can match rules from any segment in a Shared library. Thus differences measure rule-library construction, not segment-restricted personalization. Co-purchase coverage, future rule quality, and Hit@5 answer different questions; neither offline metric proves revenue or causal uplift.

The previous branch README is preserved in [history](docs/history/README_before_final_integration.md); its internal relative links refer to its original location and should be followed through the pinned source branch in the review guide.

## Supplement: explicit rules versus learned co-occurrence

[Item-KNN / EASE comparison](experiments/item_knn_ease/README.md) adds a separate historical basket-completion evaluation with Validation-selected parameters, paired uncertainty, prediction-level evidence and cost measurements. It does not replace the original frozen 1123 results.

[Rule-pool expansion and capacity sensitivity](experiments/item_knn_ease_capacity/README.md) adds all-qualified directional rules and Validation-selected sparse item-item budgets, explicitly distinguishing counts from expressive capacity.

## Recommendation controls (historical supplement)

See the [2026-12-09 summary](docs/final/recommendation_supplement_summary.md) for expanded G/L/R1/R2 rule libraries, Item-KNN/EASE capacity controls, frozen Validation choices and full downloadable evidence. These supplements do not replace the original P5/120 headline protocol.

File names and compatibility entries follow the [final-report naming map](docs/final/file_naming_conventions.md).
