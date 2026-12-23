"""Exercise the actual CLI, including persisted revisions and report projections."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

from conveyancing_skill.matter_store import read_matter, verify_audit
from conveyancing_skill.workbench import main

INPUT = Path(__file__).resolve().parents[1] / 'examples/matters/DEMO-014/input'


class EvidenceWorkbench(unittest.TestCase):
    def command(self, action, *args, code=0):
        output, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            result = main([action, str(self.matter), *map(str, args)])
        self.assertEqual(result, code, errors.getvalue())
        return json.loads(errors.getvalue() if code == 2 else output.getvalue())

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.matter = self.folder / 'demo.json'
        self.command('init', '--matter-id', 'DEMO-014', '--jurisdiction', 'England',
                     '--transaction-type', 'purchase')
        for doc, kind, name in [('D1', 'contract', 'contract'), ('D4', 'lender_offer', 'offer-1'),
                                ('D5', 'charge', 'charge')]:
            self.command('add-document', INPUT / (name + '.txt'), '--id', doc, '--type', kind)
        self.command('update-data', '--patch', INPUT / 'patch.json')

    def replace(self, old='D4', code=0):
        return self.command('add-document', INPUT / 'offer-2.txt', '--id', 'D4b',
                            '--type', 'lender_offer', '--supersedes', old, code=code)

    def patch_funds(self, edit, code=0):
        funds = json.loads((INPUT / 'patch.json').read_text())['financials']
        edit(funds)
        patch = self.folder / 'patch.json'
        patch.write_text(json.dumps({'financials': funds}))
        self.command('update-data', '--patch', patch, code=code)

    def test_revision_reopens_only_linked_evidence(self):
        original = self.command('review')
        self.assertEqual(original['requirements']['open'], 0)
        self.assertEqual(original['financial_reconciliation']['state'], 'reconciled_arithmetically_only')
        self.replace()
        record = read_matter(self.matter)
        self.assertEqual(record['requirements'][1]['status'], 'verified')
        self.assertEqual(record['requirements'][0]['status'], 'outstanding')
        updated = self.command('review')
        self.assertEqual(updated['requirements']['open'], 1)
        self.assertEqual(updated['requirements']['untriaged_text_candidates'], 2)
        self.assertEqual(updated['evidence_revisions']['stale_requirements'], ['COND7'])
        self.assertEqual(updated['financial_reconciliation']['state'], 'stale_evidence')
        ids = {i['id'] for i in updated['issues']}
        self.assertIn('FUNDS-STALE', ids)
        self.assertNotIn('FACT-LOAN_AMOUNT', ids)
        self.assertNotIn('DOC-VERSION-LENDER_OFFER', ids)
        self.assertFalse(updated['ready_to_release_funds'])
        self.assertEqual(verify_audit(self.matter)['events'], 6)
        page = self.folder / 'dashboard.html'
        self.command('dashboard', '--output', page)
        for content in [page.read_text(), self.command('report-md')['markdown']]:
            for term in ['D4b', 'COND7', 'stale_evidence']:
                self.assertIn(term, content)

    def test_rejected_replacement_does_not_write(self):
        before = self.matter.read_bytes()
        self.replace('D1', code=2)
        self.replace('MISSING', code=2)
        self.assertEqual(self.matter.read_bytes(), before)
        self.assertEqual(verify_audit(self.matter)['events'], 5)

    def test_cannot_cite_retired_offer_as_new_evidence(self):
        self.replace()
        self.command('add-observation', '--field', 'loan_amount', '--value', '300000',
                     '--document-id', 'D4', '--locator', 'line 2', code=2)
        self.command('add-observation', '--field', 'loan_amount', '--value', '290000',
                     '--document-id', 'D4b', '--locator', 'line 2')
        obs = read_matter(self.matter)['fact_observations']['loan_amount'][-1]
        self.assertEqual(obs['document_revision'], 2)

    def test_balanced_but_wrong_payees(self):
        def swap(funds):
            a, b = funds['ledger']['actual'][-2:]
            a['party_id'], b['party_id'] = b['party_id'], a['party_id']
        self.patch_funds(swap)
        result = self.command('accounting')
        self.assertEqual(result['funding_shortfall_positive'], '0.00')
        self.assertEqual(result['state'], 'discrepancy_or_funding_gap')
        self.assertTrue(result['ledger']['discrepancies'])
        self.assertIn('FUNDS-RECON', [i['id'] for i in self.command('review')['issues']])

    def test_invalid_lines_refused_before_save(self):
        before = self.matter.read_bytes()
        self.patch_funds(lambda f: f['ledger']['actual'][0].update(pence=True), code=2)
        self.assertEqual(self.matter.read_bytes(), before)

    def test_partial_updates_cannot_drop_checks_after_replacement(self):
        self.replace()
        before = self.matter.read_bytes()
        for field in ('ledger', 'source_document_ids'):
            self.patch_funds(lambda f: f.pop(field), code=2)
        patch = self.folder / 'update.json'
        for text in ('{"requirements":[]}', '{"dates":{"a":1,"a":2}}',
                     '{"dates":{"a":NaN}}', '[]'):
            patch.write_text(text)
            self.command('update-data', '--patch', patch, code=2)
        self.assertEqual(self.matter.read_bytes(), before)
        self.assertEqual(verify_audit(self.matter)['events'], 6)

    def test_schema_covers_saved_revision_and_ledger(self):
        self.replace()
        record = read_matter(self.matter)
        schema = json.loads((INPUT.parents[3] / 'schemas/workbench-matter.schema.json').read_text())
        definitions = schema['$defs']
        ledger = record['financials']['ledger']
        for name, row in [('revisionEvent', record['revision_history'][0]), ('ledger', ledger),
                          *[('ledgerLine', line) for line in ledger['expected'] + ledger['actual']]]:
            self.assertEqual(set(row), set(definitions[name]['required']))
        categories = definitions['ledgerLine']['properties']['category']['enum']
        self.assertTrue(all(row['category'] in categories for row in ledger['actual']))

    def test_refresh_funding_independently_from_lender_condition(self):
        self.replace()

        def refresh(funds):
            funds['source_document_ids'] = ['D1', 'D4b']
            funds['lender_net_advance'] = '280000.00'
            for side in ('expected', 'actual'):
                funds['ledger'][side][0]['pence'] = 28000000

        self.patch_funds(refresh)
        result = self.command('review')
        self.assertEqual(result['financial_reconciliation']['state'], 'discrepancy_or_funding_gap')
        self.assertEqual(result['financial_reconciliation']['funding_shortfall_positive'], '20000.00')
        self.assertEqual(result['evidence_revisions']['stale_requirements'], ['COND7'])
        self.assertFalse(result['ready_to_release_funds'])

    def test_extraction_and_hash_use_the_same_bytes(self):
        from hashlib import sha256
        from unittest.mock import patch
        from conveyancing_skill import matter_intelligence

        path = self.folder / 'changing.txt'
        original = (INPUT / 'offer-2.txt').read_bytes()
        path.write_bytes(original)
        parse = matter_intelligence._pages

        def change_file(data, extension):
            path.write_text('Different content on disk')
            return parse(data, extension)

        with patch.object(matter_intelligence, '_pages', change_file):
            self.command('add-document', path, '--id', 'D6', '--type', 'lender_offer')
        record = read_matter(self.matter)
        self.assertEqual(record['documents'][-1]['sha256'], sha256(original).hexdigest())
        self.assertTrue(any(o['document_id'] == 'D6' and o['document_sha256'] == sha256(original).hexdigest()
                            for o in record['fact_observations']['loan_amount']))
