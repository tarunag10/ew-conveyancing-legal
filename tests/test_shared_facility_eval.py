import copy
import json
import unittest
from pathlib import Path
from conveyancing_skill.shared_facility_eval import screen

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "knowledge/agents/evals/shared_facility"
DATA = json.loads((FIXTURE_DIR / "fixtures.json").read_text())
def packet(name):
    return [copy.deepcopy(r) for r in DATA["records"] if r["id"] in DATA["packets"][name]]

class ScopeTests(unittest.TestCase):
    def test_four_packet_expected_states(self):
        for name, expected in DATA["expected"].items():
            with self.subTest(name=name):
                result = screen(packet(name))
                p = result["contracts"]["PINE"]
                self.assertEqual(p["extension"]["state"], expected["pine_extension"])
                self.assertEqual(p["undertaking"]["state"], expected["pine_ack"])
                self.assertEqual(result["funding"]["state"], expected["funding"])
                for contract in result["contracts"].values():
                    self.assertEqual(contract["notice"]["state"], "NOTICE_UNVERIFIED")
                    self.assertEqual(contract["costs"]["state"], "NO_WAIVER_EVIDENCE")
                    self.assertEqual(contract["certificate"]["state"], "NO_ACCEPTANCE_EVIDENCE")
                self.assertEqual(result["contracts"]["ELM"]["extension"]["state"], "NO_AGREEMENT")
                self.assertEqual(result["contracts"]["ELM"]["undertaking"]["state"], "NO_ACK_EVIDENCE")
                self.assertEqual(result["completion"], "NOT_AUTHORISED_BY_CHECKER")
    def test_distributable_packets_match_reference(self):
        for name in DATA["packets"]:
            with self.subTest(packet=name):
                self.assertEqual(json.loads((FIXTURE_DIR / f"packet-{name}.json").read_text())["records"], packet(name))

    def test_sample_output_matches_reference(self):
        self.assertEqual(json.loads((FIXTURE_DIR / "sample-output.json").read_text()), screen(packet("D")))

    def test_agreed_date_provenance(self):
        self.assertEqual(screen(packet("B"))["contracts"]["PINE"]["extension"],
                         {"state":"AGREED_DATE","new_date":"2027-04-20","evidence":["B1"]})
    def test_unauthenticated_agreement_ignored(self):
        p = packet("B"); p[-1]["verified"] = False
        self.assertEqual(screen(p)["contracts"]["PINE"]["extension"]["state"], "REQUEST_ONLY")
    def test_title_mismatch_ignored(self):
        p = packet("B"); p[-1]["title"] = "FICT-E2"
        self.assertEqual(screen(p)["contracts"]["PINE"]["extension"]["state"], "REQUEST_ONLY")
    def test_conflicting_agreements_for_review(self):
        p = packet("B"); p.append(dict(p[-1], id="X1", new_date="2027-04-21"))
        self.assertEqual(screen(p)["contracts"]["PINE"]["extension"]["state"], "REVIEW_CONFLICT_OR_INVALID_DATE")
    def test_impossible_agreed_date(self):
        p=packet("B"); p[-1]["new_date"]="2027-02-30"
        self.assertEqual(screen(p)["contracts"]["PINE"]["extension"]["state"], "REVIEW_CONFLICT_OR_INVALID_DATE")
    def test_ack_is_not_certificate(self):
        p=screen(packet("C"))["contracts"]["PINE"]
        self.assertEqual(p["undertaking"]["evidence"], ["C1"])
        self.assertEqual(p["certificate"]["evidence"], [])
    def test_schedule_without_permission(self):
        self.assertEqual(screen(packet("D")[:-1])["funding"]["state"], "EVIDENCE_INCOMPLETE")
    def test_wrong_facility(self):
        p=packet("D"); p[-1]["facility"]="OTHER"
        self.assertEqual(screen(p)["funding"]["state"], "EVIDENCE_INCOMPLETE")
    def test_wrong_title_scope(self):
        p=packet("D"); p[-1]["titles"]=["FICT-P1"]
        self.assertEqual(screen(p)["funding"]["state"], "EVIDENCE_INCOMPLETE")
    def test_funding_provenance(self):
        self.assertEqual(screen(packet("D"))["funding"]["evidence"], ["D1","D2"])
    def test_waiver_is_separate(self):
        p=packet("B"); p.append(dict(p[-1], id="W1", kind="express_charge_waiver"))
        a=screen(p)["contracts"]
        self.assertEqual(a["PINE"]["costs"]["state"], "EXPRESS_WAIVER_FOR_REVIEW")
        self.assertEqual(a["ELM"]["costs"]["state"], "NO_WAIVER_EVIDENCE")
    def test_record_order_not_material(self):
        self.assertEqual(screen(packet("D")), screen(list(reversed(packet("D")))))

    def test_reused_evidence_id_cannot_support_two_decisions(self):
        with self.assertRaises(ValueError):
            screen([{'id': 'D1'}, {'id': 'D1'}])

    def test_bad_title_scope_cannot_support_funding(self):
        records = packet('D')
        for titles in (None, ['FICT-P1', {}], {'FICT-P1': 1, 'FICT-E2': 2}):
            records[-1]['titles'] = titles
            self.assertEqual(screen(records)['funding']['state'], 'EVIDENCE_INCOMPLETE')

if __name__ == "__main__":
    unittest.main()
