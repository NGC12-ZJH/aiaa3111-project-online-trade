# Final result-to-code map

## RQ1 — Are the patterns distinct?

- Primary Discovery/Validation analysis: [review protocol](../../experiments/1123/review_followup/README.md),
  [runner](../../experiments/1123/review_followup/run.py), [results](../../experiments/1123/review_followup/results/README.md).
- Future category-mix gap: [Test distinctness](../../experiments/1123/review_followup/test_distinct/README.md),
  [figure values](../../experiments/1123/review_followup/test_distinct/results/fig4_values.csv),
  [600 seed draws](../../experiments/1123/review_followup/test_distinct/results/b2_draws.csv).
- Taxonomy provenance: [frozen mapping](../../data/taxonomy/item_taxonomy_v1.csv),
  [taxonomy code](../../src/online_trade/taxonomy/README.md), [C source](../../experiments/c_pattern/README.md).

A1 matches Profile customer activity; B2 additionally controls basket size under
the saved protocol. Random seed draws are not confidence intervals. Large raw
Purchase-cluster differences alone do not establish structure beyond basket size.

## RQ2 — Do differences persist and improve coverage?

- Final construction and selection: [1123 runner](../../experiments/1123/run.py),
  [Validation ranking](../../experiments/1123/results/validation_ranking.csv),
  [freeze](../../experiments/1123/results/freeze.json),
  [36,480 frozen positions](../../experiments/1123/results/frozen_rule_lists.csv).
- Future coverage and quality: [304 Test systems](../../experiments/1123/results/test/systems.csv),
  [rule evidence](../../experiments/1123/results/test/GL_quality.csv),
  [paired intervals](../../experiments/1123/results/test/paired_intervals.csv).
- B2 and greedy-global diagnostic: [results](../../experiments/1123/review_followup/test/results/RESULTS.md).

The final budget is 120 **distinct unordered category combinations**, not 120
directional rules with A→B/B→A occupying two slots. Segment libraries are pooled
and Shared. Purchase adds 96 covered Test orders over ordinary G; greedy G covers
163 more than ordinary G. Coverage is observed co-purchase, not recommendation accuracy.
Quality/BY calculations use identified customers and retain customer clustering.

## RQ3 — Do rules improve recommendation?

- Main masked-category comparison: [recommendation table](../../experiments/1123/results/test/recommendation.csv),
  [paired uncertainty](../../experiments/1123/results/test/paired_intervals.csv),
  [implementation](../../experiments/shared_full_store/run.py).
- One-factor diagnostic: [utility protocol](../../experiments/1123/test_utility/README.md),
  [results](../../experiments/1123/test_utility/results/README.md),
  [comparison table](../../experiments/1123/test_utility/results/comparisons.csv).

Category Hit@5 uses 9,728 maskable Test orders. History-based SKU comparisons use
9,204 identified maskable orders in their primary sample. G200 vs G100 is a pool
size intervention inside the fusion setup, not the P5/120 main comparison. Historical
customer information must precede each evaluated order. These evaluations measure
offline recovery of a hidden category/SKU, not online conversion or causal benefit.

## Method and historical result boundaries

- `experiments/1123/README.md` is the frozen experiment protocol; do not edit it
  just to modernize navigation because its bytes are included in freeze checks.
- Earlier `d/evaluation` Restricted/P5/100 and intermediate P5/90 studies retain
  their own denominators, budgets and ranking policies. They are not substitutes
  for the final tables above.
- Three-category and four-category explorations and broader
  recommender alternatives require their own evidence. This integration does not
  claim that an unmerged or unverified exploratory result is part of the final Test.

## Added recommendation results — separate historical supplement

For the final report's expanded G/L/R1/R2, Item-KNN/EASE comparison and capacity curves, use the [unified summary](recommendation_supplement_summary.md) and [report-aligned tables and Figures 8/11](../../experiments/segment_rule_capacity/report_aligned/recommendation_capacity_report.md).

These use separate Validation-frozen choices and expanded budgets. They are not produced by the main P5/120 `full` command. See the [experiment status guide](experiment_status.md) for the initial baseline, global-capacity and segment-capacity version boundaries and separate reproduction entries.

## §5.3.4 — Cross-dataset Check

The [external-validation module guide](cross_dataset_validation.md) maps Complete Journey and Ta-Feng protocols to source code, frozen lists and results. These imported experiments use their own inputs, environment and commands; they are not part of the Online Retail II `full` runner. See the guide for verification limits and the distinction between fixed P5/120 and dataset-specific Validation-selected configurations.
