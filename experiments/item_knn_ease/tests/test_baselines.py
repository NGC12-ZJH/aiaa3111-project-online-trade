import sys
from pathlib import Path
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run import fit_ease, fit_knn, rank_scores, rule_scores, per_order, matrix, bootstraps


class Baselines(unittest.TestCase):
    def test_ease_matches_columnwise_constrained_ridge(self):
        x = np.array([[1., 1, 0], [1, 0, 1], [0, 1, 1], [1, 0, 0]])
        b = fit_ease(x, 2.)
        for j in range(3):
            other = np.array([i for i in range(3) if i != j])
            z = x[:, other]
            reference = np.linalg.solve(z.T @ z + 2 * np.eye(2), z.T @ x[:, j])
            np.testing.assert_allclose(b[other, j], reference, atol=1e-12)
        np.testing.assert_array_equal(np.diag(b), 0)

    def test_knn_keeps_neighbors_per_target_not_diagonal(self):
        x = np.array([[1., 1, 0], [1, 1, 0], [1, 0, 1], [0, 0, 1]])
        b = fit_knn(x, 1, 0)
        self.assertTrue((np.count_nonzero(b, axis=0) <= 1).all())
        self.assertAlmostEqual(b[0, 1], 2 / np.sqrt(3 * 2))
        np.testing.assert_array_equal(np.diag(b), 0)
        self.assertTrue((fit_knn(x, 1, 10) <= b).all())

    def test_masking_ties_and_fewer_than_five_candidates(self):
        obs = np.array([[1., 0, 0, 0, 0, 0], [1, 1, 1, 1, 0, 0]])
        rec = rank_scores(np.zeros_like(obs), obs, np.array([8, 6, 6, 4, 2, 1]))
        np.testing.assert_array_equal(rec[0], [1, 2, 3, 4, 5])
        np.testing.assert_array_equal(rec[1], [4, 5, -1, -1, -1])
        # Padding must never match an unseen target's sentinel.
        self.assertEqual(per_order(rec, np.array([1, -1]))['hit_at_5'].tolist(), [1, 0])

    def test_ease_negative_scores_are_retained(self):
        obs = np.array([[1., 0, 0, 0, 0, 0]])
        scores = np.array([[0., -4, -1, -2, -3, -5]])
        rec = rank_scores(scores, obs, np.ones(6))
        np.testing.assert_array_equal(rec[0], [2, 3, 4, 1, 5])

    def test_rule_priority_requires_full_antecedent_and_deduplicates(self):
        obs = np.array([[1., 0, 0, 0, 0, 0], [1, 1, 0, 0, 0, 0]])
        rules = [{'a': [0, 1], 'c': 3}, {'a': [0], 'c': 2}, {'a': [0], 'c': 2}]
        scores, trigger = rule_scores(rules, obs, np.array([5, 4, 3, 2, 1, 1]))
        rec = rank_scores(scores, obs, np.array([5, 4, 3, 2, 1, 1]))
        self.assertEqual(rec[0, 0], 2)
        self.assertEqual(rec[1, :2].tolist(), [3, 2])
        self.assertTrue(trigger.all())
        self.assertEqual(len(set(rec[0])), 5)

    def test_basket_matrix_is_binary(self):
        np.testing.assert_array_equal(matrix([['a', 'a', 'b'], []], ['a', 'b']), [[1, 1], [0, 0]])

    def test_bootstrap_keeps_customer_orders_together_and_anonymous_separate(self):
        import pandas as pd
        meta = pd.DataFrame({'customer_id': ['a', 'a', 'b', 'b', '']})
        # Each identified customer's mean is .5; the lone anonymous observation is 1.
        values = np.array([[1.], [0.], [0.], [1.], [1.]])
        np.testing.assert_allclose(bootstraps(meta, values), .6)


if __name__ == '__main__':
    unittest.main()
