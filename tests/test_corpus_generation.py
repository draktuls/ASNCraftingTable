"""Check the ordered corpus maintenance stages without regenerating examples."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from corpus import DEFAULT_STAGES


class CorpusGenerationTests(unittest.TestCase):
    def test_default_stages_exist_and_are_unique(self):
        self.assertEqual(len(DEFAULT_STAGES), len(set(DEFAULT_STAGES)))
        for stage in DEFAULT_STAGES:
            self.assertTrue((ROOT / 'scripts/corpus' / (stage + '.py')).is_file(), stage)

    def test_audits_follow_example_generation(self):
        first_audit = next(i for i, stage in enumerate(DEFAULT_STAGES) if stage.endswith('_audit'))
        self.assertTrue(all(stage.endswith('_audit') for stage in DEFAULT_STAGES[first_audit:]))
        self.assertIn('rrc_examples', DEFAULT_STAGES[:first_audit])
        self.assertNotIn('historical_blocks', DEFAULT_STAGES)


if __name__ == '__main__':
    unittest.main()
