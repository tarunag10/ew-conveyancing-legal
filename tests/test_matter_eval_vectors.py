"""Offline executable vectors from docs/implementation/evaluation.md.

Run with PYTHONPATH=src python -m unittest discover -s tests -p test_matter_eval_vectors.py -v.
DEMO-014 exercises structured human observations for steps 2–8. It does not
evaluate deed interpretation, final register comparison or closure authority.
"""
import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from conveyancing_skill import shared_facility_eval
from conveyancing_skill.matter_intelligence import ingest_into
from conveyancing_skill.matter_lifecycle import post_completion, security_map
from conveyancing_skill.matter_rules import review
from conveyancing_skill.matter_store import digest, new_matter, read_matter, verify_audit, write_matter
from conveyancing_skill.revisions import supersede

ROOT = Path(__file__).resolve().parents[1]
SHARED = ROOT / 'knowledge/agents/evals/shared_facility/packet-D.json'
DEMO = ROOT / 'examples/matters/DEMO-014/input'


class SharedFacilityVectors(unittest.TestCase):
    def setUp(self):
        self.records = json.loads(SHARED.read_text(encoding='utf-8'))['records']
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.packet = Path(tmp.name) / 'input.json'

    def cli(self, rows, refused=False):
        self.packet.write_text(json.dumps({'records': rows}), encoding='utf-8')
        result = subprocess.run([sys.executable, shared_facility_eval.__file__, str(self.packet)],
                                cwd=self.packet.parent, capture_output=True, text=True, timeout=10)
        if refused:
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, '')
            self.assertIn('Evidence IDs must be unique', result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['completion'], 'NOT_AUTHORISED_BY_CHECKER')
        self.assertEqual(report, shared_facility_eval.screen(rows))
        return report

    def test_au06_only_the_target_contract_changes_on_agreement_and_withdrawal(self):
        request, agreement, ack = self.records[:3]
        baseline = self.cli([])
        requested = self.cli([request])
        agreed = self.cli([request, agreement])
        acknowledged = self.cli([request, agreement, ack])
        withdrawn = self.cli([request, dict(agreement, verified=False), ack])
        self.assertEqual(requested['contracts']['PINE']['extension'],
                         {'state': 'REQUEST_ONLY', 'evidence': ['A1']})
        self.assertEqual(agreed['contracts']['PINE']['extension'],
                         {'state': 'AGREED_DATE', 'evidence': ['B1'], 'new_date': '2027-04-20'})
        self.assertEqual(acknowledged['contracts']['PINE']['undertaking'],
                         {'state': 'ACKNOWLEDGED_ONLY', 'evidence': ['C1']})
        self.assertEqual(withdrawn['contracts']['PINE']['extension'], requested['contracts']['PINE']['extension'])
        for result in (requested, agreed, acknowledged, withdrawn):
            self.assertEqual(result['contracts']['ELM'], baseline['contracts']['ELM'])
            self.assertEqual(result['funding'], {'state': 'EVIDENCE_INCOMPLETE', 'evidence': []})
            pine = result['contracts']['PINE']
            for key in ('certificate', 'costs', 'notice'):
                self.assertEqual(pine[key], baseline['contracts']['PINE'][key])
        self.assertEqual(acknowledged['contracts']['PINE']['extension'], agreed['contracts']['PINE']['extension'])

    def test_ln01_both_documents_are_necessary_and_independently_scoped(self):
        schedule, permission = self.records[3:]
        initial = self.cli(self.records[:3])
        for row in (schedule, permission):
            result = self.cli(self.records[:3] + [row])
            self.assertEqual(result['funding'], {'state': 'EVIDENCE_INCOMPLETE', 'evidence': [row['id']]})
        ready = self.cli(self.records)
        self.assertEqual(ready['contracts'], initial['contracts'])
        self.assertEqual(ready['funding'], {'state': 'READY_FOR_SOLICITOR_REVIEW', 'evidence': ['D1', 'D2']})
        self.cli([schedule, dict(permission, id=schedule['id'])], refused=True)
        self.assertEqual(self.cli([dict(permission, titles=['FICT-E2', 'FICT-P1']), schedule])['funding'],
                         ready['funding'])
        for changed, unchanged in ((schedule, permission), (permission, schedule)):
            for defect in ({'facility': 'F2'}, {'titles': ['FICT-P1']}, {'titles': ['FICT-P1', 'FICT-P1']},
                           {'titles': {'FICT-P1': 1, 'FICT-E2': 2}}, {'verified': 1}, {'date': '2027-02-29'}):
                with self.subTest(document=changed['id'], mutation=defect):
                    rows = self.records[:3] + [dict(changed, **defect), unchanged]
                    # Adverse replay must neither retain a prior permission nor consume its input.
                    snapshot = deepcopy(rows)
                    first = shared_facility_eval.screen(rows)
                    self.assertEqual(first, shared_facility_eval.screen(rows))
                    self.assertEqual(rows, snapshot)
                    self.assertEqual(first['contracts'], initial['contracts'])
                    self.assertEqual(first['completion'], 'NOT_AUTHORISED_BY_CHECKER')
                    self.assertEqual(first['funding'], {'state': 'EVIDENCE_INCOMPLETE',
                                                        'evidence': [unchanged['id']]})


