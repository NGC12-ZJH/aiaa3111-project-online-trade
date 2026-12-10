"""Run an external G/L/A1 replication.

Usage: python run_complete_journey.py transactions.rds products.rda RESULT_DIR
Dependencies: numpy, pandas, scipy, scikit-learn, pyreadr
Download both inputs from bradleyboehmke/completejourney, master/data.
"""

import argparse
import hashlib
import json
from itertools import islice
from pathlib import Path

import numpy as np
import pandas as pd
import pyreadr
from scipy.sparse import csr_matrix, triu
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits


DATES = ('2017-01-01', '2017-04-01', '2017-07-01', '2017-10-01', '2018-01-01')
CONFIGS = ((10, .002, .10, 1.2), (20, .005, .15, 1.2), (20, .005, .20, 1.5))
BUDGETS = tuple(range(10, 121, 10))
SEEDS = range(1000, 1100)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_baskets(lines, products, start, stop):
    date = lines.transaction_timestamp
    raw = lines.loc[date.ge(start) & date.lt(stop)]
    good = raw.loc[raw.quantity.gt(0) & raw.sales_value.gt(0)].copy()
    good['category'] = good.product_id.map(products)
    by_order = good.groupby(['household_id', 'basket_id'], sort=True)
    orders = by_order.agg(date=('transaction_timestamp', 'max'), amount=('sales_value', 'sum'),
                          sku=('product_id', lambda values: tuple(sorted(set(values)))),
                          category=('category', lambda values: tuple(sorted(set(values.dropna())))))
    audit = dict(raw_lines=len(raw), retained_lines=len(good), orders=len(orders),
                 households=orders.index.get_level_values(0).nunique(),
                 uncategorized_lines=int(good.category.isna().sum()))
    return orders.reset_index(), audit


def profile(orders):
    rfm = orders.groupby('household_id').agg(last=('date', 'max'),
                                              frequency=('basket_id', 'size'),
                                              monetary=('amount', 'sum'))
    recency = (pd.Timestamp(DATES[1]) - rfm['last'].dt.normalize()).dt.days
    features = np.column_stack([recency, np.log1p(rfm.frequency), np.log1p(rfm.monetary)])
    scaled = StandardScaler().fit_transform(features)
    with threadpool_limits(limits=1):
        real = KMeans(n_clusters=3, n_init=10, random_state=42).fit_predict(scaled)
    strata = np.digitize(rfm.frequency.to_numpy(), [2, 3, 5, 10])
    layers = [np.flatnonzero(strata == group) for group in range(5)]
    systems = {'L': real}
    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        matched = real.copy()
        for rows in layers:
            matched[rows] = rng.permutation(real[rows])
            assert np.array_equal(np.bincount(matched[rows], minlength=3),
                                  np.bincount(real[rows], minlength=3))
        systems[f'A1_{seed}'] = matched
    return rfm.index, systems, np.bincount(real).tolist()


def baskets_to_matrix(baskets, vocabulary):
    rows, cols = [], []
    for row, basket in enumerate(baskets):
        for item in basket:
            if item in vocabulary:
                rows.append(row)
                cols.append(vocabulary[item])
    return csr_matrix((np.ones(len(cols), dtype=np.int32), (rows, cols)),
                      shape=(len(baskets), len(vocabulary)))


def rank(matrix, labels, cross=None):
    total = matrix.shape[0]
    count = np.asarray(matrix.sum(axis=0)).ravel()
    active = np.flatnonzero(count >= max(CONFIGS[0][0], np.ceil(CONFIGS[0][1] * total)))
    selected = matrix[:, active]
    pairs = triu(selected.T @ selected, k=1, format='coo')
    left, right, joint = active[pairs.row], active[pairs.col], pairs.data
    valid = joint >= CONFIGS[0][0]
    if cross is not None:
        valid &= (cross[left] != '') & (cross[right] != '') & (cross[left] != cross[right])
    left, right, joint = left[valid], right[valid], joint[valid]
    lhs, rhs = np.r_[left, right], np.r_[right, left]
    joint = np.tile(joint, 2)
    confidence = joint / count[lhs]
    lift = confidence * total / count[rhs]
    order = np.lexsort((labels[rhs], labels[lhs], -lift, -confidence, -joint))
    return [list(zip(lhs[keep].tolist(), rhs[keep].tolist())) for minimum, support, conf, min_lift in CONFIGS
            for keep in [order[(joint[order] >= max(minimum, support * total)) &
                               (confidence[order] >= conf) & (lift[order] >= min_lift)]]]


