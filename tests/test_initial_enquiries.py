import json
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from conveyancing_skill.initial_enquiries import generate, validate

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "initial_enquiries"


def fixture(name):
    return json.loads((EXAMPLES / name / "Reviewed_Input.json").read_text())


@unittest.skipUnless(sys.platform in {"linux", "darwin"}, "Secure revision publication requires Linux or macOS")
class InitialEnquiriesTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(dir=Path("/tmp").resolve())
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name) / "revision"

    def test_all_four_profiles(self):
        from docx import Document

        self.output.mkdir(mode=0o700)
        for profile, expected in (("freehold", 2), ("leasehold", 2), ("commercial", 2), ("auction", 1)):
            with self.subTest(profile=profile):
                output = self.output / profile
                data = fixture(profile)
                generate(data, output)
                doc = Document(output / "Enquiries_Raised.docx")
                rows = [row for table in doc.tables for row in list(table.rows)[1:]]
                self.assertEqual(len(rows), expected)
                tracker = json.loads((output / "Enquiry_Tracker.json").read_text())
                self.assertEqual(tracker["review_status"], "pending")
                items = {item["enquiry_number"]: item for item in tracker["items"] if item["enquiry_number"]}
                for number, row in enumerate(rows, 1):
                    self.assertTrue(row.cells[0].text.startswith(f"{number}. "))
                    self.assertIn(items[number]["question"], row.cells[0].text)
                    self.assertTrue(all(cell.text == "" for cell in row.cells[1:]))
                    self.assertEqual(items[number]["replies"], [])
                    self.assertEqual(items[number]["status"], "outstanding")
                with ZipFile(output / "Enquiries_Raised.docx") as file:
                    document_xml = file.read("word/document.xml")
                    self.assertIn(b"w:tblHeader", document_xml)
                    self.assertIn(b"w:cantSplit", document_xml)
                    self.assertIn(b"PAGE", file.read("word/footer1.xml"))

    def test_internal_evidence_and_answered_issues_are_omitted_from_word(self):
        self.output.mkdir(mode=0o700)
        for profile, private_text in (("freehold", "shed is included"), ("leasehold", "lender condition")):
            output = self.output / profile
            generate(fixture(profile), output)
            self.assertIn(private_text, (output / "Internal_Evidence.md").read_text())
            with ZipFile(output / "Enquiries_Raised.docx") as file:
                self.assertNotIn(private_text.encode(), file.read("word/document.xml"))

    def test_auction_without_contract_review_is_rejected(self):
        data = fixture("auction")
        del data["issues"][0]["constraint_check"]
        with self.assertRaisesRegex(ValueError, "constraint_check"):
            validate(data)

    def test_unknown_source_is_rejected(self):
        data = fixture("freehold")
        data["issues"][0]["sources"][0]["document_id"] = "UNLISTED"
        with self.assertRaisesRegex(ValueError, "Unknown document"):
            generate(data, self.output)
        self.assertFalse(self.output.exists())

    def test_internal_source_cannot_be_disclosed(self):
        data = fixture("leasehold")
        data["issues"][0]["sources"][0]["document_id"] = "D-03"
        with self.assertRaisesRegex(ValueError, "seller-shared"):
            validate(data)

    def test_superseded_source_cannot_anchor_seller_enquiry(self):
        data = fixture("freehold")
        data["documents"][0]["status"] = "superseded"
        with self.assertRaisesRegex(ValueError, "seller-shared"):
            validate(data)

    def test_duplicate_question_is_rejected(self):
        data = fixture("freehold")
        data["issues"][1]["question"] = data["issues"][0]["question"].upper().replace(".", "!")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate(data)

    def test_missing_document_has_separate_classification(self):
        data = fixture("commercial")
        del data["issues"][0]["missing_document"]
        with self.assertRaisesRegex(ValueError, "missing_document"):
            validate(data)

    def test_no_external_questions_is_a_valid_draft(self):
        from docx import Document

        data = fixture("freehold")
        for issue in data["issues"]:
            issue["recipient"] = "internal"
        generate(data, self.output)
        doc = Document(self.output / "Enquiries_Raised.docx")
        self.assertFalse(doc.tables)
        self.assertTrue(any("No seller enquiries" in p.text for p in doc.paragraphs))

    def test_mixed_tenure_and_use_can_be_combined_with_auction(self):
        data = fixture("auction")
        data["matter"].update(tenure="mixed", use="mixed", titles=["DEMO-001", "DEMO-002"])
        generate(data, self.output)
        self.assertIn("mixed | mixed | auction", (self.output / "Internal_Evidence.md").read_text())

    def test_later_replies_are_never_overwritten_by_regeneration(self):
        data = fixture("freehold")
        generate(data, self.output)
        path = self.output / "Enquiry_Tracker.json"
        tracker = json.loads(path.read_text())
        tracker["items"][0]["replies"].append({"answer": "Copy transfer supplied", "supporting_documents": ["D-04"]})
        path.write_text(json.dumps(tracker))
        with self.assertRaises(FileExistsError):
            generate(data, self.output)
        self.assertEqual(json.loads(path.read_text()), tracker)

    def test_failed_render_removes_partial_revision(self):
        from unittest.mock import patch

        with patch("conveyancing_skill.initial_enquiries.write_schedule", side_effect=OSError):
            with self.assertRaises(OSError):
                generate(fixture("freehold"), self.output)
        self.assertFalse(self.output.exists())

    def test_partial_source_cannot_anchor_seller_enquiry(self):
        data = fixture("freehold")
        data["documents"][0]["status"] = "partial"
        with self.assertRaisesRegex(ValueError, "reviewed, seller-shared"):
            validate(data)

    def test_auction_cannot_be_pre_exchange(self):
        data = fixture("auction")
        data["matter"]["stage"] = "pre_exchange"
        with self.assertRaisesRegex(ValueError, "pre_bid"):
            validate(data)

    def test_padded_data_is_normalised_without_mutating_input(self):
        from docx import Document

        data = fixture("freehold")
        issue = data["issues"][0]
        issue["id"] = f" {issue['id']} "
        issue["kind"] = f" {issue['kind']} "
        data["matter"]["draft_date"] = f" {data['matter']['draft_date']} "
        data["documents"][0]["id"] = f" {data['documents'][0]['id']} "
        issue["sources"][0]["document_id"] = f" {issue['sources'][0]['document_id']} "
        generate(data, self.output)
        tracker = json.loads((self.output / "Enquiry_Tracker.json").read_text())
        self.assertTrue(issue["id"].startswith(" "))
        self.assertEqual(tracker["items"][0]["id"], issue["id"].strip())
        self.assertIsNotNone(tracker["items"][0]["enquiry_number"])
        doc = Document(self.output / "Enquiries_Raised.docx")
        self.assertTrue(doc.tables)

    def test_dotted_document_id_can_be_carried_over(self):
        data = fixture("freehold")
        old = data["documents"][0]["id"]
        imported = "D-001." + "a" * 55
        data["documents"][0]["id"] = imported
        for issue in data["issues"]:
            for source in issue["sources"]:
                if source["document_id"] == old:
                    source["document_id"] = imported
        generate(data, self.output)
        tracker = json.loads((self.output / "Enquiry_Tracker.json").read_text())
        self.assertEqual(tracker["documents"][0]["id"], imported)
        self.assertEqual(tracker["items"][0]["sources"][0]["document_id"], imported)

    def test_multiple_risks_retain_separate_next_actions(self):
        data = fixture("freehold")
        del data["issues"][0]["risk"]
        data["issues"][0]["risk_classifications"] = [
            {"level": "R2", "next_action": "Review title"},
            {"level": "R3", "next_action": "Discuss whether lender referral is required"},
        ]
        generate(data, self.output)
        schedule = (self.output / "Internal_Evidence.md").read_text()
        tracker = json.loads((self.output / "Enquiry_Tracker.json").read_text())
        self.assertIn("Risk R2: Review title", schedule)
        self.assertIn("Risk R3: Discuss whether lender referral is required", schedule)
        self.assertEqual(tracker["items"][0]["risk_classifications"], data["issues"][0]["risk_classifications"])

    def test_schedule_renders_values_as_inert_text(self):
        data = fixture("freehold")
        value = "Private <sample> with [label] and\n# punctuation"
        data["documents"][0]["name"] = value
        data["issues"][0]["summary"] = value
        data["issues"][0]["sources"][0]["fact"] = value
        generate(data, self.output)
        content = (self.output / "Internal_Evidence.md").read_text()
        self.assertNotIn("<sample>", content)
        self.assertNotIn("[label]", content)
        self.assertNotIn("\n# punctuation", content)
        self.assertEqual(content.count("&#60;sample&#62;"), 5)

    def test_output_rejects_checkout_even_when_input_claims_synthetic(self):
        data = fixture("freehold")
        data["synthetic"] = True
        (Path(self.temp.name) / ".git").touch()
        with self.assertRaisesRegex(ValueError, "outside Git"):
            generate(data, self.output)
        self.assertFalse(self.output.exists())

    def test_output_rejects_shared_or_symlinked_parent(self):
        parent = Path(self.temp.name)
        shared = parent / "shared"
        shared.mkdir(mode=0o755)
        with self.assertRaisesRegex(ValueError, "owner-only"):
            generate(fixture("freehold"), shared / "revision")
        link = parent / "alias"
        link.symlink_to(parent, target_is_directory=True)
        with self.assertRaises(OSError):
            generate(fixture("freehold"), link / "revision")
        self.assertFalse(self.output.exists())

    def test_output_remains_private_and_unpublished_until_complete(self):
        from unittest.mock import patch
        from conveyancing_skill.initial_enquiries import write_schedule

        def write_and_check(file, *args):
            self.assertFalse(self.output.exists())
            stages = list(Path(self.temp.name).iterdir())
            self.assertEqual(len(stages), 1)
            self.assertEqual(stat.S_IMODE(stages[0].stat().st_mode), 0o700)
            return write_schedule(file, *args)

        with patch("conveyancing_skill.initial_enquiries.write_schedule", side_effect=write_and_check):
            generate(fixture("freehold"), self.output)
        self.assertEqual(stat.S_IMODE(self.output.stat().st_mode), 0o700)
        self.assertEqual(len(list(self.output.iterdir())), 3)
        self.assertTrue(all(stat.S_IMODE(p.stat().st_mode) == 0o600 for p in self.output.iterdir()))

    def test_parent_identity_change_prevents_publication(self):
        from unittest.mock import patch
        from conveyancing_skill.initial_enquiries import write_schedule

        root = Path(self.temp.name)
        parent = root / "approved"
        parent.mkdir(mode=0o700)
        former = root / "former"
        output = parent / "revision"

        def change_parent(file, *args):
            parent.rename(former)
            parent.mkdir(mode=0o700)
            return write_schedule(file, *args)

        with patch("conveyancing_skill.initial_enquiries.write_schedule", side_effect=change_parent):
            with self.assertRaisesRegex(ValueError, "Output parent changed"):
                generate(fixture("freehold"), output)
        self.assertEqual(list(parent.iterdir()), [])
        self.assertEqual(list(former.iterdir()), [])

    def test_collision_leaves_existing_revision_and_allows_retry_after_cleanup(self):
        from unittest.mock import patch
        from conveyancing_skill.initial_enquiries import write_schedule

        def create_destination(file, *args):
            self.output.mkdir(mode=0o700)
            return write_schedule(file, *args)

        with patch("conveyancing_skill.initial_enquiries.write_schedule", side_effect=create_destination):
            with self.assertRaises(FileExistsError):
                generate(fixture("freehold"), self.output)
        self.assertEqual(list(self.output.iterdir()), [])
        self.assertEqual(list(Path(self.temp.name).iterdir()), [self.output])
        self.output.rmdir()
        generate(fixture("freehold"), self.output)
        self.assertEqual(len(list(self.output.iterdir())), 3)


