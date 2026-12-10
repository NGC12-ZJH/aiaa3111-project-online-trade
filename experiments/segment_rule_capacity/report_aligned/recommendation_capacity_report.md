# 分群及随机规则：扩展候选池与容量敏感性分析

这是既有 Test 上的历史补充分析，不是新的前瞻性留出验证。所有本轮选择均只依据 Validation，冻结后再评价 Test。

## 主要发现

1. 放开预算后，三种分群的最优候选均为 P1、方向规则、sum_excess。使用全局证据重评分时，RFM 和 RFM+Purchase 的 Test Hit@5 为 33.141% 和 33.265%，略高于 G 的 32.987%；对应配对差异分别为 +0.154pp [−0.109, 0.436] 和 +0.278pp [−0.010, 0.578]，区间均包含零。不能据此宣称稳定胜过全局。
2. RFM+Purchase 全局重评分对 R2 的结果较突出：仅 2/100 个 R2 种子达到或超过真实分群；但 R1 为 18/100。这个信号依赖控制类型，不能概括为对所有随机控制均有明确优势。
3. 在 Shared 场景保留群内最大分数并非总有利。RFM、RFM+Purchase 的 local_max 最优方案分别为 32.000%、32.340%。固定它们各自的 20,000 条清单，只改成全局权重，分别达到 33.152%、33.388%。这显示评分本身可以改变推荐效果，但这两项是事先约定的换权重诊断，不能看过 Test 后取代原先冻结的最优模型。
4. 小预算下也存在局部积极结果：上限 120 时，RFM+Purchase 的 local_max 选择实际 100 条规则，Hit@5 为 30.510%，比调优 G 高 0.535pp；R1 达到或超过真实的为 0/100，R2 为 22/100。仍须保留对不同控制不一致的结果，且这里是多预算探索中的逐项区间。
5. 之前冻结的 EASE 最优方案仍为 35.125%，高于本轮各真实规则库的 Validation 最优方案；Item-KNN 为 32.926%。容量图也呈现 EASE 的较高命中率，但规则与连接数量不是等价表达容量。
6. 所有推荐使用 Shared 匹配，没有按顾客标签限制规则。即使某个分群规则库更好，也属于规则库构建或评分收益，不能称为按客户群个性化推荐的收益。

## 统一设置

Discovery 7,521 个有 Profile 标签的订单、76 个品类；Validation 7,136 个遮挡任务；Test 9,728 个遮挡任务。全局、三种真实分群以及 R1/R2 每种分群各 100 个种子，共 604 套系统。Shared 匹配，不限制顾客群。

所有系统均比较 P1–P5、两种去重单位、三种推荐排序、预算梯度及全部合格规则。两个评分口径独立选择并并列报告，未择优隐去其中一个。全局规则原补充实验的各预算指标已精确复现。

local_max：在该配置下规则合格的群中取最高 confidence；sum_excess 单独取最大的 confidence−群内后件基础率。global_rescore：保持候选及顺序不变，以全体 Discovery 证据评分，不重新按全局阈值删除群体规则。

## 各自 Validation 最优方案

| variant | mode | config | representation | strategy | actual_units | validation_hit_at_5 | hit_at_5 | ndcg_at_5 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Purchase | local_max | P1 | direction | sum_excess | 63717 | 31.376% | 32.915% | 0.22392 |
| Purchase | global_rescore | P1 | direction | sum_excess | 63717 | 31.404% | 32.895% | 0.22584 |
| Global | global_rescore | P1 | direction | sum_excess | 47948 | 31.418% | 32.987% | 0.22654 |
| RFM | local_max | P1 | direction | sum_excess | 20000 | 30.283% | 32.000% | 0.21928 |
| RFM | global_rescore | P1 | direction | sum_excess | 55164 | 31.642% | 33.141% | 0.22776 |
| RFM + Purchase | local_max | P1 | direction | sum_excess | 20000 | 31.026% | 32.340% | 0.22331 |
| RFM + Purchase | global_rescore | P1 | direction | sum_excess | 59965 | 31.642% | 33.265% | 0.22771 |


## 相对同样扩展后的全局规则

