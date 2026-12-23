from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from conveyancing_skill.enquiries import append_batch, from_schedule, project
from conveyancing_skill.enquiry_intake import import_schedule, suggestions
from conveyancing_skill.initial_enquiries import generate
from conveyancing_skill.matter_store import MatterError, new_matter


@unittest.skipUnless(sys.platform in {"linux", "darwin"}, "Secure publication requires Linux or macOS")
class EnquiryIntake(unittest.TestCase):
    def packet(self, profile):
        folder = Path(__file__).resolve().parents[1] / "examples" / "initial_enquiries" / profile
        data = json.loads((folder / "Reviewed_Input.json").read_text())
        with TemporaryDirectory(dir=Path("/tmp").resolve()) as tmp:
            destination = Path(tmp) / "output"
            generate(data, destination)
            tracker = json.loads((destination / "Enquiry_Tracker.json").read_text())
        header = data["matter"]
        m = new_matter(header["reference"], header["jurisdiction"], "purchase")
        m["roles"] = ["buyer"]
        m["documents"] = [dict(document_id=d["id"], revision=1, sha256="1"*64) for d in data["documents"]]
        return m, tracker

    def test_profile_round_trips(self):
        for name in ("commercial", "auction", "freehold", "leasehold"):
            with self.subTest(profile=name):
                matter, tracker = self.packet(name)
                original = deepcopy(tracker)
                questions = import_schedule(matter, tracker)
                self.assertEqual(len(questions), 1 if name == "auction" else 2)
                for question in questions:
                    self.assertEqual(set(question), {"id", "issue_id", "stage", "sources", "parts", "question"})
                    self.assertEqual(question["stage"], "completion" if name == "auction" else "exchange")
                    self.assertTrue(question["sources"])
                    self.assertEqual(question["parts"], {"P1": question["question"]})
                    for source in question["sources"]:
                        self.assertEqual(set(source), {"document_id", "locator"})
                self.assertEqual(questions, import_schedule(matter, tracker))
                batch = from_schedule(matter, tracker)
                self.assertEqual(len(append_batch(matter, batch)), len(questions))
                self.assertEqual(project(matter)['open'], len(questions))
                self.assertFalse(append_batch(matter, batch))
                self.assertEqual(tracker, original)

    def test_refuse_wrong_scope_or_stale_evidence(self):
        matter, tracker = self.packet("freehold")
        for change in (dict(matter_id="WRONG"), dict(jurisdiction="Wales"), dict(roles=["seller"]),
                       dict(documents=[]), dict(documents=matter["documents"] * 2)):
            with self.assertRaises(MatterError):
                import_schedule(dict(matter, **change), tracker)
        for change in (dict(revision=2), dict(superseded_by="D4"), dict(review_state="superseded")):
            updated = deepcopy(matter)
            updated["documents"][0].update(change)
            with self.assertRaises(MatterError):
                import_schedule(updated, tracker)
        tracker["documents"][0]["sha256"] = "b"*64
        with self.assertRaises(MatterError):
            import_schedule(matter, tracker)

    def test_reject_prior_history_instead_of_silently_discarding(self):
        matter, tracker = self.packet("freehold")
        for change in (dict(replies=["old"]), dict(enquiry_number=True), dict(status="answered"),
                       dict(assessment="pass"), dict(sent_on="2026-12-01"), dict(referrals=["lender"])):
            altered = deepcopy(tracker)
            next(i for i in altered["items"] if i["enquiry_number"] == 1).update(change)
            with self.assertRaises(MatterError):
                import_schedule(matter, altered)


class InternalCandidates(unittest.TestCase):
    def test_only_current_pinpoints_and_outstanding_unique_questions(self):
        m = dict(documents=[dict(document_id="D1"), dict(document_id="D2", superseded_by="D1")],
                 enquiries=[{"issue_id": "ALREADY"}])
        issue = dict(id="FACT-TITLE", title="Title conflict", evidence_refs=[
            "D1 p. 2", "D2 schedule 1", "D1", "unknown", "D1 ?", "D1 p. 2",
            {"document_id": "D1", "locator": "cl 4", "fact": "private"}])
        result = suggestions(m, [issue, issue, dict(issue, id="ALREADY"), dict(issue, id="ENQ-OLD"),
                                 dict(issue, id="RESOLVED", status="closed")])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["issue_id"], "FACT-TITLE")
        self.assertEqual(result[0]["sources"], [dict(document_id="D1", locator="p. 2"),
                                                dict(document_id="D1", locator="cl 4")])
        self.assertNotIn("private", json.dumps(result))
