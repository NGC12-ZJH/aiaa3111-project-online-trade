"""Discovery rule expansion and Validation-selected capacity curves."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
import baseline_core as core

HERE = Path(__file__).resolve().parent
CAPS = [20, 50, 100, 120, 200, 300, 500, 1000, 2000, 4000, 5700]
RULE_BUDGETS = [20, 50, 100, 120, 150, 200, 300, 500, 1000, 2000, 4000, 5700, 10000, 20000]
STRATEGIES = ['priority', 'sum_confidence', 'sum_excess']


def prune(b, cap):
    flat = b.ravel()
    ids = np.flatnonzero(flat != 0)
    chosen = ids[np.argsort(-np.abs(flat[ids]), kind='stable')[:cap]]
    out = np.zeros_like(flat); out[chosen] = flat[chosen]
    return out.reshape(b.shape)


def full_pools(common, inp, repo, cats):
    dense = common.module('capacity_index', repo / 'experiments/validation_budget_redesign/run.py')
    ix, defs = dense.prepare_index(repo, inp.discovery)
    counts = np.array([m.bit_count() for m in ix.masks])
    pos = {c: i for i, c in enumerate(cats)}
    rows = []
    for config, ids, _ in ix.ranks(inp.discovery.all, inp.discovery.n, inp.configs):
        for rank, direction in enumerate(ids, 1):
            a, c = defs[str(direction)]; joint = counts[ix.joint[direction]]
            ant = counts[ix.antecedent[direction]]; con = counts[ix.consequent[direction]]
            conf = joint / ant
            rows.append({'config': config, 'source_rank': rank, 'rule_id': ix.ids[direction],
                         'antecedent': ' + '.join(a), 'consequent': c[0],
                         'a': json.dumps([pos[t] for t in a]), 'c': pos[c[0]],
                         'combo': ' + '.join(sorted(a + c)), 'joint_count': joint,
                         'antecedent_count': ant, 'support': joint / inp.discovery.n,
                         'confidence': conf, 'base_rate': con / inp.discovery.n,
                         'lift': conf / (con / inp.discovery.n), 'length': len(a) + 1})
    return pd.DataFrame(rows)


def pool_for(frame, config, representation):
    pool = frame.loc[frame.config.eq(config)].sort_values('source_rank')
    if representation == 'combination':
        pool = pool.drop_duplicates('combo', keep='first')
    return pool.reset_index(drop=True)


def rule_predictions_at_budgets(pool, visible, counts, budgets, wanted_strategies=STRATEGIES):
    """One pass over each full pool; prefix scores for every predeclared budget."""
    n = len(pool)
    priority_order = pool.sort_values(['confidence', 'joint_count', 'lift', 'rule_id'],
                                     ascending=[False, False, False, True]).index.tolist()
    priority = {row: n - rank + 1 for rank, row in enumerate(priority_order)}
    fallback = counts / (counts.max() + 1)
    states = {s: np.zeros_like(visible) for s in wanted_strategies}
    triggers = {}
    for i, row in enumerate(pool.itertuples(index=False), 1):
        ant = tuple(json.loads(row.a)); con = row.c
        if ant not in triggers:
            triggers[ant] = visible[:, ant].all(axis=1)
        mask = triggers[ant] & ~visible[:, con].astype(bool)
        if 'priority' in states:
            states['priority'][mask, con] = np.maximum(states['priority'][mask, con], priority[i - 1])
        if 'sum_confidence' in states:
            states['sum_confidence'][mask, con] += row.confidence
        if 'sum_excess' in states:
            states['sum_excess'][mask, con] += max(0., row.confidence - row.base_rate)
        if i in budgets:
            for strategy, scores in states.items():
                normalized = np.where(scores > 0, 1 + scores, fallback)
                rec = core.rank_scores(normalized, visible, counts)
                yield i, strategy, rec


def evaluate_rules(frame, visible, target, counts, ntrain):
    rows, specs = [], {}
    for config in ['P1', 'P2', 'P3', 'P4', 'P5']:
        for representation in ['combination', 'direction']:
            pool = pool_for(frame, config, representation)
            budgets = sorted(set(b for b in RULE_BUDGETS if b <= len(pool)) | {len(pool)})
            for size, strategy, rec in rule_predictions_at_budgets(pool, visible, counts, budgets):
                name = f'{config}_{representation}_{size}_{strategy}'
                prefix = pool.iloc[:size]
                specs[name] = dict(family='Rules', config=config, representation=representation,
                                   budget=size, strategy=strategy, all_qualified=size == len(pool))
                rows.append(dict(candidate=name, family='Rules', actual_units=size,
                                 literal_count=int(prefix.length.sum()), pair_rules=int(prefix.length.eq(2).sum()),
                                 triple_rules=int(prefix.length.eq(3).sum()), combinations=prefix.combo.nunique(),
                                 all_qualified=size == len(pool), config=config, representation=representation,
                                 strategy=strategy, **core.metrics(rec, target, counts, ntrain)))
            print('Validation rule pool:', config, representation, len(pool), flush=True)
    return rows, specs


def sorted_candidates(grid):
    return grid.sort_values(['hit_at_5', 'ndcg_at_5', 'actual_units', 'grid_order'],
                            ascending=[False, False, True, True])


def select(repo, out):
    if out.exists():
        raise ValueError('Select requires a new output directory')
    out.mkdir(parents=True)
    common, inputs, cats, x, original = core.read_inputs(repo)
    counts = x.sum(axis=0)
    data = pd.read_csv(inputs.local / 'validation_baskets.csv', dtype=str, keep_default_na=False)
    window = common.read_json(repo / 'configs/experiment.json')['validation']
    period = common.Period(data, inputs.taxonomy, inputs.profile, window)
    visible, meta, _ = core.masked_data(common, repo, period, cats)
    target = meta.target_index.to_numpy()
    frame = full_pools(common, inputs, repo, cats)
    frame.to_csv(out / 'qualified_rule_pool.csv.gz', index=False)
    rows, specs = evaluate_rules(frame, visible, target, counts, len(x))
    matrices = {}
    for family in ['Item-KNN', 'EASE-pruned']:
        settings = [(k, s) for k in core.KNN_K for s in core.SHRINK] if family == 'Item-KNN' else core.LAMBDAS
        for h, setting in enumerate(settings):
            full = core.fit_knn(x, *setting) if family == 'Item-KNN' else core.fit_ease(x, setting)
            for cap in CAPS:
                b = prune(full, cap)
                name = f'{family}_{h}_{cap}'
                params = dict(k=setting[0], shrink=setting[1]) if family == 'Item-KNN' else {'lambda': setting}
                specs[name] = dict(family=family, cap=cap, params=params)
                matrices[name] = b
                rec, _ = core.predictions(name, b, visible, counts)
                rows.append(dict(candidate=name, family=family, actual_units=np.count_nonzero(b),
                                 zero_incoming_targets=int((np.count_nonzero(b, axis=0) == 0).sum()),
                                 negative_weights=int((b < 0).sum()),
                                 **core.metrics(rec, target, counts, len(x))))
    grid = pd.DataFrame(rows); grid['grid_order'] = np.arange(len(grid))
    grid.to_csv(out / 'validation_grid.csv', index=False)
    chosen = []
    for family in ['Rules', 'Item-KNN', 'EASE-pruned']:
        group = grid.loc[grid.family.eq(family)]
        for budget in ['unrestricted', *CAPS]:
            eligible = group if budget == 'unrestricted' else group.loc[group.actual_units.le(budget)]
            row = sorted_candidates(eligible).iloc[0]
            chosen.append({'family': family, 'cap': budget, 'candidate': row.candidate,
                           'actual_units': int(row.actual_units), 'validation_hit_at_5': row.hit_at_5,
                           'validation_ndcg_at_5': row.ndcg_at_5})
    selection = pd.DataFrame(chosen); selection.to_csv(out / 'selection.csv', index=False)
    unique = selection.candidate.unique()
    core.write_json(out / 'selected_specs.json', {n: specs[n] for n in unique})
    np.savez(out / 'selected_matrices.npz', **{n: matrices[n] for n in unique if n in matrices})
    # Reproduce the existing G120 on Validation before accessing any new Test data.
    pool = pool_for(frame, 'P5', 'combination')
    rec = next(rule_predictions_at_budgets(pool.iloc[:120], visible, counts, [120], ['priority']))[2]
    original_rules = core.load_rules(common, repo, cats)['Rules-G120']
    np.testing.assert_array_equal(rec, core.predictions('Rules-G120', original_rules, visible, counts)[0])
    artifacts = ['qualified_rule_pool.csv.gz', 'validation_grid.csv', 'selection.csv',
                 'selected_specs.json', 'selected_matrices.npz']
    core.write_json(out / 'freeze.json', dict(created_utc=datetime.now(timezone.utc).isoformat(),
        historical_supplement=True, categories=cats, input_hashes=core.fingerprints(repo, inputs),
        hashes={p: core.sha(out / p) for p in artifacts},
        sources={p: core.sha(HERE / p) for p in ['run.py', 'baseline_core.py', 'PROTOCOL.md']},
        original_G120_validation_predictions_identical=True, selection_used_test=False))
    print(selection.loc[selection.cap.eq('unrestricted')].to_string(index=False), flush=True)


def test(repo, out):
    freeze = json.loads((out / 'freeze.json').read_text(encoding='utf-8'))
    assert all(core.sha(out / p) == h for p, h in freeze['hashes'].items())
    assert all(core.sha(HERE / p) == h for p, h in freeze['sources'].items())
    dest = out / 'test'
    if dest.exists():
        raise ValueError('No Test overwrite permitted')
    dest.mkdir()
    common, inputs, cats, x, original = core.read_inputs(repo)
    assert freeze['input_hashes'] == core.fingerprints(repo, inputs) and freeze['categories'] == cats
    counts = x.sum(axis=0)
    period = common.test_period(inputs, original)
    visible, meta, _ = core.masked_data(common, repo, period, cats)
    assert len(meta) == 9728
    target = meta.target_index.to_numpy()
    frame = pd.read_csv(out / 'qualified_rule_pool.csv.gz', float_precision='round_trip')
    specs = json.loads((out / 'selected_specs.json').read_text(encoding='utf-8'))
    matrices = np.load(out / 'selected_matrices.npz')
    selection = pd.read_csv(out / 'selection.csv', dtype={'cap': str})
    predictions = {}; candidate_metrics = []
    for name, spec in specs.items():
        if spec['family'] == 'Rules':
            pool = pool_for(frame, spec['config'], spec['representation']).iloc[:spec['budget']]
            rec = next(rule_predictions_at_budgets(pool, visible, counts, [len(pool)], [spec['strategy']]))[2]
        else:
            rec = core.predictions(name, matrices[name], visible, counts)[0]
        predictions[name] = rec
        candidate_metrics.append({'candidate': name, **core.metrics(rec, target, counts, len(x))})
    candidate_metrics = pd.DataFrame(candidate_metrics)
    table = selection.merge(candidate_metrics, on='candidate', validate='many_to_one')
    table.to_csv(dest / 'capacity_metrics.csv', index=False)
    all_models = {'Popularity': None, **core.load_rules(common, repo, cats)}
    paths = common.read_csv(repo / 'experiments/1123/results/discovery_paths.csv.gz')
    subset = paths.loc[paths.control.eq('GL') & paths.method.eq('G') & paths.config.eq('P5') & paths.position.le(300)]
    all_models['Rules-G300-old'] = core.rules_model(subset, cats)
    all_models['Item-KNN-original'] = core.fit_knn(x, 40, 0)
    all_models['EASE-dense'] = core.fit_ease(x, 100)
    rows, evidence = [], {}
    for name, model in all_models.items():
        rec = core.predictions(name, model, visible, counts)[0]
        rows.append({'model': name, **core.metrics(rec, target, counts, len(x))})
        evidence[name] = core.per_order(rec, target)
    core.verify_original(common, repo, 'test', rows)
    for row in selection.loc[selection.cap.eq('unrestricted')].itertuples():
        name = row.family + '-best'
        rec = predictions[row.candidate]
        rows.append({'model': name, **core.metrics(rec, target, counts, len(x))})
        evidence[name] = core.per_order(rec, target)
    pd.DataFrame(rows).to_csv(dest / 'best_comparison.csv', index=False)
    names = list(evidence)
    values = np.column_stack([evidence[n][m] for n in names for m in ['hit_at_5', 'ndcg_at_5']])
    draws = core.bootstraps(meta, values)
    pairs = []
    for i, baseline in enumerate(names):
        for j in range(i + 1, len(names)):
            treatment = names[j]
            a = evidence[baseline]['hit_at_5'].astype(bool); b = evidence[treatment]['hit_at_5'].astype(bool)
            for k, metric in enumerate(['hit_at_5', 'ndcg_at_5']):
                delta = 100 * (draws[:, 2*j+k] - draws[:, 2*i+k])
                lo, hi = np.quantile(delta, [.025, .975])
                pairs.append(dict(baseline=baseline, treatment=treatment, metric=metric,
                     delta_pp=100 * (evidence[treatment][metric].mean() - evidence[baseline][metric].mean()),
                     low95_pp=lo, high95_pp=hi, new_hits=int((b & ~a).sum()), lost_hits=int((a & ~b).sum()),
                     common_hits=int((a & b).sum()), neither_hits=int((~a & ~b).sum())))
    pd.DataFrame(pairs).to_csv(dest / 'paired_comparisons.csv', index=False)
    orders = meta.copy()
    for name, facts in evidence.items():
        for metric, val in facts.items():
            orders[name+'__'+metric] = val
    for name, rec in predictions.items():
        facts = core.per_order(rec, target)
        orders[name+'__hit_at_5'] = facts['hit_at_5']; orders[name+'__ndcg_at_5'] = facts['ndcg_at_5']
    orders.to_csv(dest / 'per_order_evidence.csv.gz', index=False)
    core.write_json(dest / 'audit.json', dict(original_models_reproduced=True, orders=len(meta),
        frozen_unique_candidates=len(specs), freeze_sha256=core.sha(out/'freeze.json'),
        outputs={p.name: core.sha(p) for p in dest.iterdir() if p.is_file()}))
    print(pd.DataFrame(rows)[['model','hit_at_5','ndcg_at_5','hit_orders']].to_string(index=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['select','test'])
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        globals()[args.action](args.repo.resolve(), args.out.resolve())
