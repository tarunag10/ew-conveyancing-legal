"""Offline executable vectors from docs/implementation/evaluation.md.

Run with PYTHONPATH=src python -m unittest discover -s tests -p test_matter_eval_vectors.py -v.
DEMO-014 exercises structured human observations across steps 1–10.
It does not interpret deeds or grant closure authority.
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
from conveyancing_skill.matter_store import digest, new_matter, read_matter, verify_audit, write_matter
from conveyancing_skill.revisions import supersede
from conveyancing_skill.transaction import transaction, record, offline

PROFILE = 'registered-freehold-purchase'
AS_OF = '2027-01-13'


def entry(key, stage, kind, document, **values):
    return dict(id=key, kind=kind, stage=stage, reviewer='Fictional reviewer', date='2026-12-16',
                note='Synthetic ' + key, references=[dict(document_id=document, locator='paragraph 1')], **values)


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
        result = transaction(saved, PROFILE, AS_OF)
        self.assertEqual(result, transaction(saved, PROFILE, AS_OF))
        self.assertEqual(len(result['stages']), 15)
        self.assertEqual(len(result['actions']), len({a['issue_id'] for a in result['actions']}))
        self.assertFalse(result['closure_authorised'])
        for key in ('ready_to_certify', 'ready_to_exchange', 'ready_to_release_funds', 'ready_to_file'):
            self.assertIs(result[key], False)
        self.assertIs(result['financial_reconciliation']['approved_for_funds_release'], False)
        return result, {row['id']: row for row in result['issues']}

    def test_demo014_security_valuation_then_replaced_offer(self):
        self.add('D2', 'official_register', 'Entry 2 refers to transfer D3.')
        request = entry('ref-D3', 'title', 'deed', 'D2', required_id='D3')
        request['references'][0]['locator'] = 'entry 2'
        record(self.m, PROFILE, [request])
        _, issues = self.checkpoint('missing_deed')
        self.assertIn('Unresolved extent', issues['TITLE-DEED-D3']['title'])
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

        self.add('D3', 'deed', 'Complete transfer and plan covering FICT-A and FICT-B.')
        _, issues = self.checkpoint('deed_received')
        self.assertIn('review outstanding', issues['TITLE-DEED-D3']['title'])
        record(self.m, PROFILE, [entry('title-review', 'title', 'review', 'D3', decision='reviewed')])
        ingest_into(self.m, DEMO / 'charge.txt', 'D5b', 'charge')
        supersede(self.m, 'D5', 'D5b')
        for item in self.m['securities']:
            item.update(charge_instrument_ref='D5b', evidence_refs=refs[:2] + ['D5b schedule 2'])
        _, issues = self.checkpoint('corrected_schedule')
        self.assertNotIn('TITLE-DEED-D3', issues)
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
        record(self.m, PROFILE, [entry('offer-review', 'mortgage', 'review', 'D4', decision='reviewed')])
        ingest_into(self.m, DEMO / 'offer-2.txt', 'D4b', 'lender_offer')
        supersede(self.m, 'D4', 'D4b')
        result, issues = self.checkpoint('revised_offer')
        self.assertEqual(result['evidence_revisions']['stale_requirements'], ['COND7'])
        self.assertEqual(issues['FUNDS-STALE']['evidence_refs'], ['D4'])
        self.assertEqual(price['status'], 'verified')
        self.assertEqual(self.m['revision_history'][-1]['prior_requirements'][0]['lender_written_approval_ref'], 'D6')

        stages = {s['id']: s for s in result['stages']}
        self.assertTrue(stages['mortgage']['decision']['stale'])
        self.assertFalse(stages['title']['decision']['stale'])
        self.add('D4c', 'lender_offer', 'Updated valuation accepted. Retention removed. Net advance £300,000.')
        supersede(self.m, 'D4b', 'D4c')
        self.m['financials']['source_document_ids'] = ['D1', 'D4c']
        result, issues = self.checkpoint('revised_money')
        self.assertNotIn('FUNDS-STALE', issues)
        self.assertEqual(result['financial_reconciliation']['funding_shortfall_positive'], '0.00')
        self.add('D8', 'completion_record', 'Completion confirmed.')
        self.add('D9', 'receipt', 'Application received for both titles.')
        self.add('D10', 'requisition', 'FICT-B reply due 12 January.')
        self.m['registration'] = dict(application_type='AP1', title_numbers=['FICT-A', 'FICT-B'],
                                      submission_status='application_submitted', filing_acknowledgement='D9',
                                      requisitions=[dict(id='FICT-B', issued_on='2026-12-21', deadline='2027-01-12',
                                                         actual_requisition_ref='D10', evidence_refs=['D10 p1'])])
        record(self.m, PROFILE, [entry('actual', 'completion', 'event', 'D8', event='completed'),
                                 entry('filed', 'registration', 'event', 'D9', event='submitted')])
        result, issues = self.checkpoint('pending')
        self.assertTrue(result['stages'][11]['event_recorded'])
        self.assertEqual(result['register_comparison'], {'FICT-A': 'missing', 'FICT-B': 'missing'})
        self.assertTrue(next(a for a in result['actions'] if a['issue_id'] == 'REG-REQ-FICT-B')['past_due'])
        self.add('D11', 'official_register', 'FICT-A L1, FICT-B L2.')
        def compare(key, title, lender, document):
            return entry(key, 'registration', 'register', document, title_number=title,
                         lender_id=lender, other_entries='matched')
        record(self.m, PROFILE, [compare('reg-A', 'FICT-A', 'L1', 'D11'), compare('reg-B', 'FICT-B', 'L2', 'D11')])
        result, issues = self.checkpoint('wrong_lender')
        self.assertEqual(result['register_comparison'], {'FICT-A': 'matched', 'FICT-B': 'wrong_lender'})
        self.assertNotIn('REG-COMPARE-FICT-A', issues)
        self.assertIn('REG-COMPARE-FICT-B', issues)
        self.add('D12', 'official_register', 'Corrected both FICT-A and FICT-B L1.')
        supersede(self.m, 'D11', 'D12')
        self.assertEqual(transaction(self.m, PROFILE, AS_OF)['register_comparison']['FICT-A'], 'stale')
        self.m['registration']['requisitions'][0].update(status='closed_confirmed', acknowledgement_ref='D13')
        self.m['registration'].update(registration_completed_evidence='D12')
        self.m['specialist'] = {'leasehold': {'applicable': True}}
        for task, doc in [('tax', 'TAX'), ('notices', 'NOTICE'), ('undertakings', 'UT'), ('hmlr_requisitions', 'D13')]:
            self.add(doc, task, 'Independent confirmation of ' + task)
            self.m.setdefault('post_completion', {})[task] = dict(status='completed', external_evidence_ref=doc)
        record(self.m, PROFILE, [compare('new-A', 'FICT-A', 'L1', 'D12'), compare('new-B', 'FICT-B', 'L1', 'D12')])
        result, issues = self.checkpoint('closure_review')
        self.assertEqual(result['register_comparison'], {'FICT-A': 'matched', 'FICT-B': 'matched'})
        self.assertNotIn('POST-tax', issues)
        self.assertIn('POST-ledger', issues)
        self.assertIn('LEGAL-SIGNOFF', issues)
        self.assertIn('D12', offline(result))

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

    def test_cli_append_replay_and_offline(self):
        self.checkpoint('start')
        batch = self.file.parent / 'records.json'
        output = self.file.parent / 'review.html'
        row = entry('review-1', 'contract', 'review', 'D1', decision='reviewed')
        row['note'] = '<script>alert(42)</script>'
        batch.write_text(json.dumps([row]), encoding='utf-8')

        def cli(command, *args):
            result = subprocess.run([sys.executable, '-m', 'conveyancing_skill.workbench', command,
                                     str(self.file), '--profile', PROFILE, *map(str, args)],
                                    capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        self.assertEqual(cli('record-transaction', '--records', batch)['added'], 1)
        self.assertEqual(cli('record-transaction', '--records', batch)['added'], 0)
        result = cli('transaction', '--as-of', AS_OF)
        self.assertEqual(result['stages'][3]['decision']['references'][0]['revision'], 1)
        self.assertNotIn(str(self.file.parent), json.dumps(result))
        cli('transaction', '--as-of', AS_OF, '--format', 'html', '--output', output)
        html = output.read_text(encoding='utf-8')
        self.assertEqual(html.count('<section '), 15)
        self.assertIn('&lt;script&gt;', html)
        self.assertNotIn('<script>', html)
        self.assertEqual(verify_audit(self.file)['events'], 2)

    def test_invalid_batches_are_atomic_and_cannot_rewrite_history(self):
        row = entry('review-1', 'contract', 'review', 'D1', decision='reviewed')
        for patch in [dict(date='2026-02-29'), dict(decision='approved'), dict(reviewer=' '),
                      dict(stage='bad'), dict(references=[]), dict(references=[dict(document_id='D2', locator='p1')]),
                      dict(references=[dict(document_id='D1', locator=' ')])]:
            with self.assertRaises(ValueError):
                record(self.m, PROFILE, [row, dict(row, id='review-2', **patch)])
            self.assertNotIn('transaction', self.m)
        record(self.m, PROFILE, [row])
        with self.assertRaises(ValueError):
            record(self.m, PROFILE, [dict(row, note='edited')])
        with self.assertRaises(ValueError):
            transaction(self.m, 'leasehold-sale', AS_OF)
        with self.assertRaises(ValueError):
            transaction(self.m, PROFILE, '20270101')
        self.m['transaction']['records'][0]['references'][0]['sha256'] = 'broken'
        with self.assertRaises(ValueError):
            transaction(self.m, PROFILE, AS_OF)

    def test_receipt_is_not_a_register(self):
        self.add('D9', 'receipt', 'FICT-A application acknowledged')
        with self.assertRaises(ValueError):
            record(self.m, PROFILE, [entry('reg-A', 'registration', 'register', 'D9',
                                          title_number='FICT-A', lender_id='L1', other_entries='matched')])

    def test_all_profiles_are_read_only_and_have_canonical_order(self):
        from conveyancing_skill.engine import load, workflow
        before = deepcopy(self.m)
        for profile in load('knowledge/workflows/profiles.json'):
            result = transaction(self.m, profile['id'], AS_OF)
            self.assertEqual([s['id'] for s in result['stages']],
                             [s['id'] for s in workflow(profile['id'])['stages']])
            self.assertCountEqual([s['id'] for s in result['stages']],
                             'intake cdd aml contract title searches leasehold mortgage client-report exchange '
                             'precompletion completion tax registration closure'.split())
            self.assertFalse(result['closure_authorised'])
            self.assertTrue(all(s['status'] in ('blocked', 'outstanding') for s in result['stages']))
        self.assertEqual(self.m, before)

    def test_retract_mistyped_title_keeps_audit_and_expected_scope(self):
        self.m['registration'] = {'title_numbers': ['AB123']}
        self.add('D11', 'official_register', 'AB123 L1')
        typo = entry('typo', 'registration', 'register', 'D11', title_number='AB132',
                     lender_id='L1', other_entries='matched')
        retract = entry('fix', 'registration', 'retract', 'D11', record_id='typo')
        with self.assertRaises(ValueError):
            record(self.m, PROFILE, [retract])
        record(self.m, PROFILE, [typo])
        self.assertEqual(transaction(self.m, PROFILE, AS_OF)['register_comparison']['AB132'], 'unexpected_title')
        record(self.m, PROFILE, [retract])
        with self.assertRaises(ValueError):
            record(self.m, PROFILE, [dict(retract, id='second')])
        self.assertEqual(transaction(self.m, PROFILE, AS_OF)['register_comparison'], {'AB123': 'missing'})
        record(self.m, PROFILE, [dict(typo, id='correct', title_number='AB123')])
        report, issues = self.checkpoint('corrected')
        self.assertEqual(report['register_comparison'], {'AB123': 'matched'})
        self.assertNotIn('REG-COMPARE-AB132', issues)
        self.assertEqual(report['stages'][13]['records'][0]['retracted_by'], 'fix')
