# 推荐补充实验总结：全局、分群、随机控制与共现模型

更新日期：2026-12-09。供 PR #4 队友核验。

**核心结论：放开数量和排序后，全局显式规则与 Item-KNN 基本持平；EASE 仍有更高的命中率。分群规则在部分设置下有积极信号，但未形成稳定超过全局和两类随机控制的证据。评分方式本身影响明显。**

这是已经查看过的历史 Test 上的补充分析，不是新的前瞻性盲测。所有本轮模型选择仅用 Validation，冻结后才计算本轮 Test 结果。原海报的 P5／120 不同组合／Shared 流程和已有 1123 结果保持不变；以下实验独立存放。

## 1. 为什么补这些实验

原 P5／120 规则库与使用较完整共现结构的 Item-KNN／EASE，在部署规模上不一致。我们补充两个问题：

1. 允许各方法在 Validation 选择更好的配置、预算与排序，实际哪种推荐方案更好？
2. 限制最终保留的规则或连接数量，效果随预算如何变化？

随后将三种真实分群及相应 R1／R2 随机控制纳入同一选择流程，区分“候选规则不同”与“规则评分不同”的影响。

## 2. 统一实验口径

| 项目 | 口径 |
| --- | --- |
| Discovery | 7,521 个篮子，76 个二级品类，排除 other；同一订单同一品类只计一次 |
| Validation / Test | 7,136 / 9,728 个固定遮挡任务；各模型使用相同订单、目标和可见篮子 |
| 推荐任务 | 隐藏一个品类，排除已出现品类，评价 Hit@5、NDCG@5 |
| 规则候选 | Discovery 的 P1–P5 合格二／三品类方向规则；包含全部合格规则 |
| 去重 | 合并跨群重复方向；另比较不同组合表示；两者明确标注，不混淆 |
| 规则预算 | 20、50、100、120、150、200、300、500、1,000、2,000、4,000、5,700、10,000、20,000、ALL |
| 推荐排序 | priority、sum_confidence、sum_excess；后者累加正的 confidence−后件基础率，分数不是概率 |
| 选择 | Validation Hit@5，随后 NDCG@5、较小实际数量、预定网格顺序作为并列处理 |
| 分群 | RFM、RFM+Purchase、Purchase；候选按原有组规模比例顺序合并至耗尽 |
| 随机控制 | 每种分群 R1 和 R2 各 100 个种子；R1 匹配 Profile 活跃度，R2 进一步匹配 Profile 篮子大小 |
| 适用订单 | Shared：每个订单可匹配整个规则库，未按顾客群限制 |
| 区间 | 真实分群对 G 使用 2,000 次客户配对 bootstrap；随机带为种子分位范围，不是置信区间 |

每个随机种子独立完成与真实分群相同的 Validation 选择。未挑选 Test 最优种子，也未把多个组对或种子当成独立数据集。容量曲线在每个上限下选择最优候选，实际数量可能小于上限。

## 3. 放开全局规则数量，原结论如何变化

| 方案 | Test Hit@5 |
| --- | ---: |
| 原全局 P5／120 | 29.88% |
| 原全局 300 | 31.55% |
| 扩展全局：P1 全部 47,948 条方向规则，sum_excess | **32.99%** |
| Validation 最优 Item-KNN | **32.93%** |
| Validation 最优 EASE | **35.13%** |

扩展规则只比 Item-KNN 多命中 6 单，配对差异区间包含零，不能继续将结果概括为“Item-KNN 明显优于规则”。EASE 比扩展全局规则净多命中 208 单，提升 2.14pp，逐项 95% 配对区间为 [1.31, 2.93]pp。

证据：[全局扩展报告](../../experiments/item_knn_ease_capacity/results/REPORT_CN.md)、[最佳方案表](../../experiments/item_knn_ease_capacity/results/test/best_comparison.csv)、[配对差异](../../experiments/item_knn_ease_capacity/results/test/paired_comparisons.csv)。

## 4. 分群规则：分别调优后的结果

两个评分口径独立选择、并列报告：

- **local_max**：只在该配置下规则合格的群中取最大 confidence；sum_excess 则单独取最大正的 confidence−群内后件基础率。
- **global_rescore**：保持同一候选池与顺序，用全部 Discovery 订单重算评分；不因为某条群体规则未过全局阈值而删除它。

| 规则库 | 评分口径 | 选中方向规则数 | Test Hit@5 | Test NDCG@5 |
| --- | --- | ---: | ---: | ---: |
| G | global_rescore | 47,948 | 32.987% | 0.22654 |
| RFM | local_max | 20,000 | 32.000% | 0.21928 |
| RFM | global_rescore | 55,164 | 33.141% | 0.22776 |
| RFM+Purchase | local_max | 20,000 | 32.340% | 0.22331 |
| RFM+Purchase | global_rescore | 59,965 | 33.265% | 0.22771 |
| Purchase | local_max | 63,717 | 32.915% | 0.22392 |
| Purchase | global_rescore | 63,717 | 32.895% | 0.22584 |

这些不限制预算的最优方案均选择 P1、方向规则、sum_excess。RFM 和 RFM+Purchase 全局重评分相对 G 分别提升 0.154pp、0.278pp，但区间分别为 [−0.109, 0.436] 和 [−0.010, 0.578]pp，均包含零。

