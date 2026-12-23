"""Fictional completion-day flows. No account details or payment actions."""
from copy import deepcopy
from unittest import TestCase

from conveyancing_skill.matter_store import MatterError
from conveyancing_skill.reconciliation import reconcile_lines


def cash(key, party, category, pence, facility="F1"):
    return {"id": key, "party_id": party, "facility_id": facility, "category": category, "pence": pence}


def purchase():
    # DEMO-014, step 7. The earlier deposit is already deducted from the seller's balance.
    rows = [
        cash("L", "LENDER", "lender_net_advance", 30_000_000),
        cash("B", "BUYER", "client_funds_confirmed", 6_000_000),
        cash("S", "SELLER", "seller_balance_stated", 36_000_000),
    ]
    return {"purchase_price": "400000", "deposit_paid": "40000", "seller_balance_stated": "360000",
            "lender_net_advance": "300000", "client_funds_confirmed": "£60,000.00",
            "costs_and_disbursements": "0", "tax_and_filing": "0",
            "ledger": {"currency": "GBP", "expected": rows, "actual": deepcopy(rows)}}


class ReconciliationTests(TestCase):
    def test_legacy_omission_is_distinct_from_invalid_input(self):
        self.assertIsNone(reconcile_lines({"purchase_price": "400000"}))
        for invalid in (None, {}, [], "GBP", {"currency": "GBP", "expected": [], "actual": []}):
            with self.subTest(invalid=invalid), self.assertRaises(MatterError):
                reconcile_lines({"ledger": invalid})

    def test_golden_purchase_order_independent_no_authority(self):
        f = purchase()
        before = deepcopy(f)
        result = reconcile_lines(f)
        self.assertEqual(f, before)
        self.assertFalse(result["approved_for_funds_release"])
        self.assertEqual(result["state"], "reconciled_arithmetically_only")
        self.assertEqual(result["discrepancies"], [])
        self.assertEqual(result["expected"]["incoming_pence"], 36_000_000)
        self.assertEqual(result["actual"]["shortfall_pence"], 0)
        self.assertEqual(result["actual"]["by_party"]["SELLER"]["outgoing_pence"], 36_000_000)
        f["ledger"]["actual"].reverse()
        self.assertEqual(result, reconcile_lines(f))

    def test_one_penny_short(self):
        f = purchase()
        f["ledger"]["actual"][1]["pence"] -= 1
        result = reconcile_lines(f)
        self.assertEqual(result["state"], "discrepancy_or_funding_gap")
        self.assertEqual(result["actual"]["shortfall_pence"], 1)
        self.assertFalse(result["approved_for_funds_release"])

    def test_equal_amount_swapped_payees_and_offsetting_errors(self):
        for field, values in (("party_id", ("OTHER", "SELLER")), ("pence", (17_999_999, 18_000_001))):
            f = purchase()
            for side in ("expected", "actual"):
                rows = f["ledger"][side]
                rows[2]["pence"] = 18_000_000
                rows.append(cash("S2", "OTHER", "seller_balance_stated", 18_000_000))
            for row, value in zip(f["ledger"]["actual"][2:], values):
                row[field] = value
            report = reconcile_lines(f)
            self.assertEqual(report["actual"]["shortfall_pence"], 0)
            self.assertEqual({x.get("line_id") for x in report["discrepancies"]}, {"S", "S2"})
            self.assertEqual(report["state"], "discrepancy_or_funding_gap")

    def test_facilities_cannot_cross_subsidise_even_if_both_snapshots_match(self):
        f = purchase()
        for side in ("expected", "actual"):
            f["ledger"][side][0]["facility_id"] = "F2"
        result = reconcile_lines(f)
        self.assertEqual(result["actual"]["by_facility"]["F1"]["shortfall_pence"], 30_000_000)
        self.assertEqual(result["actual"]["by_facility"]["F2"]["shortfall_pence"], -30_000_000)
        self.assertEqual(result["state"], "discrepancy_or_funding_gap")

    def test_missing_unexpected_and_empty_actual(self):
        f = purchase()
        f["ledger"]["actual"][0]["id"] = "NEW"
        result = reconcile_lines(f)
        self.assertEqual({d["kind"] for d in result["discrepancies"]}, {"missing", "unexpected"})
        f["ledger"]["actual"].clear()
        result = reconcile_lines(f)
        self.assertEqual(sum(d["kind"] == "missing" for d in result["discrepancies"]), 3)

    def test_party_facility_and_category_are_compared_by_line(self):
        for field, value in (("facility_id", "OTHER"), ("party_id", "OTHER"), ("category", "client_funds_confirmed")):
            f = purchase()
            f["ledger"]["actual"][0][field] = value
            result = reconcile_lines(f)
            self.assertTrue(any(d.get("line_id") == "L" and d.get("field") == field for d in result["discrepancies"]))

    def test_legacy_totals_must_match_even_when_both_snapshots_balance(self):
        f = purchase()
        f["tax_and_filing"] = "10"
        f["costs_and_disbursements"] = "40"
        f["client_funds_confirmed"] = "60050"
        result = reconcile_lines(f)
        self.assertEqual(result["state"], "discrepancy_or_funding_gap")
        for side in ("expected", "actual"):
            rows = f["ledger"][side]
            rows[1]["pence"] += 5000
            rows.extend([cash("T", "TAX", "tax_and_filing", 1000), cash("C", "FIRM", "costs_and_disbursements", 4000)])
        self.assertEqual(reconcile_lines(f)["discrepancies"], [])

    def test_duplicate_and_malformed_entries(self):
        for side in ("expected", "actual"):
            for invalid in (None, {}, [None], [cash("L", "P", "tax_and_filing", 1)] * 2):
                f = purchase()
                f["ledger"][side] = invalid
                with self.assertRaises(MatterError):
                    reconcile_lines(f)
        for field, bad in (("id", ["", " L", "£", [], "x"*81]),
                           ("party_id", ["X ", 1]), ("facility_id", [None]),
                           ("pence", [0, -1, "100", True, 10.5, 2**53]),
                           ("category", [[], "deposit_paid"]), ("unknown", [1])):
            for value in bad:
                f = purchase()
                f["ledger"]["actual"][0][field] = value
                with self.subTest(field=field, value=value), self.assertRaises(MatterError):
                    reconcile_lines(f)

    def test_strict_ledger_shape_and_legacy_amounts(self):
        for patch in ({"currency": "EUR"}, {"extra": True}, {"expected": []}):
            f = purchase()
            f["ledger"].update(patch)
            with self.assertRaises(MatterError):
                reconcile_lines(f)
        for bad in ("1.001", "NaN", "1,00", -1, 1.0, True):
            f = purchase()
            f["tax_and_filing"] = bad
            with self.assertRaises(MatterError):
                reconcile_lines(f)

    def test_integer_range_boundary_and_sum_overflow(self):
        cap = 2**53 - 1
        rows = [cash("A", "BUYER", "client_funds_confirmed", cap), cash("B", "SELLER", "seller_balance_stated", cap)]
        f = {"ledger": {"currency": "GBP", "expected": rows, "actual": deepcopy(rows)},
             "client_funds_confirmed": "90,071,992,547,409.91"}
        self.assertEqual(reconcile_lines(f)["discrepancies"], [])
        f["ledger"]["actual"].append(cash("C", "LENDER", "lender_net_advance", 1))
        with self.assertRaises(MatterError):
            reconcile_lines(f)

    def test_separate_fully_allocated_facilities_and_negative_shortfall(self):
        f = purchase()
        for side in ("expected", "actual"):
            rows = f["ledger"][side]
            rows[0]["facility_id"] = "F2"
            rows[2]["pence"] = 6_000_000
            rows.append(cash("S2", "SELLER", "seller_balance_stated", 30_000_000, "F2"))
        self.assertEqual(reconcile_lines(f)["discrepancies"], [])
        f["ledger"]["actual"][1]["pence"] += 1
        report = reconcile_lines(f)
        self.assertEqual(report["actual"]["shortfall_pence"], -1)
        self.assertEqual(report["state"], "discrepancy_or_funding_gap")
        self.assertEqual(report["actual"]["by_facility"]["F2"]["shortfall_pence"], 0)
