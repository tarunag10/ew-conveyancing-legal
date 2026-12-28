"""Regression tests for validation resilience, workbench inputs and CLI versions."""
import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from conveyancing_skill import __version__, cli, workbench
from conveyancing_skill.cli import _manifest_errors, _schema_errors, _skill_errors
from conveyancing_skill.engine import LegalReviewRequired, forms, tax_estimate
from conveyancing_skill.form_validation import validate_tr1_panel6
from conveyancing_skill.matter_lifecycle import post_completion
from conveyancing_skill.matter_rules import accounting
from conveyancing_skill.matter_store import MatterError, new_matter, write_matter


def patched(mutate, rel):
    original = cli.load

    def load(name):
        data = copy.deepcopy(original(name))
        if name == rel:
            mutate(data)
        return data

    return patch.object(cli, 'load', load)


def valid_financials(**extra):
    values = {'purchase_price': '100', 'deposit_paid': '0', 'seller_balance_stated': '100',
              'lender_net_advance': '0', 'client_funds_confirmed': '100',
              'costs_and_disbursements': '0', 'tax_and_filing': '0'}
    values.update(extra)
    return values


class RegistryValidationResilienceTests(unittest.TestCase):
    def test_missing_form_fields_are_reported_not_crashed(self):
        for key in ('status', 'file_revision_verified', 'official_download_link'):
            with self.subTest(key=key), patched(lambda rows, key=key: rows[0].pop(key), 'knowledge/forms/catalogue.json'):
                result = cli.validate()
                self.assertEqual('FAIL', result['status'])
                self.assertTrue(result['errors'])

    def test_missing_or_invalid_source_dates_are_reported(self):
        cases = [(lambda rows: rows[0].pop('last_verified_date'), 'Incomplete source'),
                 (lambda rows: rows[0].__setitem__('last_verified_date', 12345), 'Invalid source date'),
                 (lambda rows: rows[0].__setitem__('review_by', 12345), None)]
        for mutate, expected in cases:
            with self.subTest(mutate=mutate), patched(mutate, 'knowledge/legislation/source-index.json'):
                result = cli.validate()
                self.assertIn(result['status'], ('PASS', 'FAIL'))
                if expected:
                    self.assertTrue(any(expected in error for error in result['errors']), result['errors'])

    def test_missing_stage_fields_are_reported_not_crashed(self):
        cases = [('expected_outputs', 'Stage has no expected outputs'),
                 ('default_status', 'Unproven stage is marked complete'),
                 ('dependencies', None)]
        for key, expected in cases:
            with self.subTest(key=key), patched(lambda rows, key=key: rows[0].pop(key), 'knowledge/workflows/stages.json'):
                result = cli.validate()
                if expected:
                    self.assertEqual('FAIL', result['status'])
                    self.assertTrue(any(expected in error for error in result['errors']), result['errors'])
                else:
                    self.assertIn(result['status'], ('PASS', 'FAIL'))

    def test_rule_identity_is_validated(self):
        with patched(lambda rows: rows[0].pop('id'), 'knowledge/legislation/rules.json'):
            result = cli.validate()
            self.assertEqual('FAIL', result['status'])
            self.assertTrue(any('Rule' in error for error in result['errors']), result['errors'])
        with patched(lambda rows: rows.append(copy.deepcopy(rows[0])), 'knowledge/legislation/rules.json'):
            result = cli.validate()
            self.assertIn('Duplicate rule IDs', result['errors'])

    def test_malformed_profile_overrides_are_reported(self):
        with patched(lambda rows: rows[0].__setitem__('stage_overrides', 'invalid'),
                     'knowledge/workflows/profiles.json'):
            result = cli.validate()
            self.assertEqual('FAIL', result['status'])
            self.assertTrue(any('Invalid stage overrides' in error for error in result['errors']), result['errors'])
        with patched(lambda rows: rows[0].__setitem__('stage_overrides', {'unknown-stage': {'applies': True}}),
                     'knowledge/workflows/profiles.json'):
            result = cli.validate()
            self.assertTrue(any('Unknown override stage' in error for error in result['errors']), result['errors'])

    def test_current_registry_validates(self):
        result = cli.validate()
        self.assertEqual('PASS', result['status'], result['errors'])


class SkillMetadataTests(unittest.TestCase):
    def skill(self, root, name, text):
        folder = root / 'skills' / name
        folder.mkdir(parents=True)
        (folder / 'SKILL.md').write_text(text, encoding='utf-8')

    def test_valid_skill_frontmatter_passes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.skill(root, 'demo-skill', '---\nname: demo-skill\ndescription: A short demo skill.\n---\nBody\n')
            self.assertEqual([], _skill_errors(root))

    def test_missing_or_invalid_skill_metadata_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.skill(root, 'no-frontmatter', 'Just text.\n')
            self.skill(root, 'bad-name', '---\nname: Bad_Name\ndescription: Text.\n---\n')
            self.skill(root, 'no-description', '---\nname: no-description\n---\n')
            errors = _skill_errors(root)
            self.assertTrue(any('frontmatter missing' in error for error in errors), errors)
            self.assertTrue(any('Invalid skill name' in error for error in errors), errors)
            self.assertTrue(any('Missing skill description' in error for error in errors), errors)

    def test_duplicate_skill_names_are_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.skill(root, 'first', '---\nname: same-name\ndescription: First description.\n---\n')
            self.skill(root, 'second', '---\nname: same-name\ndescription: Second description.\n---\n')
            self.assertTrue(any('Duplicate skill name' in error for error in _skill_errors(root)))

    def test_long_description_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.skill(root, 'long', '---\nname: long\ndescription: ' + 'x' * 1025 + '\n---\n')
            self.assertTrue(any('too long' in error for error in _skill_errors(root)))


