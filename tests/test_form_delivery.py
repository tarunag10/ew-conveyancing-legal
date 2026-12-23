from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from conveyancing_skill.form_delivery import catalogue, resolve, register, worksheet, PACKS, ROOT
from conveyancing_skill.form_outputs import render_manifest, publish, verify_render


class Delivery(unittest.TestCase):
    def test_catalogue(self):
        index = catalogue()
        self.assertEqual(len(index), 108)
        self.assertEqual(sum(row['historical'] is not None for row in index.values()), 100)
        self.assertEqual(sum(row['mapping_available'] for row in index.values()), 9)
        for code, row in index.items():
            for name in row['aliases']:
                self.assertEqual(resolve(name, registry=index)['code'], code)
        self.assertEqual(resolve('cpse7')['code'], 'CPSE.7')
        self.assertEqual(resolve('CPSE.1')['historical']['code'], 'CPSE1')
        self.assertIsNone(resolve('CPSE4')['url'])
        self.assertFalse(resolve('AP1', original=b'changed')['original_verified'])
        self.assertIn('Unconfirmed or mismatched publisher', resolve('DS1', publisher='wrong')['reasons'])
        self.assertTrue(all(not row['fill_supported'] for row in index.values()))
        with self.assertRaises(ValueError):
            resolve('CPSE.8')

    def test_interval_is_exclusive_and_rights_independent(self):
        index = catalogue()
        index['AP1'].update(effective_from='2025-01-01', effective_to='2026-01-01', transition='reviewed')
        for day, missing in [('2024-12-31', True), ('2025-01-01', False), ('2026-01-01', True)]:
            result = resolve('AP1', registry=index, operative_date=day)
            self.assertEqual('Applicability or transition unresolved' in result['reasons'], missing)
            self.assertIn('Permission unverified', result['reasons'])
            self.assertTrue(result['read_only'])

    def test_registry_and_pack_contradictions(self):
        rows = register()['entries']
        self.assertEqual(len(rows), 450)
        self.assertTrue(all(row['gap'] and row['owner'] and row['dependencies'] for row in rows.values()))
        for code, (ids, _, checks) in PACKS.items():
            with self.subTest(code=code):
                source = ROOT / 'examples/precedents' / (code + '.json')
                record = json.loads(source.read_text())
                report = worksheet(code, record)
                self.assertEqual(set(report['outputs']), set(ids.split()))
                self.assertFalse(report['issues'])
                self.assertFalse(report['authorisation'])
                field = checks[0][1]
                record[field]['value'] = ['AA-1'] if code == 'LN01' else 'wrong'
                self.assertEqual(worksheet(code, record)['state'], 'blocked')
                self.assertEqual(worksheet(code, {})['state'], 'blocked')

    def test_manifest_detects_tampering_before_publish(self):
        def package(body, header=b'header'):
            data = BytesIO()
            with ZipFile(data, 'w') as z:
                z.writestr('word/document.xml', body)
                z.writestr('word/header1.xml', header)
            return data.getvalue()
        blank, draft = package(b'blank'), package(b'draft')
        report = dict(form='TR1', reference_revision='fixture', word_source_sha256='a' * 64,
                      fields={'1': dict(status='populated', value='value', evidence=['D1'])}, evidence={'D1': {}})
        with self.assertRaises(ValueError):
            render_manifest(blank, package(b'draft', b'changed'), report, 1)
        seal = render_manifest(blank, draft, report, 1)
        self.assertEqual(list(seal['diff']), ['word/document.xml'])
        report['render_manifest'] = seal
        self.assertEqual(verify_render(report, draft), seal['manifest_sha256'])
        with TemporaryDirectory() as tmp:
            out = Path(tmp).resolve() / 'packet'
            with self.assertRaises(ValueError):
                publish(out, report, draft + b'changed')
            self.assertFalse(out.exists())
            publish(out, report, draft)
            saved = json.loads((out / 'evidence-log.json').read_text())
            verify_render(saved, (out / 'review.docx').read_bytes())
            saved['fields']['1']['value'] = 'changed'
            with self.assertRaises(ValueError):
                verify_render(saved, draft)

    def test_independent_worksheet_sources_and_dates(self):
        example = ROOT / 'examples/precedents'
        sale = json.loads((example / 'RP02.json').read_text())
        sale['discharge']['document_id'] = sale['mortgage']['document_id']
        result = worksheet('RP02', sale)
        self.assertEqual(result['state'], 'blocked')
        self.assertTrue(result['outputs']['SEL021']['unresolved'])
        self.assertNotIn('authority', result['outputs']['SEL009']['inputs'])
        notice = json.loads((example / 'EN07.json').read_text())
        notice['start']['value'] = '2026-02-29'
        self.assertEqual(worksheet('EN07', notice)['state'], 'blocked')
        self.assertTrue(resolve('CPSE.7')['index_url'].startswith('https://'))
