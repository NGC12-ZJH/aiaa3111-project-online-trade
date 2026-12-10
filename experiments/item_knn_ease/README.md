> 当前论文展示口径与 R1/R2 图表见 [统一总结](../../docs/final/recommendation_supplement_summary.md)。冻结实验的历史 A1/B2 字段、源码和哈希保持不变。

> Follow-up: [expanded rules and sparse capacity comparison](../item_knn_ease_capacity/README.md) revises the broad Item-KNN conclusion: unrestricted tuned rules match Item-KNN; EASE remains ahead. The original results below retain their original budget scope.

# Item-KNN / EASE recommendation supplement

Completed results: **[中文报告](results_v2/REPORT_CN.md)** ·
[accuracy chart](results_v2/accuracy_comparison.png) ·
[paired differences](results_v2/paired_gains.png) ·
[presentation table](results_v2/presentation_table.csv).

This experiment asks whether explicit rules outperform other co-occurrence models
on the existing basket-completion task. It uses the frozen 1123 category setup,
Discovery-only training, Validation tuning, and the exact original Test masks.
It is a historical supplementary evaluation, not a replacement for the original
final submission or a fresh prospective Test.

All models use the same 9,728 maskable Test orders. Hit@5:

| Model | Hit@5 | NDCG@5 |
| --- | ---: | ---: |
| Popularity | 27.60% | 0.1823 |
| Original global rules, P5/120 | 29.88% | 0.2043 |
| Greedy global rules, P5/120 | 31.35% | 0.2137 |
| Recommendation-tuned global rules, P5/300 | 31.55% | 0.2130 |
| Item-KNN, k=40, no shrinkage | 32.93% | 0.2298 |
| EASE, lambda=100 | 35.13% | 0.2436 |

EASE improves on tuned P5/300 by 3.58 percentage points (pointwise paired 95% CI
2.62–4.57 pp), with 348 net additional hits. This favors EASE for ranking in this
offline task; explicit rules still offer count-based, auditable associations.
Human interpretability utility and online business value were not measured.

## Reproduction

Use Python 3.12 and the parent repository's `requirements-final.txt` environment.
From a full-history checkout, first prepare the pinned inputs:

```text
python -X utf8 scripts/prepare_validation_inputs.py
python -X utf8 experiments/item_knn_ease/run.py select --repo . --out ../item-knn-ease-replay
python -X utf8 experiments/item_knn_ease/run.py test --repo . --out ../item-knn-ease-replay
python -X utf8 experiments/item_knn_ease/report.py --out ../item-knn-ease-replay
python -m unittest discover -s experiments/item_knn_ease/tests -v
```

For the standalone local folder, run `run.py` / `report.py` there and pass an
absolute prepared repository path. Use a new output directory; never overwrite
the published freezes or Test results.

- [Protocol](PROTOCOL.md): fixed grids, definitions and reference papers.
- [Completed freeze](results_v2/freeze.json): parameters, model/input/code hashes.
- [Test audit](results_v2/test/audit.json): original-model reproduction and output hashes.
- [Predictions](results_v2/test/per_order_predictions.csv.gz): all 9 × 9,728 results.
- [Case examples](results_v2/test/examples.json): successes, failures and additive contributions.
- [Implementation recovery](implementation_recovery.json): one pandas compatibility fix;
  original freeze and initial source retained, model matrices and rule lists unchanged.

Seven focused unit tests passed. An independent read-back of all predictions
verified seen-category exclusion, unique top-five lists, aggregate metrics and
new/lost/common/neither decompositions. All files in the original output hash
manifest also passed read-back verification. Timing excludes data loading and
bootstrap; rule build timing excludes mining. Model bytes are not peak RSS.