def shared_lists(ranked, sizes):
    chosen, seen = [], set()
    streams = [iter(group) for group in ranked]
    current = [next(stream, None) for stream in streams]
    contributed = [0] * len(streams)
    while any(rule is not None for rule in current) and len(chosen) < max(BUDGETS):
        group = min((i for i, rule in enumerate(current) if rule is not None),
                    key=lambda i: (contributed[i] / sizes[i], i))
        rule = current[group]
        current[group] = next(streams[group], None)
        combination = tuple(sorted(rule))
        if combination not in seen:
            seen.add(combination)
            chosen.append(rule)
            contributed[group] += 1
    return chosen


def item_masks(baskets, vocabulary):
    matrix = baskets_to_matrix(baskets, vocabulary).tocsc()
    bits = bytearray((len(baskets) + 7) // 8)
    masks = []
    for col in range(matrix.shape[1]):
        rows = matrix.indices[matrix.indptr[col]:matrix.indptr[col + 1]]
        for row in rows.tolist():
            bits[row >> 3] |= 1 << (row & 7)
        masks.append(int.from_bytes(bits, 'little'))
        for row in rows.tolist():
            bits[row >> 3] = 0
    return masks


def coverage_grid(roster, masks, n):
    hits = 0
    scores = {}
    for i, (a, b) in enumerate(roster, 1):
        hits |= masks[a] & masks[b]
        if i in BUDGETS:
            scores[i] = hits.bit_count() / n
    return scores


def prepare(level, discovery, validation, customers, groups, products, out):
    column = 'category' if level == 'category' else 'sku'
    labels = np.array(sorted({item for basket in discovery[column] for item in basket}))
    vocabulary = {item: i for i, item in enumerate(labels)}
    cross = None if level != 'sku_cross_category' else products.reindex(labels).fillna('').to_numpy()
    matrix = baskets_to_matrix(discovery[column], vocabulary)
    customer_rows = customers.get_indexer(discovery.household_id)
    assert (customer_rows >= 0).all()
    global_ranks = rank(matrix, labels, cross)
    rosters = {'G': [shared_lists([rules], [len(discovery)]) for rules in global_ranks]}
    for name, group_ids in groups.items():
        matrices = [matrix[group_ids[customer_rows] == i] for i in range(3)]
        local = [rank(subset, labels, cross) for subset in matrices]
        rosters[name] = [shared_lists(list(rules), [sub.shape[0] for sub in matrices])
                         for rules in zip(*local)]
    masks = item_masks(validation[column], vocabulary)
    grid = []
    for i, config in enumerate(CONFIGS):
        limit = min(len(roster[i]) for roster in rosters.values())
        scores = {name: coverage_grid(roster[i][:limit], masks, len(validation))
                  for name, roster in rosters.items()}
        for budget in scores['G']:
            g, l = scores['G'][budget], scores['L'][budget]
            grid.append(dict(config=i, budget=budget, G=g, L=l,
                             A1_median=float(np.median([scores[name][budget] for name in groups if name != 'L'])),
                             objective=50 * (g + l) - .5 * (budget / 10)))
    if not grid:
        raise ValueError(f'{level} has no common budget in Validation')
    chosen = max(grid, key=lambda row: (row['objective'], -row['budget'], -row['config']))
    popular = np.argsort(-np.asarray(matrix.sum(axis=0)).ravel(), kind='stable').tolist()
    frozen = {name: roster[chosen['config']][:chosen['budget']] for name, roster in rosters.items()}
    for roster in frozen.values():
        assert len({tuple(sorted(rule)) for rule in roster}) == chosen['budget']
    disc_masks = item_masks(discovery[column], vocabulary)
    scores = {}
    for rule in {rule for roster in frozen.values() for rule in roster}:
        a, b = rule
        joint = (disc_masks[a] & disc_masks[b]).bit_count()
        confidence = joint / disc_masks[a].bit_count()
        scores[rule] = (confidence, joint, confidence * len(discovery) / disc_masks[b].bit_count())
    payload = dict(level=level, selection=chosen, grid=grid, configs=CONFIGS, budget_grid=BUDGETS,
                   popularity=labels[popular].tolist(),
                   rules={name: [[str(labels[a]), str(labels[b]), *scores[a, b]] for a, b in roster]
                          for name, roster in frozen.items()})
    path = out / f'{level}_freeze.json'
    path.write_text(json.dumps(payload, indent=2), encoding='utf-8')
    print(f'{level} frozen at {chosen}', flush=True)
    return path


def recommendation_tasks(baskets, keys):
    tasks = []
    for i, (basket, key) in enumerate(zip(baskets, keys)):
        if len(basket) >= 2:
            hidden = basket[int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], 'big') % len(basket)]
            tasks.append((i, set(basket) - {hidden}, hidden))
    return tasks


