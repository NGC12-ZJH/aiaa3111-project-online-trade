"""Compare a fresh reproduction with the published numeric tables (no new fitting)."""
import argparse
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MAIN_TABLES = ('systems', 'GL_quality', 'coverage_comparisons', 'recommendation',
               'recommendation_comparisons', 'paired_intervals')


def check(work):
    record = json.loads((work / 'run_summary.json').read_text(encoding='utf-8'))
    source, actual = ROOT / 'experiments/1123', work / '1123'
    pairs = []
    if record['mode'] in ('full', 'replay'):
        dest = 'results' if record['mode'] == 'full' else 'results_replay'
        pairs += [(f'results/test/{name}.csv', f'{dest}/test/{name}.csv') for name in MAIN_TABLES]
        if record['mode'] == 'full':
            for name in ('profile_clusters.csv', 'discovery_paths.csv.gz', 'discovery_capacities.csv',
                         'discovery_popularity.csv', 'validation_systems.csv', 'validation_ranking.csv',
                         'validation_A1.csv', 'validation_GL_quality.csv', 'validation_recommendation.csv',
                         'frozen_rule_lists.csv'):
                pairs.append((f'results/{name}', f'results/{name}'))
    elif record['mode'] == 'discovery-review':
        for path in sorted((source / 'review_followup/results').glob('*.csv')):
            pairs.append((f'review_followup/results/{path.name}', f'review_followup/results_replay/{path.name}'))
    else:
        pairs += [('test_utility/results/comparisons.csv', 'test_utility/results_replay/comparisons.csv')]
        for name in ('systems', 'recommendation', 'B2_comparisons', 'greedy_paired', 'GL_quality'):
            pairs.append((f'review_followup/test/results/{name}.csv',
                          f'review_followup/test/results_replay/{name}.csv'))
        for name in ('fig4_values', 'b2_draws'):
            pairs.append((f'review_followup/test_distinct/results/{name}.csv',
                          f'review_followup/test_distinct/results_replay/{name}.csv'))
    checks = []
    for reference, reproduction in pairs:
        expected = pd.read_csv(source / reference, low_memory=False)
        observed = pd.read_csv(actual / reproduction, low_memory=False)
        pd.testing.assert_frame_equal(expected, observed, check_dtype=False,
                                      check_exact=False, rtol=1e-10, atol=1e-12)
        checks.append({'table': reference, 'rows': len(expected), 'columns': len(expected.columns), 'match': True})
        print(f'PASS {reference}: {len(expected):,} rows')
    result = {'mode': record['mode'], 'all_tables_match': True, 'rtol': 1e-10, 'atol': 1e-12,
              'tables': checks, 'note': 'Timestamps and machine paths are not compared; original runner validates input hashes.'}
    (work / 'comparison.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    check(parser.parse_args().work.resolve())