## 5. 是否超过随机组

下表针对上面的 **global_rescore、不限制预算** 方案。最后两列为随机种子达到或超过真实分群的数量。

| 分群 | 真实 Hit@5 | R1 中位数 | R2 中位数 | R1 ≥ 真实 | R2 ≥ 真实 |
| --- | ---: | ---: | ---: | ---: | ---: |
| RFM | 33.141% | 33.162% | 33.105% | 58/100 | 35/100 |
| RFM+Purchase | 33.265% | 33.100% | 33.090% | 18/100 | 2/100 |
| Purchase | 32.895% | 33.059% | 33.105% | 90/100 | 92/100 |

RFM+Purchase 对 R2 有较强的相对信号，但对 R1 没有同样明显；不能概括为稳定超过所有随机控制。小预算下亦有局部积极结果：120 上限时，RFM+Purchase/local_max 实际选 100 条，Hit@5 为 30.510%，高于调优 G 0.535pp；R1/R2 达到或超过真实的分别为 0/100、22/100。这里涉及多种设置，逐项区间未做多重比较校正。

## 6. 固定名单，只换评分

| 固定清单 | 群内最大评分 Hit@5 | 改为全局评分 Hit@5 |
| --- | ---: | ---: |
| RFM 的 20,000 条 | 32.000% | 33.152% |
| RFM+Purchase 的 20,000 条 | 32.340% | 33.388% |

规则没有增加或更换，这个差异来自评分。**它们是预先约定的诊断，不能看过 Test 后拿 33.388% 替换原先由 Validation 冻结的模型。** 在 Shared 推荐中，局部高 confidence 不一定适合所有订单。

## 7. 容量曲线

![群内最大评分](../../experiments/segment_rule_capacity/report_aligned/figure_11_recommendation_capacity_local_max.png)

![全局证据重评分](../../experiments/segment_rule_capacity/report_aligned/figure_08_recommendation_capacity_pooled.png)

每个点是 Validation 冻结的选择，不是 Test 最优包络。随机阴影是 100 个种子的 2.5–97.5 分位范围。**一个共现权重与一条二前件规则的表达能力不同；直接剪枝 EASE 是单独调优的变体，而且仍先完整拟合。相同保留数量不代表完全公平或相同训练成本。**

## 8. 代码、完整证据与复现

| 位置 | 内容 |
| --- | --- |
| [item_knn_ease](../../experiments/item_knn_ease/README.md) | 初始 Popularity／规则／Item-KNN／EASE 对照；后续结论以扩展实验为准 |
| [item_knn_ease_capacity](../../experiments/item_knn_ease_capacity/README.md) | 全局完整候选池与稀疏连接容量实验 |
| [segment_rule_capacity](../../experiments/segment_rule_capacity/README.md) | G/L/R1/R2 统一选择、双评分口径、固定名单换权重 |
| [完整分群报告](../../experiments/segment_rule_capacity/report_aligned/recommendation_capacity_report.md) | 所有模式、预算、配对结果和解释 |
| [冻结选择](../../experiments/segment_rule_capacity/results/selection.csv) | 14,484 个预算点的模型选择 |
| [全部 Test 指标](../../experiments/segment_rule_capacity/results/test/capacity_metrics.csv) | Hit@5、NDCG@5、实际规则数 |
| [完整证据附件](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/releases/tag/recommendation-controls-20261209) | 7 个分卷，含 4,271 个结果文件；使用下载脚本及清单校验恢复 |

安装 `requirements-recommendation.txt`；先按原指南准备完整 Git 历史和固定数据，再按各实验 README 运行。完整证据中含派生客户 ID 和冻结分组，未添加原始交易工作簿、凭据或本地环境。分卷不需要全部下载即可阅读报告；若要复算随机证据或核验完整冻结指纹，应恢复全部分卷。

## 9. 已完成的核验与队友重点

- 全局扩展：613 个 Validation 候选设置，36 个冻结预算选择。
- 分群扩展：604 套系统、469,968 个 Validation 候选设置、14,484 个冻结选择与逐订单 Test 指标均已复核。
- 360 个全局 Validation 候选精确复现；抽查 465 个原组合排名前缀与 3 个 R2 名单一致。
- 全部合格候选并集、去重、群内最大得分和选择排序通过独立检查；P1–P5 没有空组。
- 队友重点核验：方向与组合预算的区别、Shared 语义、两种评分定义、随机种子选择机会、固定名单诊断不能事后替代冻结模型。

**本 PR 仍须队友核验后再合并 main。新补充实验不自动替换原海报结论，也不能从离线命中率推出收入提升或因果收益。**

## 与 AIAA3111.pdf 的统一口径（2026-12-10）

展示名称 R1/R2 分别映射历史工件的 A1/B2；原始冻结字段和分卷名保留，以免破坏证据校验。R1 在原主实验中预先指定，R2 为后验篮子大小诊断；本轮新的配置搜索与推荐比较整体为历史补充分析。参见 [Recommendation Utility 修改建议与英文插入稿](recommendation_utility_revision_notes.md)。