def recommend(tasks, size, rule_rows, popular):
    candidates = {}
    ranked_rules = sorted(rule_rows, key=lambda row: (-row[2], -row[3], -row[4], row[:2]))
    for priority, (a, b, *_) in enumerate(ranked_rules):
        candidates.setdefault(a, []).append((priority, b))
    hits = np.zeros(size, dtype=bool)
    for i, visible, hidden in tasks:
        available = sorted(rule for a in visible for rule in candidates.get(a, ()) if rule[1] not in visible)
        ranked = list(islice(dict.fromkeys(b for _, b in available), 5))
        excluded = visible | set(ranked)
        ranked.extend(islice((b for b in popular if b not in excluded), 5 - len(ranked)))
        hits[i] = hidden in ranked
    return hits


def paired_interval(difference, household):
    aggregate = pd.DataFrame({'delta': difference, 'household': household}).groupby('household').delta.agg(['sum', 'size'])
    values = aggregate.to_numpy()
    rng = np.random.default_rng(3111)
    ratios = []
    for _ in range(20):
        indices = rng.integers(0, len(values), size=(100, len(values)))
        totals = values[indices].sum(axis=1)
        ratios.extend(totals[:, 0] / totals[:, 1])
    return np.quantile(ratios, [.025, .975]).tolist()


def compare(metrics):
    g, l = metrics['G'], metrics['L']
    a1 = np.array([value for name, value in metrics.items() if name.startswith('A1_')])
    return dict(G=g, L=l, A1_median=float(np.median(a1)), L_minus_G=l - g,
                L_minus_A1=float(l - np.median(a1)), A1_ge_L=int((a1 >= l - 1e-12).sum()),
                descriptive_upper_tail=float((1 + (a1 >= l - 1e-12).sum()) / (len(a1) + 1)))


