"""Audit an isolated installed project environment and the separate audit toolchain.

Run this script with a modern, dedicated pip-audit venv. The target may use an
older supported interpreter; all its installed package metadata is audited.
No advisory exclusions or target dependency filtering are performed.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
import subprocess
import sys

from packaging.version import Version

PROJECT = "ew-conveyancing-legal-skill"
BASE_PACKAGES = {"pip", "setuptools", PROJECT, "lxml", "python-docx", "pypdf"}
FULL_PACKAGES = BASE_PACKAGES | {"pdfminer-six", "pypdfium2"}

# Introspect the target using its own interpreter (not the auditor's metadata).
PROBE = """
import importlib.metadata as metadata
import json
import re
import sys
import sysconfig
from pathlib import Path
paths = sorted({sysconfig.get_path("purelib"), sysconfig.get_path("platlib")})
packages = {}
for d in metadata.distributions(path=paths):
    name = re.sub(r"[-_.]+", "-", d.metadata["Name"]).lower()
    if name in packages:
        raise RuntimeError("Duplicate distribution metadata: " + name)
    packages[name] = d.version
settings = Path(sys.prefix, "pyvenv.cfg")
print(json.dumps({"prefix": sys.prefix, "base_prefix": sys.base_prefix,
                  "paths": paths, "packages": packages,
                  "isolated": settings.is_file() and any(
                      line.strip().lower() == "include-system-site-packages = false"
                      for line in settings.read_text().splitlines())}))
"""


def inspect_target(target_python: str, profile: str) -> tuple[list[str], dict[str, str]]:
    result = subprocess.run([target_python, "-I", "-c", PROBE], check=True,
                            capture_output=True, text=True)
    info = json.loads(result.stdout)
    prefix = Path(info["prefix"]).resolve()
    if (not info["isolated"] or prefix == Path(info["base_prefix"]).resolve()
            or prefix == Path(sys.prefix).resolve()):
        raise ValueError("Use a distinct, isolated target virtual environment")
    paths = [Path(path).resolve() for path in info["paths"]]
    if not paths or any(not path.is_dir() or not path.is_relative_to(prefix) for path in paths):
        raise ValueError("Target package metadata paths are missing or outside its virtual environment")
    expected = FULL_PACKAGES if profile == "full" else BASE_PACKAGES
    inventory = info["packages"]
    packages = set(inventory)
    missing = expected - packages
    if missing:
        raise ValueError("Target lacks required profile packages: " + ", ".join(sorted(missing)))
    if packages & {"pillow", "pdfplumber", "reportlab"}:
        raise ValueError("Unexpected Pillow dependency path in target")
    if profile == "core" and packages & {"pdfminer-six", "pypdfium2"}:
        raise ValueError("Core profile unexpectedly includes optional image/PDF providers")
    if "pip-audit" in packages or "filelock" in packages:
        raise ValueError("Target unexpectedly includes the isolated audit toolchain")
    return [str(p) for p in paths], inventory


def verify_scan(report: dict, inventory: dict[str, str]) -> int:
    """Require one exact-version scan record per installed distribution.

    pip-audit --strict rejects *even the expected local editable project*.
    Instead reconcile the JSON report, reject every other skip/missing entry,
    and fail on every reported vulnerability (including a nonzero scanner exit).
    """
    seen = set()
    findings = 0
    for dep in report["dependencies"]:
        name = re.sub(r"[-_.]+", "-", dep["name"]).lower()
        if name in seen or name not in inventory:
            raise ValueError("Unexpected or duplicate audit record: " + name)
        seen.add(name)
        if dep.get("skip_reason"):
            if name != PROJECT or dep["skip_reason"] != "distribution marked as editable":
                raise ValueError("Unexpected audit skip: " + name + ": " + dep["skip_reason"])
            print("Local editable project excluded from public registry lookup: " + name)
            continue
        if Version(dep["version"]) != Version(inventory[name]):
            raise ValueError("Audit version differs from installed metadata: " + name)
        for finding in dep["vulns"]:
            findings += 1
            fix = ", ".join(finding["fix_versions"]) or "none listed"
            print(f"{name} {dep['version']} {finding['id']} | fixed: {fix}")
    if seen != set(inventory):
        raise ValueError("Audit omitted installed packages: " + ", ".join(sorted(set(inventory) - seen)))
    print(f"Coverage reconciled: {len(seen)} distributions; {findings} reported vulnerability entries.")
    return findings


def audit(target_python: str, profile: str = "full") -> int:
    if sys.version_info < (3, 11):
        raise ValueError("Use Python 3.11+ for the separate audit toolchain")
    paths, inventory = inspect_target(target_python, profile)
    # Never let a configured skip/exclusion in a user's environment change these checks.
    env = {key: value for key, value in os.environ.items() if not key.startswith("PIP_AUDIT_")}
    steps = [
        ("Target dependency consistency", [target_python, "-I", "-m", "pip", "check"]),
        ("Audit tool dependency consistency", [sys.executable, "-I", "-m", "pip", "check"]),
        ("Audit toolchain", [sys.executable, "-I", "-m", "pip_audit", "--strict"]),
    ]
    failures = []
    for label, command in steps:
        print(f"=== {label} ===", flush=True)
        if subprocess.run(command, env=env, check=False).returncode:
            failures.append(label)
    print("=== Installed target environment ===", flush=True)
    command = [sys.executable, "-I", "-m", "pip_audit", "--skip-editable", "--format", "json"]
    command += [part for path in paths for part in ("--path", path)]
    scanned = subprocess.run(command, env=env, check=False, capture_output=True, text=True)
    if scanned.stderr:
        print(scanned.stderr, file=sys.stderr, end="")
    try:
        findings = verify_scan(json.loads(scanned.stdout), inventory)
        if scanned.returncode or findings:
            failures.append("Installed target environment")
    except (ValueError, KeyError, TypeError) as exc:
        print(f"Incomplete or invalid audit coverage: {exc}", file=sys.stderr)
        failures.append("Installed target environment")
    if failures:
        print("Failed checks: " + ", ".join(failures), file=sys.stderr)
        return 1
    print("All isolated audit checks passed.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-python", required=True)
    parser.add_argument("--profile", choices=("core", "full"), default="full")
    args = parser.parse_args()
    try:
        return audit(args.target_python, args.profile)
    except (OSError, ValueError, subprocess.CalledProcessError, KeyError) as exc:
        print(f"Audit environment validation failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
