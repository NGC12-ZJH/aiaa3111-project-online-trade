"""Report pre-frozen capacity comparisons without further model selection."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main(out):
    grid = pd.read_csv(out/'validation_grid.csv')
    choices = pd.read_csv(out/'selection.csv',dtype={'cap':str})
    specs = json.loads((out/'selected_specs.json').read_text(encoding='utf-8'))
    table = pd.read_csv(out/'test/capacity_metrics.csv',dtype={'cap':str})
    best = pd.read_csv(out/'test/best_comparison.csv').set_index('model')
    pairs = pd.read_csv(out/'test/paired_comparisons.csv')
    pool = pd.read_csv(out/'qualified_rule_pool.csv.gz')
    meta_cols = ['candidate','literal_count','pair_rules','triple_rules','combinations',
                 'zero_incoming_targets','negative_weights']
    detailed = table.merge(grid[meta_cols],on='candidate',validate='many_to_one')
    detailed.to_csv(out/'selected_capacity_details.csv',index=False)
    all_rows = grid.loc[grid.all_qualified.eq(True)].copy()
    all_rows.to_csv(out/'all_qualified_validation.csv',index=False)
    curves = table.loc[table.cap.ne('unrestricted')].copy();curves['B']=curves.cap.astype(int)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    colors={'Rules':'#b47c3e','Item-KNN':'#4778b2','EASE-pruned':'#218477'}
    fig, axes=plt.subplots(1,2,figsize=(12,4.9))
    for family,color in colors.items():
        d=curves.loc[curves.family.eq(family)].sort_values('B')
        for ax,key,title in zip(axes,['validation_hit_at_5','hit_at_5'],['Validation (selection)','Historical Test (evaluation)']):
            ax.plot(d.B,100*d[key],'-o',label=family,color=color,markersize=4)
            ax.set_xscale('log');ax.set_xlabel('Maximum stored units B');ax.set_ylabel('Hit@5 (%)')
            ax.set_title(title);ax.grid(alpha=.18)
    axes[1].axhline(100*best.loc['Rules-best','hit_at_5'],color=colors['Rules'],ls=':',lw=1.4,label='Rules: unrestricted best')
    axes[0].legend(fontsize=9);axes[1].legend(fontsize=8)
    fig.suptitle('Budget sensitivity: rules versus item-item coefficients',fontsize=13)
    fig.text(.5,.02,'Each point selected on Validation using at most B units. A rule and a coefficient do not have equal expressiveness.',ha='center',fontsize=8.5)
    fig.tight_layout(rect=(0,.06,1,.94))
    for suffix in ['png','svg']:fig.savefig(out/f'capacity_curves.{suffix}',dpi=220)
    plt.close(fig)
    names=['Popularity','Rules-G120','Rules-G300-old','Rules-best','Item-KNN-best','EASE-pruned-best']
    labels=['Popularity','Original rules (120)','Previous tuned rules (300)',
            'Expanded rules (47,948)','Item-KNN (3,040 weights)','EASE (5,700 weights)']
    fig,axes=plt.subplots(1,2,figsize=(11.5,4.8),sharey=True)
    y=np.arange(len(names))
    cols=['#b7bac0',colors['Rules'],colors['Rules'],colors['Rules'],colors['Item-KNN'],colors['EASE-pruned']]
    for ax,metric,title in zip(axes,['hit_at_5','ndcg_at_5'],['Hit@5 (%)','NDCG@5 (%)']):
        values=100*best.loc[names,metric].to_numpy();ax.barh(y,values,color=cols,height=.62)
        for i,v in enumerate(values):ax.text(v+.2,i,f'{v:.2f}',va='center',fontsize=9)
        ax.set_xlim(0,values.max()*1.17);ax.set_xlabel(title);ax.grid(axis='x',alpha=.15);ax.set_axisbelow(True)
    axes[0].set_yticks(y,labels);axes[0].invert_yaxis()
    fig.suptitle('Expanded rules close the gap to Item-KNN; EASE remains ahead',fontsize=12)
    fig.text(.5,.02,'Same 9,728 masked Test orders; configurations selected on Validation. Historical supplementary analysis.',ha='center',fontsize=8.5)
    fig.tight_layout(rect=(0,.05,1,.93))
    for suffix in ['png','svg']:fig.savefig(out/f'expanded_comparison.{suffix}',dpi=220)
    plt.close(fig)

    lines=['# 放开规则数量与稀疏共现模型：容量对照报告','',
           '## 结论更新','',
           '**之前“Item-KNN 明显优于显式规则”的结论不再成立。** 在放开规则池并允许累计证据排序后，'
           '最优规则方案的 Test Hit@5 达到 **32.99%**，与 Item-KNN 的 **32.93%** 基本相当；规则多命中 6 单，配对区间包含 0。'
           '**EASE 仍以 35.13% 领先**，比扩展规则净多命中 208 单，差值 2.14pp，点对点 95% 配对区间 [1.31, 2.93]pp。','',
           '这支持更窄的判断：**旧规则的预算和排序限制解释了它对 Item-KNN 的不少劣势；扩大到全部合格规则后，EASE 的优势仍未消失。** '
           '这里的最佳仅指预设搜索范围，不能泛化为所有规则方法的能力上限。','',
           '## 1. 两组对照如何完成','',
           '- 同一 7,521 张 Discovery 训练订单、76 个品类、7,136 张 Validation 遮挡订单、9,728 张 Test 遮挡订单。',
           '- 保留原遮挡函数、候选目录、已见品类排除和 Popularity 兜底；没有增加客户历史或分群路由。',
           '- **规则扩展：** P1–P5；保留单方向组合／保留全部方向；14 档数值预算及 ALL；规则优先、累计 confidence、累计 max(confidence−后件基础率,0) 三种排序。',
           '- **稀疏化：** KNN 的 k／收缩与 EASE 的 λ 沿用预设网格；按绝对权重全局保留最多 B 个非零系数，保留 EASE 负权重，不在剪枝后重新拟合。',
           '- 每个容量点只按 Validation Hit@5→NDCG@5→更少实际单元→预设顺序选方案，然后冻结。Test 只评价这些选择。',
           '- 共评估 **360 个规则设置、165 个 KNN 设置、88 个 EASE 设置**；搜索数量不等，不声称相同调参成本。','',
           '## 2. 全部合格规则到底有多少','',
           '| 配置 | 所有合格方向规则 | 不同组合 | 二品类方向规则 | 三品类方向规则 |',
           '| --- | ---: | ---: | ---: | ---: |']
    for config,g in pool.groupby('config',sort=True):
        lines.append(f'| {config} | {len(g):,} | {g.combo.nunique():,} | {int(g.length.eq(2).sum()):,} | {int(g.length.eq(3).sum()):,} |')
    lines += ['', '**“全部方向规则”不等于“每个组合只保留一个方向”。** 本轮两种表示都测试了；对不同方向不再统一做组合去重，'
              '避免在声称“全部规则”时仍删掉潜在可用的推荐方向。它们在表格和预算中分别标明。','',
              '全规则池来自原 Discovery 阈值与三品类增量检查；ALL 仍指“全部合格规则”，不是不设任何门槛的全部理论规则。','',
              '## 3. 各自最佳方案：只由 Validation 决定','',
              '| 家族 | 冻结方案 | 实际单元数 | Validation Hit@5 | Test Hit@5 | Test NDCG@5 | Test 命中 |',
              '| --- | --- | ---: | ---: | ---: | ---: | ---: |']
    for row in choices.loc[choices.cap.eq('unrestricted')].itertuples():
        spec=specs[row.candidate];r=best.loc[row.family+'-best']
        desc=(f"{spec['config']}／{spec['representation']}／{spec['strategy']}／ALL" if row.family=='Rules'
              else str(spec['params'])+f"；剪枝上限 {spec['cap']}")
        lines.append(f'| {row.family} | {desc} | {row.actual_units:,} | {100*row.validation_hit_at_5:.2f}% | {100*r.hit_at_5:.2f}% | {r.ndcg_at_5:.4f} | {int(r.hit_orders):,} |')
    lines += ['', '规则最佳为 **P1 全部 47,948 条方向规则 + sum_excess**。它累加每条匹配规则超出后件基础率的 confidence，'
              '而不是只看排序最靠前的一条规则。不同规则有依赖，累计分数**不是购买概率**。','',
              'KNN 最佳仍是 k=40、无收缩，实际 3,040 条连接；EASE 最佳仍是 λ=100 的完整 5,700 个非零权重。'
              '新网格没有在 Validation 选出优于其原完整模型的稀疏版本。','',
              '![放开规则数量后的结果](expanded_comparison.png)','',
              '| 对比（后者−前者） | Hit@5 差 pp | 95% 配对区间 pp | 新增命中 | 丢失命中 | 净增 |',
              '| --- | ---: | --- | ---: | ---: | ---: |']
    for left,right in [('Rules-G120','Rules-best'),('Rules-G300-old','Rules-best'),
                       ('Item-KNN-original','Rules-best'),('Rules-best','EASE-pruned-best')]:
        r=pairs.loc[pairs.baseline.eq(left)&pairs.treatment.eq(right)&pairs.metric.eq('hit_at_5')].iloc[0]
        lines.append(f'| {right} − {left} | {r.delta_pp:+.2f} | [{r.low95_pp:+.2f}, {r.high95_pp:+.2f}] | {r.new_hits:,} | {r.lost_hits:,} | {r.new_hits-r.lost_hits:+,} |')
    lines += ['', '配对区间按客户成组重抽 2,000 次，匿名订单单独重抽；是逐比较区间，不是多重比较同时校正。'
              'EASE 比全规则方案新增命中 905 单、丢失命中 697 单，所以它仍不是逐单支配规则。','',
              '## 4. 限制容量后的曲线','',
              '**B 是最多保留的部署单元数。** 规则计保留的方向规则数，矩阵计非零系数数；每点可以选择更少的单元，实际使用量另列。'
              '曲线不是从 Test 上挑出的上包络，也不要求为了凑满预算填入弱连接。','',
              '| B 上限 | 规则 Test Hit@5 | KNN Test Hit@5 | 剪枝 EASE Test Hit@5 | 实际规则／KNN／EASE 单元数 |',
              '| ---: | ---: | ---: | ---: | --- |']
    for b in sorted(curves.B.unique()):
        data=curves.loc[curves.B.eq(b)].set_index('family')
        numbers=[f'{100*data.loc[f,"hit_at_5"]:.2f}%' for f in ['Rules','Item-KNN','EASE-pruned']]
        sizes=' / '.join(f'{int(data.loc[f,"actual_units"]):,}' for f in ['Rules','Item-KNN','EASE-pruned'])
        lines.append(f'| {b:,} | '+' | '.join(numbers)+f' | {sizes} |')
    lines += ['', '![容量曲线](capacity_curves.png)','',
              '关键观察：','',
              '- **120 单元上限：** 规则 29.98%、KNN 31.54%、剪枝 EASE 32.97%。EASE 的领先并非只有保留全部 5,700 个权重时才出现。',
              '- **1,000 单元上限：** 规则 32.46%、KNN 32.85%、剪枝 EASE 34.62%。剪枝 EASE 已保留完整模型的大部分命中能力。',
              '- 规则在 2,000 上限仍选用 1,000 条，在 4,000／5,700 上限选用 P5 的全部 2,048 条。不是所有模型都用满上限。',
              '- Test 曲线不必单调：各点由 Validation 选择。EASE 的 4,000 权重在 Test 略高于完整模型，**不能据此改选最终容量**；Validation 选中的是完整模型。','',
              '## 5. 公平性问题解决到什么程度','',
              '**已补齐的控制：** 不再仅比较 120 条规则与完整矩阵；开放全部合格方向、增加预算、允许多规则累计证据、按推荐指标调参；'
              '并把矩阵缩到相同数值预算，展示多个预定容量点。','',
              '**仍不等价的方面：**','',
              '- 一条 A+B→C 规则有两个前件，一条矩阵系数只连接一个源品类与一个目标；规则条数和权重数不是相同表达能力。详表提供规则 literal 数及二／三品类构成。',
              '- 稀疏 EASE 先拟合完整模型、再剪枝，控制的是保留／部署连接数，不是训练时只能接触 B 个关系或相同计算成本；它也不是重新优化的稀疏回归模型。',
              '- 全局绝对值剪枝可能集中保留部分品类关系，留下无入边目标；详表列出数量。换成按目标平衡剪枝，结果可能不同。',
              '- 规则预算前缀仍按原联合次数→confidence→lift 排列，本轮改变推荐聚合而未穷举所有规则子集优化、可学习加权或更长规则。',
              '- 各家族调参网格大小不同，本轮是明确范围内的方案比较，不是对算法家族的普遍优劣证明。','',
              '## 6. 对项目结论的修订','',
              '> Expanding the qualified rule pool and aggregating rule evidence closed the gap to Item-KNN. '
              'EASE retained a higher Hit@5, including under smaller coefficient budgets. '
              'These are budget-sensitivity results, not evidence that rules and coefficients have equal expressive capacity.','',
              '中文可讲：**规则的旧表现确实被预算和排序限制了。放开后，它与 Item-KNN 相当；EASE 的优势仍然存在，且不完全依赖完整矩阵。** '
              '因此可继续把 EASE 作为当前任务的排序候选，把规则作为带计数证据的业务解释与审计工具；解释性收益仍未经过人工评测。','',
              '## 7. 文件与复现','',
              '- [预先固定方案](../PROTOCOL.md) · [代码](../run.py) · [冻结记录](freeze.json)。',
              '- [613 个 Validation 设置](validation_grid.csv) · [所有 ALL 设置](all_qualified_validation.csv) · [冻结选择](selection.csv)。',
              '- [完整合格规则池](qualified_rule_pool.csv.gz) · [实际容量与结构明细](selected_capacity_details.csv)。',
              '- [最佳方案对比](test/best_comparison.csv) · [容量点结果](test/capacity_metrics.csv) · [配对比较](test/paired_comparisons.csv)。',
              '- [逐订单证据](test/per_order_evidence.csv.gz) · [复算审计](test/audit.json)。',
              '- 新增 4 项测试覆盖符号保留剪枝、累计规则评分、方向／组合区别和选择顺序。',
              '- 原 Popularity 和四套规则的未来指标已精确复现；原 G120 的 Validation 完整推荐序列也核对一致。',
              '- 这是已查看过的历史 Test 补充分析。未使用新 Test 结果扩充网格；不等同于一次新的独立前瞻性验证。','']
    (out/'REPORT_CN.md').write_text('\n'.join(lines),encoding='utf-8')
    print('Wrote report, capacity details, ALL validation table and two PNG/SVG figures.')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True)
    main(p.parse_args().out.resolve())
