import unittest
from conveyancing_skill.building_society_execution import screen_execution

class BuildingSocietyExecutionTests(unittest.TestCase):
    def screen(self, when='2027-01-01', method='two_officers', officers=('director','director'), **kw):
        return screen_execution(when, method, officers, expressed=True, delivery='presumption', **kw)['findings']
    def test_execution_date_not_application_date(self):
        self.assertIn('new statutory route unavailable at execution date', self.screen('2026-12-31', application_date='2027-01-02'))
        self.assertNotIn('new statutory route unavailable at execution date', self.screen('2027-01-01', application_date='2026-12-31'))
    def test_combinations(self):
        for officers in [('director','director'),('director','secretary')]:
            self.assertFalse(any('capacities' in x for x in self.screen(officers=officers)))
        for officers in [('secretary','secretary'),('director',),('director','other')]:
            self.assertTrue(any('capacities' in x for x in self.screen(officers=officers)))
    def test_witness_and_attestation(self):
        self.assertIn('witness and attestation not evidenced', self.screen(method='witnessed_director',officers=('director',),witnessed=True,attested=False))
        self.assertNotIn('witness and attestation not evidenced', self.screen(method='witnessed_director',officers=('director',),witnessed=True,attested=True))
    def test_existing_methods_remain_reviewable(self):
        for method in ('seal','constitution','attorney'):
            self.assertIn('verify applicable authority and formalities for existing route', self.screen('2026-12-31',method))
        for form in ('DS1','DS3'):
            self.assertNotIn('board-authorised receipt practice is not a general deed route', self.screen('2026-12-31','board_receipt',form=form))
        self.assertIn('board-authorised receipt practice is not a general deed route', self.screen(method='board_receipt',form='TR1'))
    def test_missing_date_and_delivery(self):
        self.assertIn('execution date missing or invalid', self.screen(None))
        f=screen_execution('2027-01-01','two_officers',('director','director'),expressed=True,delivery='contrary_intention')
        self.assertIn('contrary intention: delivery cannot be presumed; investigate',f['findings'])
        self.assertFalse(f['legal_approval'])
    def test_missing_expression(self):
        self.assertIn('execution by society not expressed or not evidenced',screen_execution('2027-01-01','two_officers',('director','director'),delivery='presumption')['findings'])

class BuildingSocietyIntegrationTests(unittest.TestCase):
    def test_matter_review_preserves_practitioner_blocker_and_date(self):
        from conveyancing_skill.engine import review_matter
        record={'execution_date':'2026-12-31','application_date':'2027-01-03','method':'two_officers','signatories':['director','director'],'expressed':True,'delivery':'presumption','evidence_ref':'doc1'}
        result=review_matter({'building_society_executions':[record]})
        self.assertIn('BUILDING_SOCIETY_EXECUTION_REVIEW',result['completion_blockers'])
        self.assertTrue(any('unavailable' in issue['recorded_fact'] for issue in result['issues']))
    def test_complete_record_still_requires_practitioner(self):
        from conveyancing_skill.engine import review_matter
        result=review_matter({"building_society_executions":[{"execution_date":"2027-01-01","method":"witnessed_director","signatories":["director"],"witnessed":True,"attested":True,"expressed":True,"delivery":"delivered"}]})
        self.assertIn("BUILDING_SOCIETY_EXECUTION_REVIEW",result["completion_blockers"])

    def test_cli_and_bad_shapes(self):
        import contextlib, io, json, tempfile
        from pathlib import Path
        from conveyancing_skill.cli import main
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'record.json'; path.write_text(json.dumps({'execution_date':'2027-01-01','method':'witnessed_director','signatories':['director'],'witnessed':True,'attested':False}))
            output=io.StringIO()
            with contextlib.redirect_stdout(output): self.assertEqual(0,main(['building-society-execution',str(path)]))
            self.assertTrue(any('attestation' in x['recorded_fact'] for x in json.loads(output.getvalue())['issues']))
            path.write_text(json.dumps({'signatories':'director'}))
            with contextlib.redirect_stderr(io.StringIO()): self.assertEqual(2,main(['building-society-execution',str(path)]))
