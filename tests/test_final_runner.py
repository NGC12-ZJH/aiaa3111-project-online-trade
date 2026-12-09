"""The final runner must never overwrite a run or copy a checkout into itself."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('final_runner', ROOT / 'scripts/reproduce_final.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class FinalRunnerSafety(unittest.TestCase):
    def test_existing_workspace_is_preserved(self):
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            sentinel = directory / 'existing.txt'
            sentinel.write_text('keep', encoding='utf-8')
            with self.assertRaisesRegex(SystemExit, 'Refusing to overwrite'):
                runner.stage(directory, full=True)
            self.assertEqual(sentinel.read_text(encoding='utf-8'), 'keep')

    def test_workspace_inside_source_is_rejected(self):
        directory = ROOT / 'experiments/1123/recursive-copy-must-not-exist'
        self.assertFalse(directory.exists())
        with self.assertRaisesRegex(SystemExit, 'outside the source checkout'):
            runner.stage(directory, full=False)
        self.assertFalse(directory.exists())


class NumericalEnvironment(unittest.TestCase):
    def test_kmeans_with_wheel_threadpool(self):
        import numpy as np
        from sklearn.cluster import KMeans
        from threadpoolctl import threadpool_limits
        values = np.array([[0., 0.], [0., .1], [10., 10.], [10., 10.1]])
        with threadpool_limits(limits=1):
            labels = KMeans(n_clusters=2, n_init=5, random_state=3111).fit_predict(values)
        self.assertEqual(labels[0], labels[1])
        self.assertEqual(labels[2], labels[3])
        self.assertNotEqual(labels[0], labels[2])