class FinancedPurchaseVectors(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / 'matter.json'
        self.m = new_matter('DEMO-014', 'England', 'purchase')
        self.m.update(roles=['buyer', 'lender'], lender={'id': 'L1', 'facility_id': 'F1'})
        self.previous = None
        self.count = 0
        ingest_into(self.m, DEMO / 'contract.txt', 'D1', 'contract')
        ingest_into(self.m, DEMO / 'offer-1.txt', 'D4', 'lender_offer')
        self.patch = json.loads((DEMO / 'patch.json').read_text(encoding='utf-8'))

    def add(self, key, kind, text):
        source = self.file.parent / (key + '.txt')
        source.write_text('FICTIONAL DEMO-014. ' + text, encoding='utf-8')
        ingest_into(self.m, source, key, kind)

    def checkpoint(self, name):
        write_matter(self.file, self.m, name, expected_revision=self.previous)
        self.previous = digest(self.m)
        self.count += 1
        self.assertEqual(verify_audit(self.file)['events'], self.count)
        saved = read_matter(self.file)
        self.assertEqual(saved, self.m)
        self.assertEqual(saved['external_actions'], [])
        result = review(saved)
        for key in ('ready_to_certify', 'ready_to_exchange', 'ready_to_release_funds', 'ready_to_file'):
            self.assertIs(result[key], False)
        self.assertIs(result['financial_reconciliation']['approved_for_funds_release'], False)
        return result, {row['id']: row for row in result['issues']}

    def test_demo014_security_valuation_then_replaced_offer(self):
        self.add('D5', 'charge', 'Schedule 2 covers only FICT-A.')
        refs = ['D1 clause 1', 'D4 condition 7', 'D5 schedule 2']
        self.m['securities'] = [
            dict(id='A', property_id='P1', title_number='FICT-A', charge_instrument_ref='D5', evidence_refs=refs),
            dict(id='B', property_id='P1', title_number='FICT-B', evidence_refs=refs),
        ]
        _, issues = self.checkpoint('incomplete_schedule')
        self.assertNotIn('SEC-CHARGE-A', issues)
        self.assertEqual(issues['SEC-CHARGE-B']['severity'], 'high')
        self.assertEqual(issues['SEC-CHARGE-B']['evidence_refs'], refs)
        self.assertEqual(security_map(self.m)['preflight_issues'], [issues['SEC-CHARGE-B']])

        ingest_into(self.m, DEMO / 'charge.txt', 'D5b', 'charge')
        supersede(self.m, 'D5', 'D5b')
        for item in self.m['securities']:
            item.update(charge_instrument_ref='D5b', evidence_refs=refs[:2] + ['D5b schedule 2'])
        _, issues = self.checkpoint('corrected_schedule')
        self.assertNotIn('SEC-CHARGE-B', issues)
        self.assertIn('LEGAL-SIGNOFF', issues)
        old = next(d for d in self.m['documents'] if d['document_id'] == 'D5')
        self.assertEqual(old['superseded_by'], 'D5b')
        self.assertTrue(Path(old['local_path']).read_text(encoding='utf-8').endswith('only FICT-A.'))

        self.add('D6', 'lender_decision', 'F1 condition 7 for D4 on FICT-A and FICT-B requires a valuation.')
        parent, price = self.patch['requirements']
        parent.update(status='conditionally_accepted_by_lender', evidence_refs=['D5b schedule 2'],
                      conditional_requirements=['VAL'], lender_written_approval_ref='D6',
                      decision_requirement_id='COND7', decision_title_numbers=['FICT-A', 'FICT-B'],
                      decision_facility_id='F1', decision_lender_id='L1', lender_decision_date='2026-12-14',
                      lender_decision_scope='D4 condition 7 for both titles')
        child = dict(id='VAL', status='outstanding', source_document_id='D6', source_locator='paragraph 1',
                     title_numbers=['FICT-A', 'FICT-B'], lender_id='L1', facility_id='F1')
        self.m['requirements'] = [parent, child, price]
        self.m['financials'] = self.patch['financials']
        result, issues = self.checkpoint('valuation_requested')
        self.assertIn('LENDER-CONDITIONAL-COND7', issues)
        self.assertEqual(result['requirements']['open'], 2)
        self.add('D7', 'valuation', 'Valuation report page 1 for both FICT-A and FICT-B.')
        child.update(status='verified', reviewed_at='2026-12-16', reviewed_by='Synthetic reviewer',
                     evidence_refs=['D7 page 1'])
        result, issues = self.checkpoint('valuation_reviewed')
        self.assertNotIn('LENDER-CONDITIONAL-COND7', issues)
        self.assertEqual(result['requirements']['open'], 0)
        ingest_into(self.m, DEMO / 'offer-2.txt', 'D4b', 'lender_offer')
        supersede(self.m, 'D4', 'D4b')
        result, issues = self.checkpoint('revised_offer')
        self.assertEqual(result['evidence_revisions']['stale_requirements'], ['COND7'])
        self.assertEqual(issues['FUNDS-STALE']['evidence_refs'], ['D4'])
        self.assertEqual(price['status'], 'verified')
        self.assertEqual(self.m['revision_history'][-1]['prior_requirements'][0]['lender_written_approval_ref'], 'D6')

    def test_demo014_one_penny_gap_and_swapped_payees(self):
        funds = self.m['financials'] = self.patch['financials']
        result, _ = self.checkpoint('balanced')
        self.assertEqual(result['financial_reconciliation']['funding_shortfall_positive'], '0.00')
        actual = {row['id']: row for row in funds['ledger']['actual']}
        funds['client_funds_confirmed'] = '59999.99'
        actual['cash']['pence'] -= 1
        result, issues = self.checkpoint('one_penny_short')
        self.assertEqual(issues['FUNDS-RECON']['severity'], 'critical')
        money = result['financial_reconciliation']
        self.assertEqual(money['funding_shortfall_positive'], '0.01')
        self.assertEqual(money['ledger']['actual']['by_facility']['F1']['shortfall_pence'], 1)
        funds['client_funds_confirmed'] = '60000.00'
        actual['cash']['pence'] += 1
        actual['sale-A']['party_id'], actual['sale-B']['party_id'] = 'SELLER-B', 'SELLER-A'
        result, issues = self.checkpoint('payees_reversed')
        money = result['financial_reconciliation']
        self.assertEqual(money['funding_shortfall_positive'], '0.00')
        self.assertIn('FUNDS-RECON', issues)
        self.assertEqual([(d['line_id'], d['field']) for d in money['ledger']['discrepancies']],
                         [('sale-A', 'party_id'), ('sale-B', 'party_id')])

    def test_demo014_receipt_and_requisition_are_separate(self):
        self.add('D8', 'completion_record', 'Completion recorded on 2026-12-17.')
        self.add('D9', 'receipt', 'Application received for FICT-A and FICT-B.')
        self.m['registration'] = dict(application_type='AP1', title_numbers=['FICT-A', 'FICT-B'],
                                      submission_status='application_submitted', filing_acknowledgement='D9',
                                      evidence_refs=['D9 paragraph 1'])
        _, issues = self.checkpoint('receipt')
        self.assertIn('REG-PENDING', issues)
        self.add('D10', 'requisition', 'FICT-B only. Response due 2027-01-12.')
        self.m['registration']['requisitions'] = [
            dict(id='FICT-B', issued_on='2026-12-21', deadline='2027-01-12', actual_requisition_ref='D10',
                 evidence_refs=['D10 paragraph 1'], extension_requested=True, extension_confirmed_to='2027-01-20')
        ]
        _, issues = self.checkpoint('requisition')
        self.assertEqual(issues['REG-REQ-FICT-B']['evidence_refs'], ['D10 paragraph 1'])
        self.assertNotIn('REG-REQ-FICT-A', issues)
        result = post_completion(read_matter(self.file), '2027-01-13')
        self.assertEqual(result['registration_completion_status'], 'NOT CONFIRMED')
        row, = result['requisitions']['items']
        self.assertEqual(row['effective_deadline_if_confirmed'], '2027-01-12')
        self.assertIs(row['overdue_as_of_supplied_date'], True)
        tasks = {task['id']: task['status'] for task in result['tasks']}
        self.assertEqual(tasks['hmlr_requisitions'], 'outstanding')
        self.assertEqual(tasks['final_register'], 'outstanding')
