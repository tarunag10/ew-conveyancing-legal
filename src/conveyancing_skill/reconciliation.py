"""Compare GBP completion-day cash lines. Positive amounts, category determines direction.

The seller balance is net of any deposit already paid. An independently balanced
facility is a funding pool. Allocate shared payments to separate lines for each
pool. Input IDs must be pseudonymous references, never bank account details.
"""
from __future__ import annotations

import re

from .matter_store import MatterError

_INCOMING = ("lender_net_advance", "client_funds_confirmed")
_CATEGORIES = (*_INCOMING, "seller_balance_stated", "costs_and_disbursements", "tax_and_filing")
_IDS = ("id", "party_id", "facility_id")
_FIELDS = {*_IDS, "category", "pence"}
_MAX = 2**53 - 1  # Preserve exact JSON numbers across Python and browser clients.
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")
_GBP = re.compile(r"£?([0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.([0-9]{1,2}))?")


def _legacy_pence(value, field: str) -> int:
    """Read existing GBP strings without rounding or accepting malformed grouping."""
    if type(value) is int and 0 <= value <= _MAX // 100:
        return value * 100
    if isinstance(value, str) and len(value) <= 32:
        match = _GBP.fullmatch(value)
        if match:
            pounds, fraction = match.groups("")
            pence = int(pounds.replace(",", "")) * 100 + int(fraction.ljust(2, "0"))
            if pence <= _MAX:
                return pence
    raise MatterError(f"{field}: expected nonnegative GBP with at most two decimal places")


def _index(rows, side: str) -> dict:
    if not isinstance(rows, list) or (side == "expected" and not rows):
        raise MatterError(f"ledger.{side} must be an array with at least one planned line in expected")
    indexed = {}
    for index, row in enumerate(rows):
        path = f"ledger.{side}[{index}]"
        if not isinstance(row, dict) or set(row) != _FIELDS:
            raise MatterError(f"{path}: supply exactly id, facility_id, party_id, category and pence")
        for key in _IDS:
            if not isinstance(row[key], str) or not _ID.fullmatch(row[key]):
                raise MatterError(f"{path}: invalid {key}")
        if row["id"] in indexed:
            raise MatterError(f"{path}: duplicate line ID")
        if row["category"] not in _CATEGORIES:
            raise MatterError(f"{path}: invalid category")
        if type(row["pence"]) is not int or not 1 <= row["pence"] <= _MAX:
            raise MatterError(f"{path}: expected positive integer pence in range")
        indexed[row["id"]] = row
    return indexed


def _balance() -> dict:
    return {"incoming_pence": 0, "outgoing_pence": 0, "shortfall_pence": 0}


def _totals(lines: dict) -> dict:
    categories = dict.fromkeys(_CATEGORIES, 0)
    parties, facilities = {}, {}
    totals = _balance()
    for key in sorted(lines):
        row = lines[key]
        amount, category = row["pence"], row["category"]
        categories[category] += amount
        party = parties.setdefault(row["party_id"], _balance())
        facility = facilities.setdefault(row["facility_id"], _balance())
        direction = "incoming_pence" if category in _INCOMING else "outgoing_pence"
        for group in (totals, party, facility):
            group[direction] += amount
            group["shortfall_pence"] = group["outgoing_pence"] - group["incoming_pence"]
        if totals[direction] > _MAX:
            raise MatterError("Ledger total exceeds the exact range for integer pence")
    return {**totals, "by_category": categories, "by_party": parties, "by_facility": facilities}


def reconcile_lines(financials: dict) -> dict | None:
    """Return a deterministic arithmetic report or None for a legacy matter.

    The caller must also perform the purchase price, deposit and adjustment
    checks. Matching records cannot establish cleared funds or authority.
    """
    if not isinstance(financials, dict):
        raise MatterError("financials must be an object")
    if "ledger" not in financials:
        return None
    ledger = financials["ledger"]
    if not isinstance(ledger, dict) or set(ledger) != {"currency", "expected", "actual"}:
        raise MatterError("ledger must contain exactly currency, expected and actual")
    if ledger["currency"] != "GBP":
        raise MatterError("ledger currency must be GBP")
    expected = _index(ledger["expected"], "expected")
    actual = _index(ledger["actual"], "actual")
    differences = []
    for key in sorted(expected.keys() | actual.keys()):
        if key not in expected or key not in actual:
            differences.append({"kind": "missing" if key not in actual else "unexpected", "line_id": key})
            continue
        for field in ("party_id", "facility_id", "category", "pence"):
            before, after = expected[key][field], actual[key][field]
            if before != after:
                differences.append({"kind": "mismatch", "line_id": key, "field": field,
                                    "expected": before, "actual": after})

    legacy = {k: _legacy_pence(financials[k], k) for k in _CATEGORIES if financials.get(k) is not None}
    summaries = {"expected": _totals(expected), "actual": _totals(actual)}
    for side, summary in summaries.items():
        for facility, totals in summary["by_facility"].items():
            if totals["shortfall_pence"]:
                differences.append({"kind": "facility_imbalance", "side": side, "facility_id": facility,
                                    "shortfall_pence": totals["shortfall_pence"]})
        for category, stated in legacy.items():
            recorded = summary["by_category"][category]
            if recorded != stated:
                differences.append({"kind": "aggregate_mismatch", "side": side, "category": category,
                                    "stated_pence": stated, "ledger_pence": recorded})

    return {
        "state": "discrepancy_or_funding_gap" if differences else "reconciled_arithmetically_only",
        "currency": "GBP", **summaries, "discrepancies": differences,
        "approved_for_funds_release": False,
    }
