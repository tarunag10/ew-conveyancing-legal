"""Synthetic matter, date and publication regression tests."""
import contextlib
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest

from conveyancing_skill.engine import review_matter, LegalReviewRequired
from conveyancing_skill.matter_store import (
    MatterError, audit_path, new_matter, read_matter, write_matter, validate_matter,
)
from conveyancing_skill.matter_outputs import export_handoff
from conveyancing_skill.workbench import main, save_output


class ReviewIntegrity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / 'matter.json'
        self.out = self.file.with_name('out.json')
        self.m = new_matter('DEMO-123', 'England', 'purchase')
        write_matter(self.file, self.m)

    def run_cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return main(list(map(str, args)))

    def test_changed_file_blocks_reports_and_fails_audit_exit(self):
        self.file.write_text(json.dumps(dict(self.m, roles=['seller'])))
        self.assertEqual(self.run_cli('review', self.file, '--output', self.out), 2)
        self.assertFalse(self.out.exists())
        self.assertEqual(self.run_cli('audit', self.file), 1)

    def test_missing_or_altered_log_blocks_reads(self):
        audit = audit_path(self.file)
        audit.write_text(audit.read_text().replace('revision', 'changed'))
        with self.assertRaises(MatterError):
            read_matter(self.file)
        audit.unlink()
        with self.assertRaises(MatterError):
            read_matter(self.file)

    def test_non_destructive_output(self):
        self.assertEqual(self.run_cli('review', self.file, '--output', self.file), 2)
        self.out.symlink_to(self.file)
        with self.assertRaises(FileExistsError):
            save_output({}, self.out)
        self.assertEqual(read_matter(self.file), self.m)

    def test_private_handoff_and_spreadsheet_text(self):
        report = {'matter_id': 'DEMO', 'actions': [
            {'issue_id': 'X', 'action': '  =1+2', 'status': 'open'}]}
        export_handoff(report, self.out)
        self.assertEqual(self.out.stat().st_mode & 0o077, 0)
        with self.out.open() as stream:
            self.assertEqual(next(csv.DictReader(stream))['action'], "'  =1+2")
        with self.assertRaises(FileExistsError):
            export_handoff(report, self.out, 'json')

    def test_malformed_collections(self):
        for field, value in [('documents', [None]), ('execution', ['text']),
                             ('requirements', [{'id': []}]), ('securities', [{'id': {}}]),
                             ('dates', 1), ('jurisdiction', [])]:
            with self.subTest(field=field):
                self.assertTrue(validate_matter({**self.m, field: value}))

    def test_date_shapes(self):
        for key in ('execution_date', 'application_date'):
            for value in ('2027-02-29', '20270101', '2027-W01-1', ''):
                with self.assertRaises(LegalReviewRequired):
                    review_matter({'building_society_executions': [{key: value}]})
        with self.assertRaises(LegalReviewRequired):
            review_matter({'documents': [{'received_date': '2026-11-31'}]})

    def test_workbench_discharge_findings(self):
        records = [{'execution_date': '2027-01-01', 'application_date': '2026-12-31',
                    'form': form, 'method': 'board_receipt', 'evidence_ref': 'D1'}
                   for form in ('ds1', ' DS3 ')]
        patch = self.file.with_name('patch.json')
        patch.write_text(json.dumps({'building_society_executions': records}))
        self.assertEqual(self.run_cli('update-data', self.file, '--patch', patch), 0)
        self.assertEqual(self.run_cli('review', self.file, '--output', self.out), 0)
        report = json.loads(self.out.read_text())
        issues = [i for i in report['issues'] if i['id'].startswith('BUILDING-SOCIETY-')]
        self.assertEqual({i['form'] for i in issues}, {'DS1', 'DS3'})
        self.assertTrue(all('practice-guide-31' in i['authority_url'] and i['completion_blocker']
                            and i['application_date'] == '2026-12-31' and i['execution_date'] == '2027-01-01'
                            for i in issues))
        self.assertTrue(any('predates' in i['title'] for i in issues))
        self.assertFalse(report['ready_to_file'])

    def test_general_deed_authority(self):
        result = review_matter({'building_society_executions': [{'method': 'seal', 'form': 'TR1'}]})
        self.assertIn('practice-guide-8', result['issues'][0]['authority_url'])

    def test_empty_lender_directory_cannot_pass(self):
        from unittest.mock import patch
        with patch('conveyancing_skill.workbench.read_json', return_value={'lenders': []}):
            self.assertEqual(self.run_cli('validate'), 2)
