"""Run the cross-period structure and Discovery SKU analyses on the original ZIP."""

import argparse
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import triu

from run_complete_journey import baskets_to_matrix
from run_dunnhumby_two_year import (Baskets, DAYS, VARIANTS, SEEDS, SPECS, greedy,
                                    make_orders, measure, profiles, ranked_scopes,
                                    read_inputs, rec_tasks, recommend, restricted, rules_for, save,
                                    scores, shared, shuffle)


def sku_diagnostics(raw, positive, catalog, customers, groups):
    data = raw.loc[positive & raw.DAY.ge(DAYS[1]) & raw.DAY.lt(DAYS[2]) & raw.household_key.isin(customers)]
    baskets = data.groupby(['household_key', 'BASKET_ID']).PRODUCT_ID.agg(lambda x: tuple(set(x)))
    words = pd.Index(sorted(data.PRODUCT_ID.unique()))
    vocabulary = {word: i for i, word in enumerate(words)}
    matrix = baskets_to_matrix(baskets, vocabulary)
    categories = catalog.reindex(words).fillna('').to_numpy()
    group = groups[customers.get_indexer(baskets.index.get_level_values(0))]
    results = {}
    for name, selected in [('G', matrix), *[(str(i), matrix[group == i]) for i in range(3)]]:
        count = np.asarray(selected.sum(axis=0)).ravel()
        minimum = max(20, np.ceil(.01 * selected.shape[0]))
        active = np.flatnonzero(count >= minimum)
        small = selected[:, active]
        pairs = triu(small.T @ small, k=1, format='coo')
        i, j, joint = active[pairs.row], active[pairs.col], pairs.data
        keep = (joint >= minimum) & (joint * selected.shape[0] >= count[i] * count[j])
        i, j, joint = i[keep], j[keep], joint[keep]
        mapped = (categories[i] != '') & (categories[j] != '')
        same = mapped & (categories[i] == categories[j])
        different = mapped & ~same
        directions = (joint >= .2 * count[i]).astype(int) + (joint >= .2 * count[j]).astype(int)
        results[name] = dict(orders=selected.shape[0], sku_rules=int(directions.sum()),
                             sku_same_category=int(directions[same].sum()),
                             sku_cross_category=int(directions[different].sum()),
                             unmapped_rules=int(directions[~mapped].sum()))
    return results


def pair_catalog(disc):
    available = [i for i, mask in enumerate(disc.masks) if mask.bit_count() >= 20]
    return [(a, b) for a, b in combinations(available, 2) if (disc.masks[a] & disc.masks[b]).bit_count() >= 20]


def structure_draws(baskets, pair_masks, labels, strata):
    totals = np.fromiter((p.bit_count() for p in pair_masks), dtype=float)

    def distance(mapping):
        distances = []
        for mask in baskets.scopes(mapping):
            n = mask.bit_count()
            if not 0 < n < baskets.n:
                continue
            in_counts = np.fromiter(((p & mask).bit_count() for p in pair_masks), dtype=float)
            group, other = in_counts / n, (totals - in_counts) / (baskets.n - n)
            distances.append(float(np.abs(group - other).sum() / (group + other).sum()))
        return float(np.mean(distances))

    true = distance(labels)
    draws = [distance(shuffle(labels, strata, seed)) for seed in SEEDS]
    return dict(real=true, median=float(np.median(draws)), at_least=sum(x >= true for x in draws), draws=draws)


def fixed_shared(args, raw, positive, catalog, customers, labels, disc, vocabulary):
    """Repeat the published 1123 settings as a fixed protocol sensitivity."""
    spec = {'P5': SPECS['P5']}
    global_ranks = rules_for(disc, disc.full, spec)['P5']
    rosters = {'G': shared([global_ranks], [disc.n], 120), 'greedy_G': greedy(disc, global_ranks, 120)}
    for variant in VARIANTS:
        ranks, orders = ranked_scopes(disc, labels[variant], spec)
        rosters[variant] = shared([r['P5'] for r in ranks], orders, 120)
    popular = sorted(range(len(vocabulary)), key=lambda i: (-disc.masks[i].bit_count(), i))
    save(args.result / 'fixed_p5_120_freeze.json', {'category_order': list(vocabulary), 'rosters': rosters,
                                                    'popularity': popular, 'spec': spec})
    test, _ = make_orders(raw, positive, catalog, *DAYS[-2:])
    sample = Baskets(test, vocabulary, customers)
    priority = scores(disc, {rule for roster in rosters.values() for rule in roster})
    tasks = rec_tasks(sample, vocabulary, popular)
    values = {}
    for name, roster in rosters.items():
        metrics, _ = measure(sample, [roster], [sample.full])
        values[name] = metrics | recommend(tasks, roster, priority)
    save(args.result / 'fixed_p5_120_test.json', values)


