"""Public synthetic regression vectors, independent from runtime routing data."""
import json
from pathlib import Path
import unittest

from conveyancing_skill.residential_routes import ROUTES, evaluate


ROOT = Path(__file__).resolve().parents[1]
VECTORS = json.loads((ROOT / 'examples/residential/routes.json').read_text(encoding='utf-8'))


class ResidentialRouteTests(unittest.TestCase):
    def test_complete_order_and_roles(self):
        ids = [f'RP{i:02}' for i in range(1, 26)]
        self.assertEqual(list(ROUTES), ids)
        self.assertEqual(list(VECTORS), ids)
        stages = {s['id'] for s in json.loads((ROOT / 'knowledge/workflows/stages.json').read_text())}
        for key, route in ROUTES.items():
            self.assertIn(route['stage'], stages)
            self.assertTrue(set(route['roles']) <= {'buyer', 'seller', 'lender'})
            self.assertTrue(route['roles'])
            if key in ('RP01', 'RP02'):
                self.assertEqual(set(route['roles']), {'buyer', 'seller', 'lender'})

    def test_trace_each_register_entry(self):
        briefs = [line.split('|') for line in (ROOT / 'docs/implementation/matters.md').read_text(
            encoding='utf-8').splitlines() if line.startswith('| RP')]
        self.assertEqual(len(briefs), len(ROUTES))
        for _, code, _, name, trigger, action, _ in briefs:
            key = code.strip()
            spec = ROUTES[key]
            with self.subTest(route=key, trigger=trigger.strip()):
                self.assertEqual((spec['name'], spec['action']), (name.strip(), action.strip()))
                self.assertTrue(evaluate(key, VECTORS[key]['adverse']))

    def test_each_brief_on_both_paths(self):
        for key, vectors in VECTORS.items():
            with self.subTest(key=key):
                self.assertEqual(set(ROUTES[key]['required']), set(vectors['clean']))
                self.assertEqual(evaluate(key, vectors['clean']), [])
                self.assertTrue(evaluate(key, vectors['adverse']))
                self.assertTrue(evaluate(key, {}))
                self.assertTrue(evaluate(key, None))
                for field in ROUTES[key]['required']:
                    self.assertTrue(evaluate(key, {k: v for k, v in vectors['clean'].items() if k != field}), field)
                    for invalid in (None, [], {}, True, ' ', 'unknown', 'not provided', 'pending'):
                        self.assertTrue(evaluate(key, dict(vectors['clean'], **{field: invalid})), field)

    def test_unsupported_route_and_unknown_fact(self):
        with self.assertRaises(ValueError):
            evaluate('RP99', {})
        self.assertTrue(evaluate('RP01', dict(VECTORS['RP01']['clean'], approved=True)))

    def test_scope_and_release_are_independent(self):
        facts = dict(VECTORS['RP02']['clean'], release_title='OTHER', release_kind='marked_paid',
                     release_charge_id='CH-OTHER')
        self.assertEqual(len(evaluate('RP02', facts)), 3)
        self.assertTrue(evaluate('RP01', dict(VECTORS['RP01']['clean'], transfer_plan_id='OTHER')))

    def test_calendar_share_and_numeric_boundaries(self):
        for key, field, invalid in [('RP05', 'sale_date', '2027-02-29'), ('RP08', 'purchase_bps', 10001),
                                    ('RP08', 'valuation_pence', 123.45), ('RP24', 'expires_date', '20270101')]:
            self.assertTrue(evaluate(key, dict(VECTORS[key]['clean'], **{field: invalid})), field)
        self.assertTrue(evaluate('RP05', dict(VECTORS['RP05']['clean'], sale_date='2027-02-29', chain_date='2027-02-29')))
        facts = dict(VECTORS['RP24']['clean'])
        facts['expires_date'] = facts['completion_date']
        self.assertFalse(evaluate('RP24', facts))