def evaluate(freeze_path, orders, new_orders):
    frozen = json.loads(freeze_path.read_text())
    column = 'category' if frozen['level'] == 'category' else 'sku'
    vocabulary = {item: i for i, item in enumerate(frozen['popularity'])}
    masks = item_masks(orders[column], vocabulary)
    new_masks = item_masks(new_orders[column], vocabulary)
    keys = (orders.household_id + ':' + orders.basket_id).tolist()
    result = {}
    known_hits, rec_hits = {}, {}
    tasks = recommendation_tasks(orders[column], keys)
    eligible = np.array([i for i, _, _ in tasks])
    base = recommend(tasks, len(orders), [], frozen['popularity'])
    for name, rows in frozen['rules'].items():
        mask, new_mask = 0, 0
        rule_stats = []
        for a, b, old_conf, _, _ in rows:
            x, y = vocabulary[a], vocabulary[b]
            joint = masks[x] & masks[y]
            mask |= joint
            new_mask |= new_masks[x] & new_masks[y]
            trigger, consequent = masks[x].bit_count(), masks[y].bit_count()
            if trigger and consequent:
                conf = joint.bit_count() / trigger
                rule_stats.append((conf, conf * len(orders) / consequent, conf - old_conf))
        hits = np.unpackbits(np.frombuffer(mask.to_bytes((len(orders) + 7) // 8, 'little'), dtype=np.uint8),
                             bitorder='little')[:len(orders)].astype(bool)
        predicted = recommend(tasks, len(orders), rows, frozen['popularity'])
        known_hits[name], rec_hits[name] = hits, predicted[eligible]
        macro = pd.Series(hits, index=orders.household_id).groupby(level=0).mean().mean()
        stats = np.mean(rule_stats, axis=0).tolist() if rule_stats else [None] * 3
        result[name] = dict(coverage=float(hits.mean()), macro_coverage=float(macro),
                            hit_at_5=float(predicted[eligible].mean()),
                            estimable_rules=len(rule_stats), mean_confidence=stats[0],
                            mean_lift=stats[1], mean_confidence_change=stats[2],
                            new_coverage=(new_mask.bit_count() / len(new_orders) if len(new_orders) else None))
    comparisons = {metric: compare({name: values[metric] for name, values in result.items()})
                   for metric in ('coverage', 'macro_coverage', 'hit_at_5')}
    for metric, hits, ids in [('coverage', known_hits, orders.household_id),
                               ('hit_at_5', rec_hits, orders.household_id.iloc[eligible])]:
        comparisons[metric]['L_minus_G_95_ci'] = paired_interval(hits['L'].astype(int) - hits['G'], ids.to_numpy())
    comparisons['hit_at_5']['popularity'] = float(base[eligible].mean())
    comparisons['hit_at_5']['eligible_orders'] = len(eligible)
    return dict(freeze_sha256=digest(freeze_path), selection=frozen['selection'],
                comparisons=comparisons, systems=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('transactions', type=Path)
    parser.add_argument('products', type=Path)
    parser.add_argument('result_dir', type=Path)
    args = parser.parse_args()
    out = args.result_dir
    out.mkdir(parents=True, exist_ok=True)
    lines = pyreadr.read_r(str(args.transactions))[None]
    catalog = pyreadr.read_r(str(args.products))['products'].set_index('product_id')
    products = (catalog.department + ' / ' + catalog.product_category).dropna()
    assert products.index.is_unique
    audit = {'dates': DATES, 'input_sha256': {p.name: digest(p) for p in (args.transactions, args.products)},
             'code_sha256': digest(Path(__file__)), 'input_lines': len(lines)}
    orders = []
    for phase, start, stop in zip(('profile', 'discovery', 'validation'), DATES, DATES[1:]):
        batch, audit[phase] = load_baskets(lines, products, start, stop)
        orders.append(batch)
    customers, groups, sizes = profile(orders[0])
    audit['cluster_sizes'] = sizes
    discovery, validation = [x.loc[x.household_id.isin(customers)].reset_index(drop=True) for x in orders[1:]]
    audit['discovery']['profile_orders'] = len(discovery)
    audit['validation']['profile_orders'] = len(validation)
    frozen = [prepare(level, discovery, validation, customers, groups, products, out)
              for level in ('category', 'sku', 'sku_cross_category')]
    test, audit['test'] = load_baskets(lines, products, *DATES[-2:])
    is_known = test.household_id.isin(customers)
    audit['test']['profile_orders'] = int(is_known.sum())
    audit['test']['profile_households'] = int(test.loc[is_known, 'household_id'].nunique())
    results = {path.name.split('_freeze')[0]: evaluate(path, test[is_known], test[~is_known]) for path in frozen}
    (out / 'complete_journey_results.json').write_text(json.dumps(dict(audit=audit, levels=results), indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
