"""Fictional scenarios, no legal or documentary sign-off."""
import unittest
import tempfile
import json
import shutil
from pathlib import Path
from unittest.mock import patch
from conveyancing_skill import engine
from conveyancing_skill.building_safety import notice_dates, historical_review, illustrate_cap, illustrate_statutory_value, preflight

ROOT=Path(__file__).resolve().parents[1]

class DeadlineTests(unittest.TestCase):
    def baseline(self, **kwargs):
        n={'issue_date':'2026-07-01','received_date':'2026-07-03','receipt_ref':'Fictional receipt', 'reply_date':'2026-08-28','notice_ref':'Fictional notice page 1'}
        n.update(kwargs)
        return n
    def test_minimum_from_receipt(self):
        r=notice_dates(self.baseline(reply_date='2026-08-26'),'2026-08-20')
        self.assertEqual('2026-08-28',r['minimum_reply_date_if_receipt_correct'])
        self.assertIn('REPLY_BEFORE_EIGHT_WEEK_MINIMUM',r['issues'])
    def test_no_inferred_receipt(self):
        r=notice_dates(self.baseline(received_date=None),'2026-08-20')
        self.assertIsNone(r['minimum_reply_date_if_receipt_correct'])
        self.assertIn('ACTUAL_RECEIPT_UNEVIDENCED',r['issues'])
    def test_timely_four_weeks(self):
        r=notice_dates(self.baseline(statutory_request_received_date='2026-08-25',statutory_request_ref='Fictional delivery receipt'),'2026-08-26')
        self.assertEqual('2026-09-25',r['protective_diary_date'])
        self.assertTrue(r['timely_request_evidenced'])
    def test_on_deadline_not_before(self):
        r=notice_dates(self.baseline(statutory_request_received_date='2026-08-28',statutory_request_ref='Receipt'),'2026-08-28')
        self.assertFalse(r['timely_request_evidenced'])
        self.assertEqual('2026-08-28',r['protective_diary_date'])
    def test_no_receipt_of_request(self):
        r=notice_dates(self.baseline(statutory_request_received_date='2026-08-25'),'2026-08-26')
        self.assertEqual('2026-08-28',r['protective_diary_date'])
    def test_no_notice_evidence(self):
        r=notice_dates(self.baseline(notice_ref='',statutory_request_received_date='2026-08-25',statutory_request_ref='Receipt'),'2026-08-26')
        self.assertFalse(r['timely_request_evidenced'])
    def test_agreement_not_request(self):
        r=notice_dates(self.baseline(statutory_request_received_date='2026-08-25',statutory_request_ref='Receipt',further_requested_date='2026-10-31'),'2026-08-26')
        self.assertEqual('2026-09-25',r['protective_diary_date'])
        self.assertIn('FURTHER_EXTENSION_NOT_CONFIRMED',r['issues'])
    def test_written_reviewed_agreement(self):
        r=notice_dates(self.baseline(statutory_request_received_date='2026-08-25',statutory_request_ref='Receipt',further_agreed_date='2026-10-31',further_agreement_date='2026-09-01',further_agreement_ref='Written agreement',agreement_reviewed_by_solicitor=True),'2026-09-02')
        self.assertEqual('2026-10-31',r['protective_diary_date'])
        self.assertEqual('2026-10-30',r['internal_working_day_target'])
        self.assertEqual('UNDETERMINED',r['notice_validity'])
    def test_late_agreement_escalates(self):
        r=notice_dates(self.baseline(further_agreed_date='2026-10-31',further_agreement_date='2026-09-01',further_agreement_ref='Written agreement',agreement_reviewed_by_solicitor=True),'2026-09-02')
        self.assertEqual('2026-08-28',r['protective_diary_date'])
        self.assertIn('LATE_AGREEMENT_REQUIRES_REVIEW',r['issues'])
    def test_reminder_and_expired(self):
        r=notice_dates(self.baseline(),'2026-08-29')
        self.assertEqual('2026-08-14',r['no_reply_checkpoint'])
        self.assertEqual('2026-08-21',r['reminder_deadline'])
        self.assertIn('STATUTORY_REMINDER_EVIDENCE_MISSING_OR_LATE',r['issues'])
        self.assertIn('DEADLINE_PASSED_URGENT_REVIEW',r['issues'])

