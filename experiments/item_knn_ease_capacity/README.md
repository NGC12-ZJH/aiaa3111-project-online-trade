> 当前论文展示口径与 R1/R2 图表见 [统一总结](../../docs/final/recommendation_supplement_summary.md)。冻结实验的历史 A1/B2 字段、源码和哈希保持不变。

# Expanded rule pools and sparse item-item capacity comparison

[中文完整报告](results/REPORT_CN.md) · [Capacity curves](results/capacity_curves.png) ·
[Expanded comparison](results/expanded_comparison.png) · [Frozen protocol](PROTOCOL.md).

This follow-up qualifies the earlier Item-KNN/EASE result. After expanding to all
47,948 qualified P1 directional rules and selecting accumulated excess-confidence
ranking on Validation, rules reach **32.99% Test Hit@5**, essentially matching
Item-KNN's **32.93%** (6 more hits; paired interval includes zero). EASE retains
**35.13%**, 208 net hits / 2.14 pp above expanded rules (pointwise 95% paired CI
1.31–2.93 pp). These are the same 9,728 historical Test masks.

Capacity curves select the best candidate using at most B stored units on
Validation, then evaluate that frozen choice on Test. At B=120, Hit@5 is 29.98%
for rules, 31.54% for Item-KNN and 32.97% for magnitude-pruned EASE. A coefficient
is not equivalent to a two-antecedent rule. EASE is fit densely before pruning:
the budget limits retained coefficients, not training information or compute.

## Reproduce

Use the parent repository's `requirements-final.txt` environment and full Git
history. Prepare pinned data, then from the repository root:

```text
python -X utf8 scripts/prepare_validation_inputs.py
python -X utf8 experiments/item_knn_ease_capacity/run.py select --repo . --out ../capacity-replay
python -X utf8 experiments/item_knn_ease_capacity/run.py test --repo . --out ../capacity-replay
python -X utf8 experiments/item_knn_ease_capacity/report.py --out ../capacity-replay
python -m unittest discover -s experiments/item_knn_ease_capacity/tests -v
```

Standalone: run `run.py` in this folder with `--repo` pointing to a prepared
checkout. Both select and test refuse existing output stages. Frozen input,
source, selected model and table hashes are checked before Test.

## Evidence

- 613 predeclared Validation candidates: 360 rule, 165 KNN, 88 EASE settings.
- [Full qualified rule pool](results/qualified_rule_pool.csv.gz), including both
  directions and explicit combination identifiers.
- [36 frozen choices](results/selection.csv), including 11 capped points plus one
  unrestricted winner per family; 31 unique candidates.
- [All-qualified Validation results](results/all_qualified_validation.csv).
- [Actual counts, rule literals and sparse structure](results/selected_capacity_details.csv).
- [Best-model Test results](results/test/best_comparison.csv),
  [paired comparisons](results/test/paired_comparisons.csv), and
  [per-order evidence](results/test/per_order_evidence.csv.gz).

Four new algorithm/selection tests passed. All freeze hashes, 36 Validation choices,
Test aggregates and pairwise new/lost/common/neither decompositions were verified
independently on read-back. A separate scalar implementation reproduced 30
spread-out predictions of the 47,948-rule accumulator. Existing Popularity and
four rule-model Test metrics, and the original G120 Validation recommendations,
were reproduced. A pandas performance warning during output assembly did not
change results; frozen code was retained.

This is a supplementary evaluation on an already examined historical Test period,
not a new prospective holdout. Neither equal expressive capacity nor universal
algorithm superiority is claimed. The original 1123 scientific outputs remain separate and unchanged; this supplement is now included in the final-submission review PR.
