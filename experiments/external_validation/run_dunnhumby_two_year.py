"""External replication using the original Dunnhumby ZIP and its integer DAY field.

Usage: python run_dunnhumby_two_year.py INPUT.zip RESULT_DIR
Requires the adjacent run_complete_journey.py and its Python dependencies.
"""

import argparse
from functools import lru_cache
from itertools import combinations, islice
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
from scipy.stats import t
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from run_complete_journey import digest, item_masks, paired_interval, recommendation_tasks


DAYS = (1, 179, 357, 535, 712)
SPECS = {'P1': (.01, .2, 1., 0), 'P2': (.02, .4, 1.3, 0),
         'P3': (.03, .5, 1.5, 0), 'P4': (.02, .4, 1.3, .05), 'P5': (.02, .4, 1.3, .10)}
VARIANTS = ('rfm', 'rfm_form', 'form')
SEEDS = range(1000, 1100)
FORM = ['units', 'skus', 'concentration', 'price', 'low', 'high']


def save(path, payload):
    path.write_text(json.dumps(payload, indent=2, allow_nan=False), encoding='utf-8')


def read_inputs(path):
    with ZipFile(path) as archive:
        def read(name, fields):
            matches = [x for x in archive.namelist() if x.endswith('/' + name)]
            assert len(matches) == 1
            with archive.open(matches[0]) as source:
                return pd.read_csv(source, usecols=fields, encoding='latin1')

        raw = read('transaction_data.csv', ['household_key', 'BASKET_ID', 'DAY', 'PRODUCT_ID', 'QUANTITY', 'SALES_VALUE'])
        catalog = read('product.csv', ['PRODUCT_ID', 'DEPARTMENT', 'COMMODITY_DESC']).set_index('PRODUCT_ID')
    assert catalog.index.is_unique and raw.DAY.min() == 1 and raw.DAY.max() == 711
    assert raw[['household_key', 'BASKET_ID', 'DAY', 'PRODUCT_ID']].notna().all().all()
    valid = raw.QUANTITY.gt(0) & raw.SALES_VALUE.gt(0)
    stats = dict(raw_lines=len(raw), positive_lines=int(valid.sum()), households=int(raw.household_key.nunique()))
    catalog = catalog.loc[catalog.COMMODITY_DESC.notna() & catalog.DEPARTMENT.notna() &
                          ~catalog.COMMODITY_DESC.str.startswith('NO COMMODITY', na=False)]
    return raw, valid, (catalog.DEPARTMENT + ' / ' + catalog.COMMODITY_DESC), stats


def make_orders(lines, valid, categories, start, end, forms=False):
    selected_day = lines.DAY.ge(start) & lines.DAY.lt(end)
    batch = lines.loc[selected_day & valid].rename(columns={'household_key': 'customer', 'BASKET_ID': 'basket'})
    batch['category'] = batch.PRODUCT_ID.map(categories)
    grouped = batch.groupby(['customer', 'basket'], sort=True)
    order = grouped.agg(day=('DAY', 'min'), amount=('SALES_VALUE', 'sum'), units=('QUANTITY', 'sum'),
                        skus=('PRODUCT_ID', 'nunique'),
                        items=('category', lambda s: tuple(sorted(set(s.dropna())))))
    assert grouped.DAY.max().eq(order.day).all()
    if forms:
        batch['price'] = batch.SALES_VALUE / batch.QUANTITY
        low, high = batch.price.quantile([.33, .67])
        batch['low'] = batch.QUANTITY.where(batch.price.le(low), 0)
        batch['high'] = batch.QUANTITY.where(batch.price.ge(high), 0)
        order['concentration'] = batch.groupby(['customer', 'basket', 'PRODUCT_ID']).QUANTITY.sum().groupby(level=[0, 1]).max() / order.units
        order['price'] = grouped.price.median()
        order['low'] = grouped.low.sum() / order.units
        order['high'] = grouped.high.sum() / order.units
    audit = dict(raw_lines=int(selected_day.sum()), positive_lines=len(batch), orders=len(order),
                 customers=int(order.index.get_level_values(0).nunique()),
                 unmapped_lines=int(batch.category.isna().sum()), empty_category_baskets=int(order['items'].map(len).eq(0).sum()))
    return order.reset_index(), audit


