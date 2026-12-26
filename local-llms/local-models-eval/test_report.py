import json
from pathlib import Path
import tempfile
import unittest

from report_tables import agent_table, comparison, comparison_turn, low_profiles, memory_notes, update_readme


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.off = {'score': None, 'details': {'samples': 20, 'error':
                    'thinking-off evaluation is not supported by this configuration'}}
        self.row = {'name': 'candidate', 'gguf': 'a.gguf', 'tasks': {'ifeval': self.off}}
        self.low = dict(self.row, external_thinking={'ifeval': {
            'score': 95, 'details': {'samples': 20, 'reasoning_effort': 'low'}}})

    def test_only_unsupported_off_uses_low_from_matching_model(self):
        low = {'candidate': self.low}
        self.assertEqual(comparison(self.row, 'ifeval', low)[0]['score'], 95)
        self.assertIsNone(self.off['score'])
        other = dict(self.row, gguf='b.gguf')
        self.assertIsNone(comparison(other, 'ifeval', low)[0]['score'])
        self.off['details']['error'] = 'timeout'
        self.assertIsNone(comparison(self.row, 'ifeval', low)[0]['score'])
        self.off['score'] = 0
        self.assertEqual(comparison(self.row, 'ifeval', low)[0]['score'], 0)

    def test_linux_never_borrows_windows_scores(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            (path / 'results-low.json').write_text(json.dumps([self.low]), encoding='utf-8')
            self.assertEqual(low_profiles(path / 'results-linux-high.json', []), {})
            self.assertEqual(low_profiles(path / 'results-high.json', []), {'candidate': self.low})

    def test_thinking_on_monitor_is_included(self):
        self.row['vram'] = {'coding': {'spill': False}}
        self.row['external_thinking_vram'] = {'ifeval': {'spill': True, 'bus_mbs': 8000, 'sm_pct': 10}}
        notes = '\n'.join(memory_notes([self.row]))
        self.assertIn('1 of 2', notes)
        self.assertIn('ifeval (thinking on)', notes)
        self.assertIn('does not cover the context grid', notes)

    def test_agent_header_and_separator_have_same_width(self):
        rows = [line for line in agent_table([{'name': 'mock', 'agents_low': {'tools': None}}])
                if line.startswith('|')]
        self.assertEqual([7, 7, 7], [line.count('|') for line in rows])

    def test_comparison_turn_requires_matching_low_measurement(self):
        row = dict(self.row, speed={'decode_effort': 'low', 'turn_no_thinking_low': None})
        turn = {'seconds_mean': 0.9}
        other = dict(row, speed={'reasoning_effort': 'low', 'turn_medium': turn})
        low = {row['name']: other}
        self.assertIs(comparison_turn(row, low), turn)
        other['gguf'] = 'different.gguf'
        self.assertIsNone(comparison_turn(row, low))
        self.assertIsNone(row['speed']['turn_no_thinking_low'])

    def test_readme_tables_match_published_profiles(self):
        root = Path(__file__).parent
        high = json.loads((root / 'results-high.json').read_text(encoding='utf-8'))
        low = low_profiles(root / 'results-high.json', high)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'README.md'
            original = (root / path.name).read_text(encoding='utf-8')
            path.write_text(original, encoding='utf-8')
            update_readme(path, low, high)
            self.assertEqual(path.read_text(encoding='utf-8'), original)
