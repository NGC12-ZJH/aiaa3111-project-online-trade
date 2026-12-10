> 当前论文展示口径与 R1/R2 图表见 [统一总结](../../docs/final/recommendation_supplement_summary.md)。冻结实验的历史 A1/B2 字段、源码和哈希保持不变。

# 扩展真实分群与随机分组的推荐规则库

本补充实验将 Global、RFM、RFM+Purchase、Purchase 及对应 A1/B2 随机控制接入相同的 Validation 选择流程。

正式结果摘要、图表与真实分群清单位于 `results/`。完整候选池、客户分组、逐种子网格和逐订单证据存放于 [GitHub 附件](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/releases/tag/recommendation-controls-20261209)，不将约 3.4 GB 中间证据写入 Git 历史。下载脚本逐分卷验证 SHA-256，恢复后逐文件验证。

从本目录运行 `python fetch_artifacts.py --out . --cache PATH_TO_CACHE` 可补齐已发布结果；已有相同文件保留，发现冲突即报错。可加 `--only common` 仅下载全局/真实分群及公共元数据。不要把发布结果目录作为重跑输出目录。

## 设计

- 共 604 套系统：1 个 G、3 个真实分群、每种分群 A1/B2 各 100 个种子。
- P1–P5；预算梯度及全部合格规则；direction 和 combination 两种去重单位；三种推荐排序。
- 全部规则来自 Discovery。合并为 Shared 库，任意订单均可匹配任意群贡献的规则。
- `local_max` / `global_rescore` 两个评分口径独立在 Validation 选择，并列报告。没有根据 Test 选其中一个。
- 对每个真实分群的冻结清单另做只换权重、不换名单的诊断。
- 使用已知历史 Test 进行补充审计，不声称是新的一次盲测。
- 同样数量的连接与规则并不等价；EASE 剪枝限制的是部署权重，不是完整拟合阶段的信息或成本。

详细定义见 [PROTOCOL.md](PROTOCOL.md)，分析见 [results/REPORT_CN.md](results/REPORT_CN.md)。

## 复现

沿用主仓库的完整输入准备与依赖，额外需要 `numba==0.68.1`、`llvmlite==0.50.0`。当前验证环境为 Python 3.12、NumPy 1.26.4。所有工作线程共享只读输入，单个模型计算不采用 BLAS 多线程。

```powershell
# 先在仓库根目录：pip install -r requirements-recommendation.txt
# 然后：python -X utf8 scripts/prepare_validation_inputs.py
# 以下从 experiments/segment_rule_capacity 执行，REPO 是当前完整历史仓库：
python test_engine.py
python run.py select --repo ../.. --out ../../../segment-replay --workers 12
python audit.py --out ../../../segment-replay --previous ../item_knn_ease_capacity/results
python run.py test --repo ../.. --out ../../../segment-replay --workers 12
python report.py --out ../../../segment-replay --previous ../item_knn_ease_capacity/results
```

`select` 可恢复未完成的同版本运行；若源码或输入改变，会拒绝复用旧选择。完成后的 freeze 文件禁止再次运行 select。Test 验证源码、数据指纹和候选工件指纹。不得删除 freeze 后用 Test 调参重跑。

可运行 `python audit.py --out results --previous PATH_TO_PREVIOUS_CAPACITY_RESULTS` 独立复算全部冻结选择和合格候选并集。重新读取 Validation 浮点指标进行排序时须使用 pandas 的 `float_precision='round_trip'`，避免默认 CSV 解析器改变极接近的并列分数。

## 数据解释

- `rule_definitions.json`：整型 direction 索引 → 前件、后件。
- `global_index.npz`：规则 ID、方向与组合索引，以及全局 evidence（confidence、excess、joint、lift）。
- `systems/<system>/pools.npz`：P1–P5 完整 direction/combination 序列；每组的合格方向与 evidence；逐配置 local_max evidence。
- 全部 evidence 数组行序均为 confidence、max(confidence−base rate,0)、joint count、lift。local_max 的 excess 可能来自不同于最高 confidence 的群，按协议单独取最大值。
- `systems/*/validation_grid.csv`：每个配置、预算、去重和评分方式的全部 Validation 指标。
- `selection.csv`：每个系统、评分口径、最大预算的冻结选择；`actual_units` 是实际数，可能小于预算。
- `test/*/target_ranks.npz`：逐订单被遮挡目标的排名，键为 `评分口径__预算`；1000 表示目标不在候选词表。Hit@5 为 rank≤5；NDCG 为命中时 1/log2(rank+1)。
- `test/orders.csv.gz` 定义上述数组的共同订单顺序。

## 导出任意冻结清单

```powershell
python export_rules.py --system GL__rfm__none --mode local_max --cap unrestricted --destination results/selected_libraries/rfm_local_all.csv.gz
python export_rules.py --system B2__form__1000 --mode global_rescore --cap 120 --destination results/selected_libraries/B2_purchase_seed1000_120.csv.gz
```

所有随机种子均保留；报告展示分布，未挑选 Test 最优种子。随机分布区间不是统计置信区间。真实分群与 G 的客户配对 bootstrap 区间为逐项区间，未进行多重比较校正。
