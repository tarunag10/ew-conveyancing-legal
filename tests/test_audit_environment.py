"""The scanner must audit its own dependencies and the exact target profile."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "audit_environment", Path(__file__).resolve().parents[1] / "tools/audit_environment.py")
assert SPEC and SPEC.loader
audit_env = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit_env)


class TargetProbeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.prefix = Path(self.temp.name).resolve()
        self.site = self.prefix / "site-packages"
        self.site.mkdir()
        self.target = {
            "prefix": str(self.prefix), "base_prefix": "/system",
            "isolated": True, "paths": [str(self.site)],
            "packages": {name: "1.0" for name in audit_env.FULL_PACKAGES},
        }

    def inspect(self, profile="full"):
        with patch.object(audit_env.subprocess, "run", return_value=subprocess.CompletedProcess(
                [], 0, stdout=json.dumps(self.target))) as runner:
            result = audit_env.inspect_target("target-python", profile)
            self.assertEqual(["target-python", "-I", "-c"], runner.call_args.args[0][:3])
            return result

    def test_valid_full_profile(self):
        self.assertEqual([str(self.site)], self.inspect()[0])

    def test_missing_full_provider_is_not_a_pass(self):
        del self.target["packages"]["pdfminer-six"]
        with self.assertRaisesRegex(ValueError, "pdfminer-six"):
            self.inspect()

    def test_refuses_reintroduced_pillow(self):
        self.target["packages"]["pillow"] = "13.0.0"
        with self.assertRaisesRegex(ValueError, "Pillow"):
            self.inspect()

    def test_disallows_system_site_packages(self):
        self.target["isolated"] = False
        with self.assertRaisesRegex(ValueError, "isolated"):
            self.inspect()

    def test_disallows_same_audit_environment(self):
        with patch.object(audit_env.sys, "prefix", str(self.prefix)):
            with self.assertRaisesRegex(ValueError, "distinct"):
                self.inspect()

    def test_disallows_outside_metadata_paths(self):
        self.target["paths"] = [str(self.prefix.parent)]
        with self.assertRaisesRegex(ValueError, "outside"):
            self.inspect()

    def test_audit_toolchain_in_target_requires_review(self):
        self.target["packages"]["filelock"] = "4.1.0"
        with self.assertRaisesRegex(ValueError, "toolchain"):
            self.inspect()

    def test_core_profile_cannot_silently_include_optional_providers(self):
        with self.assertRaisesRegex(ValueError, "optional"):
            self.inspect("core")
        self.target["packages"] = {name: "1.0" for name in audit_env.BASE_PACKAGES}
        self.assertEqual([str(self.site)], self.inspect("core")[0])


class AuditExecutionTests(unittest.TestCase):
    def test_all_checks_executed_even_when_one_fails(self):
        outcomes = [subprocess.CompletedProcess([], n) for n in (0, 1, 0)]
        outcomes.append(subprocess.CompletedProcess([], 1, stdout=json.dumps(
            {"dependencies": [{"name": "pip", "version": "1.0",
                               "vulns": [{"id": "synthetic", "fix_versions": []}]}]}), stderr=""))
        with patch.object(audit_env.sys, "version_info", (3, 12)), \
                patch.object(audit_env, "inspect_target", return_value=(["/target/site"], {"pip": "1.0"})), \
                patch.object(audit_env.subprocess, "run", side_effect=outcomes) as run, \
                patch.dict(audit_env.os.environ, {"PIP_AUDIT_IGNORE_VULN": "example"}):
            self.assertEqual(1, audit_env.audit("target-python"))
        self.assertEqual(4, run.call_count)
        commands = [c.args[0] for c in run.call_args_list]
        self.assertEqual(["target-python", "-I", "-m", "pip", "check"], commands[0])
        self.assertEqual([sys.executable, "-I", "-m", "pip_audit", "--strict"], commands[2])
        self.assertEqual([sys.executable, "-I", "-m", "pip_audit", "--skip-editable",
                          "--format", "json", "--path", "/target/site"], commands[3])
        for call in run.call_args_list:
            self.assertNotIn("PIP_AUDIT_IGNORE_VULN", call.kwargs["env"])

    def test_all_checks_must_pass(self):
        with patch.object(audit_env.sys, "version_info", (3, 12)), \
                patch.object(audit_env, "inspect_target", return_value=(["/target/site"], {"pip": "1.0"})), \
                patch.object(audit_env.subprocess, "run", return_value=subprocess.CompletedProcess(
                    [], 0, stdout=json.dumps({"dependencies": [{"name": "pip", "version": "1.0",
                                                                 "vulns": []}]}), stderr="")):
            self.assertEqual(0, audit_env.audit("target-python"))


class ScanCoverageTests(unittest.TestCase):
    def test_reconciles_local_editable_and_normal_packages(self):
        inventory = {audit_env.PROJECT: "0.6.10", "pillow": "13.0.0"}
        entries = [{"name": audit_env.PROJECT, "skip_reason": "distribution marked as editable"},
                   {"name": "Pillow", "version": "13.0.0", "vulns": []}]
        self.assertEqual(0, audit_env.verify_scan({"dependencies": entries}, inventory))
        entries[1]["vulns"] = [{"id": "TEST-VULN", "fix_versions": []}]
        self.assertEqual(1, audit_env.verify_scan({"dependencies": entries}, inventory))

    def test_rejects_missing_entries(self):
        with self.assertRaisesRegex(ValueError, "omitted"):
            audit_env.verify_scan({"dependencies": []}, {"filelock": "4.7.0"})

    def test_rejects_nonproject_skip(self):
        with self.assertRaisesRegex(ValueError, "Unexpected audit skip"):
            audit_env.verify_scan({"dependencies": [
                {"name": "filelock", "skip_reason": "unavailable"}]}, {"filelock": "4.7.0"})

    def test_rejects_version_drift(self):
        with self.assertRaisesRegex(ValueError, "version differs"):
            audit_env.verify_scan({"dependencies": [
                {"name": "filelock", "version": "4.3.0", "vulns": []}]}, {"filelock": "4.7.0"})

    def test_rejects_duplicate_or_unknown_scan_entries(self):
        entry = {"name": "pip", "version": "1.0", "vulns": []}
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit_env.verify_scan({"dependencies": [entry, entry]}, {"pip": "1.0"})
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            audit_env.verify_scan({"dependencies": [entry]}, {"setuptools": "1.0"})
