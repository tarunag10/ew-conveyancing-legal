"""Regression checks for containment only (not a claim of a patched Pillow)."""
import importlib.util
import subprocess
import sys
import unittest


class DocumentWorkerSecurityTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("PIL"), "optional Pillow unavailable")
    def test_math_import_is_denied_but_other_pillow_imports_work(self):
        result = subprocess.run([sys.executable, '-c', """
from conveyancing_skill._document_worker_security import deny_image_math
import importlib
deny_image_math()
for name in ('PIL.ImageMath', 'PIL._imagingmath'):
    try:
        importlib.import_module(name)
    except ImportError as exc:
        if 'not permitted' not in str(exc):
            raise
    else:
        raise AssertionError(name + ' loaded')
try:
    from PIL import Image
except ImportError:
    import importlib.util
    assert importlib.util.find_spec('PIL') is None
else:
    assert Image.new('L', (2, 2)).size == (2, 2)
"""], capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr.decode())

    def test_preloaded_math_module_fails_closed(self):
        result = subprocess.run([sys.executable, '-c', """
from conveyancing_skill._document_worker_security import deny_image_math
import sys, types
sys.modules['PIL._imagingmath'] = types.ModuleType('PIL._imagingmath')
try:
    deny_image_math()
except RuntimeError:
    pass
else:
    raise AssertionError('preloaded ImageMath was not refused')
"""], capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