| variant | mode | delta_pp | CI | new_hits | lost_hits |
| --- | --- | --- | --- | --- | --- |
| form | local_max | -0.072 | [-0.551, 0.418] | 250 | 257 |
| form | global_rescore | -0.093 | [-0.417, 0.233] | 117 | 126 |
| rfm | local_max | -0.987 | [-1.505, -0.495] | 267 | 363 |
| rfm | global_rescore | +0.154 | [-0.109, 0.436] | 93 | 78 |
| rfm_form | local_max | -0.648 | [-1.157, -0.134] | 296 | 359 |
| rfm_form | global_rescore | +0.278 | [-0.010, 0.578] | 120 | 93 |


区间来自 2,000 次按客户配对重采样（匿名订单单独处理），为逐项 95% 区间，未做多重比较调整。

## 匹配随机组

| variant | mode | control | real | median | random_ge_real |
| --- | --- | --- | --- | --- | --- |
| form | global_rescore | R1 | 32.895% | 33.059% | 90 |
| form | global_rescore | R2 | 32.895% | 33.105% | 92 |
| form | local_max | R1 | 32.915% | 32.648% | 21 |
| form | local_max | R2 | 32.915% | 33.034% | 69 |
| rfm | global_rescore | R1 | 33.141% | 33.162% | 58 |
| rfm | global_rescore | R2 | 33.141% | 33.105% | 35 |
| rfm | local_max | R1 | 32.000% | 32.571% | 98 |
| rfm | local_max | R2 | 32.000% | 32.509% | 97 |
| rfm_form | global_rescore | R1 | 33.265% | 33.100% | 18 |
| rfm_form | global_rescore | R2 | 33.265% | 33.090% | 2 |
| rfm_form | local_max | R1 | 32.340% | 32.591% | 77 |
| rfm_form | local_max | R2 | 32.340% | 32.617% | 82 |


random_ge_real 为 100 个种子中不低于真实分群的个数。每个种子都独立完成同样的 Validation 选择；不能将其当成独立数据集，也不能选 Test 最好的种子。

## 固定同一清单，只切换权重

| variant | mode | actual_units | original_hit_at_5 | switched_hit_at_5 | delta_pp |
| --- | --- | --- | --- | --- | --- |
| form | local_max | 63717 | 0.32915 | 0.32895 | -0.02056 |
| form | global_rescore | 63717 | 0.32895 | 0.32915 | 0.02056 |
| rfm_form | local_max | 20000 | 0.3234 | 0.33388 | 1.04852 |
| rfm_form | global_rescore | 59965 | 0.33265 | 0.32278 | -0.98684 |
| rfm | local_max | 20000 | 0.32 | 0.33152 | 1.15132 |
| rfm | global_rescore | 55164 | 0.33141 | 0.32042 | -1.09992 |


这里每行保留原配置、去重单位、预算、规则清单和排序算法，仅切换 local_max/global_rescore 证据；不同于各自重选后的比较。original_hit_at_5 和 switched_hit_at_5 为 0–1 比例，delta_pp 为百分点。不能依据该诊断的 Test 分数事后选择最终模型。

## 容量曲线

![Local scores](figure_11_recommendation_capacity_local_max.png)

![Global rescoring](figure_08_recommendation_capacity_pooled.png)

横轴是允许的最大数量，实际数量见明细。每个点为 Validation 预先选定的方案，不是 Test 最优包络。随机带为种子分布分位数，不是置信区间。

一条二前件规则与一个权重连接的表达能力不等价；剪枝 EASE 仍先完整拟合，不能将相同保留数称为相同训练成本或完全公平。

## 文件

- `systems/*/pools.npz`：完整候选及逐群证据；`rule_definitions.json` / `global_index.npz` 对照规则定义。
- `systems/*/validation_grid.csv`：每套系统完整 Validation 网格；`selection.csv`：所有冻结选择。
- `test/capacity_metrics.csv`：Test 所有曲线点；`test/*/target_ranks.npz`：逐订单目标排名。
- `random_comparisons.csv` / `paired_vs_global.csv`：随机分布和配对差异。
- `fixed_list_weight_switch.csv`：固定清单换权重诊断。

## 与当前报告的口径映射

R1 对应历史数据字段 A1，R2 对应 B2。只统一展示名称；冻结 CSV、协议、源码、分卷文件名和哈希不变。本轮全部调优属于历史补充分析，R1 在原主实验中的预先指定地位不代表本轮新网格被预先指定。主实验 P5/120 按可靠覆盖率选择；这里按推荐指标选择，方向规则数不等于主实验的不同组合数。原始工件见 `../results/` 和 README 中的证据附件。
