"""Synthetic, offline regression tests for scoped document replacement."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from conveyancing_skill.matter_intelligence import ingest_into
from conveyancing_skill.matter_store import (
    MatterError, digest, new_matter, read_matter, verify_audit, write_matter,
)
from conveyancing_skill.revisions import summary, supersede, validation_errors


class RevisionTests(TestCase):
    def setUp(self):
        self.m = new_matter('SYN-01', 'England', 'purchase')
        self.m['documents'] = [
            {'document_id': key, 'sha256': hex(i)[2:] * 64, 'document_type': 'offer',
             'review_state': 'unreviewed'}
            for i, key in enumerate(('D1', 'D10', 'D2'), 1)
        ]
        self.m['documents'][0]['review_state'] = 'reviewed_by_lawyer'
        self.m['fact_observations'] = {'rent': [
            {'document_id': 'D1', 'value': '50'}, {'document_id': 'D2', 'value': '60'}]}
        self.m['requirements'] = [
            {'id': 'Top', 'conditional_requirements': ['Mid'], 'status': 'conditionally_accepted_by_lender'},
            {'id': 'Mid', 'conditional_requirements': ['Loan'], 'status': 'verified'},
            {'id': 'Loan', 'source_document_id': 'D1', 'reviewed_by': 'Example', 'status': 'verified'},
            {'id': 'Other', 'source_document_id': 'D10', 'evidence_refs': ['D10 p.1'], 'status': 'verified'}]

    def test_invalidation_and_history(self):
        old = deepcopy(self.m)
        result = supersede(self.m, 'D1', 'D2')
        self.assertEqual(result['affected_requirements'], ['Loan', 'Mid', 'Top'])
        self.assertEqual(self.m['requirements'][3], old['requirements'][3])
        self.assertEqual(self.m['documents'][1], old['documents'][1])
        self.assertEqual(self.m['documents'][0]['review_state'], 'superseded')
        self.assertEqual(self.m['documents'][2]['review_state'], 'unreviewed')
        self.assertEqual(self.m['documents'][2]['logical_document_id'], 'D1')
        self.assertEqual(self.m['fact_observations']['rent'][0]['superseded_by'], 'D2')
        self.assertEqual(self.m['fact_observations']['rent'][1]['document_revision'], 2)
        for req in self.m['requirements'][:3]:
            self.assertEqual(req['status'], 'outstanding')
            self.assertTrue(req['superseded'])
            self.assertNotIn('reviewed_by', req)
        self.assertEqual(self.m['revision_history'][0]['prior_requirements'], old['requirements'][:3])
        self.assertEqual(summary(self.m)['stale_requirements'], ['Loan', 'Mid', 'Top'])
        self.assertEqual(validation_errors(self.m), [])

    def test_reference_types(self):
        self.m['lender_condition_candidates'] = [{'candidate_id': 'C1', 'source_document_id': 'D1'}]
        for key, value in [('candidate_ref', 'C1'), ('lender_written_approval_ref', 'D1'),
                           ('evidence_refs', ['D1 clause 7'])]:
            with self.subTest(key=key):
                m = deepcopy(self.m)
                m['requirements'] = [{'id': 'R', key: value}]
                self.assertEqual(supersede(m, 'D1', 'D2')['affected_requirements'], ['R'])

    def test_cycle_dangling_and_ambiguous_links(self):
        for deps in (['Top'], ['Loan'], ['Q'], ['Other', 'Other'], [{}], 'Other'):
            with self.subTest(deps=deps):
                self.m['requirements'][2]['conditional_requirements'] = deps
                self.assertTrue(validation_errors(self.m))
                self.assert_rejected()

    def assert_rejected(self, old='D1', new='D2'):
        before = deepcopy(self.m)
        with self.assertRaises(MatterError):
            supersede(self.m, old, new)
        self.assertEqual(self.m, before)

    def test_distinct_new_document_required(self):
        self.assert_rejected('D1', 'D1')
        self.assert_rejected('unknown')
        self.assert_rejected('D1', 'D10')
        for key, val in [('document_id', 'D1'), ('document_type', 'title'), ('sha256', '1' * 64),
                         ('sha256', '2' * 64), ('sha256', 'oops'), ('review_state', 'reviewed_by_lawyer')]:
            original = deepcopy(self.m)
            self.m['documents'][-1][key] = val
            self.assert_rejected()
            self.m = original

    def test_linear_history_and_reuse(self):
        supersede(self.m, 'D1', 'D2')
        self.assert_rejected()
        self.assert_rejected('D10', 'D2')
        self.m['documents'].append({'document_id': 'D3', 'document_type': 'offer',
                                    'review_state': 'unreviewed', 'sha256': '4' * 64})
        self.assert_rejected('D1', 'D3')
        self.assertEqual(supersede(self.m, 'D2', 'D3')['revision'], 3)
        self.assertFalse(validation_errors(self.m))
        for key, val in [('supersedes', 'D1'), ('logical_document_id', 'D10'),
                         ('revision', 9), ('sha256', '5' * 64)]:
            copy = deepcopy(self.m)
            copy['documents'][-1][key] = val
            self.assertTrue(validation_errors(copy))
        self.m['revision_history'].clear()
        self.assertTrue(validation_errors(self.m))

    def test_historical_approval_cannot_be_reused_and_summary_is_redacted(self):
        req = self.m['requirements'][2]
        req.update(source_document_id='D10', lender_written_approval_ref='D1',
                   decision_facility_id='F1', lender_decision_scope='Internal decision')
        supersede(self.m, 'D1', 'D2')
        self.assertNotIn('decision_facility_id', req)
        self.assertNotIn('lender_written_approval_ref', req)
        self.assertNotIn('Internal decision', str(summary(self.m)))
        self.assertEqual(self.m['revision_history'][0]['prior_requirements'][2]['lender_decision_scope'],
                         'Internal decision')

    def test_observation_and_lineage_tampering(self):
        supersede(self.m, 'D1', 'D2')
        for key, val in [('document_sha256', '9' * 64), ('document_revision', True),
                         ('superseded_by', 'D10')]:
            copy = deepcopy(self.m)
            copy['fact_observations']['rent'][0][key] = val
            self.assertTrue(validation_errors(copy))
        self.m['revision_history'].append(deepcopy(self.m['revision_history'][0]))
        self.assertTrue(validation_errors(self.m))

    def test_legacy_snapshot_updates_on_copy(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            original = new_matter('SYN-02', 'Wales', 'purchase')
            for n in (1, 2):
                (root / f'{n}.txt').write_text(f'Loan amount: £{n}00,000.00')
            ingest_into(original, root / '1.txt', 'OfferA', 'lender_offer')
            path = root / 'matter.json'
            write_matter(path, original)
            working = read_matter(path)
            ingest_into(working, root / '2.txt', 'OfferB', 'lender_offer')
            supersede(working, 'OfferA', 'OfferB')
            self.assertEqual(read_matter(path), original)
            write_matter(path, working, expected_revision=digest(original))
            self.assertEqual(verify_audit(path)['events'], 2)
            self.assertEqual(read_matter(path), working)
            self.assertNotIn('revision_history', original)
