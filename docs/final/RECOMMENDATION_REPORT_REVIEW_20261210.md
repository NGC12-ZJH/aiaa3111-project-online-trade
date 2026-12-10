# 当前报告 Recommendation Utility 修改建议与英文插入稿

依据：用户提供的 `AIAA3111.pdf`，14 页，重点为第 2、5–6、8–10、14 页。本文不修改原 PDF；提供可用于 LaTeX/Word 源稿的修改方案。新增实验的展示名称已统一为 R1/R2。

## 一、现有内容—修改建议

| 位置 | 现有内容或问题 | 建议 |
| --- | --- | --- |
| §2、§3.2 | 主实验预算是 120 个不同无向组合 | 保留。新增实验同时搜索组合和方向规则表示，最终最优为方向规则；不可将 47,948 条方向规则称为 47,948 个不同组合，也不能直接并入等预算主表。 |
| §4.2，第 5–6 页 | R1 预先指定，R2 为 Validation 后引入的篮子大小诊断 | 保留这一时间定位。展示用 R1/R2；实现和原冻结表 A1/B2 不改。明确新增推荐网格整体是事后补充分析，不能声称新一轮 R1 调优属于主实验的预先指定方案。 |
| §4.2 | P5/120 由可靠覆盖率与预算惩罚选择 | 不替换为 Hit@5 选参。新增实验另写：在 Validation 按 Hit@5、NDCG@5、较少实际存储单元、固定网格顺序选择。 |
| §4.2 | “full-store Discovery confidence” | 建议明确本轮 global_rescore 基于 7,521 个有 Profile 标签的 Discovery 订单，避免被理解为全部 11,273 个 Discovery 订单。主实验具体评分定义仍以原实现为准。 |
| §4.3.3 首段，第 8 页 | None of the three cluster-derived libraries provides a clear positive gain | 加限定：“Under the main P5/120 protocol”。原结论及区间保持，不概括为所有预算和排序下均无收益。 |
| §4.3.3 第二段 | Purchase 对 R1 好、对 R2 不突出；Greedy G 达 31.35% | 保留，这回答主实验中的库构建问题。然后插入独立的补充类别推荐段，不用新 P1 结果覆盖原 P5 行。 |
| Table 3 | 9,728 单类别推荐与 9,204 单 SKU 推荐放在同表 | 保留分母和层级，最好拆成 category/product 两个 panel。不得比较 35.13% 类别命中率与 9.56% 产品命中率来评价模型优劣。 |
| Figure 5 | 主实验类别对比与 SKU history | 保留。新增容量曲线放附录或新 Figure 6，图例用 R1/R2，阴影写 seed percentiles，不写 95% CI。 |
| 新增补充分析 | 原规则 120 与共现模型容量不一致 | 同时报告扩展规则池的最优结果和容量曲线。解释一个权重不等于一条二前件规则；EASE 剪枝是单独选择的变体，且先完整拟合。 |
| 新增分群结果 | 33.265% 高于 G 32.987% | 同时给出 +0.278pp、区间 [−0.010,0.578]pp、R1/R2 的 18/100 与 2/100；R2 为描述性诊断，不能据此写总体显著胜出。 |
| 固定清单诊断 | 换权重后的 RFM+Purchase 达 33.388% | 明确名单、配置和排序算法固定，仅换 Discovery 评分。不能用 Test 诊断的 33.388% 替换 Validation 冻结的 33.265%。 |
| §5，第 10 页 | Future work 提出 recommendation-aligned selection | 改成“本次补充已初步比较，未来需独立评估窗口验证”，不能仍将全部相关工作写成未完成。 |
| References [6]、Appendix G | 仅列旧提交 6a62a84 和旧复现入口 | 6a62a84 保留为主实验基线；新增补充证据提交 9de2a86、独立实验目录、requirements-recommendation.txt 和附件链接。本次展示口径更新见 PR 最新提交。 |

## 二、建议插入 §4.3.3 的英文正文

保留原主实验、Greedy G 和产品级历史实验的结果。在 SKU 段落前插入以下补充段落；若篇幅有限，将后两段放附录，并从正文引用。

### Supplementary category-level model and capacity comparisons

The preceding results concern the main P5/120 protocol, whose configuration was selected using reliable coverage rather than recommendation accuracy. We therefore conducted a separate historical supplementary analysis on the same 9,728 masked Test orders. Using the 7,521 labelled Discovery orders, we compared explicit rules with Item-KNN and EASE on the same binary order–category representation. Rule configurations P1–P5, library budgets including all qualifying rules, and recommendation scoring methods were selected using Validation Hit@5, with NDCG@5 and smaller retained size as tie-breakers, followed by a fixed grid order. The selected models were frozen before this supplementary Test evaluation; however, the Test period had already been examined in earlier experiments.

