from collections import Counter
from copy import deepcopy
import unittest

from conveyancing_skill.precedents import library, prepare, correspondence, lease_comparison, fields
from conveyancing_skill.form_delivery import register
from conveyancing_skill.matter_store import new_matter


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.m = new_matter('DEMO-001', 'England', 'purchase')
        self.doc = dict(document_id='DEMO', revision=1, sha256='a'*64)
        self.m['documents'].append(self.doc)
        self.answer = dict(self.doc, type='text', value='Example Ltd', locator='page 1', recorded_by='Test',
                           quality='primary', verification='reviewed')

    def test_all_batches(self):
        entries = register()['entries']
        self.assertEqual(len(entries), 450)
        self.assertEqual(set(entries), set(library()))
        groups = Counter()
        for key, spec in library().items():
            with self.subTest(key=key):
                groups[spec['family'], spec['batch']] += 1
                self.assertEqual(entries[key]['route'], spec['kind'])
                answers = {name: dict(self.answer, value='Test ' + name) for name in spec['inputs']}
                self.m['jurisdiction'] = spec['jurisdiction'] or 'England'
                result = prepare(self.m, key, answers)
                self.assertFalse(result['approved'])
                self.assertEqual(result['body'], spec['text'].format(**{k: v['value'] for k,v in answers.items()}))
                self.assertEqual(result['external_actions'], [])
                self.assertEqual(bool(result['exclusion']), spec['kind'].endswith('intake'))
                self.assertEqual(result, prepare(self.m, key, answers))
                self.assertIsNone(prepare(self.m, key, {})['body'])
                self.doc['superseded_by'] = 'NEW'
                self.assertIsNone(prepare(self.m, key, answers)['body'])
                del self.doc['superseded_by']
        self.assertEqual(len(groups), 90)
        self.assertEqual(set(groups.values()), {5})

    def test_wrong_land_blocks_complete_answers(self):
        for land, codes in [('England', ['NOT025', 'TEN029', 'TEN032', 'TEN035']),
                            ('Wales', ['TEN001', 'TEN011', 'NOT021', 'NOT022'])]:
            self.m['jurisdiction'] = land
            for code in codes:
                with self.subTest(code=code):
                    report = prepare(self.m, code, dict.fromkeys(library()[code]['inputs'], self.answer))
                    self.assertEqual(list(report['missing']), ['jurisdiction'])
                    self.assertIsNone(report['body'])
                    self.assertIsNone(report['output_digest'])

    def test_exact_values_and_hostile_format(self):
        answers = {k: self.answer.copy() for k in library()['BUY012']['inputs']}
        answers['register_entry'].update(type='pence', value=0)
        answers['instrument_description'].update(type='boolean', value=False)
        result = prepare(self.m, 'BUY012', answers)
        self.assertIn('£0.00', result['body'])
        self.assertIn('No', result['body'])
        for patch in [dict(verification='disputed'), dict(locator=' '), dict(revision=True),
                      dict(value='pending', type='text'), dict(type='date', value='2026-02-29')]:
            data = deepcopy(answers)
            data['register_entry'].update(patch)
            self.assertIsNone(prepare(self.m, 'BUY012', data)['body'])
        for bad in ['{party.name}', '{x[1]}', '{x!s}', '{a:{width}}']:
            with self.assertRaises(ValueError):
                fields(bad)

    def test_separate_audiences(self):
        data = dict(fact='The filed transfer is absent.', request='the complete transfer in entry 2',
                    impact='The extent remains uncertain.', internal='PRIVATE', reviewed=True, shareable=True)
        out = correspondence(data, 'D2 entry 2')
        for key in ('client', 'enquiry', 'lender'):
            self.assertNotIn('PRIVATE', out[key])
            self.assertNotIn('D2', out[key])
        with self.assertRaises(ValueError):
            correspondence(dict(data, shareable=False), 'D2')

    def test_deposit_review_and_dependencies(self):
        heads = dict(extent='part', plan='P1', rent_pence=6000000, break_party='tenant', deposit_basis='trust',
                     deposit_rent_linked=False, guarantee_rent_linked=True)
        draft = dict(extent='whole', rent_pence=6500000, break_party='both', deposit_basis='landlord_ownership')
        report = lease_comparison(heads, draft)
        self.assertEqual(len(report['issues']), 5)
        self.assertEqual(report['equal_quarter_pence'], 1500000)
        self.assertIsNone(report['deposit_clause'])
        after = lease_comparison(heads, heads, draft)
        self.assertNotIn('deposit', after['reopen'])
        self.assertIn('guarantee', after['reopen'])
        self.assertFalse(after['deed_authorised'])

    def test_all_structured_comparisons(self):
        import runpy
        from pathlib import Path
        import sys
        from unittest.mock import patch
        tools = Path(__file__).resolve().parents[1] / 'tools'
        with patch.object(sys, 'path', [str(tools), *sys.path]):
            result = runpy.run_path(str(tools / 'replay_library.py'))['run']()
        self.assertEqual(result['briefs'], 150)
        self.assertEqual(result['executions'], 450)

    def test_word_copy_excludes_internal_notes_and_provenance(self):
        from io import BytesIO
        from docx import Document
        from conveyancing_skill.precedents import word_review
        data = {k: dict(self.answer, recorded_by='Private reviewer') for k in library()['BUY012']['inputs']}
        report = prepare(self.m, 'BUY012', data)
        doc = Document(BytesIO(word_review(report)))
        self.assertEqual([p.text for p in doc.paragraphs], [library()['BUY012']['title'], report['body']])
        self.assertNotIn('Private reviewer', doc.paragraphs[1].text)
        with self.assertRaises(ValueError):
            word_review(dict(report, body='changed'))
