"""End-to-end tests for separate, private residential matter records."""
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
import io
import json
import runpy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from conveyancing_skill.matter_store import new_matter, write_matter, verify_audit, read_matter, validate_matter
from conveyancing_skill.matter_intelligence import ingest_into
from conveyancing_skill.matter_outputs import draft, DRAFTS
from conveyancing_skill.matter_rules import review
from conveyancing_skill.revisions import supersede
from conveyancing_skill.transaction import transaction, offline, record
from conveyancing_skill.workbench import main
from conveyancing_skill.residential import project, append, render, ROUTES


build = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'examples/residential/replay.py'))['build']


class ResidentialWorkbench(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.m = new_matter('RP-DEMO', 'England', 'purchase')

    def test_missing_deed_remains_open(self):
        append(self.m, dict(id='first', role='buyer', tenure='freehold', registration='registered',
                            financed=False, routes=['RP01'], observations={}))
        self.assertIn('RES-RP01', [f['id'] for f in project(self.m)['findings']])

    def test_every_route_role_and_variant_through_real_ingestion(self):
        for code, route in ROUTES.items():
            for role in route['roles']:
                for variant in ('clean', 'adverse'):
                    with self.subTest(code=code, role=role, variant=variant):
                        m = build(self.root, role, code, variant)
                        self.assertEqual(validate_matter(m), [])
                        report = project(m)
                        self.assertFalse(report['authorised'])
                        self.assertEqual(report['external_actions'], [])
                        expected = [] if variant == 'clean' else ['RES-' + code]
                        self.assertEqual([item['id'] for item in report['findings']], expected)
                        self.assertEqual(report, project(m))
                        self.assertTrue(render(report, 'REG'))

    def test_correction_and_replacement_reopen_only_affected_checks(self):
        m = build(self.root, 'buyer', 'RP01', 'clean')
        profile = 'registered-freehold-purchase'
        batch = m['residential'][0]
        source = batch['observations']['operative_transfer_id']
        record(m, profile, [dict(id='decision', kind='review', stage='title', reviewer='Demo', date='2026-12-23',
                                 note='Title comparison', decision='reviewed',
                                 references=[dict(document_id=source['document_id'], locator='line 2')])])
        file = self.root / 'new.txt'
        file.write_text('Fictional revised transfer TR-01', encoding='utf-8')
        replacement = ingest_into(m, file, 'NEW', 'deed')['document']
        supersede(m, source['document_id'], 'NEW')
        self.assertFalse(append(m, batch))
        with self.assertRaises(ValueError):
            append(m, dict(batch, id='new-batch'))
        tx = transaction(m, profile, '2026-12-23')
        self.assertEqual(tx['residential'], project(m))
        title = next(s for s in tx['stages'] if s['id'] == 'title')
        self.assertEqual(title['status'], 'stale')
        self.assertIn('RES-RP01', title['issue_ids'])
        self.assertEqual(title['action_ids'].count('RES-RP01'), 1)
        self.assertIn('superseded', offline(tx))
        updated = dict(source, document_id='NEW', revision=2, sha256=replacement['sha256'])
        append(m, dict(batch, id='new-batch', observations={'operative_transfer_id': updated}))
        self.assertEqual(project(m)['findings'], [])
        self.assertEqual(len(m['residential']), 2)
        self.assertTrue(transaction(m, profile, '2026-12-23')['stages'][4]['decision']['stale'])

    def test_scope_hash_and_role_are_enforced_atomically(self):
        m = build(self.root, 'seller', 'RP02', 'clean')
        batch = m['residential'][0]
        before = deepcopy(m)
        obs = batch['observations']['charge_id']
        for patch in [dict(role='buyer'), dict(financed=1), dict(routes=['RP99']), dict(routes=['RP02'] * 2),
                      dict(observations={'core_offer': obs}), dict(observations={'charge_id': dict(obs, revision=True)}),
                      dict(observations={'charge_id': dict(obs, sha256='0' * 64)}),
                      dict(observations={'charge_id': dict(obs, locator=' ')})]:
            with self.assertRaises(ValueError):
                append(m, dict(batch, id='later', **patch))
        with self.assertRaises(ValueError):
            append(m, dict(batch, observations={}))
        self.assertEqual(m, before)
        self.assertTrue(validate_matter(dict(m, roles=['seller', 'buyer'])))
        self.assertTrue(validate_matter(dict(m, residential=[])))
        legacy = dict(m)
        del legacy['residential']
        self.assertEqual(validate_matter(legacy), [])

    def test_one_source_cannot_substitute_for_two(self):
        m = build(self.root, 'buyer', 'RP01', 'clean')
        docs = {d['document_id']: d for d in m['documents']}
        observations = m['residential'][0]['observations']
        title = observations['core_title']
        contract = observations['core_contract']
        contract['sha256'] = docs[contract['document_id']]['sha256'] = title['sha256']
        self.assertEqual(set(project(m)['missing_core']), {'core_title', 'core_contract'})

    def test_matched_release_for_an_unrelated_title_still_fails(self):
        m = build(self.root, 'seller', 'RP02', 'clean')
        for field in ('charged_title', 'release_title'):
            m['residential'][0]['observations'][field]['value'] = 'OTHER'
        self.assertEqual(project(m)['findings'][0]['id'], 'RES-RP02')

    def cli(self, *args, expected=0):
        out = io.StringIO()
        error = io.StringIO()
        with redirect_stdout(out), redirect_stderr(error):
            rc = main(list(map(str, args)))
        self.assertEqual(rc, expected, error.getvalue())
        return json.loads((error if expected else out).getvalue())

    def test_cli_seller_privacy_audit_idempotency_and_rollback(self):
        m = build(self.root, 'seller', 'RP02', 'adverse')
        batch = m.pop('residential')[0]
        batch['observations']['release_kind']['locator'] = 'Private advice XYZ'
        matter = self.root / 'matter.json'
        path = self.root / 'batch.json'
        path.write_text(json.dumps(batch), encoding='utf-8')
        write_matter(matter, m, 'start')
        self.assertTrue(self.cli('residential', matter, '--intake')['documents'])
        for expected in (True, False):
            self.assertIs(self.cli('record-residential', matter, '--input', path)['added'], expected)
        self.assertEqual(verify_audit(matter)['events'], 2)
        saved = read_matter(matter)
        report = self.cli('residential', matter)
        self.assertEqual(report, project(saved))
        self.assertIn('wrong_source_type', json.dumps(report))
        self.assertIn('Private advice XYZ', self.cli('residential', matter, '--draft', 'SEL')['markdown'])
        self.assertNotIn('Private advice XYZ', self.cli('residential', matter, '--draft', 'REPLY')['markdown'])
        for kind in DRAFTS:
            self.assertNotIn('Private advice XYZ', json.dumps(draft(saved, review(saved), kind)))
        self.cli('residential', matter, '--draft', 'BUY', expected=2)
        self.cli('residential', matter, '--draft', 'REFERRAL', expected=2)
        path.write_text(json.dumps(dict(batch, role='buyer')), encoding='utf-8')
        self.cli('record-residential', matter, '--input', path, expected=2)
        self.assertEqual(read_matter(matter), saved)
        self.assertEqual(verify_audit(matter)['events'], 2)

    def test_scope_cannot_be_switched_by_the_transaction_cli(self):
        m = build(self.root, 'seller', 'RP02', 'clean')
        with self.assertRaises(ValueError):
            transaction(m, 'registered-freehold-purchase', '2026-12-23')
        with self.assertRaises(ValueError):
            transaction(m, 'leasehold-sale', '2026-12-23')
        result = transaction(m, 'registered-freehold-sale', '2026-12-23')
        self.assertEqual(result['residential']['role'], 'seller')

    def test_later_route_does_not_erase_an_earlier_problem(self):
        m = build(self.root, 'buyer', 'RP04', 'adverse')
        batch = m['residential'][0]
        append(m, dict(batch, id='new-route', routes=['RP01'], observations={}))
        report = project(m)
        self.assertEqual(report['routes'], ['RP01', 'RP04'])
        self.assertEqual([f['id'] for f in report['findings']], ['RES-RP01', 'RES-RP04'])
        self.assertIn('cashback', render(report, 'REFERRAL'))
        self.assertNotIn('DOC-', render(report, 'REFERRAL'))
        self.assertEqual(len(report['findings'][1]['evidence_refs']), 5)

    def test_cross_stage_corrections_invalidate_only_active_dependencies(self):
        for code, role, stage in [('RP24', 'buyer', 'precompletion'), ('RP05', 'seller', 'exchange'),
                                  ('RP01', 'buyer', 'precompletion')]:
            with self.subTest(code=code):
                m = build(self.root, role, code, 'clean')
                profile = 'registered-freehold-' + ('purchase' if role == 'buyer' else 'sale')
                batch = m['residential'][0]
                ref = batch['observations']['core_title']
                record(m, profile, [dict(id='decision', kind='review', stage=stage, reviewer='Demo',
                                         date='2026-12-23', note='Prior review', decision='reviewed',
                                         references=[dict(document_id=ref['document_id'], locator='line 2')])])
                contract = deepcopy(batch['observations']['core_contract'])
                contract['value']['completion_date'] = '2027-01-16'
                append(m, dict(batch, id='correction', observations={'core_contract': contract}))
                tx = transaction(m, profile, '2026-12-23')
                decision = next(s['decision'] for s in tx['stages'] if s['id'] == stage)
                self.assertEqual(decision['stale'], code != 'RP01')

    def test_enquiry_candidates_include_residential_concerns_once(self):
        m = build(self.root, 'seller', 'RP02', 'adverse')
        report = review(m)
        rows = [r for r in report['enquiries']['candidates'] if r['issue_id'] == 'RES-RP02']
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]['sources'])
        self.assertEqual(report['enquiries']['items'], [])
        self.assertNotIn(rows[0]['question'], json.dumps(draft(m, report, 'enquiry-follow-ups')))
