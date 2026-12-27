#!/usr/bin/env python3
"""Deterministic golden evaluation of the offline conveyancing CLI contract.

Runs the local command line without network or model calls and compares the
structured output with the expected fields in the case file. Add cases here
for contract-level regressions (validation, deadlines, tax arithmetic,
completion arithmetic, panel 6 checks). Legal approval is not implied.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASES = ROOT / 'evals/cases/cli_core.json'

try:
    from conveyancing_skill import cli
except ImportError:  # Running from an uninstalled checkout
    sys.path.insert(0, str(ROOT / 'src'))
    from conveyancing_skill import cli


def value_at(data, path):
    current = data
    for part in str(path).split('.'):
        if isinstance(current, list):
            current = current[int(part)]
        elif isinstance(current, dict):
            current = current[part]
        else:
            raise KeyError(path)
    return current


def run_case(case):
    """Run one command in-process and return (exit code, payload, output, error)."""
    with tempfile.TemporaryDirectory(prefix='conveyancing-eval-') as temp:
        folder = Path(temp)
        source = folder / 'input.json'
        if 'input' in case:
            source.write_text(json.dumps(case['input']), encoding='utf-8')
        arguments = [argument.replace('{input}', str(source)) for argument in case['command']]
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = cli.main(arguments)
    text = stderr.getvalue() if case.get('stream') == 'stderr' else stdout.getvalue()
    return code, text.strip(), stderr.getvalue().strip(), case.get('exit', 0)


def evaluate(cases_file=DEFAULT_CASES):
    document = json.loads(Path(cases_file).read_text(encoding='utf-8'))
    failures = []
    passed = 0
    for case in document['cases']:
        identifier = case['id']
        try:
            code, text, stderr, expected_code = run_case(case)
            payload = json.loads(text)
            if code != expected_code:
                raise AssertionError(f'exit code {code} != {expected_code}')
            for path, expected in case.get('expect', {}).items():
                actual = value_at(payload, path)
                if actual != expected:
                    raise AssertionError(f'{path}: expected {expected!r}, got {actual!r}')
            passed += 1
        except Exception as exc:  # Report every failure; a malformed case is a failure.
            failures.append({'id': identifier, 'error': str(exc)})
    return {'status': 'PASS' if not failures else 'FAIL', 'cases': len(document['cases']),
            'passed': passed, 'failures': failures, 'case_file': str(cases_file)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases', type=Path, default=DEFAULT_CASES, help='Deterministic case JSON file')
    args = parser.parse_args(argv)
    result = evaluate(args.cases)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
