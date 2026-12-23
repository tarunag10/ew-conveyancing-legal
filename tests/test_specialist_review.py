"""Specialist comparisons from the public scenario register."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from conveyancing_skill.specialist_review import ROUTES, review

ROOT = Path(__file__).resolve().parents[1]
VECTORS = json.loads((ROOT / 'examples/specialist/routes.json').read_text(encoding='utf-8'))


def run(code, **changes):
    row = VECTORS[code]
    return review(code, dict(row['clean'], **changes), row['jurisdiction'])


class SpecialistReviewTests(unittest.TestCase):
    def test_every_brief_and_every_required_observation(self):
        self.assertEqual(len(ROUTES), 65)
        self.assertEqual(set(ROUTES), set(VECTORS))
        register = (ROOT / 'docs/implementation/matters.md').read_text(encoding='utf-8')
        stages = {r['id'] for r in json.loads((ROOT / 'knowledge/workflows/stages.json').read_text())}
        for code, row in VECTORS.items():
            with self.subTest(code=code):
                before = deepcopy(row)
                output = run(code)
                self.assertEqual(output['findings'], [])
                self.assertIn(output['stage'], stages)
                self.assertFalse(output['authorised'])
                self.assertEqual(output['external_actions'], [])
                self.assertIn('| ' + code + ' |', register)
                self.assertEqual(set(row['clean']), set(output['required']))
                self.assertTrue(review(code, row['adverse'], row['jurisdiction'])['findings'])
                self.assertTrue(run(code, unrecognised=True)['findings'])
                for field in output['required']:
                    for bad in (None, True, '', 'unknown', {}, []):
                        self.assertTrue(run(code, **{field: bad})['findings'], field)
                self.assertEqual(row, before)

    def test_geography_and_notice_history(self):
        self.assertEqual(run('WA01', client_country='England')['tax_route'], 'LTT_review')
        self.assertIsNone(run('WA01', property_country='cross_border')['tax_route'])
        self.assertIsNone(review('WA03', {}, 'unknown')['tax_route'])
        self.assertTrue(review('WA08', VECTORS['WA08']['clean'], 'England')['findings'])
        self.assertTrue(run('WA08', form_code='3A')['findings'])
        self.assertTrue(run('EN07', form_code='4')['findings'])
        self.assertTrue(run('EN08', proceedings_date='2025-01-02')['findings'])
        self.assertTrue(run('EN08', service_date='2026-02-29')['findings'])
        self.assertEqual(run('EN02', service_date='2026-04-30')['service_period'], 'prior')
        self.assertEqual(run('EN02', service_date='2026-05-01')['service_period'], 'current')
        self.assertTrue(run('EN02', service_date='2026-04-30')['findings'])

    def test_operative_land_and_scope(self):
        self.assertTrue(run('XT01', plan_estate=None)['findings'])
        self.assertTrue(run('XT01', linked_estate='A')['findings'])
        self.assertEqual(run('XT01')['mapping'], {'cover_title': 'A', 'operative_estate': 'B'})
        self.assertTrue(run('LN01', permission_facility='OTHER')['findings'])
        self.assertTrue(run('LN01', scheduled_titles=['A', 'A'])['findings'])
        self.assertTrue(run('LN01', scheduled_titles={'A': 1, 'B': 1})['findings'])
        self.assertTrue(run('LN01', permission_ref='schedule-1')['findings'])
        self.assertTrue(run('AU04', service_status='disputed')['findings'])
        self.assertIsNone(run('AU04', receipt_date=None)['deadline'])

    def test_auction_independence_and_costs(self):
        result = review('AU06', VECTORS['AU06']['adverse'], 'England')
        self.assertEqual(result['contracts']['PINE']['review_date'], '2027-04-20')
        self.assertEqual(result['contracts']['ELM']['review_date'], '2027-04-10')
        self.assertFalse(result['contracts']['ELM']['agreed'])
        self.assertEqual(run('AU03')['costs_pence'], 301)
        self.assertTrue(run('AU03', actual_lines={'fee': 100, 'search': 201})['findings'])
        with self.assertRaises(ValueError):
            run_bad = review('AU00', {}, 'England')
            self.fail(run_bad)
