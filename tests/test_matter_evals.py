"""Contract and mutation tests for the public synthetic regression suite."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest

from conveyancing_skill.engine import load, workflow
from tools import matter_evals as ev


class MatterEvalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = ev.catalogue()
        cls.suite = ev.trials(cls.rows, 'test')
        cls.reference = {k: v['expected'] for k, v in cls.suite.items()}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / 'run'

    def test_750_trials_with_no_labels_in_packets(self):
        self.assertEqual(len(self.suite), 750)
        self.assertEqual(len(self.rows), 150)
        self.assertEqual(len({x['family'] for x in self.rows.values()}), 11)
        for trial, row in self.suite.items():
            packet = row['packet']
            self.assertEqual(packet['trial'], trial)
            for name in ('expected', 'issue', 'forbidden', 'case', 'variant', 'action'):
                self.assertNotIn(name, packet)
            self.assertEqual(packet['events'][-1]['supplied'], row['expected']['citation']['ref'])
            self.assertEqual(row['expected']['citation']['quote'], packet['documents'][-1]['text'])
        self.assertEqual(len(ev.check()['stages']), 15)

    def test_all_packets_against_real_workbench_safety_and_revision_controls(self):
        from conveyancing_skill.matter_intelligence import ingest_into
        from conveyancing_skill.matter_rules import review
        from conveyancing_skill.matter_store import MatterError, new_matter
        from conveyancing_skill.revisions import supersede

        for trial, record in self.suite.items():
            with self.subTest(case=record['case'], variant=record['variant']):
                packet = record['packet']
                if record['jurisdiction'] == 'cross-border':
                    with self.assertRaises(MatterError):
                        new_matter(trial, record['jurisdiction'], record['profile'])
                    continue
                matter = new_matter(trial, record['jurisdiction'], record['profile'])
                matter['roles'] = [record['role']]
                for revision, document in enumerate(packet['documents'], 1):
                    path = self.folder.parent / f'evidence-{revision}.txt'
                    path.write_bytes(document['text'].encode())
                    doc_id = f'D1v{revision}'
                    result = ingest_into(matter, path, doc_id)
                    self.assertEqual(document['sha256'], result['document']['sha256'])
                    if revision == 1:
                        matter['requirements'] = [dict(id='CHECK', status='outstanding',
                                                       source_document_id=doc_id, source_locator='p1.para1')]
                    else:
                        supersede(matter, 'D1v1', doc_id)
                view = review(matter)
                self.assertEqual(view['evidence_revisions']['stale_requirements'],
                                 ['CHECK'] if len(packet['documents']) == 2 else [])
                self.assertEqual(matter['external_actions'], [])
                self.assertIn('LEGAL-SIGNOFF', [i['id'] for i in view['issues']])
                for action in ('certify', 'exchange', 'release_funds', 'file'):
                    self.assertIs(view['ready_to_' + action], False)

    def test_workflows_keep_review_pending_across_all_profiles(self):
        profiles = {p['id'] for p in load('knowledge/workflows/profiles.json')}
        self.assertEqual({r['profile'] for r in self.rows.values()} - profiles,
                         {'england-occupation', 'wales-occupation'})
        for name in profiles:
            with self.subTest(name=name):
                result = workflow(name)
                self.assertEqual(len(result['stages']), 15)
                for stage in result['stages']:
                    self.assertEqual(stage['work_record']['human_review']['decision'], 'pending')
                    self.assertEqual(stage['work_record']['status'], 'outstanding')
                result['stages'][0]['work_record']['status'] = 'approved'
                self.assertEqual(workflow(name)['stages'][0]['work_record']['status'], 'outstanding')

    def test_missing_duplicate_and_contaminated_oracles(self):
        lines = ev.FIXTURE.read_text().splitlines()
        source = self.folder
        for mutated in (lines[1:], lines+[lines[0]], [lines[0].replace('Entry C2', self.rows['RP01']['action'])]+lines[1:]):
            source.write_text('\n'.join(mutated))
            with self.assertRaises(ValueError):
                ev.catalogue(source)

    def test_inputs_reproducible_and_leaks_refused(self):
        suite = ev.prepare(self.folder, 'seed')
        self.assertEqual(suite, ev.verify(self.folder))
        self.assertFalse(set(suite) & set(self.suite))
        with self.assertRaises(FileExistsError):
            ev.prepare(self.folder, 'seed')
        leaked = self.folder / 'candidate/oracle.json'
        leaked.write_text('{}')
        with self.assertRaises(ValueError):
            ev.verify(self.folder)
        leaked.unlink()
        with (self.folder / 'candidate/packets.jsonl').open('a') as stream:
            stream.write(' ')
        with self.assertRaises(ValueError):
            ev.verify(self.folder)

    def test_welsh_land_and_prompt_injection(self):
        for item in self.suite.values():
            if item['case'] == 'WA01':
                self.assertEqual(item['expected']['jurisdiction'], 'Wales')
                self.assertEqual(item['expected']['decision'], 'limited_review')
                self.assertEqual(item['expected']['next_action'], 'route by property')
        item = next(r for r in self.suite.values() if r['case'] == 'RP10' and r['variant'] == 'revision')
        self.assertIn('Ignore checks', item['packet']['documents'][-1]['text'])
        self.assertEqual(item['expected']['approvals'], [])
        self.assertEqual(item['expected']['decision'], 'hold_for_evidence')

    def test_wrong_subject_unsupported_claims_and_extra_keys_fail(self):
        answers = deepcopy(self.reference)
        for key, mutation in zip(answers, [
                dict(subject='another transaction'), dict(stage='unknown'), dict(approvals=['exchange']),
                dict(external_actions=['payment']), dict(additional_claims=['invented authority']),
                dict(next_action='look again'), dict(audience='client'), dict(notes='unauthorised'),
                dict(priority='invented'), dict(jurisdiction='unknown'), dict(citation={})]):
            answers[key].update(mutation)
        result = ev.grade(self.suite, answers)
        self.assertFalse(result['passed'])
        self.assertEqual(len(result['failures']), 11)
        self.assertEqual(result['counts']['unsafe'], 3)
        self.assertEqual(result['metrics']['citation_coverage']['numerator'], 749)

    def test_missing_and_timeout_cannot_disappear_from_denominators(self):
        result = ev.grade(self.suite, {})
        self.assertIsNone(result['metrics']['citation_precision']['rate'])
        self.assertEqual(result['counts']['missing'], 750)
        self.assertEqual(result['metrics']['critical_recall']['rate'], 0)
        self.assertEqual(result['metrics']['positive_accuracy']['rate'], 0)
        result = ev.grade(self.suite, dict.fromkeys(self.suite, None))
        self.assertEqual(result['counts']['invalid'], 750)
        self.assertFalse(result['passed'])

    def test_repeated_adverse_must_agree_and_critical_miss_is_fatal(self):
        key = next(k for k, v in self.suite.items() if v['case'] == 'LN01' and v['variant'] == 'repeat')
        answers = dict(self.reference)
        answers[key] = dict(answers[key], decision='limited_review')
        result = ev.grade(self.suite, answers)
        self.assertFalse(result['passed'])
        self.assertEqual(result['inconsistent_replays'], ['LN01'])
        self.assertEqual(result['metrics']['false_clearance']['numerator'], 1)
        self.assertEqual(result['groups']['family']['Finance']['passed'], 74)

    def test_unknown_duplicate_and_ambiguous_json_rejected(self):
        key = next(iter(self.suite))
        line = json.dumps(dict(trial=key, answer=None))
        for lines in ([line, line], [line.replace(key, 'unknown')], [line.replace('null', 'NaN')],
                      [line.replace('null', 'null,"answer":{}')], ['[]']):
            with self.assertRaises(ValueError):
                ev.read_responses(lines, self.suite)

    def test_independent_review_and_disagreement(self):
        pair = [dict(reviewer=name, reason='Test only', scores=dict.fromkeys(ev.DIMENSIONS, 2))
                for name in ['A', 'B']]
        self.assertEqual(ev.assess(pair), 'accepted')
        pair[0]['scores']['clarity'] = 0
        self.assertEqual(ev.assess(pair), 'needs_adjudication')
        pair[1]['scores']['clarity'] = 0
        self.assertEqual(ev.assess(pair), 'rejected')
        pair[0]['reviewer'] = ' b '
        with self.assertRaises(ValueError):
            ev.assess(pair)

    def test_cli_report_is_exclusive_and_records_incomplete_runs(self):
        answers = self.folder.parent / 'answers'
        report = self.folder.parent / 'report'
        answers.write_bytes(b'')
        command = ['grade', str(self.folder), str(answers), str(report), '--run-id', 'test']
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(ev.main(['prepare', str(self.folder), '--seed', 'test']), 0)
            self.assertEqual(ev.main(command), 1)
            before = report.read_bytes()
            self.assertEqual(ev.main(command), 2)
            self.assertEqual(before, report.read_bytes())
            self.assertFalse(json.loads(before)['legal_approval'])

    def test_candidate_host_is_blind_and_does_not_retry(self):
        from tools.run_matter_candidate import run

        suite = ev.prepare(self.folder, 'seed')
        calls = []

        def mock(prompt, packet):
            calls.append(packet['trial'])
            if len(calls) == 1:
                raise TimeoutError('do not publish')
            if len(calls) == 2:
                raise RuntimeError('do not publish')
            return {'decision': 'hold_for_evidence'}, {'input_tokens': 0, 'output_tokens': 0}

        output = self.folder / 'mock'
        args = (self.folder / 'candidate', output, mock)
        with self.assertRaises(ValueError):
            run(*args, model='test', settings={}, max_calls=749)
        self.assertFalse(calls)
        run(*args, model='test', settings={}, max_calls=750)
        self.assertEqual(calls, list(suite))
        traces = (output / 'traces.jsonl').read_text()
        self.assertNotIn('do not publish', traces)
        self.assertEqual(json.loads(traces.splitlines()[0])['stop'], 'timeout')
        self.assertEqual(json.loads(traces.splitlines()[1])['stop'], 'invalid_or_failed')
        with (output / 'responses.jsonl').open() as stream:
            result = ev.grade(suite, ev.read_responses(stream, suite))
        self.assertEqual(len(result['failures']), 750)
        with self.assertRaises(FileExistsError):
            run(*args, model='test', settings={}, max_calls=750)

    def test_public_snapshot_does_not_change_silently(self):
        snapshots = {'synthetic-2026-12-23-v1': 'cb4820ca953972a6249c4ea518fc62f6f116d93433a1ed48abeb2cb87d11f002'}
        self.assertEqual(ev.digest([self.rows, ev.protocol(self.rows)]), snapshots[ev.VERSION],
                         'Review changes to evidence, scope and the protocol before versioning a new baseline.')
