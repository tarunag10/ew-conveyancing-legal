"""Fictional lender decisions must concern the exact question and version."""
from copy import deepcopy
from unittest import TestCase

from conveyancing_skill.enquiry_lender import assess_lender


class EnquiryLenderTests(TestCase):
    def setUp(self):
        self.scope = dict(lender_id="L1", facility_id="F1", product="Bridge", representation="separate",
                          offer_id="OFF-2", title_numbers=["A", "B"])
        self.offer = dict(document_id="OFF-2", document_type="lender_offer", revision=2)
        self.letter = dict(document_id="DEC", document_type="lender_decision")
        self.matter = dict(lender=dict(id="L1", facility_id="F1", product="Bridge", representation="separate"),
                           documents=[self.offer, self.letter])
        self.q = dict(id="Q1", lender_scope=self.scope)
        self.reply = dict(id="R1", question_id="Q1")
        self.d = dict(question_id="Q1", reply_id="R1", document_id="DEC", locator="paragraph 2",
                      decision_date="2026-12-01", reviewed_at="2026-12-02", reviewed_by="Reviewer",
                      status="accepted", lender_scope=deepcopy(self.scope))

    def result(self, **changes):
        return assess_lender(self.matter, self.q, self.reply, dict(self.d, **changes))

    def test_scope_reordered_and_explicitly_waived(self):
        self.d["lender_scope"]["title_numbers"].reverse()
        for state in ("accepted", "waived"):
            self.assertEqual(self.result(status=state), {"status": "recorded", "flags": []})

    def test_missing_response_is_pending_only_when_required(self):
        self.assertEqual(assess_lender({}, {}, None, None)["flags"], [])
        self.assertTrue(assess_lender({}, {}, None, self.d)["flags"])
        self.assertEqual(assess_lender(self.matter, self.q, None, None)["status"], "pending")
        self.assertTrue(assess_lender(self.matter, self.q, None, self.d)["flags"])

    def test_mismatch_of_each_scope_dimension_blocks(self):
        for key in self.scope:
            with self.subTest(key=key):
                self.assertTrue(self.result(lender_scope=dict(self.scope, **{key: "other"}))["flags"])
        for titles in ([], ["A"], ["A", "B", "C"], ["A", "B", "B"], {}, ["A", {}]):
            self.assertTrue(self.result(lender_scope=dict(self.scope, title_numbers=titles))["flags"])

    def test_missing_or_superseded_approval_or_offer(self):
        for doc in (self.offer, self.letter):
            for field, value in (("review_state", "superseded"), ("superseded_by", "V3"),
                                 ("lender_id", "WRONG"), ("title_numbers", ["B"])):
                doc[field] = value
                self.assertTrue(self.result()["flags"])
                del doc[field]
            self.matter["documents"].append(deepcopy(doc))
            self.assertTrue(self.result()["flags"])
            self.matter["documents"].pop()
        self.letter["document_type"] = "lender_instructions"
        self.assertTrue(self.result()["flags"])

    def test_matter_scope_and_replaced_reply(self):
        for field in ("id", "product", "representation", "facility_id"):
            old = self.matter["lender"].pop(field)
            self.assertTrue(self.result()["flags"])
            self.matter["lender"][field] = old
        self.reply["id"] = "R2"
        self.assertTrue(self.result()["flags"])

    def test_contradictory_claims_cannot_advance(self):
        self.assertTrue(self.result(conditions=["valuation"])["flags"])
        self.assertTrue(self.result(withdrawn=True)["flags"])
        self.letter["reply_id"] = "R2"
        self.assertTrue(self.result()["flags"])

    def test_dates_reviewer_and_approval_are_required(self):
        for key, value in (("decision_date", "2026-02-30"), ("reviewed_at", "2026-11-30"),
                           ("reviewed_by", " "), ("locator", ""), ("status", "acknowledged"),
                           ("status", "conditional"), ("question_id", "other"), ("reply_id", None)):
            self.assertTrue(self.result(**{key: value})["flags"])
