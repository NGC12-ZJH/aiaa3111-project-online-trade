import sys
from pathlib import Path
import unittest
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run import prune, rule_predictions_at_budgets, sorted_candidates, pool_for
import baseline_core as core


class CapacityTests(unittest.TestCase):
    def test_pruning_keeps_absolute_weights_signs_and_deterministic_ties(self):
        b = np.array([[0., -3, 1], [3, 0, 2], [1, -2, 0]])
        p = prune(b, 3)
        np.testing.assert_array_equal(p, [[0, -3, 0], [3, 0, 2], [0, 0, 0]])
        np.testing.assert_array_equal(prune(b, 20), b)
        self.assertEqual(np.count_nonzero(prune(b, 0)), 0)

    def test_rule_prefix_matches_direct_priority_and_accumulation(self):
        pool = pd.DataFrame([
            dict(a='[0]', c=2, confidence=.6, base_rate=.2, joint_count=30, lift=3., rule_id='a'),
            dict(a='[1]', c=3, confidence=.8, base_rate=.3, joint_count=20, lift=2.6, rule_id='b'),
            dict(a='[0, 1]', c=2, confidence=.9, base_rate=.2, joint_count=15, lift=4.5, rule_id='c')])
        x = np.array([[1., 1, 0, 0, 0, 0], [1, 0, 0, 0, 0, 0]])
        counts = np.array([5, 4, 3, 2, 1, 1])
        got = {(b,s):r for b,s,r in rule_predictions_at_budgets(pool,x,counts,[2,3])}
        self.assertEqual(got[2,'priority'][0,:2].tolist(),[3,2])
        self.assertEqual(got[3,'priority'][0,:2].tolist(),[2,3])
        self.assertEqual(got[3,'sum_confidence'][0,:2].tolist(),[2,3])
        self.assertEqual(got[3,'sum_excess'][0,:2].tolist(),[2,3])
        self.assertEqual(got[3,'priority'][1,0],2)

    def test_all_directions_are_not_all_combinations(self):
        frame = pd.DataFrame({'config':['P1']*3,'source_rank':[1,2,3], 'combo':['a+b','a+b','a+c']})
        self.assertEqual(len(pool_for(frame,'P1','direction')),3)
        self.assertEqual(len(pool_for(frame,'P1','combination')),2)

    def test_selection_uses_validation_metrics_then_actual_capacity(self):
        grid = pd.DataFrame({'candidate':['a','b','c'], 'hit_at_5':[.3,.3,.2],
                             'ndcg_at_5':[.2,.2,.4], 'actual_units':[20,10,1], 'grid_order':[0,1,2]})
        self.assertEqual(sorted_candidates(grid).iloc[0].candidate,'b')


if __name__ == '__main__':
    unittest.main()
