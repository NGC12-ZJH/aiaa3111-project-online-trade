# Rule-pool expansion and capacity sensitivity

Historical supplementary evaluation, not a fresh holdout. Use the exact original
1123 masks and common category catalog. Fit on 7,521 Discovery baskets, choose on
7,136 Validation masks, evaluate on the 9,728 original Test masks. No Test-based
grid expansion, ranking selection, or model routing. `baseline_core.py` is the
audited prior comparison implementation, copied verbatim for a standalone run.

## 1. Expanded explicit-rule family

Reconstruct **all** globally qualified two-/three-category directional rules under
the existing P1–P5 thresholds using the original DirectionIndex. Retain exact
support, antecedent/joint counts, confidence, lift and existing triple increment
requirements. Source rank: joint count descending, confidence descending, lift
descending, rule ID ascending, exactly as in the original Discovery library.

Two representations: (a) `combination`: retain the first qualified direction per
unordered combination, preserving the old library definition; (b) `direction`:
retain each distinct qualified antecedent→consequent direction. The second's ALL
setting means **all qualified directional rules**, not merely one per combination.

Evaluate budgets 20, 50, 100, 120, 150, 200, 300, 500, 1000, 2000, 4000, 5700,
10000, 20000 plus **ALL** in each pool. Skip numeric budgets above that pool's
capacity; ALL is retained even when smaller than a numeric cap.

Three predeclared recommendation scoring policies on the same source-ranked pool:
1. `priority`: first applicable rule by confidence, joint count, lift, rule ID;
2. `sum_confidence`: sum Discovery confidence of applicable rules per consequent;
3. `sum_excess`: sum max(confidence − consequent Discovery base rate, 0).

Rules require the entire antecedent in the visible cart. Deduplicate recommended
categories; exclude seen categories. Positive rule scores take priority over the
same Discovery popularity fallback; ties use that popularity then category ID.
Summed evidence can double-count dependent rules; it is a ranking score, NOT a
calibrated probability. Do not interpret it as independent probabilistic evidence.

## 2. Sparse item-item models

Upper connection budgets B = 20, 50, 100, 120, 200, 300, 500, 1000, 2000, 4000,
5700. Reuse KNN grids k={5,10,20,40,75}, shrink={0,10,100}, and EASE lambda=
{.01,.1,1,10,100,1000,10000,100000}. Fit each full model on Discovery only.

For each B, retain the globally strongest **absolute** B nonzero off-diagonal
coefficients, ties by lexical source then target category. KNN is nonnegative;
EASE keeps both signs. This is **post-hoc magnitude-pruned EASE**, not a newly
optimized sparse ridge estimator. Pruning may leave targets with no incoming
connections. Do not refit after pruning; measure the coverage effects.

Selection within each family maximizes Validation Hit@5, then NDCG@5, then fewer
stored rules/nonzero coefficients, then declared candidate order. For the curve,
select the best already-evaluated candidate using **at most B** units. Thus the
actual count can be below B and is reported. A qualified ALL rule pool that fits
under B remains eligible. Also freeze each family's unrestricted best candidate.
Include the original 120/300 rules, Popularity, dense EASE and original KNN as fixed
references. Never select a capacity or model from the Test curve.

**A directed weight is not equivalent to a two-antecedent rule.** Also report rule
literal counts, two-/three-category composition, nonzero weights and zero-incoming
targets. Curves are resource-budget sensitivity, not equal expressiveness or equal
information-theoretic complexity. Preserve historical 120/300 combo baselines.

## Evaluation

Primary Hit@5, secondary NDCG@5; same original output cardinalities and candidate
exclusion. Report full grids, full-pool results, actual counts, frozen choices,
per-order hit/rank evidence, and new/lost/common/neither hit decompositions.
For frozen unrestricted family winners versus fixed references, use 2,000 paired
customer-cluster bootstrap draws (seed 3111), anonymous orders sampled separately;
intervals are pointwise 95%, not simultaneous or a multiple-testing guarantee.

Commands: `python run.py select --repo PREPARED_REPO --out NEW_OUTPUT`, then
`python run.py test --repo PREPARED_REPO --out NEW_OUTPUT`, then
`python report.py --out NEW_OUTPUT`. Source, pools, selected coefficients and
Validation tables are hashed before the new Test evaluation. Do not overwrite.
