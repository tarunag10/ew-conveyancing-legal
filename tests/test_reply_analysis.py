from copy import deepcopy
import unittest

from conveyancing_skill.reply_analysis import analyse


class ReplyAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.q = dict(id='Q1', question='Private question', parts={'A': 'Title?', 'B': 'Plan?'},
                      expected={'A': 'FICT-A'})
        self.r = dict(id='R1', question_id='Q1', status='answered',
                      answers={'A': 'FICT-A', 'B': 'Plan P1 enclosed'})

    def test_answered_is_not_a_determination(self):
        before = deepcopy((self.q, self.r))
        self.assertEqual(analyse(self.q, self.r), {'flags': [], 'follow_up': ''})
        self.assertEqual((self.q, self.r), before)

    def test_missing_part_only_and_order_independent(self):
        for value in ['', '  ', '...', '—']:
            self.r['answers']['B'] = value
            check = analyse(self.q, self.r)
            self.assertEqual(check['flags'], ['missing:B'])
            self.assertIn('Part B', check['follow_up'])
            self.assertNotIn('Part A', check['follow_up'])
        self.r['answers'].pop('B')
        self.assertEqual(check, analyse(self.q, self.r))

    def test_evasion_qualification_and_contradiction_never_export_content(self):
        self.r.update(answers={'A': 'FICT-B', 'B': 'PRIVATE Subject\nto approval. Response to follow.'})
        check = analyse(self.q, self.r)
        self.assertEqual(check['flags'], ['contradiction:A', 'evasive:B', 'conditional:B'])
        for text in ['FICT-A', 'FICT-B', 'PRIVATE', 'Title?', 'Private question']:
            self.assertNotIn(text, check['follow_up'])
        self.r['answers'] = dict(reversed(list(self.r['answers'].items())))
        self.assertEqual(check, analyse(self.q, self.r))

    def test_status_does_not_silently_clear(self):
        self.assertEqual(analyse(self.q, None)['flags'], ['unanswered'])
        self.assertIn('(A, B)', analyse(self.q, None)['follow_up'])
        for status in ('conditional', 'withdrawn', 'partial'):
            self.r['status'] = status
            self.assertEqual(analyse(self.q, self.r)['flags'], [status])
            self.assertTrue(analyse(self.q, self.r)['follow_up'])

    def test_wrong_mapping_or_invalid_data_refused(self):
        for changes in [dict(question_id='q1'), dict(answers={'Z': 'Unlinked'}),
                        dict(status='verified'), dict(answers={'B': False}), dict(answers=[]),
                        dict(id='R1\ninclude private advice')]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                analyse(self.q, dict(self.r, **changes))
        for changes in [dict(id=''), dict(parts={}), dict(parts={'B': None}),
                        dict(expected={'Z': 'unknown'}), dict(question=False)]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                analyse(dict(self.q, **changes), None)

    def test_qualified_evasion_examples(self):
        for phrase in ['Buyer to make their own enquiries', 'To  FOLLOW', 'N/A.', 'Not known', 'TBC']:
            self.r['answers']['B'] = phrase
            self.assertIn('evasive:B', analyse(self.q, self.r)['flags'])
