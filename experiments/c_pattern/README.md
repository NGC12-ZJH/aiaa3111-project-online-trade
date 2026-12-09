# Historical C pattern-mining source

This directory preserves 40 source files from C's final development branch,
including CPU Apriori/FP-Growth benchmarking, SKU/category mining, P1–P5 exports,
random controls, and specificity/behaviour analyses. Provenance is recorded in
[source_manifest.json](source_manifest.json).

These are historical scripts, with their original working-directory and input
assumptions. They are **not** the final P5/120 entry point. Large intermediate
outputs and complete historical instructions remain in the
[pinned C snapshot](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/tree/656b6d432320d731c3ced7835326da513679100a/experiments/c_pattern).
Use that snapshot to replay a historical C experiment; do not interpret an older
20/50/100-rule or Restricted result as the final Shared result.

For the submitted workflow use [the final reproduction guide](../../docs/final/REPRODUCE.md).
The 1123 category runner counts the same bounded two-/three-category candidate
space directly with bitsets; C's original SKU and category implementation uses
FP-Growth. These are separate implementations and should be described accurately.
The final runner verifies its original RFM/global rule paths against saved inputs.

No new scientific result is introduced by importing these source files.
