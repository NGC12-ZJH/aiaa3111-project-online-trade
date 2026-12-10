# Basket-level Item-KNN and EASE versus explicit rules

This is a supplementary analysis of an already examined historical Test period,
not a new prospective holdout. New parameters are selected on Validation only;
the frozen Test command verifies the protocol, code and input hashes.

## Question and common task

Does an explicit association-rule recommender offer better offline recommendation
accuracy than other ways of learning category co-occurrence, and what operational
or interpretability trade-offs remain?

Use the 1123 category vocabulary (`l2_id`, excluding other), the same 7,521 eligible
Discovery baskets, the existing Validation period and all 9,728 maskable Test
orders. Duplicate categories per basket count once. Every method sees only the
same visible cart; no customer history or segment routing is supplied. All methods
exclude visible categories and return up to five of the same Discovery categories.
The exact original `validation-basket-v1|basket_id` masking function is reused.
Anonymous and non-Profile customers remain in the evaluation.

For these baselines, rows of X are **baskets, not users**. This is a deliberate
adaptation of item-item methods to the basket-completion task. It does not evaluate
long-term personalized collaborative filtering or new-product cold start.

## Models and selection, fixed before new Test execution

- Popularity: Discovery basket frequency, then category ID; original fallback.
- Existing Rules: G, RFM, RFM+Purchase and Purchase at frozen P5/120, plus the
  saved greedy-global P5/120 diagnostic. Global Discovery confidence, joint count,
  lift and rule ID determine proposal priority; then the same popularity fallback.
- Rules-G-tuned: same saved Discovery G paths, P1–P5 crossed with budgets
  20, 50, 100, 120, 150, 200, 300. This avoids comparing recommendation-tuned
  new models only against rules whose original P5/120 selection optimized coverage.
- Item-KNN: binary cosine `Gij / sqrt(Gii Gjj)` from `G=X.T X`, diagonal zero;
  optional co-occurrence shrinkage `Gij/(Gij+alpha)`; retain the k strongest
  positive source neighbors **per target column**. Score a visible cart as `x B`.
  k = 5, 10, 20, 40, 75; alpha = 0, 10, 100 (15 settings).
- EASE: `P=(X.T X + lambda I)^(-1)`; `Bij=-Pij/Pjj`, diagonal zero.
  Keep negative coefficients. lambda = .01, .1, 1, 10, 100, 1000, 10000, 100000
  (8 settings); score as `x B`. No centering, normalization or future-data refit.

Each new/tuned family selects highest Validation Hit@5, then NDCG@5, then its
predeclared grid order. Grids are not expanded after Test inspection. For numeric
models, tied scores use Discovery popularity and category ID. Zero KNN scores
therefore fall back deterministically; negative EASE scores are not clipped.
Main rule budgets count distinct combinations. Dense models are NOT claimed to
have equal representational capacity to 120 rules; record parameter counts instead.

## Evaluation and costs

Primary: Hit@5; secondary: NDCG@5, Hit@1 and MRR@5. Also report catalog coverage,
average novelty (-log2 Discovery frequency), actual slots, fallback/zero-positive
context rates, customer strata, visible-cart-size strata, and new/lost/common hits.
Recall@5 equals Hit@5 for one hidden target, so it is not a separate endpoint.

For all pairwise comparisons, use 2,000 paired customer-cluster bootstrap draws
(seed 3111): sample identified customers with all their orders; resample anonymous
orders separately. Report pointwise 95% intervals for Hit@5 and NDCG@5. They are
not simultaneous intervals or an omnibus multiple-comparison claim. Validation
is selection evidence; Test is the supplementary future-period comparison.

Report seven-repeat median single-thread CPU fit/build and batched inference time,
matrix nonzero counts and serialized model bytes. For rules, build time loads an
already mined roster and **excludes mining**; do not equate it with end-to-end
training time. Dense baseline fitting includes Gram construction. Timing excludes
shared data loading, evaluation and bootstrap. Explainability is discussed through
actual per-cart examples; no fabricated human interpretability score is used.

## References

- Sarwar et al., [Item-based Collaborative Filtering Recommendation Algorithms](https://archives.iw3c2.org/www10/cdrom/papers/519/node10.html), 2001.
- Steck, [Embarrassingly Shallow Autoencoders for Sparse Data](https://arxiv.org/abs/1905.03375), 2019.

## Commands

Use the final submission CPU environment. `--repo` must point to a prepared,
full-history checkout (run `scripts/prepare_validation_inputs.py` there first).
Source final integration: `6a62a849462e73bd5058f772c70ced90341d12ec`; scientific
1123 baseline: `1bf356f1a520c73323945067a75109cfb3afd997`.

```text
python -X utf8 run.py select --repo PATH_TO_PREPARED_REPO --out results
python -X utf8 run.py test --repo PATH_TO_PREPARED_REPO --out results
python -X utf8 report.py --out results
python -m unittest discover -s tests -v
```

The select command refuses an existing freeze; Test refuses existing Test outputs.
Frozen matrices and rule lists are saved with hashes before Test is loaded.
