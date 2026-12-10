# Experiment status and reading guide

This is a navigation index, not a change to frozen experiments. Start with the root [README](../../README.md), then use the [reproduction guide](reproduction_guide.md) or [results index](results_index.md).

## Main reported version

**1123 / P5 / 120 distinct unordered category combinations / Shared** is the main RQ1–RQ3 protocol. Profile, Discovery, Validation and Test have separate roles. Use the published freeze and final 1123 tables, rather than earlier Restricted/P5/100 or intermediate budget outputs.

Report labels R1 and R2 map to historical IDs A1 and B2. This label mapping does not redefine earlier controls: older S/A2 experiments retain their own protocols.

| Reproduction entry | What it runs | What it does not replace |
| --- | --- | --- |
| `reproduce_final.py full` | Profile, Discovery, Validation selection, freeze and main Test evaluation | Separate follow-up and expanded recommender experiments |
| `reproduce_final.py replay` | Test evaluation using published frozen lists | Discovery mining or Validation selection |
| `reproduce_final.py discovery-review` | RQ1 and Discovery/Validation follow-ups, including basket-size controls | Main model selection |
| `reproduce_final.py supplements` | Saved utility, future control and distinctness follow-ups | New Item-KNN/EASE and segment-capacity experiments |

Exact commands and input requirements are in the reproduction guide. Use a fresh output workspace; do not overwrite published evidence.

## Recommendation supplement versions

| Version / location | Read these results | Relationship to other versions |
| --- | --- | --- |
| Initial baseline: [item_knn_ease](../../experiments/item_knn_ease/README.md) | `results_v2`; recovery provenance in `implementation_recovery.json` | Compares limited rule libraries with learned co-occurrence models. Initial `results` and source snapshots remain for audit, not as an alternative final output. |
| Global capacity: [item_knn_ease_capacity](../../experiments/item_knn_ease_capacity/README.md) | `results`, including Validation-frozen best models and capacity comparisons | Expands eligible rules and adds sparse model variants; qualifies conclusions drawn from the limited-budget baseline. |
| Segment capacity: [segment_rule_capacity](../../experiments/segment_rule_capacity/README.md) | `results` for evidence; `report_aligned` for final-report terminology and Figures 8/11 | Adds identically tuned real/random libraries, two scoring policies and fixed-list diagnostics. |

Use the [unified recommendation summary](recommendation_supplement_summary.md) for conclusions across these versions. Separate commands and additional dependencies are documented in the experiment READMEs; the main `full` command does not execute them.

The report-aligned view is generated from underlying results. It is not an independent experiment. Full downloadable evidence is kept in the linked Release, with checksums and a fetch script; its absence from Git is intentional.

## Historical files that remain necessary

- `experiments/1122` and `experiments/1123/replay_inputs/1122`: staged feature/replay dependencies used by the final wrapper.
- `experiments/shared_full_store`: evaluation implementation reused by the final workflow; its older output files are not the final 1123 results.
- `experiments/validation_budget_redesign`, `validation_four_metrics` and `discovery_residual_refill`: earlier code and inputs referenced by later workflows. Do not delete them based on their directory names.
- `experiments/c_pattern`: original SKU/category mining and historical analysis provenance; consult its README for source-run artifacts. It is not the canonical final numerical runner.
- Other earlier experiment/results directories: retained provenance. Not being a recommended reading entry does not establish that a file has no runtime dependency.

## Intentional duplication and compatibility

Frozen `baseline_core.py`, `capacity_core.py` and vendor snapshots retain the exact implementation used by their manifests. They are not separate recommended implementations for new development. Sharing modules would require a new validated version, not silently replacing a freeze.

Old uppercase final-document names and `report_aligned/REPORT_CN.md` are short compatibility pointers. Maintained documentation uses the canonical names in the [naming map](file_naming_conventions.md). Preserve those pointers for existing report and PR links.

No experiment source, freeze, published numerical result or release asset was deleted or renamed for this navigation cleanup.

## Report §5.3.4: external validation

[Cross-dataset external validation](cross_dataset_validation.md) is now included under `experiments/external_validation`, imported unchanged from the cross-dataset branch. Complete Journey and Ta-Feng have independent data, environments and commands. Their pilot, reselected and fixed-configuration results remain separately labelled. Inclusion in this PR does not imply a full-data rerun or inclusion in the Online Retail II main command.
