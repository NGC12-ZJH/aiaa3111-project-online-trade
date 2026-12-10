"""Ta-Feng external evaluation: python run_ta_feng.py ta_feng.csv.zip OUTPUT_DIR."""

import argparse
from itertools import islice
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

import run_dunnhumby_two_year as core


DATES = ('2000-11-01', '2000-12-01', '2001-01-01', '2001-02-01', '2001-03-01')
DAYS = tuple((pd.Timestamp(date) - pd.Timestamp(DATES[0])).days + 1 for date in DATES)
SPEC_NAMES = list(core.SPECS)


def load(zip_path):
    fields = ['TRANSACTION_DT', 'CUSTOMER_ID', 'PRODUCT_ID', 'PRODUCT_SUBCLASS', 'AMOUNT', 'SALES_PRICE']
    with ZipFile(zip_path) as archive:
        csvs = [filename for filename in archive.namelist() if filename.endswith('.csv') and not filename.startswith('__MACOSX/')]
        assert len(csvs) == 1, csvs
        with archive.open(csvs[0]) as stream:
            data = pd.read_csv(stream, usecols=fields, dtype={name: 'str' for name in fields[:4]})
    dates = pd.to_datetime(data.TRANSACTION_DT, format='%m/%d/%Y')
    data['day'] = (dates - pd.Timestamp(DATES[0])).dt.days + 1
    assert data.day.min() == DAYS[0] and data.day.max() + 1 == DAYS[-1]
    code = data.PRODUCT_SUBCLASS.str.strip().str.zfill(6)
    data['subclass'] = code.where(code.str.fullmatch(r'\d{6}', na=False))
    data['prefix4'] = data.subclass.str[:4]
    valid = data.CUSTOMER_ID.notna() & data.PRODUCT_ID.notna() & data.AMOUNT.gt(0) & data.SALES_PRICE.gt(0)
    audit = dict(raw_lines=len(data), eligible_lines=int(valid.sum()), households=int(data.CUSTOMER_ID.nunique()),
                 taxonomy={level: int(data[level].nunique()) for level in ('subclass', 'prefix4')})
    return data.loc[valid].copy(), audit


def orders(data, i, level):
    batch = data.loc[data.day.ge(DAYS[i]) & data.day.lt(DAYS[i + 1])].copy()
    batch['customer'] = batch.CUSTOMER_ID
    batch['basket'] = batch.day.astype(str)
    group = batch.groupby(['customer', 'basket'], sort=True)
    result = group.agg(day=('day', 'first'), amount=('SALES_PRICE', 'sum'), units=('AMOUNT', 'sum'),
                       skus=('PRODUCT_ID', 'nunique'),
                       items=(level, lambda values: tuple(sorted(set(values.dropna())))))
    if i == 0:
        batch['price'] = batch.SALES_PRICE / batch.AMOUNT
        low, high = batch.price.quantile([.33, .67])
        batch['low'] = batch.AMOUNT.where(batch.price.le(low), 0)
        batch['high'] = batch.AMOUNT.where(batch.price.ge(high), 0)
        result['concentration'] = batch.groupby(['customer', 'basket', 'PRODUCT_ID']).AMOUNT.sum().groupby(level=[0, 1]).max() / result.units
        result['price'] = group.price.median()
        result['low'] = group.low.sum() / result.units
        result['high'] = group.high.sum() / result.units
    return result.reset_index()


def summary(baskets, cohort):
    known = baskets.loc[baskets.customer.isin(cohort)]
    return dict(orders=len(baskets), customers=int(baskets.customer.nunique()),
                known_orders=len(known), known_customers=int(known.customer.nunique()),
                multi_category_orders=int(baskets['items'].map(len).ge(2).sum()),
                known_multi_category_orders=int(known['items'].map(len).ge(2).sum()))


