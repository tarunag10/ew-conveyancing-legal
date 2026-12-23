import csv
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

class OCRTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('tesseract'), 'optional local Tesseract unavailable')
    def test_image_ocr_returns_unverified_page_location(self):
        try:
            from PIL import Image, ImageDraw
        except ImportError:
            self.skipTest('optional Pillow unavailable')
        from conveyancing_skill.ocr import ocr_document
        with tempfile.TemporaryDirectory() as tmp:
            image=Image.new('RGB',(400,60),'white')
            ImageDraw.Draw(image).text((10,10),'TITLE XX123456',fill='black')
            image=image.resize((1600,240))
            for extension in ('png', 'jpg', 'tiff'):
                with self.subTest(format=extension):
                    path = Path(tmp) / f'scan.{extension}'
                    image.save(path)
                    result = ocr_document(str(path))
                    self.assertEqual('page 1', result['elements'][0]['location'])
                    self.assertEqual('unverified_ocr', result['elements'][0]['status'])
                    self.assertTrue(result['elements'][0]['text'])

    @unittest.skipUnless(shutil.which('tesseract') and shutil.which('pdftoppm'), 'optional OCR tools unavailable')
    def test_pdf_ocr_reports_the_original_page(self):
        if importlib.util.find_spec('pypdf') is None:
            self.skipTest('optional OCR dependencies unavailable')
        try:
            from PIL import Image, ImageDraw
        except ImportError:
            self.skipTest('optional OCR dependencies unavailable')
        from conveyancing_skill.ocr import ocr_document
        with tempfile.TemporaryDirectory() as tmp:
            image=Image.new('RGB',(1200,300),'white')
            ImageDraw.Draw(image).text((30,30),'TITLE XX123456',fill='black')
            path=Path(tmp)/'scan.pdf'; image.save(path,'PDF',resolution=72)
            result=ocr_document(str(path))
            self.assertEqual('page 1',result['elements'][0]['location'])
            self.assertEqual('unverified_ocr',result['elements'][0]['status'])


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

    @unittest.skipUnless(importlib.util.find_spec('PIL'), 'optional Pillow unavailable')
    def test_missing_ocr_tool_is_refused(self):
        from PIL import Image
        from conveyancing_skill.ocr import ocr_document
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'scan.png'
            Image.new('RGB', (40, 20), 'white').save(path)
            with patch('conveyancing_skill.ocr.subprocess.run', side_effect=FileNotFoundError):
                with self.assertRaises(LegalReviewRequired):
                    ocr_document(str(path))

    @unittest.skipUnless(importlib.util.find_spec('PIL'), 'optional Pillow unavailable')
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

    @unittest.skipUnless(importlib.util.find_spec('PIL'), 'optional Pillow unavailable')
    def test_multiframe_tiff_and_large_image_refused(self):
        from PIL import Image
        from conveyancing_skill.ocr import _validate_image
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tiff = root / 'multiple.tiff'
            first = Image.new('L', (20, 20))
            first.save(tiff, save_all=True, append_images=[first])
            with self.assertRaisesRegex(LegalReviewRequired, 'Multi-frame'):
                _validate_image(tiff, 1)
            # A large one-bit image needs little disk space but exceeds the pixel cap.
            large = root / 'large.png'
            Image.new('1', (8001, 5000)).save(large)
            with self.assertRaisesRegex(LegalReviewRequired, '40 megapixels'):
                _validate_image(large, 1)

    @unittest.skipUnless(importlib.util.find_spec('PIL'), 'optional Pillow unavailable')
    def test_supported_formats_still_validate(self):
        from PIL import Image
        from conveyancing_skill.ocr import _validate_image
        with tempfile.TemporaryDirectory() as tmp:
            for extension in ('png', 'jpg', 'tiff'):
                with self.subTest(format=extension):
                    path = Path(tmp) / f'scan.{extension}'
                    Image.new('RGB', (80, 40), 'white').save(path)
                    _validate_image(path, 1)
