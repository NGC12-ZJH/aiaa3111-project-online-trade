"""Render the frozen supplementary comparison; never select or retrain models."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


LABELS = {'Popularity': 'Popularity', 'Rules-G120': 'Global rules (120)',
          'Rules-RFM120': 'RFM rules (120)', 'Rules-RFM-Purchase120': 'RFM + Purchase rules (120)',
          'Rules-Purchase120': 'Purchase rules (120)', 'Rules-Greedy120': 'Greedy global rules (120)',
          'Rules-G-tuned': 'Validation-tuned global rules (300)', 'Item-KNN': 'Item-KNN', 'EASE': 'EASE'}


def main(out):
    test = out / 'test'
    metric = pd.read_csv(test / 'metrics.csv').set_index('model')
    validation = pd.read_csv(out / 'validation_metrics.csv').set_index('model')
    pair = pd.read_csv(test / 'paired_comparisons.csv')
    cost = pd.read_csv(test / 'costs.csv').set_index('model')
    strata = pd.read_csv(test / 'strata_metrics.csv')
    freeze = json.loads((out / 'freeze.json').read_text(encoding='utf-8'))
    order = metric.sort_values('hit_at_5', ascending=False).index.tolist()
    colors = ['#258075' if n == 'EASE' else '#4b76ac' if n == 'Item-KNN' else
              '#b5b9c2' if n == 'Popularity' else '#c5a578' for n in order]
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.spines.top': False,
                         'axes.spines.right': False})
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.8), sharey=True)
    y = np.arange(len(order))
    for ax, field, label in zip(axes, ['hit_at_5', 'ndcg_at_5'], ['Hit@5 (%)', 'NDCG@5 (%)']):
        values = metric.loc[order, field].to_numpy() * 100
        ax.barh(y, values, color=colors, height=.62)
        for i, v in enumerate(values):
            ax.text(v + .25, i, f'{v:.2f}', va='center', fontsize=9)
        ax.set_xlim(0, values.max() * 1.16)
        ax.set_xlabel(label); ax.grid(axis='x', alpha=.15); ax.set_axisbelow(True)
    axes[0].set_yticks(y, [LABELS[n] for n in order]); axes[0].invert_yaxis()
    fig.suptitle('Basket completion: explicit rules vs item-item models', fontsize=14)
    fig.text(.5, .02, 'Same 9,728 masked Test orders; Discovery-only fitting; Validation selection. Historical supplementary evaluation.',
             ha='center', fontsize=8.5)
    fig.tight_layout(rect=(0, .045, 1, .95))
    fig.savefig(out / 'accuracy_comparison.png', dpi=220)
    fig.savefig(out / 'accuracy_comparison.svg')
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 4.6))
    delta_rows = []
    for baseline in ['Rules-G120', 'Rules-Greedy120', 'Rules-G-tuned']:
        for method in ['Item-KNN', 'EASE']:
            row = pair.loc[pair.baseline.eq(baseline) & pair.treatment.eq(method) & pair.metric.eq('hit_at_5')].iloc[0]
            delta_rows.append(row)
    for i, row in enumerate(delta_rows):
        ax.errorbar(row.delta_pp, i, xerr=[[row.delta_pp - row.low95_pp], [row.high95_pp - row.delta_pp]],
                    fmt='D', color='#258075' if row.treatment == 'EASE' else '#4b76ac', capsize=4)
        ax.text(row.high95_pp + .12, i, f'{row.delta_pp:+.2f}', va='center', fontsize=9)
    ax.set_yticks(range(len(delta_rows)), [f'{r.treatment} - {LABELS[r.baseline]}' for r in delta_rows])
    ax.axvline(0, color='#666666', lw=1); ax.invert_yaxis(); ax.set_xlim(-.25, 7.3)
    ax.set_xlabel('Difference in Hit@5 (percentage points)')
    ax.set_title('Gains over explicit-rule baselines')
    fig.text(.5, .02, '2,000 paired customer-cluster bootstrap draws; anonymous orders sampled separately. Pointwise 95% intervals.',
             ha='center', fontsize=8)
    fig.tight_layout(rect=(0, .05, 1, 1)); fig.savefig(out / 'paired_gains.png', dpi=220)
    fig.savefig(out / 'paired_gains.svg'); plt.close(fig)

    lines = ['# Item-KNN／EASE 与显式规则推荐：补充实验报告', '',
             '## 结论先行', '',
             '**在当前品类级购物篮补全任务上，没有证据支持“显式规则是更好的纯推荐排序器”。** '
             'EASE 和 Item-KNN 均优于原 P5／120 规则；即使让全局规则按推荐指标重新选择配置与预算，差距仍存在。'
             '规则仍适合表达可审核的业务逻辑，但本实验没有测量人工解释效用，也不能把解释性直接折算为更高推荐收益。', '',
             '这是对**已经分析过的历史 Test** 的补充，不是新的前瞻性最终测试；参数只按 Validation 选择，未根据新增 Test 结果调整。', '',
             '## 1. 公平对照与冻结', '',
             '- 训练：相同的 **7,521** 张 eligible Discovery 订单、**76** 个子类；每单每类仅记一次，排除 other。',
             '- 调参：相同的 **7,136** 张可遮挡 Validation 订单；优先 Hit@5、其次 NDCG@5、最后预设网格顺序。',
             '- 评价：相同的 **9,728** 张可遮挡 Test 订单，沿用原遮挡函数与目标；只输入剩余购物篮，排除已见类别，最多推荐五个类别。',
             '- Item-KNN/EASE 的 X 是**订单×品类**矩阵，属于面向购物篮共现的应用，未使用客户购买历史或分群标签。',
             '- 保留全局、三套分群、贪心全局 P5／120；另加按推荐指标调参的全局规则，避免只拿覆盖率导向的旧设置作弱基线。',
             '- 模型容量不相等：规则预算不等于矩阵参数数，本轮没有声称相同参数预算或相同解释长度。', '',
             '| 家族 | 预设搜索 | Validation 选择 |', '| --- | --- | --- |',
             '| Item-KNN | k∈{5,10,20,40,75} × 收缩∈{0,10,100} | k=40，收缩=0 |',
             '| EASE | λ∈{0.01,0.1,1,10,100,1000,10000,100000} | λ=100 |',
             '| 全局规则 | P1–P5 × 预算{20,50,100,120,150,200,300} | P5／300 |', '',
             '**P5／300 位于预设规则预算上限。** 所以它是本轮网格内的最佳选择，不代表所有规则方法的最优上限；本轮未在看到 Test 后扩大网格。'
             '贪心全局 P5／120 在 Validation 的 Hit@5 高于这套常规排名的 P5／300，因此也保留为较强的既有规则对照。', '',
             '## 2. 主要结果', '',
             '| 模型 | Validation Hit@5 | Test Hit@5 | Test NDCG@5 | Test 命中订单 |',
             '| --- | ---: | ---: | ---: | ---: |']
    for name in metric.index:
        r = metric.loc[name]
        lines.append(f'| {LABELS[name]} | {100 * validation.loc[name, "hit_at_5"]:.2f}% | {100*r.hit_at_5:.2f}% | {r.ndcg_at_5:.4f} | {int(r.hit_orders):,} |')
    lines += ['', '![推荐准确度](accuracy_comparison.png)', '',
              '原 Popularity 与四套规则库在 Validation、Test 的 Hit@1、Hit@5、NDCG@5、推荐槽位数和填满五项的订单数均与旧表核对一致。'
              '13 张 Test 订单剩余候选不足五个，所有模型使用同一处理方式。', '',
              '## 3. 配对差异：不是只看两个百分比', '',
              '区间按客户成组重抽 2,000 次，同一客户的订单一起进入样本；匿名订单独立重抽。下表差值均为新模型减规则模型；'
              '区间是逐比较的 95% 区间，未经多重比较同时校正。', '',
              '| 对比 | Hit@5 差（pp） | 95% 配对区间（pp） | 新增命中 | 丢失命中 | 净增 |',
              '| --- | ---: | --- | ---: | ---: | ---: |']
    for r in delta_rows:
        lines.append(f'| {r.treatment} − {LABELS[r.baseline]} | {r.delta_pp:+.2f} | [{r.low95_pp:+.2f}, {r.high95_pp:+.2f}] | {r.new_hits:,} | {r.lost_hits:,} | {r.new_hits-r.lost_hits:+,} |')
    lines += ['', '![配对提升](paired_gains.png)', '',
              'EASE 对 P5／300 多命中 1,226 单，也丢失该规则模型原能命中的 878 单，净多 348 单。'
              '**它是总体更好，不是逐单支配规则。** 这些互补命中可以提出混合模型假设，但不能用 Test 的赢家逐单挑选来制造一个“可部署”的组合模型。', '',
              '## 4. 分层表现', '',
              '| 子样本 | 订单数 | P5／120 | P5／300 | Item-KNN | EASE |',
              '| --- | ---: | ---: | ---: | ---: | ---: |']
    for sample, title in [('profile', 'Profile 老顾客'), ('identified_non_profile', '非 Profile 有 ID 顾客'),
                           ('anonymous', '匿名顾客'), ('visible_1', '可见品类=1'),
                           ('visible_2_4', '可见品类=2–4'), ('visible_5plus', '可见品类≥5')]:
        data = strata.loc[strata['sample'].eq(sample)].set_index('model')
        values = [f'{100*data.loc[n,"hit_at_5"]:.2f}%' for n in ['Rules-G120', 'Rules-G-tuned', 'Item-KNN', 'EASE']]
        lines.append(f'| {title} | {int(data.iloc[0].orders):,} | ' + ' | '.join(values) + ' |')
    lines += ['', 'EASE 总体更好，但在只剩一个可见品类的订单中，Item-KNN 的点估计更高。'
              '这是描述性分层结果，不能据此直接在 Test 上制定路由策略；若研究按购物篮大小切换模型，需另行在 Validation 确定。', '',
              '## 5. 计算代价与模型复杂度', '',
              '以下为单线程 CPU、固定整批 Test 输入、7 次重复的中位数；不是生产在线请求延迟。'
              'Item-KNN/EASE 拟合含 Gram 矩阵构建。规则只计已挖掘规则的表示构建，**不含挖掘时间，不能用该列宣称规则训练更快**。', '',
              '| 模型 | 拟合／表示构建 ms | 整批推荐 ms | 权重／规则数 | 模型表示 KiB |',
              '| --- | ---: | ---: | --- | ---: |']
    for name in ['Popularity', 'Rules-G120', 'Rules-G-tuned', 'Item-KNN', 'EASE']:
        r = cost.loc[name]
        size = f'{int(r.rules)} 条规则' if r.rules else f'{int(r.nonzero_weights):,} 个非零权重' if pd.notna(r.nonzero_weights) else '76 个频次'
        lines.append(f'| {LABELS[name]} | {r.fit_or_build_median_s*1000:.3f} | {r.predict_median_s*1000:.2f} | {size} | {r.serialized_model_bytes/1024:.2f} |')
    lines += ['', '矩阵按 float64 原始字节、规则按 JSON 字节统计；这是模型表示大小，**不是进程峰值内存**。'
              '76 品类的规模下，两种共现模型都很轻量，因此本轮没有理由仅以“模型太重”为由排除 EASE；更不需要 GPU。'
              '规则复杂度与矩阵系数数不是相同含义，成本结果也取决于这里的具体实现。', '',
              '## 6. 如何回答“显式规则是否更值得采用”', '',
              '1. **作为唯一的推荐排序方法：本轮不支持优先选择显式规则。** 两个共现模型超过普通、贪心和推荐调参后的规则对照；EASE 的总体 Hit@5/NDCG@5 最好。',
              '2. **作为证据与业务沟通工具：规则仍有不同用途。** A→B 或 A+B→C 可以附 support、confidence、lift、顾客计数和跨期保持检查；业务方可逐条审核、禁用或制定搭售约束。',
              '3. **EASE 也不是完全不可解释。** 每个候选分数可拆成可见品类贡献的权重和，允许正负贡献；但权重不是置信度、不能直接读成购买概率，也不等同于一条有计数证据的关联规则。',
              '4. **解释性优势本身尚未被量化验证。** 本轮没有人工可理解度、业务审核耗时或在线转化测试，不能直接宣称规则“更可用”或“带来更高收入”。', '',
              '可用于汇报的表述：', '',
              '> Explicit rules provided auditable associations, but they were not the strongest basket-completion ranker. '
              'EASE achieved 35.13% Hit@5, versus 29.88% for the original global rules and 31.55% for recommendation-tuned global rules. '
              'This supports separating rule discovery and explanation from recommendation ranking.', '',
              '## 7. 复现、案例与限制', '',
              '- [预先固定的实验方案](../PROTOCOL.md) · [运行代码](../run.py) · [冻结记录](freeze.json)。',
              '- [Validation 全网格](validation_grid.csv) · [Test 全指标](test/metrics.csv) · [配对差异](test/paired_comparisons.csv)。',
              '- [分层指标](test/strata_metrics.csv) · [计算成本](test/costs.csv) · [逐订单预测](test/per_order_predictions.csv.gz)。',
              '- [案例与 EASE 贡献分解](test/examples.json)：按固定顺序取前几个不同胜负案例，仅作示意；不是总体结论的统计依据。',
              '- 7 项单元测试覆盖 EASE 与逐列 ridge 解一致、KNN 邻居方向、负系数、遮挡排除、规则前件、二值化、客户成组重抽。',
              '- 初次 Test 在 pandas 3 的 factorize 类型兼容处中止；仅增加 np.asarray 后重跑。旧冻结记录保留，参数、模型矩阵、规则和 Validation 表全部一致，见 [修复记录](../implementation_recovery.json)。',
              '- 单一零售商、固定 taxonomy、单次确定性遮挡，属于离线订单共现评价；不能推广成所有推荐场景下 EASE 必胜。',
              '- 固定品类目录；没有做 SKU 级推荐、客户长期偏好模型、规则+EASE 融合或在线收益实验。',
              '- 编码、数据载入与区间计算不计入推理耗时；规则原始挖掘成本未重新测量。',
              '- 候选目录覆盖率较高也受“大篮子排除许多已见品类”影响，不能仅据此认定推荐多样性或新颖性有业务价值。', '',
              '方法来源：[Sarwar et al., 2001](https://archives.iw3c2.org/www10/cdrom/papers/519/node10.html)；'
              '[Steck, EASE, 2019](https://arxiv.org/abs/1905.03375)。', '']
    (out / 'REPORT_CN.md').write_text('\n'.join(lines), encoding='utf-8')
    view = pd.DataFrame({'model': metric.index, 'validation_hit5': validation.loc[metric.index, 'hit_at_5'].to_numpy(),
                         'test_hit5': metric.hit_at_5.to_numpy(), 'test_ndcg5': metric.ndcg_at_5.to_numpy(),
                         'test_hit_orders': metric.hit_orders.to_numpy()})
    view.to_csv(out / 'presentation_table.csv', index=False)
    print('Wrote REPORT_CN.md, two PNG/SVG figures and presentation_table.csv')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    main(parser.parse_args().out.resolve())
