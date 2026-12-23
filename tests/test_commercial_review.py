import json
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import unittest

from conveyancing_skill.commercial_review import review, RULES
from conveyancing_skill.commercial_tax import bands, RATES

EXAMPLES = json.loads((Path(__file__).resolve().parents[1] / 'examples/commercial/reviews.json').read_text())


class CommercialTests(unittest.TestCase):
    def test_all_routes(self):
        self.assertEqual(set(EXAMPLES), set(RULES) | {'TAX'})
        self.assertEqual(len(EXAMPLES), 46)
        for code, cases in EXAMPLES.items():
            with self.subTest(code=code):
                before = deepcopy(cases)
                result = review(code, cases['clean'], 'England')
                self.assertEqual(result['findings'], [])
                self.assertFalse(result['authorised'])
                self.assertTrue(review(code, cases['adverse'], 'England')['findings'])
                self.assertTrue(review(code, {}, 'England')['findings'])
                self.assertTrue(review(code, cases['clean'], 'unknown')['findings'])
                self.assertEqual(cases, before)

    def test_unit_missing_in_either_direction(self):
        for key in ('schedule', 'leases', 'cpse', 'accounts', 'inspection'):
            f = deepcopy(EXAMPLES['CA01']['clean'])
            f[key].append(dict(f[key][0], unit='U2'))
            result = review('CA01', f, 'England')
            self.assertTrue(any('U2' in i for i in result['findings']))
            self.assertEqual(len(result['details']['units']), 2)
            f[key][-1]['unit'] = 'U1'
            self.assertTrue(any('duplicate' in i for i in review('CA01', f, 'England')['findings']))

    def test_mixed_use_and_vat(self):
        f = deepcopy(EXAMPLES['CA03']['clean'])
        f['inspection'][0]['occupation'] = 'residential'
        f['vat'] = 'unknown'
        result = review('CA03', f, 'England')
        self.assertEqual(result['details']['cpse_candidates'], ['CPSE.1', 'CPSE.2', 'CPSE.6'])
        self.assertTrue(any('VAT' in i for i in result['findings']))
        self.assertTrue(any('inspection' in i for i in result['findings']))

    def test_separate_lease_gates(self):
        f = deepcopy(EXAMPLES['CL14']['clean'])
        f['draft'].update(plan='P2', security='excluded', landlord='L9')
        f['hierarchy'][0]['consent'] = 'requested'
        f['common_director'] = True
        result = review('CL14', f, 'Wales')
        for issue in ('plan', 'security', 'landlord', 'consent', 'conflict'):
            self.assertTrue(any(issue in text for text in result['findings']))

    def test_official_examples(self):
        facts = EXAMPLES['TAX']['clean']
        details = review('TAX', facts, 'England')['details']
        self.assertEqual(details['premium']['raw_tax_pence'], '325000')
        for extent, first, expected in (('England', 4000, 5719225), ('Wales', 5000, 6550885)):
            rents = [(first + i * 1000) * 100 for i in range(10)]
            f = dict(facts, extent=extent, kind='new_lease', annual_rents_pence=rents, whole_years=10,
                     rent_basis='fixed_full_year_steps', premium_pence=0)
            detail = review('TAX', f, extent)['details']
            self.assertEqual(detail['npv_pence'], expected)
            self.assertEqual(detail['npv_stream_pence'][5:], [rents[4]] * 5)
            self.assertEqual(detail['contractual_pence'], rents)

    def test_thresholds(self):
        for table in RATES.values():
            for key in ('premium', 'rent'):
                rates = table[key]
                for i, (threshold, rate) in enumerate(rates[1:], 1):
                    a, b, c = [Decimal(bands(threshold * 100 + d, rates)['raw_tax_pence']) for d in (-1, 0, 1)]
                    self.assertEqual(b - a, Decimal(rates[i-1][1]) / 100)
                    self.assertEqual(c - b, Decimal(rate) / 100)

    def test_tax_exclusions(self):
        facts = EXAMPLES['TAX']['clean']
        for patch in (dict(vat='unknown'), dict(property='mixed'), dict(linked=True), dict(prior_lease=True),
                      dict(relief='group'), dict(complexities=['overlap']), dict(complexities=['surrender_regrant']),
                      dict(debt_pence=1), dict(effective_date='2026-02-29'), dict(whole_years=False),
                      dict(premium_pence=0.1), dict(rent_basis='uncertain'), dict(unknown=True)):
            self.assertNotIn('premium', review('TAX', dict(facts, **patch), 'England')['details'])
        self.assertFalse(review('TAX', dict(facts, effective_date='2024-02-29'), 'England')['findings'])
        f = dict(facts, extent='Wales', kind='new_lease', annual_rents_pence=[0, 2000000], whole_years=2,
                 rent_basis='fixed_full_year_steps')
        self.assertNotIn('premium', review('TAX', f, 'Wales')['details'])
