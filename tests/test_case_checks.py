import io
import json
import unittest
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from conveyancing_skill.case_checks import append, assess, project
from conveyancing_skill.matter_intelligence import ingest_into
from conveyancing_skill.matter_store import new_matter, read_matter, write_matter, verify_audit
from conveyancing_skill.matter_rules import review
from conveyancing_skill.leasehold_review import ROUTES, GATES
from conveyancing_skill.revisions import supersede
from conveyancing_skill.transaction import transaction, offline, record
from conveyancing_skill.workbench import main

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / 'examples/leasehold/routes.json').read_text())


class CaseChecks(unittest.TestCase):
    def test_leasehold_matrix(self):
        register = (ROOT / 'docs/implementation/matters.md').read_text()
        self.assertEqual(len(CASES), 15)
        self.assertEqual(set(CASES), set(ROUTES))
        outputs = set()
        for code, variants in CASES.items():
            with self.subTest(code=code):
                result = assess(code, variants['clean'], 'England')
                self.assertFalse(result['findings'])
                self.assertFalse(result['authorised'])
                self.assertIn(result['action'], next(line for line in register.splitlines() if code in line))
                outputs.update(result['outputs'])
                self.assertTrue(assess(code, variants['adverse'], 'England')['findings'])
                for key in variants['clean']:
                    facts = variants['clean'].copy()
                    del facts[key]
                    self.assertTrue(assess(code, facts, 'England')['findings'], key)
        self.assertEqual(outputs, {f'LHD{i:03}' for i in range(1, 36)})

    def test_jurisdiction_term_and_independent_events(self):
        self.assertTrue(assess('LH11', CASES['LH11']['clean'], 'Wales')['findings'])
        self.assertEqual(assess('LH03', CASES['LH03']['clean'], 'England')['illustrative_expiry'], '2088-12-31')
        self.assertTrue(assess('LH03', dict(CASES['LH03']['clean'], years=True), 'England')['findings'])
        for code, gates in GATES.items():
            f = CASES[code]['clean'].copy()
            f[gates[-1]] = f[gates[0]]
            self.assertTrue(assess(code, f, 'England')['findings'])

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.m = new_matter('CASE-001', 'England', 'purchase')
        facts = CASES['LH15']['clean'].copy()
        sources = {}
        for key, value in facts.items():
            identifier = value if key in GATES['LH15'] else 'SRC-' + key
            sources[key] = self.add(key, identifier)
        self.item = dict(id='event-1', subject='unit-1', previous=None, code='LH15', facts=facts, sources=sources)

    def add(self, key, identifier):
        source = self.root / (identifier + '.txt')
        source.write_text('Fictional evidence ' + identifier)
        d = ingest_into(self.m, source, identifier, key)['document']
        return dict(document_id=identifier, locator='line 1', sha256=d['sha256'], revision=d['revision'])

    def test_immutable_corrections_and_revision_replay(self):
        item = self.item
        self.assertTrue(append(self.m, item))
        self.assertFalse(append(self.m, item))
        with self.assertRaises(ValueError):
            append(self.m, dict(item, id='late'))
        other = dict(item, subject='unit-2', id='second', facts={}, sources={})
        append(self.m, other)
        profile = 'leasehold-purchase'
        record(self.m, profile, [dict(id='audit', stage='registration', kind='review', date='2026-12-22',
                                      decision='reviewed', reviewer='Demo', note='Review receipt',
                                      references=[dict(document_id='NOT', locator='line 1')])])
        ref = self.add('receipt', 'NEW')
        supersede(self.m, 'REC', 'NEW')
        ref['revision'] = 2
        tx = transaction(self.m, profile, '2026-12-23')
        self.assertEqual(tx['case_checks'][0]['stale'], ['receipt'])
        self.assertTrue(tx['stages'][13]['decision']['stale'])
        self.assertIn('CASE-LH15-unit-1', offline(tx))
        self.assertIn('CASE-LH15-unit-2', tx['stages'][13]['action_ids'])
        fixed = dict(item, id='update', previous='event-1', facts=dict(item['facts'], receipt='NEW'),
                     sources=dict(item['sources'], receipt=ref))
        append(self.m, fixed)
        self.assertEqual([r['status'] for r in project(self.m)], ['awaiting_review', 'open'])
        self.assertEqual(len(self.m['case_checks']), 3)

    def test_refuse_wrong_evidence_without_mutation(self):
        before = deepcopy(self.m)
        for change in [dict(revision=True), dict(locator=' '), dict(sha256='0' * 64)]:
            bad = deepcopy(self.item)
            bad['sources']['receipt'].update(change)
            with self.assertRaises(ValueError):
                append(self.m, bad)
        self.item['sources']['receipt'] = self.item['sources']['notice']
        self.item['facts']['receipt'] = 'NOT'
        with self.assertRaises(ValueError):
            append(self.m, self.item)
        self.assertEqual(self.m, before)

    def test_cli_history_and_triage(self):
        file, payload = self.root / 'matter.json', self.root / 'record.json'
        write_matter(file, self.m, 'new')
        for part in ('facts', 'sources'):
            del self.item[part]['receipt']
        payload.write_text(json.dumps(self.item))
        for action in ['record-check', 'record-check', 'case-checks']:
            out = io.StringIO()
            with redirect_stdout(out), redirect_stderr(out):
                args = [action, str(file)] + (['--input', str(payload)] if action == 'record-check' else [])
                self.assertEqual(main(args), 0, out.getvalue())
        self.assertEqual(verify_audit(file)['events'], 2)
        self.assertEqual(json.loads(out.getvalue())['checks'][0]['status'], 'open')
        self.assertIn('CASE-LH15-unit-1', [x['issue_id'] for x in review(read_matter(file))['enquiries']['candidates']])

    def test_every_scenario_via_workbench(self):
        stages = {s['id'] for s in json.loads((ROOT / 'knowledge/workflows/stages.json').read_text())}
        vectors = dict(CASES)
        for path in ('commercial/reviews.json', 'specialist/routes.json'):
            vectors.update(json.loads((ROOT / 'examples' / path).read_text()))
        self.assertEqual(len(vectors), 126)
        source = self.root / 'facts.json'
        for code, pair in vectors.items():
            for variant in ('clean', 'adverse'):
                with self.subTest(code=code, variant=variant):
                    source.write_text(json.dumps(pair[variant]))
                    out = io.StringIO()
                    with redirect_stdout(out), redirect_stderr(out):
                        rc = main(['scenario', code, '--jurisdiction', pair.get('jurisdiction', 'England'),
                                   '--input', str(source)])
                    self.assertEqual(rc, 0, out.getvalue())
                    report = json.loads(out.getvalue())
                    self.assertIn(report['stage'], stages)
                    self.assertEqual(bool(report['findings']), variant == 'adverse')
                    self.assertFalse(report['authorised'])

    def test_lease_chain_variations_and_location(self):
        facts = json.loads((ROOT / 'examples/leasehold/intake.json').read_text())
        self.assertFalse(assess('LHD', facts, 'England')['findings'])
        self.assertTrue(assess('LHD', facts, 'Wales')['findings'])
        facts['instruments'][1]['lease'] = 'WRONG'
        self.assertIn('VAR-1', str(assess('LHD', facts, 'England')['findings']))
        facts['instruments'].pop()
        self.assertIn('VAR-1', str(assess('LHD', facts, 'England')['findings']))
