"""Independent pool, eligibility-union and frozen-choice checks."""
from pathlib import Path
import argparse
import json
import numpy as np
import pandas as pd
import baseline_core as core


def main(out,previous):
    freeze=json.loads((out/'freeze.json').read_text());ix=np.load(out/'global_index.npz')
    joint=ix['joint']; checked=0; candidates=0; empty=[]
    gnew=pd.read_csv(out/'systems/GL__G__none/validation_grid.csv',float_precision='round_trip')
    gold=pd.read_csv(previous/'validation_grid.csv',float_precision='round_trip').query("family=='Rules'")
    z=gnew.merge(gold,on=['config','representation','actual_units','strategy'],suffixes=('_new','_old'),validate='one_to_one')
    assert len(z)==len(gold)==len(gnew)
    for m in ['hit_at_5','ndcg_at_5']:np.testing.assert_allclose(z[m+'_new'],z[m+'_old'],rtol=0,atol=1e-14)
    capacities=[]
    for system_number,(name,manifest) in enumerate(freeze['systems'].items(),1):
        dest=out/'systems'/name;data=np.load(dest/'pools.npz')
        assert all(core.sha(dest/p)==h for p,h in manifest['hashes'].items())
        grid=pd.read_csv(dest/'validation_grid.csv',float_precision='round_trip');chosen=pd.read_csv(dest/'selection.csv',dtype={'cap':str},float_precision='round_trip')
        assert data['sizes'].sum()==7521
        candidates+=len(grid)
        for config in ['P1','P2','P3','P4','P5']:
            union=set(); best_conf=np.zeros(len(joint));best_excess=np.zeros(len(joint))
            for g in range(len(data['sizes'])):
                ids=data[f'{config}_g{g}_ids'];e=data[f'{config}_g{g}_evidence'];union.update(ids)
                best_conf[ids]=np.maximum(best_conf[ids],e[0]);best_excess[ids]=np.maximum(best_excess[ids],e[1])
                if not len(ids):empty.append(dict(system=name,config=config,group=g))
            local=data[f'{config}_local'];np.testing.assert_array_equal(local[0],best_conf);np.testing.assert_array_equal(local[1],best_excess)
            direction=data[f'{config}_direction'];combo=data[f'{config}_combination']
            assert len(direction)==len(set(direction)) and set(direction)==union
            assert len(combo)==len(set(joint[combo])) and set(joint[combo])==set(joint[direction])
            capacities.append(dict(system=name,config=config,directions=len(direction),combinations=len(combo)))
        for r in chosen.itertuples():
            eligible=grid.loc[grid['mode'].eq(r.mode)]
            if r.cap!='unrestricted':eligible=eligible.loc[eligible.actual_units.le(int(r.cap))]
            ordered=sorted(eligible.to_dict('records'),key=lambda v:(-v['hit_at_5'],-v['ndcg_at_5'],v['actual_units'],v['grid_order']))
            assert int(r.grid_order)==ordered[0]['grid_order'],(name,r.mode,r.cap,r.grid_order,ordered[0]['grid_order']);checked+=1
        data.close()
        if system_number % 50 == 0: print('Audited systems:',system_number,flush=True)
    pd.DataFrame(capacities).to_csv(out/'pool_capacities.csv',index=False)
    pd.DataFrame(empty,columns=['system','config','group']).to_csv(out/'empty_groups.csv',index=False)
    result=dict(systems=len(freeze['systems']),validation_candidates=candidates,selections_recomputed=checked,
                global_candidates_reproduced=len(z),full_union_and_dedup_verified=True,local_maxima_verified=True,
                empty_group_configurations=len(empty))
    core.write_json(out/'independent_audit.json',result);print(json.dumps(result,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('results'));p.add_argument('--previous',type=Path,default=Path('../recommendation_capacity_20261209/results'));a=p.parse_args();main(a.out,a.previous)
