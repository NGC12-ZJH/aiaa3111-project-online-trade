"""Freeze Validation-selected basket baselines, then evaluate the historical Test."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
KNN_K = [5, 10, 20, 40, 75]
SHRINK = [0, 10, 100]
LAMBDAS = [.01, .1, 1, 10, 100, 1000, 10000, 100000]
BUDGETS = [20, 50, 100, 120, 150, 200, 300]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write_json(p, x):
    Path(p).write_text(json.dumps(x, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def matrix(baskets, cats):
    pos = {c: j for j, c in enumerate(cats)}
    x = np.zeros((len(baskets), len(cats)), dtype=np.float64)
    for i, basket in enumerate(baskets):
        for c in basket:
            if c in pos:
                x[i, pos[c]] = 1
    return x


def fit_knn(x, k, shrink):
    gram = x.T @ x
    norm = np.sqrt(np.outer(np.diag(gram), np.diag(gram)))
    sim = np.divide(gram, norm, out=np.zeros_like(gram), where=norm > 0)
    if shrink:
        sim *= gram / (gram + shrink)
    np.fill_diagonal(sim, 0)
    b = np.zeros_like(sim)
    for j in range(len(b)):
        neighbors = np.argsort(-sim[:, j], kind='stable')[:k]
        b[neighbors, j] = sim[neighbors, j]
    return b


def fit_ease(x, lam):
    if lam <= 0:
        raise ValueError('EASE requires positive regularization')
    p = np.linalg.solve(x.T @ x + lam * np.eye(x.shape[1]), np.eye(x.shape[1]))
    b = -p / np.diag(p)[None, :]
    np.fill_diagonal(b, 0)
    return b


def rank_scores(scores, observed, counts):
    # Category columns are lexically sorted. Secondary sort uses Discovery counts.
    priority = np.argsort(-counts, kind='stable')
    s = scores.copy()
    s[observed.astype(bool)] = -np.inf
    order = priority[np.argsort(-s[:, priority], axis=1, kind='stable')[:, :5]]
    valid = np.isfinite(np.take_along_axis(s, order, axis=1))
    return np.where(valid, order, -1)


def rules_model(block, cats):
    pos = {c: i for i, c in enumerate(cats)}
    ordered = block.sort_values(['disc_conf', 'disc_joint', 'disc_lift', 'rule_id'],
                               ascending=[False, False, False, True])
    return [{'a': [pos[c] for c in r.antecedent.split(' + ')], 'c': pos[r.consequent],
             'rule_id': r.rule_id, 'confidence': float(r.disc_conf)} for r in ordered.itertuples()]


def rule_scores(rules, observed, counts):
    scores = np.broadcast_to(counts / (counts.max() + 1), observed.shape).copy()
    triggered = np.zeros(len(observed), dtype=bool)
    for rank, rule in enumerate(rules):
        active = observed[:, rule['a']].all(axis=1) & ~observed[:, rule['c']].astype(bool)
        triggered |= active
        scores[active, rule['c']] = np.maximum(scores[active, rule['c']], len(rules) - rank + 1)
    return scores, triggered


def predictions(name, model, observed, counts):
    if name == 'Popularity':
        scores = np.broadcast_to(counts, observed.shape)
        context = np.zeros(len(observed), dtype=bool)
    elif isinstance(model, list):
        scores, context = rule_scores(model, observed, counts)
    else:
        scores = observed @ model
        context = ((scores > 0) & ~observed.astype(bool)).any(axis=1)
    return rank_scores(scores, observed, counts), context


def masked_data(common, repo, period, cats):
    masked = common.module('original_mask', repo / 'experiments/validation_four_metrics/run.py').MaskedBaskets(period.store, period.ids)
    idx = [bit.bit_length() - 1 for bit, _, _ in masked.examples]
    contexts = [b for _, b, _ in masked.examples]
    pos = {c: i for i, c in enumerate(cats)}
    meta = pd.DataFrame({'basket_id': [period.ids[i] for i in idx],
                         'customer_id': [period.store.customers[i] for i in idx],
                         'target': [c for _, _, c in masked.examples],
                         'visible_size': [len(b) for b in contexts]})
    meta['target_index'] = meta.target.map(pos).fillna(-1).astype(int)
    meta['stratum'] = ['profile' if (1 << i) & period.strata['profile'] else
                       'anonymous' if (1 << i) & period.strata['anonymous'] else 'identified_non_profile' for i in idx]
    return matrix(contexts, cats), meta, contexts


def per_order(rec, target):
    hit = (rec == target[:, None]) & (target[:, None] >= 0)
    return {'hit_at_5': hit.any(axis=1).astype(float),
            'hit_at_1': hit[:, 0].astype(float),
            'ndcg_at_5': (hit / np.log2(np.arange(2, 7))).sum(axis=1),
            'mrr_at_5': (hit / np.arange(1, 6)).sum(axis=1)}


def metrics(rec, target, counts, ntrain):
    m = {k: float(v.mean()) for k, v in per_order(rec, target).items()}
    valid = rec[rec >= 0]
    m.update(orders=len(rec), hit_orders=int(m['hit_at_5'] * len(rec) + .5),
             catalog_coverage=len(np.unique(valid)) / len(counts),
             recommendation_slots=len(valid), five_recommendation_orders=int((rec >= 0).all(axis=1).sum()),
             mean_novelty_bits=float((-np.log2(counts[valid] / ntrain)).mean()))
    return m


def read_inputs(repo):
    sys.path.insert(0, str(repo / 'src'))
    common = module('frozen_shared', repo / 'experiments/shared_full_store/run.py')
    inputs = common.Inputs(repo)
    cats = sorted(inputs.discovery.items)
    x = matrix(inputs.discovery.baskets, cats)
    assert x.shape == (7521, 76)
    spec = common.read_json(repo / 'experiments/1123/results/freeze.json')
    assert spec['selection']['config'] == 'P5' and spec['selection']['budget'] == 120
    return common, inputs, cats, x, spec


def fingerprints(repo, inputs):
    paths = ['experiments/1123/results/freeze.json', 'experiments/1123/results/frozen_rule_lists.csv',
             'experiments/1123/results/discovery_paths.csv.gz',
             'experiments/1123/review_followup/results/validation_rosters.csv',
             'experiments/1123/results/validation_recommendation.csv',
             'experiments/shared_full_store/run.py']
    return {**inputs.hashes(), **{p: sha(repo / p) for p in paths}}


def load_rules(common, repo, cats):
    frame = common.read_csv(repo / 'experiments/1123/results/frozen_rule_lists.csv').query("control == 'GL'")
    result = {}
    for method, name in [('G', 'Rules-G120'), ('rfm', 'Rules-RFM120'),
                         ('rfm_form', 'Rules-RFM-Purchase120'), ('form', 'Rules-Purchase120')]:
        result[name] = rules_model(frame.loc[frame.method.eq(method)], cats)
    greedy = common.read_csv(repo / 'experiments/1123/review_followup/results/validation_rosters.csv')
    result['Rules-Greedy120'] = rules_model(greedy.loc[greedy.control.eq('GL') & greedy.method.eq('G_greedy')], cats)
    assert all(len(m) == 120 for m in result.values())
    return result


def verify_original(common, repo, phase, rows):
    path = 'results/test/recommendation.csv' if phase == 'test' else 'results/validation_recommendation.csv'
    old = common.read_csv(repo / 'experiments/1123' / path).query("sample == 'all' and control in ['GL', 'BASE']")
    names = {'G': 'Rules-G120', 'rfm': 'Rules-RFM120', 'rfm_form': 'Rules-RFM-Purchase120',
             'form': 'Rules-Purchase120', 'popular': 'Popularity'}
    new = pd.DataFrame(rows).set_index('model')
    for row in old.itertuples():
        actual = new.loc[names[row.method]]
        for key in ['hit_at_1', 'hit_at_5', 'ndcg_at_5', 'five_recommendation_orders', 'recommendation_slots']:
            np.testing.assert_allclose(actual[key], getattr(row, key), rtol=1e-12, atol=1e-12)


def select(repo, out):
    if (out / 'freeze.json').exists():
        raise ValueError('Freeze already exists; choose a new output directory')
    out.mkdir(parents=True, exist_ok=True)
    common, inputs, cats, x, spec = read_inputs(repo)
    counts = x.sum(axis=0)
    data = pd.read_csv(inputs.local / 'validation_baskets.csv', dtype=str, keep_default_na=False)
    window = common.read_json(repo / 'configs/experiment.json')['validation']
    period = common.Period(data, inputs.taxonomy, inputs.profile, window)
    visible, meta, _ = masked_data(common, repo, period, cats)
    target = meta.target_index.to_numpy()
    original = {'Popularity': None, **load_rules(common, repo, cats)}
    rows, candidates, models = [], [], {}
    for name, model in original.items():
        rec, _ = predictions(name, model, visible, counts)
        rows.append({'model': name, **metrics(rec, target, counts, len(x))})
    verify_original(common, repo, 'validation', rows)
    paths = common.read_csv(repo / 'experiments/1123/results/discovery_paths.csv.gz')
    paths = paths.loc[paths.control.eq('GL') & paths.method.eq('G')]
    for k in KNN_K:
        for shrink in SHRINK:
            name = f'knn_k{k}_s{shrink}'
            models[name] = fit_knn(x, k, shrink)
            candidates.append((name, 'Item-KNN', {'k': k, 'shrink': shrink}))
    for lam in LAMBDAS:
        name = f'ease_l{lam}'
        models[name] = fit_ease(x, lam)
        candidates.append((name, 'EASE', {'lambda': lam}))
    for config in ['P1', 'P2', 'P3', 'P4', 'P5']:
        for budget in BUDGETS:
            name = f'rules_{config}_{budget}'
            pool = paths.loc[paths.config.eq(config) & paths.position.le(budget)]
            assert len(pool) == budget
            models[name] = rules_model(pool, cats)
            candidates.append((name, 'Rules-G-tuned', {'config': config, 'budget': budget}))
    grid = []
    for i, (name, family, param) in enumerate(candidates):
        rec, _ = predictions(name, models[name], visible, counts)
        grid.append({'candidate': name, 'family': family, 'params': json.dumps(param), 'grid_order': i,
                     **metrics(rec, target, counts, len(x))})
    grid = pd.DataFrame(grid)
    grid.to_csv(out / 'validation_grid.csv', index=False)
    selections = {}
    for family in ['Item-KNN', 'EASE', 'Rules-G-tuned']:
        chosen = grid.loc[grid.family.eq(family)].sort_values(
            ['hit_at_5', 'ndcg_at_5', 'grid_order'], ascending=[False, False, True]).iloc[0]
        selections[family] = {'candidate': chosen.candidate, 'params': json.loads(chosen.params)}
        original[family] = models[chosen.candidate]
        rows.append({'model': family, **{key: chosen[key] for key in metrics(
            predictions(family, original[family], visible, counts)[0], target, counts, len(x))}})
    pd.DataFrame(rows).to_csv(out / 'validation_metrics.csv', index=False)
    write_json(out / 'rules.json', {name: model for name, model in original.items() if isinstance(model, list)})
    np.savez(out / 'models.npz', knn=original['Item-KNN'], ease=original['EASE'], counts=counts)
    write_json(out / 'freeze.json', {'created_utc': datetime.now(timezone.utc).isoformat(),
               'historical_test_supplement': True, 'selection_accessed_test': False,
               'training_baskets': len(x), 'categories': cats, 'validation_orders': len(meta),
               'selected': selections, 'input_hashes': fingerprints(repo, inputs),
               'code_sha256': sha(__file__), 'protocol_sha256': sha(HERE / 'PROTOCOL.md'),
               'artifacts': {p: sha(out / p) for p in ['models.npz', 'rules.json', 'validation_grid.csv', 'validation_metrics.csv']}})
    print('Frozen selections:', json.dumps(selections), flush=True)


def bootstraps(meta, values):
    # All contrasts share exactly the same customer resamples.
    customers = meta.customer_id.to_numpy()
    group_ids = ['c:' + c if c else 'o:' + str(i) for i, c in enumerate(customers)]
    codes, keys = pd.factorize(np.asarray(group_ids), sort=True)
    totals = np.bincount(codes)
    aggregates = np.zeros((len(keys), values.shape[1]))
    np.add.at(aggregates, codes, values)
    known = np.array([k.startswith('c:') for k in keys])
    rng = np.random.default_rng(3111)
    num = np.zeros((2000, values.shape[1])); den = np.zeros(2000)
    for group in [np.flatnonzero(known), np.flatnonzero(~known)]:
        if not len(group):
            continue
        for start in range(0, 2000, 100):
            w = rng.multinomial(len(group), np.full(len(group), 1 / len(group)), size=min(100, 2000 - start))
            num[start:start + len(w)] += w @ aggregates[group]
            den[start:start + len(w)] += w @ totals[group]
    return num / den[:, None]


def test(repo, out):
    freeze = json.loads((out / 'freeze.json').read_text(encoding='utf-8'))
    assert freeze['code_sha256'] == sha(__file__) and freeze['protocol_sha256'] == sha(HERE / 'PROTOCOL.md')
    assert all(sha(out / p) == h for p, h in freeze['artifacts'].items())
    common, inputs, cats, x, spec = read_inputs(repo)
    assert freeze['input_hashes'] == fingerprints(repo, inputs) and cats == freeze['categories']
    dest = out / 'test'
    if dest.exists():
        raise ValueError('Test outputs already exist; no overwrite permitted')
    dest.mkdir()
    arrays = np.load(out / 'models.npz')
    counts = arrays['counts']
    models = {'Popularity': None, **json.loads((out / 'rules.json').read_text(encoding='utf-8')),
              'Item-KNN': arrays['knn'], 'EASE': arrays['ease']}
    period = common.test_period(inputs, spec)
    visible, meta, contexts = masked_data(common, repo, period, cats)
    assert len(meta) == 9728
    target = meta.target_index.to_numpy()
    recs, evidence, rows, stratified, costs = {}, {}, [], [], []
    for name, model in models.items():
        rec, context = predictions(name, model, visible, counts)
        assert all(len(set(r[r >= 0])) == (r >= 0).sum() for r in rec)
        assert not any(visible[i, r[r >= 0]].any() for i, r in enumerate(rec))
        recs[name] = rec; evidence[name] = per_order(rec, target)
        rows.append({'model': name, **metrics(rec, target, counts, len(x)),
                     'context_positive_order_share': float(context.mean())})
        for label, mask in [(v, meta.stratum.eq(v).to_numpy()) for v in meta.stratum.unique()] + [
            ('visible_1', meta.visible_size.eq(1).to_numpy()),
            ('visible_2_4', meta.visible_size.between(2, 4).to_numpy()),
            ('visible_5plus', meta.visible_size.ge(5).to_numpy())]:
            stratified.append({'model': name, 'sample': label, **metrics(rec[mask], target[mask], counts, len(x))})
        times = []
        for _ in range(7):
            t = time.perf_counter(); predictions(name, model, visible, counts); times.append(time.perf_counter() - t)
        training = []
        for _ in range(7):
            t = time.perf_counter()
            if name == 'Item-KNN':
                p = freeze['selected'][name]['params']; fit_knn(x, p['k'], p['shrink'])
            elif name == 'EASE':
                fit_ease(x, freeze['selected'][name]['params']['lambda'])
            elif name == 'Popularity':
                x.sum(axis=0)
            else:
                json.loads(json.dumps(model))  # representation build only; NOT rule mining
            training.append(time.perf_counter() - t)
        costs.append({'model': name, 'fit_or_build_median_s': float(np.median(training)),
                      'fit_scope': 'premined rule representation only' if isinstance(model, list) else 'fit from encoded Discovery',
                      'predict_median_s': float(np.median(times)), 'predict_us_per_order': float(np.median(times) * 1e6 / len(meta)),
                      'serialized_model_bytes': len(json.dumps(model).encode()) if isinstance(model, list) else
                          (counts.nbytes if model is None else model.nbytes),
                      'nonzero_weights': int(np.count_nonzero(model)) if isinstance(model, np.ndarray) else None,
                      'rules': len(model) if isinstance(model, list) else 0})
    verify_original(common, repo, 'test', rows)
    names = list(models)
    vals = np.column_stack([evidence[n][metric] for n in names for metric in ['hit_at_5', 'ndcg_at_5']])
    draws = bootstraps(meta, vals)
    comparisons = []
    for i, left in enumerate(names):
        for j in range(i + 1, len(names)):
            right = names[j]
            left_hit, right_hit = evidence[left]['hit_at_5'].astype(bool), evidence[right]['hit_at_5'].astype(bool)
            for k, metric in enumerate(['hit_at_5', 'ndcg_at_5']):
                delta = draws[:, j * 2 + k] - draws[:, i * 2 + k]
                lo, hi = np.quantile(delta * 100, [.025, .975])
                comparisons.append({'baseline': left, 'treatment': right, 'metric': metric,
                    'delta_pp': 100 * (evidence[right][metric].mean() - evidence[left][metric].mean()),
                    'low95_pp': lo, 'high95_pp': hi, 'new_hits': int((right_hit & ~left_hit).sum()),
                    'lost_hits': int((left_hit & ~right_hit).sum()), 'common_hits': int((left_hit & right_hit).sum()),
                    'neither_hits': int((~left_hit & ~right_hit).sum())})
    pd.DataFrame(rows).to_csv(dest / 'metrics.csv', index=False)
    pd.DataFrame(stratified).to_csv(dest / 'strata_metrics.csv', index=False)
    pd.DataFrame(costs).to_csv(dest / 'costs.csv', index=False)
    pd.DataFrame(comparisons).to_csv(dest / 'paired_comparisons.csv', index=False)
    orders = meta.copy()
    orders['visible_categories'] = [' + '.join(sorted(b)) for b in contexts]
    for name in names:
        orders[name + '_recommendations'] = [' | '.join(cats[j] for j in row if j >= 0) for row in recs[name]]
        for metric, value in evidence[name].items():
            orders[name + '_' + metric] = value
    orders.to_csv(dest / 'per_order_predictions.csv.gz', index=False)
    # Deterministic descriptive examples, not selected evidence of general performance.
    cases = []
    for winner, loser in [('EASE', 'Rules-G120'), ('Rules-G120', 'EASE'), ('Item-KNN', 'Rules-G120')]:
        chosen = np.flatnonzero((evidence[winner]['hit_at_5'] == 1) & (evidence[loser]['hit_at_5'] == 0))[:3]
        for i in chosen:
            target_i = int(target[i])
            contributions = sorted([(cats[j], float(visible[i, j] * arrays['ease'][j, target_i]))
                                    for j in np.flatnonzero(visible[i])], key=lambda v: -abs(v[1])) if target_i >= 0 else []
            cases.append({'basket_id': meta.iloc[i].basket_id, 'winner': winner, 'loser': loser,
                          'target': meta.iloc[i].target, 'visible': sorted(contexts[i]),
                          'ease_target_contributions': contributions,
                          'matching_G_rules': [r for r in models['Rules-G120'] if all(visible[i, a] for a in r['a']) and not visible[i, r['c']]],
                          'recommendations': {n: [cats[j] for j in recs[n][i] if j >= 0] for n in ['Rules-G120', 'Item-KNN', 'EASE']}})
    write_json(dest / 'examples.json', cases)
    write_json(dest / 'audit.json', {'original_popularity_and_four_rule_models_reproduced': True,
               'maskable_orders': len(meta), 'unknown_target_orders': int((target < 0).sum()),
               'freeze_sha256': sha(out / 'freeze.json'), 'bootstrap_repeats': 2000,
               'bootstrap_unit': 'identified customer; anonymous order separately',
               'output_hashes': {p.name: sha(p) for p in dest.iterdir() if p.is_file()}})
    print(pd.DataFrame(rows)[['model', 'hit_at_5', 'ndcg_at_5', 'hit_orders']].to_string(index=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['select', 'test'])
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--out', type=Path, default=HERE / 'results')
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        globals()[args.action](args.repo.resolve(), args.out.resolve())