class ManifestAndSchemaTests(unittest.TestCase):
    def test_manifest_versions_and_json_are_checked(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'plugin.json').write_text(json.dumps({'version': __version__}), encoding='utf-8')
            (root / '.codex-plugin').mkdir()
            (root / '.codex-plugin/plugin.json').write_text(json.dumps({'version': '0.0.1'}), encoding='utf-8')
            (root / 'gemini-extension.json').write_text('not json', encoding='utf-8')
            errors = _manifest_errors(root)
            self.assertTrue(any('.codex-plugin/plugin.json' in error for error in errors), errors)
            self.assertTrue(any('gemini-extension.json' in error for error in errors), errors)

    def test_schema_documents_are_checked(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'schemas').mkdir()
            (root / 'schemas/good.json').write_text(json.dumps({'$schema': 'https://json-schema.org/draft/2020-12/schema'}), encoding='utf-8')
            (root / 'schemas/missing.json').write_text(json.dumps({'title': 'No schema identifier'}), encoding='utf-8')
            (root / 'schemas/broken.json').write_text('{', encoding='utf-8')
            errors = _schema_errors(root)
            self.assertTrue(any('missing.json' in error for error in errors), errors)
            self.assertTrue(any('broken.json' in error for error in errors), errors)


class EngineInputTests(unittest.TestCase):
    def test_tax_estimate_validates_selector_and_date(self):
        with self.assertRaises(LegalReviewRequired) as ctx:
            tax_estimate('england', 300000, '2026-12-04', 'false', acknowledge_simple=True)
        self.assertIn('boolean', str(ctx.exception))
        with self.assertRaises(LegalReviewRequired):
            tax_estimate(None, 300000, '2026-12-04', False, acknowledge_simple=True)
        with self.assertRaises(LegalReviewRequired):
            tax_estimate('england', 300000, 'not-a-date', False, acknowledge_simple=True)
        self.assertEqual('5000.00', tax_estimate('england', 300000, '2026-12-04', False, acknowledge_simple=True)['tax'])

    def test_forms_requires_text_query(self):
        with self.assertRaises(LegalReviewRequired):
            forms(None)


class WorkbenchInputTests(unittest.TestCase):
    def test_malformed_seller_adjustments_refused(self):
        for adjustments in ([1], ['x'], {'amount': '1'}, [{'amount': None}], 'x'):
            with self.subTest(adjustments=adjustments):
                with self.assertRaises(MatterError):
                    accounting({'financials': valid_financials(seller_adjustments=adjustments)})
        result = accounting({'financials': valid_financials(seller_adjustments=[{'amount': '10'}])})
        self.assertEqual('discrepancy_or_funding_gap', result['state'])
        self.assertEqual('110.00', result['seller_expected'])

    def test_malformed_post_completion_entries_refused(self):
        matter = new_matter('SYN-1', 'England', 'registered-freehold-sale')
        for values in ('x', [], {'tax': 'x'}, {'tax': []}):
            with self.subTest(values=values):
                with self.assertRaises(MatterError):
                    post_completion(dict(matter, post_completion=values))
        result = post_completion(dict(matter, specialist={'leasehold': 'x'}))
        self.assertNotIn('notices', [task['id'] for task in result['tasks']])

    def test_workbench_accounting_returns_structured_refusal(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'matter.json'
            matter = new_matter('SYN-1', 'England', 'registered-freehold-sale')
            matter['financials'] = valid_financials(seller_adjustments=[1])
            write_matter(path, matter, 'created')
            stderr = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(stderr):
                code = workbench.main(['accounting', str(path)])
            self.assertEqual(2, code)
            payload = json.loads(stderr.getvalue())
            self.assertEqual('REFUSED_UNVERIFIED_OR_INVALID', payload['status'])
            self.assertIn('seller_adjustments', payload['error'])

    def test_workbench_version_flag(self):
        output = io.StringIO()
        with self.assertRaises(SystemExit) as ctx, contextlib.redirect_stdout(output):
            workbench.main(['--version'])
        self.assertEqual(0, ctx.exception.code)
        self.assertIn(__version__, output.getvalue())


class CliMetadataTests(unittest.TestCase):
    def test_main_version_flag(self):
        output = io.StringIO()
        with self.assertRaises(SystemExit) as ctx, contextlib.redirect_stdout(output):
            cli.main(['--version'])
        self.assertEqual(0, ctx.exception.code)
        self.assertIn(__version__, output.getvalue())

    def test_agent_team_version_flag(self):
        from conveyancing_skill import agent_team
        output = io.StringIO()
        with self.assertRaises(SystemExit) as ctx, contextlib.redirect_stdout(output):
            agent_team.main(['--version'])
        self.assertEqual(0, ctx.exception.code)
        self.assertIn(__version__, output.getvalue())


class Panel6ValidationTests(unittest.TestCase):
    def test_care_of_flag_must_be_boolean(self):
        errors = validate_tr1_panel6([{'type': 'postal', 'value': '1 High Street', 'care_of': 'yes'}])
        self.assertTrue(any('care_of' in error for error in errors), errors)
        self.assertEqual([], validate_tr1_panel6([{'type': 'postal', 'value': '1 High Street', 'care_of': True}]))


if __name__ == '__main__':
    unittest.main()
