import csv
import subprocess
import zlib
from ctypes.util import find_library
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from conveyancing_skill.engine import LegalReviewRequired
from conveyancing_skill.handoff import export_actions

class HandoffTests(unittest.TestCase):
    def test_export_escapes_formula_and_refuses_overwrite(self):
        data={'stages':[{'id':'title','title':'Title','work_record':{'open_actions':[{'action':'=HYPERLINK("x")','status':'outstanding','owner':None,'due_date':None}]}}]}
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'actions.csv'
            self.assertEqual(1,export_actions(data,dest)['rows'])
            with dest.open(encoding='utf-8-sig',newline='') as f:
                row=next(csv.DictReader(f))
            self.assertTrue(row['action'].startswith("'="))
            with self.assertRaises(LegalReviewRequired):export_actions(data,dest)

    def test_invalid_workflow_is_refused_before_file_creation(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'actions.csv'
            with self.assertRaises(LegalReviewRequired):export_actions({'stages':[{}]},dest)
            self.assertFalse(dest.exists())

LEPT = find_library('leptonica') or find_library('lept')


def scan(path):
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    writer = PdfWriter()
    page = writer.add_blank_page(width=310, height=62)
    font = DictionaryObject({NameObject('/Type'): NameObject('/Font'), NameObject('/Subtype'): NameObject('/Type1'),
                             NameObject('/BaseFont'): NameObject('/Helvetica')})
    page[NameObject('/Resources')] = DictionaryObject({
        NameObject('/Font'): DictionaryObject({NameObject('/F1'): font})})
    content = DecodedStreamObject()
    content.set_data(b'BT /F1 24 Tf 16 21 Td (TITLE XX123456) Tj ET')
    page[NameObject('/Contents')] = writer._add_object(content)
    pdf = path.with_suffix('.pdf')
    writer.write(str(pdf))
    if pdf != path:
        flag = {'.jpg': '-jpeg', '.tiff': '-tiff', '.png': '-png'}[path.suffix]
        subprocess.run(['pdftoppm', '-singlefile', flag, str(pdf), str(path.with_suffix(''))], check=True)
        if path.suffix == '.tiff' and not path.exists():
            path.with_suffix('.tif').rename(path)


@unittest.skipUnless(LEPT and shutil.which('pdftoppm') and importlib.util.find_spec('pypdf'), 'OCR runtime unavailable')
class OCRTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('tesseract'), 'optional local Tesseract unavailable')
    def test_image_ocr_returns_unverified_page_location(self):
        from conveyancing_skill.ocr import ocr_document
        with tempfile.TemporaryDirectory() as tmp:
            for extension in ('png', 'jpg', 'tiff'):
                with self.subTest(format=extension):
                    path = Path(tmp) / f'scan.{extension}'
                    scan(path)
                    result = ocr_document(str(path))
                    self.assertEqual('page 1', result['elements'][0]['location'])
                    self.assertEqual('unverified_ocr', result['elements'][0]['status'])
                    self.assertIn('TITLE', result['elements'][0]['text'].upper())

    @unittest.skipUnless(shutil.which('tesseract'), 'optional OCR tools unavailable')
    def test_pdf_ocr_reports_the_original_page(self):
        from conveyancing_skill.ocr import ocr_document
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'scan.pdf'
            scan(path)
            result = ocr_document(str(path))
            self.assertIn('TITLE', result['elements'][0]['text'].upper())
            self.assertEqual('page 1', result['elements'][0]['location'])
            self.assertEqual('unverified_ocr', result['elements'][0]['status'])


class OCRFailureTests(unittest.TestCase):
    def test_missing_file_is_refused(self):
        from conveyancing_skill.ocr import ocr_document
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(LegalReviewRequired):
                ocr_document(str(Path(tmp) / 'missing.pdf'))

    def test_unsupported_extension_is_refused(self):
        from conveyancing_skill.ocr import ocr_document
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'notes.txt'
            path.write_text('not an image', encoding='utf-8')
            with self.assertRaises(LegalReviewRequired):
                ocr_document(str(path))

    def test_missing_ocr_tool_is_refused(self):
        from conveyancing_skill.ocr import ocr_document
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'scan.png'
            path.write_bytes(b'fixture')
            with patch('conveyancing_skill.ocr.subprocess.run', side_effect=FileNotFoundError):
                with self.assertRaises(LegalReviewRequired):
                    ocr_document(str(path))

    def test_unreadable_image_is_refused(self):
        from conveyancing_skill.ocr import ocr_document
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'scan.png'
            path.write_bytes(b'not a png')
            with self.assertRaises(LegalReviewRequired):
                ocr_document(str(path))


class OCRImageContainmentTests(unittest.TestCase):
    def test_image_worker_failure_is_controlled_and_tesseract_not_called(self):
        from types import SimpleNamespace
        from conveyancing_skill.ocr import ocr_document
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'scan.png'
            path.write_bytes(b'fictional image')
            with patch('conveyancing_skill.ocr.subprocess.run', return_value=SimpleNamespace(returncode=-8)) as run:
                with self.assertRaisesRegex(LegalReviewRequired, 'validation worker failed'):
                    ocr_document(str(path))
            run.assert_called_once()
            self.assertIn('conveyancing_skill._ocr_image_worker', run.call_args.args[0])

    def test_image_worker_timeout_is_controlled(self):
        import subprocess
        from conveyancing_skill.ocr import _validate_image
        with patch('conveyancing_skill.ocr.subprocess.run',
                   side_effect=subprocess.TimeoutExpired('worker', 30)):
            with self.assertRaisesRegex(LegalReviewRequired, 'timed out at page 2'):
                _validate_image(Path('scan.png'), 2)

    @unittest.skipUnless(LEPT, 'Leptonica unavailable')
    def test_multiframe_tiff_and_large_image_refused(self):
        from conveyancing_skill.ocr import _validate_image
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tiff = root / 'multiple.tiff'
            tiff.write_bytes(b'II*\0\x08\0\0\0\x01\0' + bytes(12) + b'\x1a\0\0\0')
            with self.assertRaisesRegex(LegalReviewRequired, 'Multi-frame'):
                _validate_image(tiff, 1)
            # A large one-bit image needs little disk space but exceeds the pixel cap.
            large = root / 'large.png'
            def chunk(tag, body):
                return len(body).to_bytes(4, 'big') + tag + body + zlib.crc32(tag+body).to_bytes(4, 'big')
            header = (8001).to_bytes(4, 'big') + (5000).to_bytes(4, 'big') + bytes([1, 0, 0, 0, 0])
            large.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header)
                              + chunk(b'IDAT', zlib.compress(bytes(1002*5000))) + chunk(b'IEND', b''))
            with self.assertRaisesRegex(LegalReviewRequired, '40 megapixels'):
                _validate_image(large, 1)

    @unittest.skipUnless(LEPT and shutil.which('pdftoppm') and importlib.util.find_spec('pypdf'), 'OCR runtime unavailable')
    def test_supported_formats_still_validate(self):
        from conveyancing_skill.ocr import _validate_image
        with tempfile.TemporaryDirectory() as tmp:
            for extension in ('png', 'jpg', 'tiff'):
                with self.subTest(format=extension):
                    path = Path(tmp) / f'scan.{extension}'
                    scan(path)
                    _validate_image(path, 1)
