"""Synthetic evidence tests for lender scope and dependent decisions."""
from copy import deepcopy
import unittest

from conveyancing_skill.matter_rules import evaluate_requirements
from conveyancing_skill.matter_store import MatterError


class LenderScopeTests(unittest.TestCase):
    def setUp(self):
        self.parent = dict(
            id='SEC', status='conditional_acceptance', conditional_requirements=['VAL'],
            source_document_id='OFF', source_locator='condition 7',
            lender_written_approval_ref='ACK', lender_decision_date='2026-12-01',
            lender_decision_scope='Security package', reviewed_by='Reviewer', reviewed_at='2026-12-02',
            lender_id='BANK', decision_lender_id='BANK', decision_requirement_id='SEC',
            facility_id='F1', decision_facility_id='F1',
            title_numbers=['FICT-A', 'FICT-B'], decision_title_numbers=['FICT-B', 'FICT-A'],
        )
        self.child = dict(
            id='VAL', status='verified', source_document_id='OFF', source_locator='condition 8',
            facility_id='F1', lender_id='BANK', evidence_refs=['REPORT p.2'],
            reviewed_by='Reviewer', reviewed_at='2026-12-03',
        )
        self.matter = {'documents': [{'document_id': key} for key in ('OFF', 'ACK', 'REPORT')],
                       'requirements': [self.parent, self.child]}

    def assert_result(self, matter, count, *codes):
        issues, summary = evaluate_requirements(matter)
        self.assertEqual(summary['open'], count, issues)
        self.assertTrue(set(codes) <= {i['id'] for i in issues}, issues)
        if not count:
            self.assertEqual(issues, [])

    def test_order_and_alias_independent(self):
        self.assert_result(self.matter, 0)
        self.matter['requirements'].reverse()
        self.child['status'] = 'verified evidence'
        self.assert_result(self.matter, 0)

    def test_invalid_title_sets_cannot_pass(self):
        for titles in (['FICT-A', 'FICT-B', 'FICT-A'], ['FICT-A', {}], [''], [], None, 'FICT-A'):
            for field in ('title_numbers', 'decision_title_numbers'):
                with self.subTest(titles=titles, field=field):
                    m = deepcopy(self.matter)
                    m['requirements'][0][field] = titles
                    self.assert_result(m, 1, 'LENDER-ACCEPTANCE-SEC')
        self.parent['covered_title_numbers'] = ['FICT-B']
        self.assert_result(self.matter, 1, 'LENDER-ACCEPTANCE-SEC')

    def test_facility_must_match_and_have_a_counterpart(self):
        for change in ({'decision_facility_id': 'F2'}, {'facility_id': ''}, {'facility_id': None}):
            with self.subTest(change=change):
                m = deepcopy(self.matter)
                m['requirements'][0].update(change)
                self.assert_result(m, 1, 'LENDER-ACCEPTANCE-SEC')
        del self.parent['facility_id']
        self.assert_result(self.matter, 1, 'LENDER-ACCEPTANCE-SEC')
        self.matter['lender'] = {'id': 'BANK', 'facility_id': 'F1'}
        self.assert_result(self.matter, 0)
        self.matter['lender']['id'] = 'OTHER'
        self.assert_result(self.matter, 2, 'LENDER-ACCEPTANCE-SEC')

    def test_verified_label_does_not_resolve_unverified_condition(self):
        for change in ({'reviewed_by': ' '}, {'reviewed_at': '2026-02-30'}, {'superseded': True},
                       {'source_document_id': 'UNKNOWN'}, {'evidence_refs': []},
                       {'evidence_refs': ['MISSING']}, {'evidence_refs': [{}]}):
            with self.subTest(change=change):
                m = deepcopy(self.matter)
                m['requirements'][1].update(change)
                self.assert_result(m, 2, 'LENDER-CONDITIONAL-SEC')

    def test_ambiguous_document_or_stale_revision(self):
        for change in ({'review_state': 'superseded'}, {'superseded_by': 'REPORT2'}):
            m = deepcopy(self.matter)
            m['documents'][-1].update(change)
            self.assert_result(m, 2, 'LENDER-CONDITIONAL-SEC', 'LENDER-EVIDENCE-VAL')
        self.matter['documents'].append({'document_id': 'REPORT'})
        self.assert_result(self.matter, 2, 'LENDER-CONDITIONAL-SEC', 'LENDER-EVIDENCE-VAL')

    def test_candidate_must_come_from_same_current_document(self):
        self.child['candidate_ref'] = 'C1'
        self.matter['lender_condition_candidates'] = [{'candidate_id': 'C1', 'source_document_id': 'OFF'}]
        self.assert_result(self.matter, 0)
        self.matter['lender_condition_candidates'][0]['source_document_id'] = 'OTHER'
        self.assert_result(self.matter, 2, 'LENDER-CONDITIONAL-SEC')

    def test_dependencies_cannot_reuse_another_facility_or_lender(self):
        for change in ({'lender_id': 'OTHER'}, {'facility_id': 'F2'}, {'title_numbers': ['FICT-C']}):
            m = deepcopy(self.matter)
            m['requirements'][1].update(change)
            self.assert_result(m, 1, 'LENDER-CONDITIONAL-SEC')

    def test_invalid_dependency_list(self):
        for deps in (['VAL', 'VAL'], ['SEC'], ['MISSING'], [{}], [], None):
            self.parent['conditional_requirements'] = deps
            self.assert_result(self.matter, 1, 'LENDER-CONDITIONAL-SEC')

    def test_transitive_condition_and_cycle(self):
        self.child['conditional_requirements'] = ['FINAL']
        final = dict(self.child, id='FINAL', conditional_requirements=['VAL'])
        self.matter['requirements'].append(final)
        self.assert_result(self.matter, 3, 'LENDER-CONDITIONAL-SEC')
        del final['conditional_requirements']
        self.assert_result(self.matter, 0)
        final['source_document_id'] = 'MISSING'
        self.assert_result(self.matter, 3, 'LENDER-CONDITIONAL-SEC')

    def test_written_document_scope_cannot_be_overridden_by_requirement(self):
        approval = self.matter['documents'][1]
        approval.update(lender_id='BANK', facility_id='F1', title_numbers=['FICT-A', 'FICT-B'])
        self.assert_result(self.matter, 0)
        for change in ({'facility_id': 'F2'}, {'lender_id': 'OTHER'}, {'title_numbers': ['FICT-B']},
                       {'review_state': 'superseded'}):
            with self.subTest(change=change):
                m = deepcopy(self.matter)
                m['documents'][1].update(change)
                self.assert_result(m, 1, 'LENDER-ACCEPTANCE-SEC')

    def test_legacy_condition_without_facility_and_scoped_lender_mismatch(self):
        del self.parent['facility_id'], self.parent['decision_facility_id'], self.child['facility_id']
        self.assert_result(self.matter, 0)
        self.parent['decision_lender_id'] = 'OTHER'
        self.assert_result(self.matter, 1, 'LENDER-ACCEPTANCE-SEC')

    def test_malformed_collection_is_refused(self):
        with self.assertRaises(MatterError):
            evaluate_requirements({'requirements': {}})
