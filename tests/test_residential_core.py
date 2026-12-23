import json
import unittest
from copy import deepcopy
from pathlib import Path

from conveyancing_skill.residential_core import compare, required


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.examples = json.loads((Path(__file__).resolve().parents[1] / 'examples/residential/core.json')
                                   .read_text(encoding='utf-8'))

    def check(self, role, facts, financed=True):
        return compare(role, 'freehold', 'registered', financed, facts)

    def test_every_source_and_nested_value_required(self):
        for role, facts in self.examples.items():
            self.assertEqual(self.check(role, facts), [])
            self.assertEqual(list(facts), list(required(role, 'freehold', 'registered', True)))
            for source, observation in facts.items():
                reduced = facts.copy()
                del reduced[source]
                issues = self.check(role, reduced)
                self.assertEqual(len(issues), 1)
                self.assertEqual(issues, self.check(role, reduced))
                for field in observation:
                    with self.subTest(role=role, source=source, field=field):
                        modified = dict(facts, **{source: dict(observation, **{field: None})})
                        self.assertTrue(self.check(role, modified))

    def test_buyer_mismatches_and_private_data(self):
        buyer = self.examples['buyer']
        buyer['core_searches'].update(plan='DIFFERENT', open_results=['A'])
        buyer['core_offer'].update(occupiers=['S1', 'S2'], price_pence=40000001)
        buyer['core_authority'].update(sellers=['S2'])
        buyer['core_replies'].update(restrictions=[])
        before = deepcopy(buyer)
        findings = self.check('buyer', buyer)
        self.assertEqual({row['id'] for row in findings},
                         {'CORE-BUYER-SEARCHES-PLAN', 'CORE-BUYER-SEARCHES-OPEN-RESULTS',
                          'CORE-BUYER-OFFER-OCCUPIERS', 'CORE-BUYER-OFFER-PRICE-PENCE',
                          'CORE-BUYER-AUTHORITY-SELLERS', 'CORE-BUYER-REPLIES-RESTRICTIONS'})
        self.assertEqual(buyer, before)
        self.assertNotIn('DIFFERENT', json.dumps(findings))

    def test_seller_disclosure_execution_vacancy_and_redemption(self):
        seller = self.examples['seller']
        seller['core_disclosure']['unanswered'] = ['Q1']
        seller['core_signing']['authorised_signers'] = ['S2']
        seller['core_vacancy']['remaining_occupiers'] = ['S1']
        seller['core_redemption'].update(release_routes=['OTHER'], statement_until='2027-01-14')
        self.assertEqual({row['id'] for row in self.check('seller', seller)},
                         {'CORE-SELLER-DISCLOSURE-UNANSWERED', 'CORE-SELLER-SIGNING-AUTHORISED-SIGNERS',
                          'CORE-SELLER-POSSESSION', 'CORE-SELLER-RELEASE-SCOPE', 'CORE-SELLER-STATEMENT-EXPIRED'})

    def test_lender_scope_and_duplicate_identifiers(self):
        lender = self.examples['lender']
        lender['core_security']['estates'].reverse()
        self.assertEqual(self.check('lender', lender), [])
        lender['core_security']['estates'] = ['FICT-A', 'FICT-A']
        lender['core_security']['facility'] = 'NEW'
        lender['core_mandate']['representation'] = 'joint'
        lender['core_offer']['price_pence'] = True
        self.assertEqual(len(self.check('lender', lender)), 4)
        lender['core_disclosure'] = {'private': 'PRIVILEGED'}
        findings = self.check('lender', lender)
        self.assertEqual(findings[0]['id'], 'CORE-LENDER-SCOPE')
        self.assertNotIn('PRIVILEGED', json.dumps(findings))

    def test_cash_routes_do_not_hide_existing_charge(self):
        buyer = self.examples['buyer']
        del buyer['core_offer']
        self.assertEqual(self.check('buyer', buyer, False), [])
        seller = self.examples['seller']
        del seller['core_redemption']
        self.assertEqual(self.check('seller', seller, False)[0]['id'], 'CORE-SELLER-CHARGE-SCOPE')
        seller['core_title']['charges'] = []
        self.assertEqual(self.check('seller', seller, False), [])

    def test_invalid_scope_rejected(self):
        for args in [('joint', 'freehold', 'registered', True), ('buyer', 'other', 'registered', True),
                     ('seller', 'freehold', 'unknown', True), ('lender', 'freehold', 'registered', False),
                     ('seller', 'freehold', 'registered', 1)]:
            with self.assertRaises(ValueError):
                required(*args)

    def test_unregistered_and_tenure_evidence(self):
        for tenure, key, data in [('leasehold', 'core_lease', dict(outstanding_consents=[])),
                                  ('commonhold', 'core_community', dict(statement_version='V1', currency='current'))]:
            buyer = deepcopy(self.examples['buyer'])
            buyer['core_title'].update(tenure=tenure, registration='unregistered')
            args = 'buyer', tenure, 'unregistered', True, buyer
            self.assertEqual(len(compare(*args)), 2)
            extent = dict(estates=['FICT-A', 'FICT-B'], plan='PLAN-1')
            buyer[key] = dict(extent, **data)
            buyer['core_chain'] = dict(extent, sellers=['S1'], missing_links=[])
            self.assertEqual(compare(*args), [])
            buyer['core_chain']['missing_links'] = ['LINK-1']
            self.assertEqual(compare(*args)[0]['stage'], 'title')
