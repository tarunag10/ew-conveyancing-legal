"""Regression checks for containment only (not a claim of a patched Pillow)."""
import subprocess
import sys
import unittest


class DocumentWorkerSecurityTests(unittest.TestCase):
    def test_math_import_is_denied_without_optional_provider(self):
        result = subprocess.run([sys.executable, '-c', """
from conveyancing_skill._document_worker_security import deny_image_math
import importlib.util, sys, types
if importlib.util.find_spec('PIL') is None:
    module = types.ModuleType('PIL')
    module.__path__ = []
    sys.modules['PIL'] = module
deny_image_math()
for name in ('PIL.ImageMath', 'PIL._imagingmath'):
    try:
        importlib.import_module(name)
    except ImportError as exc:
        if 'not permitted' not in str(exc):
            raise
    else:
        raise AssertionError(name + ' loaded')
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
