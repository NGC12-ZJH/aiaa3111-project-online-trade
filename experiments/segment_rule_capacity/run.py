"""Expanded Shared segment rules; no Test access during selection."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
from pathlib import Path
import time
import numpy as np
import pandas as pd
from numba import njit
from threadpoolctl import threadpool_limits
import baseline_core as core
import capacity_core as cap

HERE = Path(__file__).resolve().parent
SOURCES = ['run.py', 'baseline_core.py', 'capacity_core.py', 'PROTOCOL.md']
MODES = ['local_max', 'global_rescore']


@njit(cache=True, nogil=True)
def nested(rankings, sizes, joints, combination):
    pointers = np.zeros(3, np.int64); contributed = np.zeros(3, np.int64)
    used = np.zeros(len(joints) if not combination else joints.max()+1, np.bool_)
    total = 0
    for a in rankings: total += len(a)
    out = np.empty(total, np.int64); n = 0
    while True:
        owner = -1; deficit = 1e30
        for g in range(3):
            r = rankings[g]
            while pointers[g] < len(r):
                key = joints[r[pointers[g]]] if combination else r[pointers[g]]
                if not used[key]: break
                pointers[g] += 1
            if pointers[g] < len(r):
                value = contributed[g] * sizes.sum() - (n+1) * sizes[g]
                if value < deficit: deficit = value; owner = g
        if owner < 0: break
        rule = rankings[owner][pointers[owner]]
        used[joints[rule] if combination else rule] = True
        out[n] = rule; n += 1; contributed[owner] += 1; pointers[owner] += 1
    return out[:n]


@njit(cache=True, nogil=True)
def rank_targets(scores, visible, target, counts):
    ranks = np.full(len(target), 1000, np.int16)
    maximum = counts.max() + 1
    for i in range(len(target)):
        t = target[i]
        if t < 0 or visible[i,t]: continue
        val = 1 + scores[i,t] if scores[i,t] > 0 else counts[t]/maximum
        rank = 1
        for c in range(len(counts)):
            if visible[i,c]: continue
            s = 1 + scores[i,c] if scores[i,c] > 0 else counts[c]/maximum
            if s > val or (s == val and (counts[c] > counts[t] or (counts[c] == counts[t] and c < t))):
                rank += 1
        ranks[i] = rank
    return ranks


@njit(cache=True, nogil=True)
def evaluate(order, antecedents, consequents, offsets, active, visible, target, counts,
             weights, priorities, budgets):
    # weights[mode, field(conf/excess), rule]; priorities[mode, position].
    scores = np.zeros((2,3,len(target),len(counts)))
    output = np.empty((len(budgets),2,3,len(target)), np.int16)
    checkpoint = 0
    for p in range(len(order)):
        r = order[p]; c = consequents[r]; a = antecedents[r]
        for j in range(offsets[a], offsets[a+1]):
            i = active[j]
            if visible[i,c]: continue
            for mode in range(2):
                scores[mode,0,i,c] = max(scores[mode,0,i,c], priorities[mode,p])
                scores[mode,1,i,c] += weights[mode,0,r]
                scores[mode,2,i,c] += weights[mode,1,r]
        if checkpoint < len(budgets) and p+1 == budgets[checkpoint]:
            for mode in range(2):
                for strategy in range(3):
                    output[checkpoint,mode,strategy] = rank_targets(scores[mode,strategy],visible,target,counts)
            checkpoint += 1
    if len(order) == 0:
        for mode in range(2):
            for strategy in range(3):
                output[0,mode,strategy] = rank_targets(scores[mode,strategy],visible,target,counts)
    return output


def context(repo):
    common, inputs, cats, x, old = core.read_inputs(repo)
    dense = common.module('segment_index', repo/'experiments/validation_budget_redesign/run.py')
    ix, defs = dense.prepare_index(repo, inputs.discovery)
    pos = {c:i for i,c in enumerate(cats)}
    terms = [defs[str(i)] for i in range(len(ix.ids))]
    antkeys = sorted(set(tuple(pos[t] for t in a) for a,c in terms))
    ap = {a:i for i,a in enumerate(antkeys)}
    ants = np.array([ap[tuple(pos[t] for t in a)] for a,c in terms])
    cons = np.array([pos[c[0]] for a,c in terms])
    gc = np.array([m.bit_count() for m in ix.masks])
    j = gc[ix.joint]; cf = j/gc[ix.antecedent]; base = gc[ix.consequent]/inputs.discovery.n
    global_evidence = np.array([cf, np.maximum(cf-base,0), j, cf/base])
    return common, inputs, cats, x, old, ix, defs, antkeys, ants, cons, global_evidence


def trigger_csr(visible, antkeys):
    blocks = [np.flatnonzero(visible[:,a].all(axis=1)).astype(np.int32) for a in antkeys]
    return np.r_[0,np.cumsum([len(b) for b in blocks])], np.concatenate(blocks)


def partitions(repo, common, inputs, out):
    original = common.module('segment_original', repo/'experiments/1123/run.py')
    maps = original.cluster_and_shuffle(repo, common, inputs, out)
    profile, _ = original.profile_features(repo, common, inputs)
    frequency = pd.cut(profile.frequency,[0,1,2,4,9,np.inf],labels=['1','2','3-4','5-9','10+']).astype(str).to_numpy()
    tertiles = pd.qcut(profile.mean_basket_size.rank(method='first'),3,labels=False).astype(str).to_numpy()
    cells = np.array([f'{a}|{b}' for a,b in zip(frequency,tertiles)])
    groups = [np.flatnonzero(cells == s) for s in sorted(set(cells))]
    for variant in original.VARIANTS:
        labels = np.array([maps['GL',variant,''][c] for c in profile.index])
        for seed in original.SEEDS:
            noisy = labels.copy(); rng = np.random.default_rng(seed)
            for ids in groups:
                noisy[ids] = rng.permutation(labels[ids])
                assert sorted(noisy[ids]) == sorted(labels[ids])
            maps['B2',variant,str(seed)] = dict(zip(profile.index,noisy))
    return maps


def build_pool(ix, disc, configs, mapping, glob):
    data = {}; rankings = []; evidence = []
    scopes = [disc.all] if mapping is None else [disc.scope(mapping,str(g)) for g in range(3)]
    sizes = np.array([s.bit_count() for s in scopes]); assert sizes.sum() == disc.n
    for scope,n in zip(scopes,sizes):
        rankings.append({p:np.array(ids,dtype=np.int64) for p,ids,_ in ix.ranks(scope,int(n),configs)})
        counts = np.array([(s & scope).bit_count() for s in ix.masks])
        joint = counts[ix.joint]; ant = counts[ix.antecedent]; base = counts[ix.consequent]/n
        conf = np.divide(joint,ant,out=np.zeros(len(joint),float),where=ant>0)
        lift = np.divide(conf,base,out=np.zeros(len(joint),float),where=base>0)
        evidence.append(np.array([conf,np.maximum(conf-base,0),joint,lift]))
    data['sizes'] = sizes
    for config in configs:
        local = np.zeros_like(glob); chosen = np.full(len(ix.ids),-1)
        for g,ranks in enumerate(rankings):
            ids = ranks[config]; e = evidence[g]
            better = (chosen[ids] < 0) | (e[0,ids] > local[0,ids]) | ((e[0,ids] == local[0,ids]) & ((e[2,ids] > local[2,ids]) | ((e[2,ids] == local[2,ids]) & (e[3,ids] > local[3,ids]))))
            win = ids[better]; local[0,win] = e[0,win]; local[2:,win] = e[2:,win]; chosen[win] = g
            local[1,ids] = np.maximum(local[1,ids],e[1,ids])
            data[f'{config}_g{g}_ids'] = ids
            data[f'{config}_g{g}_evidence'] = e[:,ids]
        data[f'{config}_local'] = local
        for representation in ['combination','direction']:
            if mapping is None:
                order = rankings[0][config]
                if representation == 'combination':
                    _,first = np.unique(ix.joint[order],return_index=True); order=order[np.sort(first)]
            else:
                order = nested(tuple(r[config] for r in rankings),sizes,ix.joint,representation=='combination')
            assert len(set(order)) == len(order)
            data[f'{config}_{representation}'] = order
    return data


def priorities(order, local, glob, ix):
    out=[]
    for e in [local,glob]:
        sort = np.lexsort((ix.id_keys[order],-e[3,order],-e[2,order],-e[0,order]))
        p = np.empty(len(order),float); p[sort]=np.arange(len(order),0,-1); out.append(p)
    return np.array(out)


def scores_of_ranks(r):
    hit = r<=5
    return float(hit.mean()), float(np.where(hit,1/np.log2(r.astype(np.float64)+1),0).mean())


def choose(grid):
    rows=[]
    for mode,block in grid.groupby('mode',sort=False):
        for budget in ['unrestricted',*cap.CAPS]:
            eligible = block if budget == 'unrestricted' else block.loc[block.actual_units.le(budget)]
            assert len(eligible)
            best=eligible.sort_values(['hit_at_5','ndcg_at_5','actual_units','grid_order'],ascending=[False,False,True,True]).iloc[0].to_dict()
            rows.append(dict(best,cap=str(budget)))
    return pd.DataFrame(rows)


def select(repo,out,workers):
    out.mkdir(parents=True,exist_ok=True)
    if (out/'freeze.json').exists(): raise ValueError('Already frozen')
    ctx=context(repo); common,inp,cats,x,old,ix,defs,antkeys,ants,cons,glob=ctx
    maps=partitions(repo,common,inp,out)
    core.write_json(out/'partitions.json',{'|'.join(k):v for k,v in maps.items()})
    baskets=pd.read_csv(inp.local/'validation_baskets.csv',dtype=str,keep_default_na=False)
    period=common.Period(baskets,inp.taxonomy,inp.profile,common.read_json(repo/'configs/experiment.json')['validation'])
    visible,meta,_=core.masked_data(common,repo,period,cats)
    counts=x.sum(axis=0); target=meta.target_index.to_numpy(); offsets,active=trigger_csr(visible,antkeys)
    np.savez_compressed(out/'global_index.npz',global_evidence=glob,ants=ants,cons=cons,joint=ix.joint,rule_ids=ix.ids)
    core.write_json(out/'rule_definitions.json',defs)
    meta.to_csv(out/'validation_orders.csv.gz',index=False)
    # Source identity ensures safe restart of an interrupted selection.
    identity=dict(sources={p:core.sha(HERE/p) for p in SOURCES},inputs=core.fingerprints(repo,inp))
    if (out/'selection_identity.json').exists(): assert json.loads((out/'selection_identity.json').read_text())==identity
    else: core.write_json(out/'selection_identity.json',identity)
    root=out/'systems'; root.mkdir(exist_ok=True)
    def work(item):
        key,mapping=item; name='__'.join(k or 'none' for k in key); dest=root/name; dest.mkdir(exist_ok=True)
        if (dest/'done.json').exists(): return name,'cached'
        started=time.time(); data=build_pool(ix,inp.discovery,inp.configs,mapping,glob)
        np.savez_compressed(dest/'pools.npz',**data)
        rows=[]
        for config in ['P1','P2','P3','P4','P5']:
            local=data[f'{config}_local']; weights=np.array([local[:2],glob[:2]])
            for rep in ['combination','direction']:
                order=data[f'{config}_{rep}']; n=len(order)
                budgets=np.array(sorted(set(b for b in cap.RULE_BUDGETS if b<=n)|{n}),dtype=np.int64)
                pr=priorities(order,local,glob,ix)
                ranks=evaluate(order,ants,cons,offsets,active,visible,target,counts,weights,pr,budgets)
                for bi,b in enumerate(budgets):
                    for mi,mode in enumerate(MODES if mapping is not None else ['global_rescore']):
                        actual_mi=mi if mapping is not None else 1
                        for si,strategy in enumerate(cap.STRATEGIES):
                            h,d=scores_of_ranks(ranks[bi,actual_mi,si])
                            rows.append(dict(config=config,representation=rep,actual_units=int(b),all_qualified=b==n,
                                mode=mode,strategy=strategy,hit_at_5=h,ndcg_at_5=d,
                                combinations=len(np.unique(ix.joint[order[:b]])),pool_size=n,grid_order=len(rows)))
        grid=pd.DataFrame(rows); grid.to_csv(dest/'validation_grid.csv',index=False)
        selected=choose(grid); selected.to_csv(dest/'selection.csv',index=False)
        core.write_json(dest/'done.json',dict(system=key,seconds=time.time()-started,candidates=len(rows),
            hashes={p:core.sha(dest/p) for p in ['pools.npz','validation_grid.csv','selection.csv']}))
        return name,round(time.time()-started,1)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures=[ex.submit(work,item) for item in maps.items()]
        for i,f in enumerate(as_completed(futures),1): print(i,len(maps),*f.result(),flush=True)
    summaries=[]; manifest={}
    for dest in sorted(root.iterdir()):
        done=json.loads((dest/'done.json').read_text()); ctl,variant,seed=done['system']
        frame=pd.read_csv(dest/'selection.csv',dtype={'cap':str}); frame['control']=ctl; frame['variant']=variant;frame['seed']=seed;frame['system']=dest.name
        summaries.append(frame); manifest[dest.name]=done
    pd.concat(summaries).to_csv(out/'selection.csv',index=False)
    core.write_json(out/'freeze.json',dict(created_utc=datetime.now(timezone.utc).isoformat(),**identity,systems=manifest,
        artifacts={p:core.sha(out/p) for p in ['selection.csv','partitions.json','global_index.npz','rule_definitions.json','validation_orders.csv.gz']},selection_used_test=False))


def test(repo,out,workers):
    frozen=json.loads((out/'freeze.json').read_text())
    assert all(core.sha(HERE/p)==h for p,h in frozen['sources'].items())
    assert all(core.sha(out/p)==h for p,h in frozen['artifacts'].items())
    common,inp,cats,x,old,ix,defs,antkeys,ants,cons,glob=context(repo)
    assert core.fingerprints(repo,inp)==frozen['inputs']
    period=common.test_period(inp,old); visible,meta,_=core.masked_data(common,repo,period,cats)
    assert len(meta)==9728
    target=meta.target_index.to_numpy();counts=x.sum(axis=0);offsets,active=trigger_csr(visible,antkeys)
    dest=out/'test';dest.mkdir(exist_ok=True);meta.to_csv(dest/'orders.csv.gz',index=False)
    selected=pd.read_csv(out/'selection.csv',dtype={'cap':str,'seed':str}).fillna({'seed':''})
    def work(item):
        name,block=item; base=out/'systems'/name; targetdir=dest/name; targetdir.mkdir(exist_ok=True)
        if (targetdir/'done.json').exists(): return pd.read_csv(targetdir/'metrics.csv',dtype={'cap':str,'seed':str})
        assert all(core.sha(base/p)==h for p,h in frozen['systems'][name]['hashes'].items())
        data=np.load(base/'pools.npz'); rows=[]; evidence={}; switches=[]
        for (config,rep),small in block.groupby(['config','representation'],sort=False):
            order=data[f'{config}_{rep}']; local=data[f'{config}_local']; weights=np.array([local[:2],glob[:2]])
            budgets=np.array(sorted(small.actual_units.unique()),dtype=np.int64)
            ranks=evaluate(order[:budgets.max()],ants,cons,offsets,active,visible,target,counts,weights,priorities(order,local,glob,ix)[:,:budgets.max()],budgets)
            for r in small.to_dict('records'):
                bi=list(budgets).index(r['actual_units']);mi=MODES.index(r['mode']);si=cap.STRATEGIES.index(r['strategy'])
                rr=ranks[bi,mi,si];h,d=scores_of_ranks(rr); label=r['mode']+'__'+r['cap']
                evidence[label]=rr
                rows.append(dict(r,validation_hit_at_5=r['hit_at_5'],validation_ndcg_at_5=r['ndcg_at_5'],hit_at_5=h,ndcg_at_5=d,hit_orders=int((rr<=5).sum())))
                if r['control']=='GL' and r['variant']!='G':
                    other=ranks[bi,1-mi,si];oh,od=scores_of_ranks(other)
                    switches.append(dict(r,original_hit_at_5=h,original_ndcg_at_5=d,switched_hit_at_5=oh,switched_ndcg_at_5=od))
                    evidence[label+'__switched']=other
        frame=pd.DataFrame(rows);frame.to_csv(targetdir/'metrics.csv',index=False)
        if switches: pd.DataFrame(switches).to_csv(targetdir/'fixed_list_weight_switch.csv',index=False)
        np.savez_compressed(targetdir/'target_ranks.npz',**evidence)
        core.write_json(targetdir/'done.json',dict(freeze=core.sha(out/'freeze.json'),hashes={p.name:core.sha(p) for p in targetdir.iterdir() if p.is_file()}))
        return frame
    tables=[]
    with ThreadPoolExecutor(max_workers=workers) as ex:
        fs=[ex.submit(work,item) for item in selected.groupby('system',sort=False)]
        for i,f in enumerate(as_completed(fs),1):
            result=f.result();tables.append(result);print('Test',i,len(fs),result.system.iloc[0],flush=True)
    pd.concat(tables).to_csv(dest/'capacity_metrics.csv',index=False)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['select','test']);p.add_argument('--repo',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--workers',type=int,default=6)
    a=p.parse_args()
    with threadpool_limits(limits=1): globals()[a.action](a.repo.resolve(),a.out.resolve(),a.workers)
