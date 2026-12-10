# 顾客分群与购物篮规则的外部验证

本目录记录 AIAA3111 项目在两套外部零售数据上的验证。研究问题是：同样的规则预算下，先按采购方式分群，再从各群挖掘并汇总规则，能否提高未来购物篮的覆盖率或推荐命中率？这里保存了完整的运行脚本、冻结名单、汇总结果和随机种子结果。

## 主要结果

| 数据和 Test 口径 | 指标 | 普通全局 G | 分群 | 贪心全局 G |
| --- | --- | ---: | ---: | ---: |
| Complete Journey 一年试跑，品类二项规则，120 个组合 | 共购覆盖 | 45.97% | 46.14%（RFM） | — |
| Complete Journey 两年版，P5／100，限群使用，历史家庭 | 共购覆盖 | 41.90% | 36.85%（RFM） | — |
| Complete Journey 两年版，P1／130，共享 | Hit@5 | 20.93% | 21.27%（采购形态） | **22.35%** |
| Complete Journey 两年版，P5／120，共享，固定原配置 | Hit@5 | 20.88% | 21.09%（采购形态） | **21.57%** |
| Ta-Feng，201 个四位前缀品类，P1／120，共享 | Hit@5 | 35.45% | **36.13%**（采购形态） | **36.47%** |

**Ta-Feng 的主要正结果。** 在同样 120 个组合及同一批 25,000 张可遮挡 Test 购物篮上，采购形态分群比普通 G 多命中 171 单（**+0.68 个百分点**，按顾客配对重抽的 95% 区间为 **+0.50 至 +0.86**）。两套匹配随机对照各有 100 个种子，均无种子达到真实分群的 Hit@5。共购覆盖分别为普通 G 64.57%、采购形态 64.19%、贪心 G 66.41%。贪心 G 的 Hit@5 比真实分群高 0.34 个百分点。P5／120 在 Ta-Feng 上容量不足：原始子类的全局 P5 只有 1 个可用组合，四位前缀品类只有 25 个。四位前缀品类的 P5／25 等容量敏感性检查也有小幅推荐增益，但 48 套 B2 的 Hit@5 达到或超过真实分群。

