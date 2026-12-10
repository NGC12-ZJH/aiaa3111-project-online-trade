"""Summarize frozen Test results; never choose configurations from Test."""
from pathlib import Path
import argparse
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import baseline_core as core

NAMES={'rfm':'RFM','rfm_form':'RFM + Purchase','form':'Purchase','G':'Global'}

def md(frame):
    return '| '+' | '.join(map(str,frame.columns))+' |\n| '+' | '.join(['---']*len(frame.columns))+' |\n'+''.join('| '+' | '.join(map(str,row))+' |\n' for row in frame.itertuples(index=False,name=None))


def main(out,previous):
    t=pd.read_csv(out/'test/capacity_metrics.csv',dtype={'cap':str,'seed':str})
    assert len(t.system.unique())==604
    assert set(t.control)=={'GL','A1','B2'}
    selections=pd.read_csv(out/'selection.csv',dtype={'cap':str,'seed':str})
    merged=t.merge(selections,on=['system','mode','cap'],suffixes=('','_frozen'),validate='one_to_one')
    assert (merged.actual_units==merged.actual_units_frozen).all()
    checked_orders=0
    for name,block in t.groupby('system',sort=False):
        ranks=np.load(out/'test'/name/'target_ranks.npz')
        for r in block.itertuples():
            rr=ranks[r.mode+'__'+r.cap]
            assert len(rr)==9728
            hit=rr<=5;ndcg=np.where(hit,1/np.log2(rr.astype(np.float64)+1),0)
            assert abs(hit.mean()-r.hit_at_5)<1e-14 and abs(ndcg.mean()-r.ndcg_at_5)<1e-14
            assert int(hit.sum())==r.hit_orders
            checked_orders+=1
        ranks.close()
    rand=[]
    for (variant,mode,budget),block in t.loc[t.variant.ne('G')].groupby(['variant','mode','cap']):
        real=block.loc[block.control.eq('GL')].iloc[0]
        for control in ['A1','B2']:
            random=block.loc[block.control.eq(control)]; assert len(random)==100
            for metric in ['hit_at_5','ndcg_at_5']:
                v=random[metric].to_numpy(); value=real[metric];ge=int((v>=value-1e-15).sum())
                rand.append(dict(variant=variant,mode=mode,cap=budget,control=control,metric=metric,real=value,
                    median=np.median(v),p025=np.quantile(v,.025),p975=np.quantile(v,.975),minimum=v.min(),maximum=v.max(),
                    random_ge_real=ge,seed_count=len(v),descriptive_upper_tail=(1+ge)/(len(v)+1)))
    random=pd.DataFrame(rand); random.to_csv(out/'random_comparisons.csv',index=False)
    real=t.loc[t.control.eq('GL')].copy()
    meta=pd.read_csv(out/'test/orders.csv.gz',dtype=str,keep_default_na=False)
    old_orders=pd.read_csv(previous/'test/per_order_evidence.csv.gz',usecols=['basket_id','target'],dtype=str,keep_default_na=False)
    np.testing.assert_array_equal(meta[['basket_id','target']].to_numpy(),old_orders[['basket_id','target']].to_numpy())
    evidence=[];labels=[]; store={}
    for r in real.itertuples():
        key=(r.variant,r.mode,r.cap)
        rank=np.load(out/'test'/r.system/'target_ranks.npz')[r.mode+'__'+r.cap]
        hit=(rank<=5).astype(float);ndcg=np.where(rank<=5,1/np.log2(rank.astype(np.float64)+1),0)
        assert abs(hit.mean()-r.hit_at_5)<1e-12 and abs(ndcg.mean()-r.ndcg_at_5)<1e-12
        store[key]=(hit,ndcg);labels.extend([(key,'hit_at_5'),(key,'ndcg_at_5')]);evidence.extend([hit,ndcg])
    draws=core.bootstraps(meta,np.column_stack(evidence));positions={key:i for i,key in enumerate(labels)}
    pairs=[]
    for (variant,mode,budget),values in store.items():
        if variant=='G':continue
        gkey=('G','global_rescore',budget);baseline=store[gkey]
        for j,metric in enumerate(['hit_at_5','ndcg_at_5']):
            d=100*(draws[:,positions[((variant,mode,budget),metric)]]-draws[:,positions[(gkey,metric)]])
            lo,hi=np.quantile(d,[.025,.975]);a=baseline[0].astype(bool);b=values[0].astype(bool)
            pairs.append(dict(variant=variant,mode=mode,cap=budget,metric=metric,delta_pp=100*(values[j].mean()-baseline[j].mean()),
                low95_pp=lo,high95_pp=hi,new_hits=int((b&~a).sum()),lost_hits=int((a&~b).sum()),common_hits=int((a&b).sum()),neither=int((~a&~b).sum())))
    paired=pd.DataFrame(pairs);paired.to_csv(out/'paired_vs_global.csv',index=False)
    switches=pd.concat([pd.read_csv(p,dtype={'cap':str}) for p in (out/'test').glob('GL__*/fixed_list_weight_switch.csv')])
    switches.to_csv(out/'fixed_list_weight_switch.csv',index=False)
    baseline=pd.read_csv(previous/'test/capacity_metrics.csv',dtype={'cap':str})
    old_g=baseline.loc[baseline.family.eq('Rules')]
    new_g=real.loc[real.variant.eq('G')].merge(old_g,on='cap',suffixes=('','_old'),validate='one_to_one')
    np.testing.assert_allclose(new_g.hit_at_5,new_g.hit_at_5_old,atol=1e-14)
    np.testing.assert_allclose(new_g.ndcg_at_5,new_g.ndcg_at_5_old,atol=1e-14)
    for mode in ['local_max','global_rescore']:
        fig,axes=plt.subplots(1,3,figsize=(15,4.6),sharey=True)
        for ax,variant in zip(axes,['rfm','rfm_form','form']):
            s=real.loc[(real.variant.eq(variant))&real['mode'].eq(mode)&real.cap.ne('unrestricted')].copy();s['B']=s.cap.astype(int);s=s.sort_values('B')
            ax.plot(s.B,100*s.hit_at_5,'o-',color='#254e81',label=NAMES[variant],lw=2)
            g=real.loc[real.variant.eq('G')&real.cap.ne('unrestricted')].copy();g['B']=g.cap.astype(int);g=g.sort_values('B')
            ax.plot(g.B,100*g.hit_at_5,'s-',color='#333333',label='Global rules',lw=1.7)
            for control,color in [('A1','#75a8d1'),('B2','#c5a46b')]:
                s=random.loc[random.variant.eq(variant)&random['mode'].eq(mode)&random.control.eq(control)&random.metric.eq('hit_at_5')&random.cap.ne('unrestricted')].copy();s['B']=s.cap.astype(int);s=s.sort_values('B')
                ax.plot(s.B,100*s['median'],color=color,label=control+' median');ax.fill_between(s.B,100*s.p025,100*s.p975,color=color,alpha=.18)
            for family,color,style in [('Item-KNN','#49835b','--'),('EASE-pruned','#a24949','-.')]:
                s=baseline.loc[baseline.family.eq(family)&baseline.cap.ne('unrestricted')].copy();s['B']=s.cap.astype(int);s=s.sort_values('B')
                ax.plot(s.B,100*s.hit_at_5,style,color=color,label=family)
            ax.set_xscale('log');ax.set_title(NAMES[variant]);ax.set_xlabel('Maximum retained rules / connections');ax.grid(alpha=.2)
        axes[0].set_ylabel('Test Hit@5 (%)');axes[-1].legend(fontsize=8,loc='lower right')
        fig.suptitle('Validation-selected capacity curves | '+mode)
        fig.text(.5,.01,'Bands: 2.5–97.5 percentiles across 100 seeds (not confidence intervals). Rule and connection counts are not equivalent capacity.',ha='center',fontsize=9)
        fig.tight_layout(rect=[0,.05,1,.95]);fig.savefig(out/f'capacity_{mode}.png',dpi=200);fig.savefig(out/f'capacity_{mode}.svg');plt.close(fig)
    best=real.loc[real.cap.eq('unrestricted')].copy();best.to_csv(out/'best_real_libraries.csv',index=False)
    display=best[['variant','mode','config','representation','strategy','actual_units','validation_hit_at_5','hit_at_5','ndcg_at_5']].copy()
    display['variant']=display.variant.map(NAMES)
    for c in ['validation_hit_at_5','hit_at_5']:display[c]=display[c].map(lambda v:f'{100*v:.3f}%')
    display['ndcg_at_5']=display.ndcg_at_5.map(lambda v:f'{v:.5f}')
    p=paired.loc[paired.cap.eq('unrestricted')&paired.metric.eq('hit_at_5')].copy()
    p['CI']=[f'[{a:.3f}, {b:.3f}]' for a,b in zip(p.low95_pp,p.high95_pp)];p['delta_pp']=p.delta_pp.map(lambda v:f'{v:+.3f}')
    rr=random.loc[random.cap.eq('unrestricted')&random.metric.eq('hit_at_5')].copy()
    for c in ['real','median']:rr[c]=rr[c].map(lambda v:f'{100*v:.3f}%')
    sw=switches.loc[switches.cap.eq('unrestricted'),['variant','mode','actual_units','original_hit_at_5','switched_hit_at_5']].copy()
    sw['delta_pp']=100*(sw.switched_hit_at_5-sw.original_hit_at_5)
    text=['# 分群及随机规则：扩展候选池与容量敏感性分析','',
          '这是既有 Test 上的历史补充分析，不是新的前瞻性留出验证。所有本轮选择均只依据 Validation，冻结后再评价 Test。',
          '','## 主要发现','',
          '1. 放开预算后，三种分群的最优候选均为 P1、方向规则、sum_excess。使用全局证据重评分时，RFM 和 RFM+Purchase 的 Test Hit@5 为 33.141% 和 33.265%，略高于 G 的 32.987%；对应配对差异分别为 +0.154pp [−0.109, 0.436] 和 +0.278pp [−0.010, 0.578]，区间均包含零。不能据此宣称稳定胜过全局。',
          '2. RFM+Purchase 全局重评分对 B2 的结果较突出：仅 2/100 个 B2 种子达到或超过真实分群；但 A1 为 18/100。这个信号依赖控制类型，不能概括为对所有随机控制均有明确优势。',
          '3. 在 Shared 场景保留群内最大分数并非总有利。RFM、RFM+Purchase 的 local_max 最优方案分别为 32.000%、32.340%。固定它们各自的 20,000 条清单，只改成全局权重，分别达到 33.152%、33.388%。这显示评分本身可以改变推荐效果，但这两项是事先约定的换权重诊断，不能看过 Test 后取代原先冻结的最优模型。',
          '4. 小预算下也存在局部积极结果：上限 120 时，RFM+Purchase 的 local_max 选择实际 100 条规则，Hit@5 为 30.510%，比调优 G 高 0.535pp；A1 达到或超过真实的为 0/100，B2 为 22/100。仍须保留对不同控制不一致的结果，且这里是多预算探索中的逐项区间。',
          '5. 之前冻结的 EASE 最优方案仍为 35.125%，高于本轮各真实规则库的 Validation 最优方案；Item-KNN 为 32.926%。容量图也呈现 EASE 的较高命中率，但规则与连接数量不是等价表达容量。',
          '6. 所有推荐使用 Shared 匹配，没有按顾客标签限制规则。即使某个分群规则库更好，也属于规则库构建或评分收益，不能称为按客户群个性化推荐的收益。',
          '','## 统一设置','',
          'Discovery 7,521 单、76 个品类；Validation 7,136 个遮挡任务；Test 9,728 个遮挡任务。全局、三种真实分群以及 A1/B2 每种分群各 100 个种子，共 604 套系统。Shared 匹配，不限制顾客群。',
          '','所有系统均比较 P1–P5、两种去重单位、三种推荐排序、预算梯度及全部合格规则。两个评分口径独立选择并并列报告，未择优隐去其中一个。全局规则原补充实验的各预算指标已精确复现。',
          '','local_max：在该配置下规则合格的群中取最高 confidence；sum_excess 单独取最大的 confidence−群内后件基础率。global_rescore：保持候选及顺序不变，以全体 Discovery 证据评分，不重新按全局阈值删除群体规则。',
          '','## 各自 Validation 最优方案','',md(display),
          '','## 相对同样扩展后的全局规则','',md(p[['variant','mode','delta_pp','CI','new_hits','lost_hits']]),
          '','区间来自 2,000 次按客户配对重采样（匿名订单单独处理），为逐项 95% 区间，未做多重比较调整。',
          '','## 匹配随机组','',md(rr[['variant','mode','control','real','median','random_ge_real']]),
          '','random_ge_real 为 100 个种子中不低于真实分群的个数。每个种子都独立完成同样的 Validation 选择；不能将其当成独立数据集，也不能选 Test 最好的种子。',
          '','## 固定同一清单，只切换权重','',md(sw.round(5)),
          '','这里每行保留原配置、去重单位、预算、规则清单和排序算法，仅切换 local_max/global_rescore 证据；不同于各自重选后的比较。original_hit_at_5 和 switched_hit_at_5 为 0–1 比例，delta_pp 为百分点。不能依据该诊断的 Test 分数事后选择最终模型。',
          '','## 容量曲线','',
          '![Local scores](capacity_local_max.png)','', '![Global rescoring](capacity_global_rescore.png)','',
          '横轴是允许的最大数量，实际数量见明细。每个点为 Validation 预先选定的方案，不是 Test 最优包络。随机带为种子分布分位数，不是置信区间。',
          '','一条二前件规则与一个权重连接的表达能力不等价；剪枝 EASE 仍先完整拟合，不能将相同保留数称为相同训练成本或完全公平。',
          '','## 文件','',
          '- `systems/*/pools.npz`：完整候选及逐群证据；`rule_definitions.json` / `global_index.npz` 对照规则定义。',
          '- `systems/*/validation_grid.csv`：每套系统完整 Validation 网格；`selection.csv`：所有冻结选择。',
          '- `test/capacity_metrics.csv`：Test 所有曲线点；`test/*/target_ranks.npz`：逐订单目标排名。',
          '- `random_comparisons.csv` / `paired_vs_global.csv`：随机分布和配对差异。',
          '- `fixed_list_weight_switch.csv`：固定清单换权重诊断。','']
    (out/'REPORT_CN.md').write_text('\n'.join(text),encoding='utf-8')
    core.write_json(out/'report_audit.json',dict(systems=t.system.nunique(),selections=len(t),original_global_capacity_reproduced=True,
        random_comparisons=len(random),paired_comparisons=len(paired),test_orders=len(meta),per_order_metric_checks=checked_orders))
    print(display.to_string(index=False));print(p[['variant','mode','delta_pp','CI']].to_string(index=False));print(rr[['variant','mode','control','real','median','random_ge_real']].to_string(index=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('results'));p.add_argument('--previous',type=Path,default=Path('../recommendation_capacity_20261209/results'));a=p.parse_args();main(a.out,a.previous)