def profiles(orders):
    by_customer = orders.groupby('customer')
    rfm = by_customer.agg(recency=('day', lambda x: DAYS[1] - x.max()),
                          frequency=('basket', 'size'), monetary=('amount', 'sum'))
    form = by_customer[FORM].median()
    combined = rfm.join(form)
    for column in ['frequency', 'monetary', 'units', 'skus', 'price']:
        combined[column] = np.log1p(combined[column])
    features = (list(rfm), list(combined), FORM)
    labels, audit = {}, {}
    for variant, columns in zip(VARIANTS, features):
        values = StandardScaler().fit_transform(combined[columns])
        with threadpool_limits(limits=1):
            model = KMeans(n_clusters=3, n_init=10, random_state=42)
            label = model.fit_predict(values)
            rng = np.random.default_rng(42)
            stability = []
            for _ in range(50):
                subset = rng.choice(len(values), size=int(.8 * len(values)), replace=False)
                predicted = model.fit(values[subset]).predict(values)
                stability.append(adjusted_rand_score(label, predicted))
            audit[variant] = dict(sizes=np.bincount(label).tolist(), mean_ARI=float(np.mean(stability)),
                                  silhouette=float(silhouette_score(values, label)))
        labels[variant] = label
    f = np.digitize(rfm.frequency.to_numpy(), [2, 3, 5, 10])
    size_rank = by_customer.skus.mean().rank(method='first').to_numpy() - 1
    b = (size_rank * 3 // len(f)).astype(int)
    return rfm.index, labels, {'S': np.zeros(len(f), dtype=int), 'A1': f, 'B2': f * 3 + b}, audit


def shuffle(labels, strata, seed):
    shuffled = labels.copy()
    rng = np.random.default_rng(seed)
    for group in np.unique(strata):
        indices = np.flatnonzero(strata == group)
        shuffled[indices] = rng.permutation(labels[indices])
        assert np.array_equal(np.bincount(shuffled[indices], minlength=3), np.bincount(labels[indices], minlength=3))
    return shuffled


class Baskets:
    def __init__(self, orders, vocabulary, customers):
        self.orders = orders
        self.n = len(orders)
        self.full = (1 << self.n) - 1
        self.masks = item_masks(orders['items'], vocabulary)
        self.customer = customers.get_indexer(orders.customer)
        self.ids = np.unique(orders.customer, return_inverse=True)[1]
        self.cache = lru_cache(maxsize=12000)(self._quality)

    def scopes(self, labels):
        codes = np.full(self.n, -1, dtype=int)
        known = self.customer >= 0
        codes[known] = labels[self.customer[known]]
        return [int.from_bytes(np.packbits(codes == group, bitorder='little').tobytes(), 'little') for group in range(3)]

    def hits(self, mask):
        return np.unpackbits(np.frombuffer(mask.to_bytes((self.n + 7) // 8, 'little'), dtype=np.uint8),
                             bitorder='little')[:self.n]

    def masks_for(self, rule):
        a, c = rule
        lhs = self.masks[a[0]]
        if len(a) == 2:
            lhs &= self.masks[a[1]]
        return lhs, self.masks[c]

    def coverage(self, roster, scope=None):
        scope = self.full if scope is None else scope
        covered = 0
        for rule in roster:
            a, c = self.masks_for(rule)
            covered |= a & c
        return covered & scope

    def _quality(self, rule, scope):
        a, c = self.masks_for(rule)
        a, c = a & scope, c & scope
        j = a & c
        na, nc, nj, n = a.bit_count(), c.bit_count(), j.bit_count(), scope.bit_count()
        if na < 20 or nj < 10:
            return False, 1., j
        confidence = nj / na
        if confidence - nc / n < .05 or confidence < 1.2 * nc / n:
            return False, 1., j
        singleton = []
        if len(rule[0]) == 2:
            for item in rule[0]:
                mask = self.masks[item] & scope
                joint = mask & c
                if confidence - joint.bit_count() / mask.bit_count() < .05:
                    return False, 1., j
                singleton.append((joint, mask))

        def counts(mask):
            return np.bincount(self.ids, weights=self.hits(mask), minlength=self.ids.max() + 1)

        na_i, nj_i = counts(a), counts(j)
        if np.count_nonzero(na_i) < 10 or np.count_nonzero(nj_i) < 5 or nj_i.max() > .5 * nj:
            return False, 1., j
        ns_i = counts(scope)
        m = np.count_nonzero(ns_i)
        influence = (nj_i - confidence * na_i) / na

        def p_value(x, y, x_i, y_i):
            ratio = x / y
            se = np.sqrt(m / (m - 1) * np.sum((influence - (x_i - ratio * y_i) / y) ** 2))
            return float(t.sf((confidence - ratio) / se, m - 1)) if se else 1.

        p = p_value(nc, n, counts(c), ns_i)
        for joint, mask in singleton:
            p = max(p, p_value(joint.bit_count(), mask.bit_count(), counts(joint), counts(mask)))
        return True, p, j


def rules_for(baskets, scope, specs):
    n = scope.bit_count()
    if not n:
        return {name: [] for name in specs}
    minimum = max(20, np.ceil(n * min(x[0] for x in specs.values())))
    masks = [mask & scope for mask in baskets.masks]
    counts = [mask.bit_count() for mask in masks]
    active = [i for i, count in enumerate(counts) if count >= minimum]
    adjacent = {i: set() for i in active}
    pairs = {}
    candidates = []

    def record(a, c, joint, antecedent, gain):
        confidence = joint / antecedent
        lift = confidence * n / counts[c]
        candidates.append((joint, confidence, lift, (a, c), gain))

    for i, j in combinations(active, 2):
        together = (masks[i] & masks[j]).bit_count()
        if together >= minimum:
            pairs[i, j] = together
            adjacent[i].add(j)
            record((i,), j, together, counts[i], 1.)
            record((j,), i, together, counts[j], 1.)
    for (i, j), ij in pairs.items():
        ab = masks[i] & masks[j]
        for k in adjacent[i] & adjacent[j]:
            joint = (ab & masks[k]).bit_count()
            if joint < minimum:
                continue
            ik, jk = pairs[i, k], pairs[j, k]
            record((i, j), k, joint, ij, joint / ij - max(ik / counts[i], jk / counts[j]))
            record((i, k), j, joint, ik, joint / ik - max(ij / counts[i], jk / counts[k]))
            record((j, k), i, joint, jk, joint / jk - max(ij / counts[j], ik / counts[k]))
    candidates.sort(key=lambda r: (-r[0], -r[1], -r[2], r[3]))
    return {name: [rule for joint, conf, lift, rule, gain in candidates
                   if joint >= support * n and conf >= threshold and lift >= min_lift and (not increment or gain >= increment - 1e-12)]
            for name, (support, threshold, min_lift, increment) in specs.items()}


def combination(rule):
    a, c = rule
    return tuple(sorted((*a, c)))


def restricted(ranks, sizes, budget):
    shares = np.asarray(sizes) * budget / sum(sizes)
    slots = shares.astype(int)
    order = np.argsort(-(shares - slots), kind='stable')
    slots[order[:budget - slots.sum()]] += 1
    return [rules[:n] for rules, n in zip(ranks, slots)]


def shared(ranks, sizes, budget=300):
    streams = [iter(rank) for rank in ranks]
    next_rule = [next(stream, None) for stream in streams]
    contributed = [0] * len(streams)
    chosen, seen = [], set()
    while len(chosen) < budget and any(rule is not None for rule in next_rule):
        group = min((i for i, rule in enumerate(next_rule) if rule is not None),
                    key=lambda i: (contributed[i] / sizes[i], i))
        rule = next_rule[group]
        next_rule[group] = next(streams[group], None)
        key = combination(rule)
        if key not in seen:
            chosen.append(rule)
            seen.add(key)
            contributed[group] += 1
    return chosen


def evaluated_rules(baskets, scopes_and_rules):
    evaluated = {key: baskets.cache(*key) for key in scopes_and_rules}
    keys = sorted(evaluated, key=lambda key: evaluated[key][1])
    m = len(keys)
    harmonic = sum(1 / i for i in range(1, m + 1))
    accepted = set()
    for index in range(m - 1, -1, -1):
        if evaluated[keys[index]][1] <= .05 * (index + 1) / (m * harmonic):
            accepted = {key for key in keys[:index + 1] if evaluated[key][0]}
            break
    return evaluated, accepted


def measure(baskets, rosters, scopes, accepted=None):
    keys = {(rule, scope) for rules, scope in zip(rosters, scopes) for rule in rules}
    if accepted is None:
        _, accepted = evaluated_rules(baskets, keys)
    raw, reliable = 0, 0
    for rules, scope in zip(rosters, scopes):
        raw |= baskets.coverage(rules, scope)
        reliable |= baskets.coverage([rule for rule in rules if (rule, scope) in accepted], scope)
    counts = np.bincount(baskets.ids)
    macro = np.mean(np.bincount(baskets.ids, weights=baskets.hits(raw)) / counts)
    slots = sum(map(len, rosters))
    return (dict(coverage=raw.bit_count() / baskets.n, reliable=reliable.bit_count() / baskets.n,
                 macro_coverage=float(macro), slots=slots, accepted=len(accepted & keys)), raw)


def ranked_scopes(baskets, labels, specs):
    scopes = baskets.scopes(labels)
    return [rules_for(baskets, scope, specs) for scope in scopes], [mask.bit_count() for mask in scopes]


def greedy(baskets, ranks, budget):
    remaining = shared([ranks], [baskets.n], len(ranks))
    masks = [baskets.coverage([rule]) for rule in remaining]
    uncovered = baskets.full
    chosen = []
    for _ in range(min(budget, len(remaining))):
        index = max(range(len(remaining)), key=lambda i: (uncovered & masks[i]).bit_count())
        chosen.append(remaining.pop(index))
        uncovered &= ~masks.pop(index)
    return chosen


def scores(baskets, rules):
    result = {}
    for rule in rules:
        a, c = baskets.masks_for(rule)
        joint = (a & c).bit_count()
        if joint:
            conf = joint / a.bit_count()
            result[rule] = (-conf, -joint, -conf * baskets.n / c.bit_count(), rule)
    return result


def rec_tasks(baskets, vocabulary, popularity):
    orders = baskets.orders
    keys = (orders.customer.astype(str) + ':' + orders.basket.astype(str)).tolist()
    return [(i, {vocabulary[x] for x in visible if x in vocabulary}, vocabulary.get(hidden, -1),
             tuple(islice((x for x in popularity if x not in {vocabulary[y] for y in visible if y in vocabulary}), 5)))
            for i, visible, hidden in recommendation_tasks(orders['items'], keys)]


def recommend(tasks, roster, priority):
    single, double = {}, {}
    for rule in roster:
        if rule not in priority:
            continue
        a, c = rule
        if len(a) == 1:
            single.setdefault(a[0], []).append((priority[rule], c))
        else:
            double.setdefault(a[0], []).append((a[1], priority[rule], c))
    hits, dcg = 0, 0.
    for _, visible, hidden, fallback in tasks:
        matches = [entry for a in visible for entry in single.get(a, ()) if entry[1] not in visible]
        matches.extend((key, c) for a in visible for b, key, c in double.get(a, ()) if b in visible and c not in visible)
        ranked = list(islice(dict.fromkeys(c for _, c in sorted(matches)), 5))
        ranked.extend(islice((x for x in fallback if x not in ranked), 5 - len(ranked)))
        if hidden in ranked:
            hits += 1
            dcg += 1 / np.log2(ranked.index(hidden) + 2)
    return dict(hit_at_5=hits / len(tasks), ndcg_at_5=dcg / len(tasks), hit_orders=hits, eligible_orders=len(tasks))


def random_summary(observed, draws, metric):
    values = [row[metric] for row in draws]
    return dict(real=observed[metric], median=float(np.median(values)), min=min(values), max=max(values),
                at_least=int(sum(v >= observed[metric] - 1e-12 for v in values)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    raw, positive, catalog, audit = read_inputs(args.archive)
    audit.update(boundaries=DAYS, archive_sha256=digest(args.archive), code_sha256=digest(Path(__file__)))
    prepared = []
    for phase, start, end in zip(('profile', 'discovery', 'validation'), DAYS, DAYS[1:]):
        frame, audit[phase] = make_orders(raw, positive, catalog, start, end, forms=phase == 'profile')
        prepared.append(frame)
        print(phase, audit[phase], flush=True)
    customers, true, strata, audit['clustering'] = profiles(prepared[0])
    eligibility = lambda frame: frame.loc[frame.customer.isin(customers)].reset_index(drop=True)
    discovery = eligibility(prepared[1])
    validation = eligibility(prepared[2])
    vocabulary = {item: i for i, item in enumerate(sorted({x for items in discovery['items'] for x in items}))}
    disc = Baskets(discovery, vocabulary, customers)
    val = Baskets(validation, vocabulary, customers)
    popularity = sorted(range(len(vocabulary)), key=lambda i: (-disc.masks[i].bit_count(), i))
    global_ranks = rules_for(disc, disc.full, SPECS)
    ranked = {v: ranked_scopes(disc, true[v], SPECS) for v in VARIANTS}
    d_grid, shared_grid, paths = [], [], {}
    for config, global_rules in global_ranks.items():
        core, sizes = ranked['rfm']
        groups = val.scopes(true['rfm'])
        for budget in (20, 50, 100):
            g = [global_rules[:budget]]
            local = restricted([r[config] for r in core], sizes, budget)
            if len(g[0]) != budget or sum(map(len, local)) != budget:
                continue
            gm, _ = measure(val, g, [val.full])
            lm, _ = measure(val, local, groups)
            d_grid.append(dict(config=config, budget=budget, G=gm, L=lm,
                               score=(gm['coverage'] + lm['coverage'] + gm['reliable'] + lm['reliable']) / 4))
        paths[config] = {'G': shared([global_rules], [disc.n])}
        for v, (ranks, sizes) in ranked.items():
            paths[config][v] = shared([r[config] for r in ranks], sizes)
    if not d_grid:
        raise RuntimeError('No common D budget under original thresholds')
    d_choice = max(d_grid, key=lambda row: (row['score'], -row['budget'], row['config']))
    d_config, d_budget = d_choice['config'], d_choice['budget']
    by_system = {name: evaluated_rules(val, {(rule, val.full) for config in paths.values() for rule in config[name]})[1]
                 for name in ('G', *VARIANTS)}
    for config, systems in paths.items():
        limit = min(map(len, systems.values()))
        for budget in range(10, limit + 1, 10):
            metrics = {name: measure(val, [rules[:budget]], [val.full], by_system[name])[0]
                       for name, rules in systems.items()}
            objective = 50 * (metrics['G']['reliable'] + np.mean([metrics[v]['reliable'] for v in VARIANTS])) - .5 * (budget / 10)
            shared_grid.append(dict(config=config, budget=budget, score=float(objective), systems=metrics))
    choice = max(shared_grid, key=lambda row: (row['score'], -row['budget'], -list(SPECS).index(row['config'])))
    config, budget = choice['config'], choice['budget']
    shared_rosters = {name: rules[:budget] for name, rules in paths[config].items()}
    shared_rosters['greedy_G'] = greedy(disc, global_ranks[config], budget)
    dc = {name: [global_ranks[d_config][:b]] for b in (20, 50, 100) if b <= d_budget for name in [f'G_{b}']}
    core, sizes = ranked['rfm']
    dc.update({f'L_{b}': restricted([r[d_config] for r in core], sizes, b) for b in (20, 50, 100) if b <= d_budget})
    controls = {}
    print('Validation selections:', d_config, d_budget, config, budget, flush=True)
    for v in VARIANTS:
        controls[v] = {}
        for control in ('A1', 'B2'):
            systems = []
            for seed in SEEDS:
                labels = shuffle(true[v], strata[control], seed)
                spec_names = {config, d_config} if v == 'rfm' and control == 'A1' else {config}
                ranks, sizes = ranked_scopes(disc, labels, {p: SPECS[p] for p in spec_names})
                roster = shared([r[config] for r in ranks], sizes, budget)
                local = {str(b): restricted([r[d_config] for r in ranks], sizes, b) for b in (20, 50, 100) if b <= d_budget} if v == 'rfm' and control == 'A1' else {}
                systems.append(dict(seed=seed, shared=roster, local=local))
            controls[v][control] = systems
            print(v, control, '100 rosters prepared', flush=True)
    frozen = dict(day_boundaries=DAYS, protocol=SPECS, category_order=list(vocabulary),
                  d_selection=d_choice, d_grid=d_grid, shared_selection=choice, shared_grid=shared_grid,
                  d_rosters=dc, shared_rosters=shared_rosters, controls=controls, popularity=popularity,
                  label_hashes={name: __import__('hashlib').sha256(labels.tobytes()).hexdigest() for name, labels in true.items()})
    freeze = out / 'freeze.json'
    save(freeze, frozen)
    print('Frozen, evaluating Test', flush=True)
    test, audit['test'] = make_orders(raw, positive, catalog, DAYS[-2], DAYS[-1])
    audit['profile_overlap'] = {phase: {'orders': len(frame), 'customers': int(frame.customer.nunique())}
                                for phase, frame in [('discovery', discovery), ('validation', validation), ('test', eligibility(test))]}
    test_known = Baskets(eligibility(test), vocabulary, customers)
    test_all = Baskets(test, vocabulary, customers)
    test_new = Baskets(test.loc[~test.customer.isin(customers)], vocabulary, customers)
    tasks = rec_tasks(test_all, vocabulary, popularity)
    group_scopes = test_known.scopes(true['rfm'])
    d_results = {}
    for b in (20, 50, 100):
        if f'G_{b}' not in dc:
            continue
        g = dc[f'G_{b}']
        local = dc[f'L_{b}']
        gm, gh = measure(test_known, g, [test_known.full])
        row = {'G': gm, 'new_household_G_coverage': test_new.coverage(g[0]).bit_count() / test_new.n if test_new.n else None}
        for flow in ('restricted', 'shared'):
            rr, ss = (local, group_scopes) if flow == 'restricted' else ([list(dict.fromkeys(r for group in local for r in group))], [test_known.full])
            lm, lh = measure(test_known, rr, ss)
            draws = []
            for member in controls['rfm']['A1']:
                ranks = member['local'][str(b)]
                if sum(map(len, ranks)) != b:
                    continue
                if flow == 'restricted':
                    labels = shuffle(true['rfm'], strata['A1'], member['seed'])
                    draws.append(measure(test_known, ranks, test_known.scopes(labels), set())[0])
                else:
                    draws.append(measure(test_known, [list(dict.fromkeys(r for group in ranks for r in group))], [test_known.full], set())[0])
            diff = test_known.hits(lh).astype(int) - test_known.hits(gh)
            row[flow] = dict(L=lm, A1=random_summary(lm, draws, 'coverage') if draws else None,
                             draws=len(draws), diff_ci=paired_interval(diff, test_known.orders.customer.to_numpy()))
        d_results[str(b)] = row
    results = {}
    all_rules = {rule for roster in shared_rosters.values() for rule in roster}
    all_rules.update(rule for families in controls.values() for family in families.values()
                     for system in family for rule in system['shared'])
    priority = scores(disc, all_rules)
    for name, roster in shared_rosters.items():
        result, _ = measure(test_all, [roster], [test_all.full])
        results[name] = result | recommend(tasks, roster, priority)
    results['popularity'] = recommend(tasks, [], priority)
    random = {}
    for variant, families in controls.items():
        random[variant] = {}
        for control, systems in families.items():
            draws = []
            for system in systems:
                roster = system['shared']
                if len(roster) != budget:
                    continue
                metrics, _ = measure(test_all, [roster], [test_all.full])
                draws.append(metrics | recommend(tasks, roster, priority))
            random[variant][control] = {'draws': draws, 'summaries': {metric: random_summary(results[variant], draws, metric)
                                        for metric in ('coverage', 'reliable', 'hit_at_5')} if draws else {}}
            print(variant, control, 'Test finished', flush=True)
    save(out / 'results.json', dict(audit=audit, freeze_sha256=digest(freeze), d_selection=d_choice,
                                    shared_selection=choice, d_test=d_results, shared_test=results, random_test=random))


if __name__ == '__main__':
    main()
