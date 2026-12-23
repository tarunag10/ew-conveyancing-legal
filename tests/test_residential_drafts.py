"""R1 working papers must stay separate from blank communication templates."""
from copy import deepcopy
import unittest

from conveyancing_skill.matter_store import MatterError
from conveyancing_skill.residential_drafts import drafts, lender_question_template, seller_reply_template


class PrivateResidentialDrafts(unittest.TestCase):
    def setUp(self):
        self.report = dict(
            matter_id='DEMO-OBSIDIAN', role='buyer', registration='registered',
            tenure='freehold', jurisdiction='England', routes=['RP01'],
            evidence=[dict(key='core_title', document_id='D2', revision=2, locator='entry 8')],
            findings=[dict(id='GAP-01', stage='title', title='Missing deed', action='Obtain the original')],
        )

    def test_purchase_and_registration_cross_references(self):
        before = deepcopy(self.report)
        pack = drafts(self.report)
        self.assertEqual(self.report, before)
        self.assertEqual(pack, drafts(before))
        self.assertEqual(set(pack), {'BUY', 'CMP', 'REG'})
        for code in ('BUY007', 'BUY010', 'BUY012', 'BUY021'):
            self.assertIn(code, pack['BUY'])
        self.assertIn('CMP005', pack['CMP'])
        self.assertIn('REG001', pack['REG'])
        self.assertIn('AP1', pack['REG'])
        for text in pack.values():
            for phrase in ('Private working draft', 'D2', 'entry 8', 'revision `2`', 'GAP-01',
                           'Obtain the original', 'Human review pending'):
                self.assertIn(phrase, text)

    def test_seller_reply_cannot_inherit_internal_information(self):
        blank = seller_reply_template()
        self.report.update(role='seller', routes=['RP02'], private_advice='privileged-canary')
        self.report['findings'][0]['action'] = 'private-ledger-canary'
        self.report['evidence'][0]['locator'] = 'privileged-note-canary'
        pack = drafts(self.report)
        self.assertEqual(set(pack), {'SEL', 'CMP', 'REG'})
        for code in ('SEL006', 'SEL009', 'SEL021'):
            self.assertIn(code, pack['SEL'])
        self.assertIn('discharge evidence outstanding', pack['SEL'])
        self.assertIn('seller obligations', pack['REG'])
        self.assertIn('private-ledger-canary', pack['CMP'])
        self.assertNotIn('privileged-canary', ''.join(pack.values()))
        self.assertEqual(blank, seller_reply_template())
        for text in (blank, lender_question_template()):
            for term in ('DEMO-OBSIDIAN', 'canary', 'GAP-01', 'RP02', 'D2', 'Missing deed'):
                self.assertNotIn(term, text)

    def test_cashback_and_lender_scope(self):
        self.report.update(routes=['RP04', 'RP17'], evidence=[
            dict(key='cashback_pence', document_id='D7', revision=1, locator='page 4'),
            dict(key='disclosed_cashback_pence', document_id='D7', revision=1, locator='page 1')])
        buyer = drafts(self.report)['BUY']
        lender = drafts(dict(self.report, role='lender'))
        self.assertEqual(set(lender), {'CMP', 'REG'})
        for text in (buyer, lender['CMP']):
            for term in ('page 1', 'page 4', 'cashback', 'permitted advance',
                         'this facility and offer revision', 'separate representation'):
                self.assertIn(term, text)
        self.assertIn('cashback', lender_question_template())
        self.assertNotIn('D7', lender_question_template())
        self.assertIn('ranking', lender['REG'])

    def test_route_and_missing_data(self):
        self.report.update(jurisdiction='Wales', tenure='leasehold', registration='unregistered',
                           routes=['RP21'], findings=[], evidence=[])
        text = drafts(self.report)['REG']
        self.assertIn('LTT', text)
        self.assertNotIn('SDLT', text)
        self.assertIn('FR1', text)
        self.assertNotIn('AP1', text)
        self.assertIn('lease', text)
        self.assertIn('No evidence supplied', text)
        self.assertIn('Review the underlying evidence', text)
        self.assertIn('community statement', drafts(dict(self.report, tenure='commonhold'))['BUY'])

    def test_mark_replaced_or_inapplicable_sources_on_every_review_sheet(self):
        for status in ('superseded', 'wrong_source_type', 'current'):
            self.report['evidence'][0]['status'] = status
            for text in drafts(self.report).values():
                self.assertIn(f'`entry 8` · `{status}`', text)

    def test_reject_mixed_roles_or_missing_revision(self):
        for invalid in ('buyer,seller', ['seller', 'buyer'], None):
            with self.assertRaises(MatterError):
                drafts(dict(self.report, role=invalid))
        self.report['evidence'][0]['revision'] = None
        with self.assertRaises(MatterError):
            drafts(self.report)

    def test_untrusted_markdown_cannot_add_headings_or_active_image(self):
        self.report['evidence'][0]['locator'] = 'p.3`\n# Injected\n![test](https://example.invalid)'
        for text in drafts(self.report).values():
            self.assertNotIn('\n# Injected', text)
            self.assertNotIn('\n![', text)
            self.assertIn('No external action authorised', text)