class HistoryTests(unittest.TestCase):
    def test_later_corporate_purchaser_not_disqualification(self):
        r=historical_review({'current_acquisition_date':'2025-03-10','current_tenant_company':True,'historical_tenant_ref':'Prior title and transfer','historical_tenant_company':False,'historical_principal_home':True,'principal_home_ref':'Fictional residence evidence'})
        self.assertEqual('POTENTIALLY_SATISFIED_ON_INPUTS',r['historical_ownership_limb'])
        self.assertIn('CORPORATE_EXECUTION_AUTHORITY_REQUIRED',r['issues'])
        self.assertIn('UNDETERMINED',r['qualifying_lease'])
    def test_unknown_not_negative(self):
        r=historical_review({'historical_tenant_ref':'Historical title'})
        self.assertEqual('UNDETERMINED',r['historical_ownership_limb'])
        self.assertIn('CHECK_EXISTING_CERTIFICATE_FIRST',r['issues'])
    def test_corporate_principal_home_conflict(self):
        r=historical_review({'historical_tenant_ref':'Company title','historical_tenant_company':True,'historical_principal_home':True,'principal_home_ref':'Assertion'})
        self.assertIn('COMPANY_PRINCIPAL_HOME_CONFLICT',r['issues'])
        self.assertEqual('UNDETERMINED',r['historical_ownership_limb'])
    def test_historical_two_other_properties(self):
        r=historical_review({'historical_tenant_ref':'Company title','historical_tenant_company':True,'historical_principal_home':False,'historical_other_uk_dwellings':2,'ownership_count_ref':'Historical verified data'})
        self.assertEqual('POTENTIALLY_SATISFIED_ON_INPUTS',r['historical_ownership_limb'])
    def test_later_price_not_allowed(self):
        r=historical_review({'last_open_market_sale_date':'2025-02-01','historical_sale_price':500000})
        self.assertIn('POST_CUTOFF_PRICE_NOT_ACCEPTABLE',r['issues'])
    def test_prior_certificate_needs_evidence(self):
        self.assertIn('PRIOR_CERTIFICATE_UNEVIDENCED',historical_review({'prior_certificate_exists':True})['issues'])

class MoneyTests(unittest.TestCase):
    def test_boundary_values(self):
        for value,london,expected in [(1000000,True,'15000.00'),(1000001,True,'50000.00'),(2000000,False,'50000.00'),(2000001,False,'100000.00'),(325000,True,'15000.00'),(324999,True,'0.00'),(175000,False,'10000.00'),(174999,False,'0.00')]:
            with self.subTest(value=value,london=london):
                r=illustrate_cap(value,london,basis_confirmed=True)
                self.assertEqual(expected,r['illustrative_max_after_simple_low_value_check'])
                self.assertIsNone(r['actual_payable'])
    def test_shared_ownership_separate(self):
        r=illustrate_cap(500000,True,25,basis_confirmed=True)
        self.assertEqual('3750.00',r['paragraph6_permitted_maximum'])
        self.assertEqual('REVIEW_SHARED_OWNERSHIP_LOW_VALUE_SEPARATELY',r['low_value_exemption'])
    def test_post_2020_sale_no_multiplier(self):
        r=illustrate_statutory_value('2021-10-01',250000,sale_ref='Fictional completion statement',basis_confirmed=True)
        self.assertEqual('250000.00',r['illustrative_value_before_shared_ownership_adjustment'])
    def test_2020_sale_requires_source(self):
        with self.assertRaises(ValueError): illustrate_statutory_value('2020-10-01',200000,sale_ref='Evidence',basis_confirmed=True)
        r=illustrate_statutory_value('2020-10-01',200000,sale_ref='Evidence',basis_confirmed=True,prescribed_multiplier='1.04',multiplier_ref='Schedule 2 checked')
        self.assertEqual('208000.00',r['illustrative_value_before_shared_ownership_adjustment'])
    def test_post_cutoff_rejected(self):
        with self.assertRaises(ValueError): illustrate_statutory_value('2022-02-14',250000,sale_ref='Evidence',basis_confirmed=True)
    def test_not_legal_signoff_and_wales_rejected(self):
        self.assertFalse(preflight({'jurisdiction':'England','history':{}})['legal_sign_off'])
        with self.assertRaises(ValueError):preflight({'jurisdiction':'Wales','history':{}})

class SupplementTests(unittest.TestCase):
    def test_additive_merge_and_conflict(self):
        registry=[('knowledge/forms/catalogue.json','forms.json','code'),('knowledge/legislation/source-index.json','sources.json','id'),('knowledge/legislation/rules.json','rules.json','id'),('knowledge/workflows/profiles.json','profiles.json','id')]
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();shutil.copytree(ROOT/'knowledge/building-safety',root/'knowledge/building-safety')
            with patch.object(engine,'ROOT',root):
                for rel,file,key in registry:
                    base=root/rel;base.parent.mkdir(parents=True,exist_ok=True)
                    extra=json.loads((root/'knowledge/building-safety'/file).read_text())
                    original=[{key:'fictional-base-record'}]
                    base.write_text(json.dumps(original))
                    self.assertEqual(original+extra,engine.load(rel))
                    base.write_text(json.dumps([{key:extra[0][key]}]))
                    with self.assertRaises(engine.LegalReviewRequired):engine.load(rel)
    def test_sources_and_rules_integrity(self):
        p=ROOT/'knowledge/building-safety'
        sources=json.loads((p/'sources.json').read_text());rules=json.loads((p/'rules.json').read_text())
        ids={s['id'] for s in sources}
        self.assertEqual(len(ids),len(sources))
        self.assertTrue(all(r['source_id'] in ids and r['legal_reviewer_approved'] is False for r in rules))
        self.assertTrue(all(s['url'].startswith('https://') for s in sources))

if __name__=='__main__':unittest.main()