def run_recommend(tasks, roster, priorities):
    singles, doubles = {}, {}
    for rule in roster:
        lhs, rhs = rule
        if rule not in priorities:
            continue
        if len(lhs) == 1:
            singles.setdefault(lhs[0], []).append((priorities[rule], rhs))
        else:
            doubles.setdefault(lhs[0], []).append((lhs[1], priorities[rule], rhs))
    hit = np.zeros(len(tasks), dtype=np.int8)
    dcg = 0.
    for i, (_, visible, hidden, fallback) in enumerate(tasks):
        matches = [entry for a in visible for entry in singles.get(a, ()) if entry[1] not in visible]
        matches.extend((key, c) for a in visible for b, key, c in doubles.get(a, ()) if b in visible and c not in visible)
        ranked = list(islice(dict.fromkeys(c for _, c in sorted(matches)), 5))
        ranked.extend(islice((x for x in fallback if x not in ranked), 5 - len(ranked)))
        if hidden in ranked:
            hit[i] = 1
            dcg += 1 / np.log2(ranked.index(hidden) + 2)
    return dict(hit_at_5=float(hit.mean()), hit_orders=int(hit.sum()), ndcg_at_5=float(dcg / len(tasks))), hit


def experiment(data, level, out, cohort, form_labels, strata):
    discovery = orders(data, 1, level)
    validation = orders(data, 2, level)
    d = discovery.loc[discovery.customer.isin(cohort)].reset_index(drop=True)
    v = validation.loc[validation.customer.isin(cohort)].reset_index(drop=True)
    vocabulary = {item: i for i, item in enumerate(sorted({x for basket in d['items'] for x in basket}))}
    disc, val = (core.Baskets(x, vocabulary, cohort) for x in (d, v))
    specs = core.SPECS
    options = core.rules_for(disc, disc.full, specs)

    def local(mapping):
        ranks, sizes = core.ranked_scopes(disc, mapping, specs)
        return {p: core.shared([rank[p] for rank in ranks], sizes, 120) for p in specs}

    paths = {'G': {p: core.shared([rank], [disc.n], 120) for p, rank in options.items()}, 'Purchase': local(form_labels)}
    controls = {k: [local(core.shuffle(form_labels, strata[k], seed)) for seed in core.SEEDS] for k in ('A1', 'B2')}
    capacities = {p: {**{k: len(x[p]) for k, x in paths.items()},
                       **{k: min(len(x[p]) for x in family) for k, family in controls.items()}} for p in specs}
    print(level, 'Discovery common capacities (capped at 120)', capacities, flush=True)
    grid = []
    for p in specs:
        common = min(capacities[p].values())
        for budget in range(10, common + 1, 10):
            g = val.coverage(paths['G'][p][:budget]).bit_count() / val.n
            l = val.coverage(paths['Purchase'][p][:budget]).bit_count() / val.n
            grid.append(dict(config=p, budget=budget, G=g, Purchase=l, score=50 * (g + l) - .5 * (budget / 10)))
    setups = []
    p5_common = min(capacities['P5'].values())
    if p5_common == 120:
        setups.append({'purpose': 'fixed_original', 'config': 'P5', 'budget': 120})
    elif p5_common:
        setups.append({'purpose': 'p5_capacity_sensitivity', 'config': 'P5', 'budget': p5_common})
    same_budget = [row for row in grid if row['budget'] == 120]
    if p5_common < 120 and same_budget:
        best_120 = max(same_budget, key=lambda row: (row['score'], -SPEC_NAMES.index(row['config'])))
        setups.append(dict(purpose='original_budget_validation_threshold', **best_120))
    if grid:
        best = max(grid, key=lambda row: (row['score'], -row['budget'], -SPEC_NAMES.index(row['config'])))
        if not any((setup['config'], setup['budget']) == (best['config'], best['budget']) for setup in setups):
            setups.append(dict(purpose='validation_selected', **best))
    elif max(min(c.values()) for c in capacities.values()) > 0:
        p = max(specs, key=lambda key: min(capacities[key].values()))
        budget = min(capacities[p].values())
        if not any((setup['config'], setup['budget']) == (p, budget) for setup in setups):
            setups.append(dict(purpose='below_original_grid', config=p, budget=budget))
    popularity = sorted(range(len(vocabulary)), key=lambda i: (-disc.masks[i].bit_count(), i))
    frozen = []
    for setup in setups:
        p, budget = setup['config'], setup['budget']
        named = dict(G=paths['G'][p][:budget], Purchase=paths['Purchase'][p][:budget],
                     greedy_G=core.greedy(disc, options[p], budget))
        random = {k: [x[p][:budget] for x in family] for k, family in controls.items()}
        for roster in [*named.values(), *(rows for family in random.values() for rows in family)]:
            assert len(roster) == len({core.combination(rule) for rule in roster}) == budget
        frozen.append(dict(setup=setup, named=named, random=random))
    metadata = {'capacities': capacities, 'validation_grid': grid, 'cutoffs': DATES, 'category_level': level}
    freeze = out / f'{level}_freeze.json'
    core.save(freeze, dict(**metadata, rosters=frozen, category_order=list(vocabulary), popularity=popularity,
                           random_seeds=list(core.SEEDS)))
    test = orders(data, 3, level)
    evaluation = []
    for protocol in frozen:
        named, random = protocol['named'], protocol['random']
        rules = {rule for roster in [*named.values(), *(rows for family in random.values() for rows in family)] for rule in roster}
        priorities = core.scores(disc, rules)
        periods = {}
        for label, sample in [('all', test), ('profile', test.loc[test.customer.isin(cohort)])]:
            baskets = core.Baskets(sample, vocabulary, cohort)
            tasks = core.rec_tasks(baskets, vocabulary, popularity)
            task_customers = sample.iloc[[row for row, *_ in tasks]].customer.to_numpy()
            metrics, coverage, hits = {}, {}, {}
            for method, roster in {**named, 'popular': []}.items():
                if method != 'popular':
                    result, mask = core.measure(baskets, [roster], [baskets.full])
                    coverage[method] = baskets.hits(mask)
                else:
                    result = {}
                recommendation, hits[method] = run_recommend(tasks, roster, priorities)
                metrics[method] = result | recommendation
            paired = {k: dict(hit_delta=float((hits['Purchase'] - hits[k]).mean()),
                              hit_ci=core.paired_interval(hits['Purchase'] - hits[k], task_customers),
                              coverage_delta=float((coverage['Purchase'].astype(int) - coverage[k]).mean()),
                              coverage_ci=core.paired_interval(coverage['Purchase'].astype(int) - coverage[k], sample.customer.to_numpy()))
                      for k in ('G', 'greedy_G')}
            distributions = {}
            for kind, family in random.items():
                draws = []
                for roster in family:
                    rate = baskets.coverage(roster).bit_count() / baskets.n
                    hit, _ = run_recommend(tasks, roster, priorities)
                    draws.append(dict(coverage=rate, **hit))
                distributions[kind] = {'summary': {k: core.random_summary(metrics['Purchase'], draws, k)
                                                   for k in ('coverage', 'hit_at_5')}, 'draws': draws}
            periods[label] = dict(metrics=metrics, purchase_minus=paired, controls=distributions)
        evaluation.append(dict(setup=protocol['setup'], samples=periods))
    return dict(**metadata, discovery=summary(discovery, cohort), validation=summary(validation, cohort),
                test=summary(test, cohort), freeze_sha256=core.digest(freeze), evaluation=evaluation)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    data, audit = load(args.archive)
    core.DAYS = DAYS
    profile = orders(data, 0, 'subclass')
    cohort, labels, strata, clusters = core.profiles(profile)
    payload = dict(audit=audit, profile=summary(profile, cohort), clustering=clusters,
                   archive_sha256=core.digest(args.archive), adapter_sha256=core.digest(Path(__file__)),
                   core_sha256=core.digest(Path(core.__file__)), levels={})
    print('Profile', payload['profile'], 'taxonomy', audit['taxonomy'], flush=True)
    for level in ('subclass', 'prefix4'):
        payload['levels'][level] = experiment(data, level, args.out, cohort, labels['form'], strata)
        core.save(args.out / 'results.json', payload)
        print(level, 'Test evaluation complete', flush=True)


if __name__ == '__main__':
    main()