**Complete Journey 两年版。** 在 73,747 张历史家庭 Test 篮上，P5／100 限群 RFM 相对全局的共购覆盖差为 −5.05 个百分点（95% 区间 −5.51 至 −4.64）。共享实验中，纯采购形态是表现最好的真实分群，贪心全局在重新选出的 P1／130 和固定 P5／120 上均领先。共购结构方面，RFM＋采购形态在外部数据的 Validation 和 Test 分别有 86 和 42 套 B2 达到或超过真实分群。[Online Retail II 的正式 Test](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/blob/d/evaluation/docs/evaluation/test/README.md) · [原项目的跨期 B2 结果](https://github.com/NGC12-ZJH/aiaa3111-project-online-trade/blob/experiments/1123/experiments/1123/review_followup/test_distinct/README.md)

整体而言，采购形态分群能为普通全局选规则提供推荐增益。用逐步最大化 Discovery 新覆盖的贪心全局规则作为更强基线时，120 组合的结果仍支持全局方法。不同数据集的品类粒度、时间段和购物篮构造不同，表中绝对指标主要用于各行内部比较。

## 方法与范围

- 时间顺序为 **Profile → Discovery → Validation → Test**。Profile 构造特征并拟合 K-means（K=3）。Discovery 挖掘规则，Validation 选配置或预算，进入 Test 评价前写出冻结名单。固定方案从 Discovery 直接冻结。
- 采购形态使用顾客每单总件数、不同 SKU 数、最大 SKU 件数占比、单位价格中位数及低价／高价商品件数占比。Complete Journey 两年版还比较纯 RFM 和 RFM＋采购形态。
- A1 按 Profile 下单频次分档打乱群标签，B2 再匹配平均篮子大小。两年版另外留有规模匹配 S、按 Discovery 篮子量匹配的 A2 和跨期 Bray–Curtis 诊断。
- 全局 G 从同一 Discovery 样本挖规则，分群规则从各群挖掘。共享实验按无向组合去重，所有系统用相同数量的组合。其中贪心 G 逐步选择在 Discovery 新覆盖最多的规则。P1–P5 门槛沿用原项目；Ta-Feng 在 Discovery 确认容量后，用 Validation 选等预算可行设置。
- **覆盖**是原购物篮同时含有规则前件及后件的比例。**Hit@5**是遮住一个品类后，该品类进入前五推荐的比例。所有方法使用相同遮挡和 Discovery 热门兜底。结果为离线比较。
- 一年版是探索性试跑，采用独立的二项规则门槛和 A1，只覆盖原流程的一部分。Ta-Feng 对应采购形态共享规则验证，同时记录原始子类和四位代码前缀（201 类）的敏感性比较。1122 的融合、订单路由、个人历史选 SKU 等补测未逐项复跑。

## 输入与复跑

三次运行都固定了输入。原始交易文件、顾客标签与环境文件由复跑者在本地准备，输入 SHA-256 记录在各结果 JSON 的审计字段中。

| 数据 | 输入 | 切分及订单口径 |
| --- | --- | --- |
| Complete Journey 一年版，1,469,307 行 | [`completejourney` R 包数据目录](https://github.com/bradleyboehmke/completejourney/tree/master/data)中的 `transactions.rds` 和 `products.rda` | 2017 年按季度，家庭 × 原始购物篮 ID |
| Complete Journey 两年版，2,595,732 行 | [dunnhumby Source Files](https://www.dunnhumby.com/source-files/) 的原始完整 ZIP，含 `transaction_data.csv`、`product.csv` | `DAY` 以 1、179、357、535、712 为切分边界，每段左闭右开。购物篮为家庭 × 原始购物篮 ID，品类为部门与商品类的组合 |
| Ta-Feng，817,741 行 | [Choice-Learn 固定提交镜像](https://github.com/artefactory/choice-learn/blob/1cb77cab7c47ff97a7a783cb22821a16b41ea7be/choice_learn/datasets/data/ta_feng.csv.zip) 的 `ta_feng.csv.zip` | 2000 年 11 月至 2001 年 2 月，按月切分，顾客 × 交易日构造购物篮 |

从本目录运行。推荐用 Python 3.14 和下面的依赖版本。输出目录用独立目录，保留已提交产物。

```bash
python -m pip install -r requirements.txt

python run_complete_journey.py /path/transactions.rds /path/products.rda replay/one-year

python run_dunnhumby_two_year.py /path/dunnhumby_The-Complete-Journey.zip replay/two-year
python dunnhumby_diagnostics.py /path/dunnhumby_The-Complete-Journey.zip replay/two-year --sku-only
python dunnhumby_diagnostics.py /path/dunnhumby_The-Complete-Journey.zip replay/two-year --fixed-shared
python dunnhumby_diagnostics.py /path/dunnhumby_The-Complete-Journey.zip replay/two-year --activity-controls
python dunnhumby_diagnostics.py /path/dunnhumby_The-Complete-Journey.zip replay/two-year

python run_ta_feng.py /path/ta_feng.csv.zip replay/ta-feng
```

## 结果索引

- [一年版试跑](results/dunnhumby_one_year/complete_journey_results.json)，同目录有三个粒度的冻结文件。
- [Complete Journey 两年版主结果](results/dunnhumby_two_year/results.json) · [主冻结记录](results/dunnhumby_two_year/freeze.json) · [固定 P5／120](results/dunnhumby_two_year/fixed_p5_120_test.json) · [跨期结构](results/dunnhumby_two_year/structure.json) · [S／A2 敏感性](results/dunnhumby_two_year/activity_sensitivity.json) · [Discovery SKU 诊断](results/dunnhumby_two_year/discovery_sku.json)。
- [Ta-Feng 完整结果](results/ta_feng/results.json) · [原始子类冻结](results/ta_feng/subclass_freeze.json) · [四位前缀冻结](results/ta_feng/prefix4_freeze.json)。
