from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest

from conveyancing_skill.enquiries import append_batch, project
from conveyancing_skill.matter_outputs import draft, markdown_report, html_dashboard
from conveyancing_skill.matter_rules import review
from conveyancing_skill.matter_store import new_matter, verify_audit, write_matter, digest
from conveyancing_skill.revisions import supersede
from conveyancing_skill.workbench import main

ROOT = Path(__file__).resolve().parents[1] / 'examples/enquiry-replies'


def events(name):
    return json.loads((ROOT / (name + '.json')).read_text())['events']


class EnquiryRegister(unittest.TestCase):
    def setUp(self):
        self.m = new_matter('DEMO-REPLIES', 'England', 'purchase')
        self.m['documents'] = [dict(document_id=f'D{i}', sha256=str(i)*64, review_state='unreviewed',
                                    document_type=kind) for i, kind in enumerate(
            ['title', 'reply', 'reply', 'lender_offer', 'lender_decision', 'title'], 1)]
        self.open = events('open')
        self.review = events('review')

    def apply(self, batch):
        return append_batch(self.m, dict(matter_id=self.m['matter_id'], events=batch))

    def test_example_cli_replay_and_audit(self):
        with tempfile.TemporaryDirectory() as folder:
            file = str(Path(folder)/'matter.json')

            def call(command, *args, code=0):
                out, err = io.StringIO(), io.StringIO()
                with redirect_stdout(out), redirect_stderr(err):
                    self.assertEqual(main([command, file, *map(str, args)]), code, err.getvalue())
                return json.loads(err.getvalue() if code else out.getvalue())
            call('init', '--matter-id', 'DEMO-REPLIES', '--jurisdiction', 'England', '--transaction-type', 'purchase')
            for i, name in enumerate(('title', 'reply', 'correction'), 1):
                call('add-document', ROOT/(name+'.txt'), '--id', f'D{i}', '--type', 'title' if i == 1 else 'reply')
            call('record-enquiries', ROOT/'open.json')
            self.assertEqual(call('enquiries')['exchange_blockers'], ['Q1'])
            body = call('draft', '--kind', 'enquiry-follow-ups')['body']
            self.assertIn('Part route', body)
            self.assertNotIn('East', body)
            self.assertNotIn('West', body)
            call('record-enquiries', ROOT/'review.json')
            self.assertEqual(call('record-enquiries', ROOT/'open.json')['appended'], [])
            self.assertEqual(call('review')['enquiries']['open'], 0)
            self.assertEqual(verify_audit(file)['events'], 6)
            call('add-document', ROOT/'title.txt', '--id', 'DX', '--type', 'title', code=2)
            self.assertEqual(verify_audit(file)['events'], 6)

    def test_changed_answer_requires_specific_reconciliation(self):
        self.review[-1]['data'].pop('reconciled_replies')
        self.apply(self.open + self.review)
        row = project(self.m)['items'][0]
        self.assertIn('conflicting_replies', row['flags'])
        self.assertEqual(row['changed_parts'], ['plan', 'route'])
        self.assertIn('reconcile', row['follow_up'])

    def test_stale_sources_reopen_only_affected_stage(self):
        separate = json.loads(json.dumps(self.open + self.review).replace('Q1', 'Q2'))
        for event in separate:
            event['event_id'] += 'b'
            data = event['data']
            if 'version' in data:
                data['version'] = 'V1b'
            if 'reply_id' in data:
                data.update(reply_id='R2b', reconciled_replies=['R1b', 'R2b'])
            if event['kind'] == 'reply':
                data['id'] += 'b'
        separate[0]['data'].update(issue_id='PLAN', stage='completion', sources=[dict(document_id='D3', locator='1')])
        self.apply(self.open + self.review + separate)
        self.assertEqual(project(self.m)['open'], 0)
        supersede(self.m, 'D1', 'D6')
        result = review(self.m)
        self.assertEqual(result['enquiries']['completion_blockers'], ['Q1'])
        self.assertFalse(result['ready_to_exchange'])
        self.assertFalse(result['ready_to_release_funds'])
        self.assertEqual(sum(t['issue_id'] == 'ENQUIRY-Q1' for t in result['actions']), 1)
        for render in (markdown_report, html_dashboard):
            self.assertIn('superseded_evidence', render(result))
        self.assertIn('No current follow-up', draft(self.m, result, 'enquiry-follow-ups')['body'])

    def test_withdrawal_reopens_resolved_reply(self):
        self.apply(self.open + self.review)
        new = deepcopy(self.review[0])
        new['event_id'] = 'E3'
        new['data'].update(id='R3', status='withdrawn', answers={}, received_on='2026-12-06')
        self.apply([new])
        self.assertEqual(project(self.m)['items'][0]['phase'], 'reopened')

    def test_refuse_mismatched_version_wrong_matter_and_history_edit(self):
        for changes in [dict(version='other'), dict(question_id='other'), dict(document_id='unknown'),
                        dict(answers={'other': 'x'}), dict(received_on='2025-01-01')]:
            batch = deepcopy(self.open)
            batch[-1]['data'].update(changes)
            with self.assertRaises(ValueError):
                self.apply(batch)
            self.assertNotIn('enquiry_events', self.m)
        with self.assertRaises(ValueError):
            append_batch(self.m, dict(matter_id='OTHER', events=self.open))
        self.apply(self.open)
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder)/'matter.json'
            write_matter(file, self.m, 'created')
            earlier = digest(self.m)
            self.m['enquiry_events'].pop()
            with self.assertRaises(ValueError):
                write_matter(file, self.m, 'edit', expected_revision=earlier)

    def test_lender_decision_needs_exact_scope_and_fresh_review(self):
        scope = dict(lender_id='L1', facility_id='F1', product='Bridge', representation='joint',
                     offer_id='D4', title_numbers=['A', 'B'])
        self.m['lender'] = dict(id='L1', facility_id='F1', product='Bridge', representation='joint')
        self.open[0]['data']['lender_scope'] = scope
        self.apply(self.open + self.review)
        self.assertEqual(project(self.m)['items'][0]['lender']['status'], 'pending')
        self.apply([dict(event_id='REF', kind='refer', data=dict(question_id='Q1', reply_id='R2',
                    version='V1', date='2026-12-05', reference='letter', actor='Solicitor'))])
        row = project(self.m)['items'][0]
        self.assertTrue(row['lender']['referral_recorded'])
        self.assertEqual(row['lender']['status'], 'pending')
        event = dict(event_id='L1', kind='lender', data=dict(question_id='Q1', reply_id='R2', version='V1',
                     document_id='D5', locator='1', reviewed_by='Solicitor', reviewed_at='2026-12-05',
                     decision_date='2026-12-05', status='accepted', lender_scope=scope))
        self.apply([event])
        self.assertEqual(project(self.m)['open'], 1)
        self.apply([dict(self.review[-1], event_id='H2')])
        self.assertEqual(project(self.m)['open'], 0)
        self.m['lender']['facility_id'] = 'F2'
        self.assertEqual(project(self.m)['open'], 1)

    def test_revised_question_does_not_inherit_decisions(self):
        self.apply(self.open + self.review)
        supersede(self.m, 'D1', 'D6')
        amended = deepcopy(self.open[0]['data'])
        amended['sources'][0]['document_id'] = 'D6'
        self.apply([dict(event_id='V2', kind='revise', data=amended)])
        row = project(self.m)['items'][0]
        self.assertEqual(row['phase'], 'proposed')
        self.assertEqual(row['reply_ids'], [])
        self.assertEqual(row['references'][0]['revision'], 2)
        with self.assertRaises(ValueError):
            self.apply([dict(self.open[1], event_id='A2')])

    def test_conditional_answer_defeats_a_favourable_assessment(self):
        self.review[0]['data']['status'] = 'conditional'
        self.apply(self.open + self.review)
        self.assertEqual(project(self.m)['open'], 1)
        self.assertIn('conditional', project(self.m)['items'][0]['flags'])
