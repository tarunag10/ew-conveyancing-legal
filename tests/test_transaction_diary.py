"""Evidence and arithmetic controls for synthetic matters."""
from contextlib import redirect_stdout
from copy import deepcopy
from datetime import date
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from conveyancing_skill import cli, diary, workbench
from conveyancing_skill.deadline_rules import offset
from conveyancing_skill.engine import LegalReviewRequired, statutory_deadline
from conveyancing_skill.matter_lifecycle import post_completion, requisitions
from conveyancing_skill.matter_outputs import html_dashboard, markdown_report
from conveyancing_skill.matter_rules import deadlines, review
from conveyancing_skill.matter_store import MatterError, new_matter, write_matter
from conveyancing_skill.revisions import supersede

CALENDAR = Path(__file__).resolve().parents[1] / 'examples/diary/winter-calendar.json'


class DiaryTests(TestCase):
    def setUp(self):
        self.cal = json.loads(CALENDAR.read_text())
        self.m = new_matter('TEST-DEADLINES', 'England', 'purchase')
        self.m['documents'] = [dict(document_id='D1', document_type='contract',
                                    review_state='unreviewed', sha256='a'*64)]
        self.dt = self.m['dates']

    def rows(self, lender=None):
        return {r['key']: r for r in deadlines(self.m, lender)['deadlines']}

    def evidence(self, key, day):
        self.dt.setdefault('evidence', {})[key] = dict(document_id='D1', locator='clause 4',
                                                       date=day, owner='Reviewer')

    def test_priority_christmas_and_substitute(self):
        self.dt.update(priority_search_receipt='2026-12-01', calendar=self.cal)
        row = self.rows()['priority']
        self.assertEqual(row['due_date'], '2027-01-15')
        self.assertEqual(row['delivery_by_noon_date'], row['due_date'])
        self.assertEqual([d['date'] for d in row['trace'] if d['reason'] == 'holiday'], self.cal['holidays'])
        self.assertEqual(row['trace'][-1]['count'], 30)
        self.assertEqual(row['trace'][0]['date'], '2026-12-02')
        self.assertEqual(row['timezone'], 'Europe/London')

    def test_missing_receipt_is_not_search_from_or_certificate(self):
        self.dt.update(search_from_date='2026-12-01', priority_certificate_expiry='2027-01-15', calendar=self.cal)
        self.assertEqual(self.rows()['priority']['reason'], 'missing_trigger')

    def test_certificate_conflict_and_interruption_withhold_noon_date(self):
        self.dt.update(priority_search_receipt='2026-12-01', calendar=self.cal,
                       priority_certificate_expiry='2027-01-14')
        self.assertEqual(self.rows()['priority']['reason'], 'certificate_conflict')
        self.dt.update(priority_certificate_expiry='2027-01-15', priority_interrupted=True)
        self.assertEqual(self.rows()['priority']['reason'], 'service_interruption')
        self.assertIsNone(self.rows()['priority']['delivery_by_noon_date'])
        self.assertIsNone(self.rows()['priority']['due_date'])

    def test_incomplete_calendar_never_populates_tasks(self):
        self.dt.update(priority_search_receipt='2026-12-01', calendar=dict(self.cal, through='2027-01-14'))
        self.assertEqual(self.rows()['priority']['reason'], 'calendar_exhausted')
        result = review(self.m)
        self.assertTrue(any(i['id'] == 'DIARY-priority' for i in result['issues']))
        self.assertFalse(any(t['deadline'] for t in result['actions']))

    def test_legacy_list_is_illustration_only(self):
        self.dt.update(priority_search_receipt='2026-12-01', bank_holidays=[])
        row = self.rows()['priority']
        self.assertIsNone(row['due_date'])
        self.assertEqual(row['illustrative_date'], '2027-01-12')
        for render in (markdown_report, html_dashboard):
            text = render(review(self.m))
            self.assertNotIn('2027-01-12', text)
            self.assertIn('calendar coverage unknown', text)

    def test_zero_holiday_interval_and_exact_endpoint(self):
        calendar = dict(self.cal, holidays=[], **{'from': '2027-01-04', 'through': '2027-02-15'})
        row = statutory_deadline('os1', '2027-01-04', calendar)
        self.assertEqual(row['due_date'], '2027-02-15')
        self.assertEqual(offset(date(2027, 1, 4), 0, 'working_days', calendar)['due_date'], '2027-01-04')

    def test_bad_calendar_rejected(self):
        for changes in ({'region': 'scotland'}, {'verified_on': '20261223'}, {'version': ' '},
                        {'source': ''}, {'through': '2026-11-01'}, {'holidays': [None]},
                        {'holidays': ['2026-01-01']}, {'holidays': self.cal['holidays'] * 2}):
            with self.subTest(changes=changes), self.assertRaises(LegalReviewRequired):
                statutory_deadline('priority', '2026-12-01', dict(self.cal, **changes))

    def test_calendar_day_tax_and_charge_rules_no_weekend_roll(self):
        self.dt.update(tax_effective_date='2024-02-15', company_charge_created='2024-02-08')
        self.m['specialist']['uk_company_or_llp_borrower'] = True
        self.assertEqual(self.rows()['sdlt']['due_date'], '2024-02-29')
        self.assertEqual(self.rows()['mr01']['due_date'], '2024-02-29')
        self.m['jurisdiction'] = 'Wales'
        self.assertEqual(self.rows()['ltt']['due_date'], '2024-03-16')
        self.assertNotIn('sdlt', self.rows())

    def test_lender_counts_back_across_holidays(self):
        self.dt.update(calendar=self.cal, target_completion='2027-01-04')
        lender = {'notice': {'minimum': 2, 'unit': 'business_days'}}
        self.assertEqual(self.rows(lender)['lender_cot_notice']['due_date'], '2026-12-30')
        lender['notice']['unit'] = 'days_unspecified'
        self.assertIsNone(self.rows(lender)['lender_cot_notice']['due_date'])
        lender['notice']['unit'] = 'business_days'
        self.dt['target_completion'] = '2026-12-02'
        self.assertEqual(self.rows(lender)['lender_cot_notice']['reason'], 'calendar_exhausted')

    def test_notice_service_and_receipt_are_distinct(self):
        notice = dict(served_on='2026-12-23', received_on='2026-12-24', origin='received_on',
                      days=1, unit='working_days', counting_convention='exclusive_start')
        self.dt.update(calendar=self.cal, auction_notice=notice)
        self.evidence('auction_notice', '2026-12-24')
        self.assertEqual(self.rows()['notice_to_complete']['due_date'], '2026-12-29')
        notice['origin'] = 'served_on'
        self.assertEqual(self.rows()['notice_to_complete']['reason'], 'conflicting_evidence')
        self.evidence('auction_notice', '2026-12-23')
        self.assertEqual(self.rows()['notice_to_complete']['due_date'], '2026-12-24')
        notice['service_disputed'] = True
        self.assertIsNone(self.rows()['notice_to_complete']['due_date'])

    def test_missing_trigger_and_invalid_inputs(self):
        self.dt.update(required_triggers=['mortgage_offer_expiry', 'registration_deadline'])
        self.assertTrue(all(not r['due_date'] for r in self.rows().values()))
        for days in (True, -1, 100000000, 2.5, '2'):
            self.dt.update(auction_notice=dict(days=days))
            with self.assertRaises(MatterError):
                self.rows()
        for day in ('2026-02-29', '20261212', True, ''):
            with self.assertRaises(LegalReviewRequired):
                statutory_deadline('sdlt', day)
        self.assertIsNone(statutory_deadline('ltt', '9999-12-31')['due_date'])

    def test_extension_cannot_displace_original_on_a_request(self):
        self.dt.update(contractual_completion='2026-12-04', agreed_extended_completion='2026-12-10')
        self.evidence('agreed_extended_completion', '2026-12-10')
        self.assertIsNone(self.rows()['completion_extended']['due_date'])
        self.dt['extension_confirmed'] = True
        self.assertEqual(self.rows()['completion_extended']['due_date'], '2026-12-10')
        self.assertEqual(self.rows()['completion_original']['due_date'], '2026-12-04')

    def test_requisition_warning_and_effective_date_parity(self):
        request = dict(id='R1', issued_on='2026-12-01', deadline='2026-12-09',
                       extension_confirmed_to='2026-12-16', extension_approval_ref=' ')
        self.m['registration']['requisitions'] = [request]
        for ref, expected in [(' ', '2026-12-09'), ('grant-1', '2026-12-16')]:
            request['extension_approval_ref'] = ref
            self.assertEqual(requisitions(self.m)['items'][0]['effective_deadline_if_confirmed'], expected)
            self.assertEqual(self.rows()['requisition-R1']['due_date'], expected)
            task = next(t for t in review(self.m)['actions'] if t['issue_id'] == 'REG-REQ-R1')
            self.assertEqual(task['deadline'], expected)
        request['deadline'] = '2026-11-01'
        request.pop('extension_confirmed_to')
        self.assertIsNone(self.rows()['requisition-R1']['due_date'])

    def test_incremental_replacement_only_rebuilds_linked_row(self):
        self.dt.update(mortgage_offer_expiry='2027-01-04', tax_effective_date='2026-12-01')
        self.evidence('mortgage_offer_expiry', '2027-01-04')
        projection = diary.Diary()
        before = projection.project(self.m)
        before['deadlines'][0]['due_date'] = '1999-01-01'
        self.m['documents'].append(dict(document_id='D2', document_type='contract', sha256='b'*64,
                                         review_state='unreviewed'))
        supersede(self.m, 'D1', 'D2')
        with patch.object(diary, '_calculate', wraps=diary._calculate) as calc:
            result = projection.project(self.m)
            self.assertEqual(calc.call_count, 1)
            self.assertEqual(calc.call_args.args[0]['key'], 'offer_expiry')
        self.assertEqual(result['deadlines'][0]['due_date'], '2026-12-15')
        self.assertEqual(result['deadlines'][1]['reason'], 'superseded_evidence')

    def test_cli_and_reports_match(self):
        self.dt.update(priority_search_receipt='2026-12-01', calendar=deepcopy(self.cal))
        self.evidence('priority_search_receipt', '2026-12-01')
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'file.json'
            write_matter(path, self.m, 'created')
            first, second = io.StringIO(), io.StringIO()
            with redirect_stdout(first):
                self.assertEqual(cli.main(['deadline', 'os1', '2026-12-01', '--holidays', str(CALENDAR)]), 0)
            with redirect_stdout(second):
                self.assertEqual(workbench.main(['deadlines', str(path)]), 0)
            row = json.loads(second.getvalue())['deadlines'][0]
            self.assertEqual(row['trace'], json.loads(first.getvalue())['trace'])
            self.assertEqual(row['due_date'], '2027-01-15')
            for render in (markdown_report, html_dashboard):
                text = render(review(self.m))
                for value in ('2027-01-15', '12:00', 'Reviewer', 'clause 4', self.cal['version']):
                    self.assertIn(value, text)
            task = next(t for t in post_completion(self.m)['tasks'] if t['id'] == 'priority')
            self.assertEqual(task['deadline'], '2027-01-15')
