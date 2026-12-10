"""Decode a frozen selected library into a human-readable CSV.gz."""
from pathlib import Path
import argparse
import json
import numpy as np
import pandas as pd


def export(out,system,mode,budget,destination):
    selected=pd.read_csv(out/'selection.csv',dtype={'cap':str})
    row=selected.loc[selected.system.eq(system)&selected['mode'].eq(mode)&selected.cap.eq(str(budget))].iloc[0]
    ix=np.load(out/'global_index.npz');defs=json.loads((out/'rule_definitions.json').read_text())
    rule_ids=ix['rule_ids']
    data=np.load(out/'systems'/system/'pools.npz');ids=data[f'{row.config}_{row.representation}'][:int(row.actual_units)]
    local=data[f'{row.config}_local'];glob=ix['global_evidence'];rows=[]
    qualified={g:set(data[f'{row.config}_g{g}_ids']) for g in range(len(data['sizes']))}
    for p,r in enumerate(ids,1):
        a,c=defs[str(r)]
        rows.append(dict(position=p,rule_id=rule_ids[r],antecedent=' + '.join(a),consequent=c[0],
            config=row.config,representation=row.representation,mode=mode,strategy=row.strategy,
            qualifying_groups='|'.join(str(g) for g,items in qualified.items() if r in items),
            local_max_confidence=local[0,r],local_max_excess=local[1,r],local_priority_joint=local[2,r],local_priority_lift=local[3,r],
            global_confidence=glob[0,r],global_excess=glob[1,r],global_joint=glob[2,r],global_lift=glob[3,r]))
    destination.parent.mkdir(parents=True,exist_ok=True);pd.DataFrame(rows).to_csv(destination,index=False)
    print(destination,len(rows))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('results'));p.add_argument('--system',required=True);p.add_argument('--mode',choices=['local_max','global_rescore'],required=True);p.add_argument('--cap',default='unrestricted');p.add_argument('--destination',type=Path,required=True);a=p.parse_args();export(a.out,a.system,a.mode,a.cap,a.destination)
