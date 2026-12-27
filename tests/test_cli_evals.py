"""Deterministic CLI contract eval cases; no network or model calls."""
import json
import tempfile
import unittest
from pathlib import Path

from tools import cli_evals

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / 'evals' / 'cases' / 'cli_core.json'


class CliEvalTests(unittest.TestCase):
    def test_all_contract_cases_pass(self):
        result = cli_evals.evaluate(CASES)
        self.assertEqual('PASS', result['status'], result['failures'])
        self.assertEqual(result['cases'], result['passed'])
        self.assertGreaterEqual(result['cases'], 12)

    def test_contract_covers_validation_tax_deadline_and_forms(self):
        document = json.loads(CASES.read_text(encoding='utf-8'))
        commands = {case['command'][0] for case in document['cases']}
        for expected in ('validate', 'deadline', 'tax-estimate', 'completion', 'review',
                         'validate-tr1-panel6', 'forms', 'workflow'):
            self.assertIn(expected, commands)

    def test_mismatch_is_reported(self):
        document = json.loads(CASES.read_text(encoding='utf-8'))
        document['cases'] = [dict(document['cases'][1])]
        document['cases'][0]['expect'] = {'due_date': '1999-01-01'}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'cases.json'
            path.write_text(json.dumps(document), encoding='utf-8')
            result = cli_evals.evaluate(path)
        self.assertEqual('FAIL', result['status'])
        self.assertEqual(1, len(result['failures']))
        self.assertIn('due_date', result['failures'][0]['error'])

    def test_runner_exit_codes(self):
        import contextlib
        import io
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = cli_evals.main([])
        self.assertEqual(0, code)
        self.assertEqual('PASS', json.loads(output.getvalue())['status'])


if __name__ == '__main__':
    unittest.main()
