from pathlib import Path
import re,json,hashlib
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
repo=Path(__file__).resolve().parents[2]
base=repo/'experiments/segment_rule_capacity';source=base/'results';out=base/'report_aligned';out.mkdir(exist_ok=True)
def rename(s):return re.sub(r'\bB2\b','R2',re.sub(r'\bA1\b','R1',s))
for name in ['REPORT_CN.md']:
    text=rename((source/name).read_text(encoding='utf-8'))
    text=text.replace('Discovery 7,521 单','Discovery 7,521 个有 Profile 标签的订单')
    text+='\n## 与当前报告的口径映射\n\nR1 对应历史数据字段 A1，R2 对应 B2。只统一展示名称；冻结 CSV、协议、源码、分卷文件名和哈希不变。本轮全部调优属于历史补充分析，R1 在原主实验中的预先指定地位不代表本轮新网格被预先指定。主实验 P5/120 按可靠覆盖率选择；这里按推荐指标选择，方向规则数不等于主实验的不同组合数。原始工件见 `../results/` 和 README 中的证据附件。\n'
    (out/name).write_text(text,encoding='utf-8')
for name in ['random_comparisons.csv','best_real_libraries.csv','paired_vs_global.csv','fixed_list_weight_switch.csv']:
    f=pd.read_csv(source/name)
    if 'control' in f:f['control']=f.control.replace({'A1':'R1','B2':'R2'})
    f.to_csv(out/name,index=False)
NAMES={'rfm':'RFM','rfm_form':'RFM + Purchase','form':'Purchase','G':'Global'}
t=pd.read_csv(source/'test/capacity_metrics.csv',dtype={'cap':str});real=t.loc[t.control.eq('GL')].copy()
random=pd.read_csv(source/'random_comparisons.csv',dtype={'cap':str})
baseline=pd.read_csv(repo/'experiments/item_knn_ease_capacity/results/test/capacity_metrics.csv',dtype={'cap':str})
code=(base/'report.py').read_text(encoding='utf-8');block=code[code.index('    for mode in ['):code.index('    best=real.loc')]
block='\n'.join(line[4:] for line in block.splitlines())
block=block.replace("label=control+' median'","label={'A1':'R1','B2':'R2'}[control]+' median'")
exec(block)

# Canonical final-report presentation filenames; frozen source files stay untouched.
FINAL_NAMES = {'REPORT_CN.md': 'recommendation_capacity_report.md', 'random_comparisons.csv': 'random_control_comparison.csv', 'best_real_libraries.csv': 'selected_rule_library_metrics.csv', 'paired_vs_global.csv': 'paired_global_comparison.csv', 'fixed_list_weight_switch.csv': 'fixed_library_scoring_comparison.csv', 'alignment.json': 'report_alignment.json', 'capacity_global_rescore.png': 'figure_08_recommendation_capacity_pooled.png', 'capacity_local_max.png': 'figure_11_recommendation_capacity_local_max.png', 'capacity_global_rescore.svg': 'figure_08_recommendation_capacity_pooled.svg', 'capacity_local_max.svg': 'figure_11_recommendation_capacity_local_max.svg'}
for old, new in FINAL_NAMES.items():
    path = out / old
    if path.exists():
        path.replace(out / new)
p = out / "recommendation_capacity_report.md"
s = p.read_text(encoding="utf-8")
for old, new in FINAL_NAMES.items():
    s = s.replace("](" + old + ")", "](" + new + ")")
p.write_text(s, encoding="utf-8")
(out / "REPORT_CN.md").write_text("# Recommendation capacity report\n\n[Canonical report](recommendation_capacity_report.md)\n", encoding="utf-8")