The selected expanded global rule library used all 47,948 qualifying P1 directional rules and accumulated positive confidence excess over the consequent's Discovery base rate. It achieved 32.99% category Hit@5, compared with 32.93% for Item-KNN and 35.13% for EASE. The expanded rules and Item-KNN differed by only six correctly completed orders, and their paired interval included zero. EASE exceeded expanded global rules by 2.14 pp (pointwise 95% paired CI [1.31, 2.93]). Thus, the initial comparison against a compact rule library does not establish that Item-KNN is generally superior to explicit rules.

We further applied the same Validation selection procedure to the three pooled local libraries and to 100 R1 and 100 R2 partitions per feature set. Two scoring conditions were reported separately: maximum scores over qualifying clusters, and rescoring the same Discovery candidate pool using pooled labelled-Discovery evidence. Under pooled rescoring, RFM + Purchase achieved 33.265% Hit@5, compared with 32.987% for expanded G: a difference of 0.278 pp with a paired interval of [−0.010, 0.578]. Eighteen of 100 R1 libraries and two of 100 R2 libraries matched or exceeded the observed result. The latter is an exploratory R2 signal, rather than evidence of consistent superiority over both matched controls and G. In a predeclared fixed-list diagnostic, changing only the scores for the 20,000-rule RFM + Purchase library increased Hit@5 from 32.340% to 33.388%; this diagnostic did not replace the Validation-selected model.

Capacity curves retained different numbers of rules or item–item connections, with each point selected on Validation. Sparse EASE was treated as a separately tuned post-fit pruning variant. Equal retained counts do not imply equal expressive capacity, and pruning EASE does not reduce the information used in its initial dense fit. All these models complete category baskets using shared libraries or item–item scores; they do not route recommendations by customer cluster. These results therefore concern category-level library construction and scoring, while the following product-level experiment isolates history-based SKU selection.

## 三、建议新增的补充表

Caption: **Supplementary category-level recommendation results on the same 9,728 masked Test orders. Each expanded model was selected on Validation. Directional-rule counts are not equivalent to the main experiment's distinct-combination budget.**

| System | Selection / representation | Test Hit@5 |
| --- | --- | ---: |
| Popularity | Original reference | 27.60% |
| G120 | Main P5, 120 distinct combinations | 29.88% |
| Greedy G | Supplementary P5, 120 distinct combinations | 31.35% |
| Expanded G | P1, 47,948 directional rules, sum_excess | 32.99% |
| Expanded RFM + Purchase | P1, 59,965 directional rules, pooled rescoring | 33.26% |
| Item-KNN | Validation-selected | 32.93% |
| EASE | Validation-selected | 35.13% |

不要给此表加“equal-budget comparison”的标题。其完整配置、NDCG@5 与两种评分结果见 [统一总结](RECOMMENDATION_CONTROLS_20261209.md)。Item-KNN 与 EASE 是类别共现模型，不是“使用全部规则”的规则挖掘算法。

## 四、建议补入 §5 的英文结论与限制

Supplementary recommendation-oriented tuning showed that a larger, differently scored global rule library can match Item-KNN, while EASE achieved higher category Hit@5. Expanded cluster-derived libraries yielded some control-dependent gains, but did not establish consistent superiority over global mining and both matched random controls. Fixed-list rescoring also showed that recommendation utility depends on how discovered associations are weighted, not solely on which clusters produce them. These findings remain exploratory because the same historical Test period had already been inspected; an independent evaluation window is needed to confirm model and tuning choices.

将原 future-work 中 “develop selection criteria aligned with recommendation utility” 改为 “validate recommendation-oriented selection and scoring on an independent evaluation window”。其余客户路由、外部数据和线上收益限制保留。

## 五、复现与引用边界

- 主实验继续使用原 requirements-final.txt 与 reproduce_final.py；不要声称该入口已经自动重跑所有新实验。
- 新增实验分别位于 experiments/item_knn_ease、experiments/item_knn_ease_capacity、experiments/segment_rule_capacity；按各 README 复现。
- R1/R2 图与展示表位于 segment_rule_capacity/report_aligned；底层 A1/B2、冻结 JSON 和分卷名不改，数值没有重跑或重选。
- 新增 Item-KNN/EASE 方法介绍应补相应算法文献，并以实际实现说明 order–category 输入、邻居数/正则化与 Validation 搜索；不要把它们写成客户历史个性化模型。
- 外部数据集的 §4.4 没有运行这些新增共现模型，不能把 Online Retail II 的 EASE 结论推广到 Complete Journey 或 Ta-Feng。
