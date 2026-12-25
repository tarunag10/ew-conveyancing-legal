"""Routing tables for the public specialist scenario register."""
import json
from pathlib import Path
import unittest

from conveyancing_skill.specialist_routes import LIST_FIELDS, MAP_FIELDS, NUMBER_FIELDS, ROUTES
from conveyancing_skill.specialist_review import review

ROOT = Path(__file__).resolve().parents[1]
VECTORS = json.loads((ROOT / 'examples/specialist/routes.json').read_text(encoding='utf-8'))

FAMILIES = {
    'AU': ('auction', 'England'),
    'LN': ('lender', 'England'),
    'XT': ('title', 'England'),
    'PS': ('probate', 'England'),
    'EN': ('english_letting', 'England'),
    'WA': ('welsh_letting', 'Wales'),
}


class SpecialistRoutesTests(unittest.TestCase):
    def test_every_route_has_a_complete_definition(self):
        self.assertEqual(set(ROUTES), set(VECTORS))
        stages = {row['id'] for row in json.loads((ROOT / 'knowledge/workflows/stages.json').read_text())}
        for code, spec in ROUTES.items():
            with self.subTest(code=code):
                self.assertIn(code[:2], FAMILIES)
                self.assertTrue(spec['name'] and spec['action'])
                self.assertIn(spec['stage'], stages)
                required = spec['required']
                self.assertIsInstance(required, tuple)
                self.assertTrue(required)
                self.assertEqual(len(required), len(set(required)))
                for source, target in spec['matches']:
                    self.assertIn(source, required)
                    self.assertIn(target, required)
                    self.assertNotEqual(source, target)
                for key in spec['expected']:
                    self.assertIn(key, required)
                self.assertTrue(all(value for value in spec['expected'].values()))

    def test_validation_field_sets_are_disjoint_and_known(self):
        fields = set(LIST_FIELDS) | set(MAP_FIELDS) | set(NUMBER_FIELDS)
        self.assertEqual(len(fields), len(LIST_FIELDS) + len(MAP_FIELDS) + len(NUMBER_FIELDS))
        declared = {name for spec in ROUTES.values() for name in spec['required']}
        for code, spec in ROUTES.items():
            for name in spec['required']:
                with self.subTest(code=code, field=name):
                    self.assertIn(name, declared)
        self.assertTrue(fields <= declared)

    def test_route_selection_per_family_and_jurisdiction(self):
        self.assertEqual(len(ROUTES), 65)
        for code, (family, jurisdiction) in FAMILIES.items():
            members = sorted(c for c in ROUTES if c.startswith(code))
            with self.subTest(family=family):
                self.assertTrue(members)
                for member in members:
                    row = VECTORS[member]
                    self.assertEqual(row['jurisdiction'], jurisdiction)
                    output = review(member, row['clean'], jurisdiction)
                    self.assertEqual(output['findings'], [], member)
                    self.assertEqual(output['stage'], ROUTES[member]['stage'])
                    self.assertEqual(output['action'], ROUTES[member]['action'])

    def test_unknown_and_misrouted_codes_report_resolution(self):
        with self.assertRaises(ValueError):
            review('ZZ01', {}, 'England')
        for code in ('EN01', 'WA01'):
            row = VECTORS[code]
            other = 'Wales' if row['jurisdiction'] == 'England' else 'England'
            output = review(code, row['clean'], other)
            self.assertIn('Resolve property jurisdiction before selecting a route.', output['findings'])

    def test_route_to_jurisdiction_and_notice_mapping(self):
        for code, (_, jurisdiction) in FAMILIES.items():
            for member in (c for c in ROUTES if c.startswith(code)):
                with self.subTest(code=member):
                    spec = ROUTES[member]
                    names = {field for field in spec['required']}
                    if code in ('EN', 'WA'):
                        self.assertIn('property_country', names)
                    if code in ('EN', 'WA'):
                        self.assertIn(spec['expected'].get('property_country'), (None, jurisdiction))


if __name__ == '__main__':
    unittest.main()