class UnsupportedPrivateOutputTests(unittest.TestCase):
    def test_unverified_windows_acl_path_is_not_written(self):
        from unittest.mock import patch

        with TemporaryDirectory() as temporary:
            output = Path(temporary) / "revision"
            with patch("conveyancing_skill.enquiry_output.sys.platform", "win32"):
                with self.assertRaisesRegex(ValueError, "needs supported macOS or Linux"):
                    generate(fixture("freehold"), output)
            self.assertFalse(output.exists())


    def test_darwin_acl_checker_accepts_no_acl_but_fails_on_allow_entry(self):
        import ctypes
        import errno
        from unittest.mock import Mock
        from conveyancing_skill.enquiry_output import _darwin_acl_checker

        def no_acl(*args):
            ctypes.set_errno(errno.ENOENT)
            return None

        lib = Mock()
        lib.acl_get_fd_np.side_effect = no_acl
        _darwin_acl_checker(lib)(7)

        def tag(_entry, out):
            ctypes.cast(out, ctypes.POINTER(ctypes.c_int))[0] = 1  # EXTENDED_ALLOW
            return 0

        lib.acl_get_fd_np.side_effect = None
        lib.acl_get_fd_np.return_value = 42
        lib.acl_get_entry.return_value = 0
        lib.acl_get_tag_type.side_effect = tag
        with self.assertRaisesRegex(ValueError, "access-granting"):
            _darwin_acl_checker(lib)(7)
        lib.acl_free.assert_called_once_with(42)
