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