def activity_controls(args, raw, positive, catalog, customers, labels, disc, vocabulary):
    spec = {'P5': SPECS['P5']}
    disc_counts = disc.orders.groupby('customer').size().reindex(customers, fill_value=0)
    strata = {'S': np.zeros(len(customers), dtype=int), 'A2': np.digitize(disc_counts, [1, 2, 3, 5, 10])}
    by_control = {}
    for control, bins in strata.items():
        by_control[control] = []
        for seed in SEEDS:
            mapping = shuffle(labels['rfm'], bins, seed)
            ranks, sizes = ranked_scopes(disc, mapping, spec)
            roster = restricted([r['P5'] for r in ranks], sizes, 100)
            by_control[control].append(roster)
    save(args.result / 'activity_sensitivity_freeze.json', {'protocol': spec, 'budget': 100, 'rosters': by_control})
    data = {}
    for period, days in [('validation', DAYS[2:4]), ('test', DAYS[3:5])]:
        orders, _ = make_orders(raw, positive, catalog, *days)
        orders = orders.loc[orders.customer.isin(customers)].reset_index(drop=True)
        sample = Baskets(orders, vocabulary, customers)
        data[period] = {}
        for control, rosters in by_control.items():
            draws = []
            for seed, roster in zip(SEEDS, rosters):
                if sum(map(len, roster)) != 100:
                    continue
                mapping = shuffle(labels['rfm'], strata[control], seed)
                masks = sample.scopes(mapping)
                covered = sum(sample.coverage(group, mask).bit_count() for group, mask in zip(roster, masks))
                draws.append(covered / sample.n)
            data[period][control] = {'n': len(draws), 'median': float(np.median(draws)), 'draws': draws} if draws else {'n': 0}
        print(period, 'S/A2 sensitivity completed', flush=True)
    save(args.result / 'activity_sensitivity.json', data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('result', type=Path)
    parser.add_argument('--sku-only', action='store_true')
    parser.add_argument('--fixed-shared', action='store_true')
    parser.add_argument('--activity-controls', action='store_true')
    args = parser.parse_args()
    raw, positive, catalog, _ = read_inputs(args.archive)
    profile, _ = make_orders(raw, positive, catalog, *DAYS[:2], forms=True)
    customers, labels, layers, _ = profiles(profile)
    if args.sku_only:
        save(args.result / 'discovery_sku.json', sku_diagnostics(raw, positive, catalog, customers, labels['rfm']))
        return
    if not args.fixed_shared and not (args.result / 'freeze.json').is_file():
        raise RuntimeError('Freeze the external replication before evaluating Test structure')
    def baskets(start, end):
        orders, _ = make_orders(raw, positive, catalog, start, end)
        return orders.loc[orders.customer.isin(customers)].reset_index(drop=True)
    discovery = baskets(*DAYS[1:3])
    vocabulary = {x: i for i, x in enumerate(sorted({x for items in discovery['items'] for x in items}))}
    disc = Baskets(discovery, vocabulary, customers)
    if args.fixed_shared:
        fixed_shared(args, raw, positive, catalog, customers, labels, disc, vocabulary)
        return
    if args.activity_controls:
        activity_controls(args, raw, positive, catalog, customers, labels, disc, vocabulary)
        return
    pairs = pair_catalog(disc)
    data = {'pair_count': len(pairs), 'periods': {}}
    for name, (start, end) in [('validation', DAYS[2:4]), ('test', DAYS[3:5])]:
        sample = Baskets(baskets(start, end), vocabulary, customers)
        masks = [sample.masks[a] & sample.masks[b] for a, b in pairs]
        data['periods'][name] = {v: structure_draws(sample, masks, labels[v], layers['B2']) for v in VARIANTS}
        print(name, 'B2 structure completed', flush=True)
    save(args.result / 'structure.json', data)


if __name__ == '__main__':
    main()
