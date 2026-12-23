"""Synthetic evidence-scope reference checker. Not a completion decision engine."""
import json
import re
import sys
from datetime import date
from pathlib import Path

TITLES = {"PINE": "FICT-P1", "ELM": "FICT-E2"}
FACILITY = "DEMO-FACILITY"

def iso_day(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False

def screen(records):
    if not isinstance(records, list) or any(not isinstance(row, dict) for row in records):
        raise ValueError("Expected an array of evidence records")
    ids = [row.get("id") for row in records]
    if any(not isinstance(key, str) or not key.strip() or key.strip() != key for key in ids):
        raise ValueError("Evidence IDs must be nonempty strings without surrounding whitespace")
    if len(set(ids)) != len(ids):
        raise ValueError("Evidence IDs must be unique")

    def both_titles(record):
        titles = record.get("titles")
        return (isinstance(titles, list) and all(isinstance(t, str) for t in titles)
                and sorted(titles) == sorted(TITLES.values()))

    def valid(r, kind):
        return (r.get("kind") == kind and r.get("verified") is True
                and isinstance(r.get("id"), str) and bool(r["id"])
                and iso_day(r.get("date")))

    def scoped(kind, contract):
        return [r for r in records if valid(r, kind)
                and r.get("contract") == contract and r.get("title") == TITLES[contract]]

    def status(state, evidence=()):
        return {"state": state, "evidence": sorted({r["id"] for r in evidence})}

    contracts = {}
    for contract in TITLES:
        requests = scoped("extension_request", contract)
        notices = scoped("notice", contract)
        agreements = scoped("extension_agreement", contract)
        dates = {r["new_date"] for r in agreements if iso_day(r.get("new_date"))}
        if len(dates) == 1 and all(iso_day(r.get("new_date")) for r in agreements):
            agreed = status("AGREED_DATE", agreements)
            agreed["new_date"] = next(iter(dates))
        elif agreements:
            agreed = status("REVIEW_CONFLICT_OR_INVALID_DATE", agreements)
        else:
            agreed = status("REQUEST_ONLY" if requests else "NO_AGREEMENT", requests)
        charges = scoped("express_charge_waiver", contract)
        ack = scoped("undertaking_ack", contract)
        cert = scoped("certificate_acceptance", contract)
        contracts[contract] = {
            "extension": agreed,
            "notice": status("NOTICE_PRESENT_FOR_REVIEW" if notices else "NOTICE_UNVERIFIED", notices),
            "costs": status("EXPRESS_WAIVER_FOR_REVIEW" if charges else "NO_WAIVER_EVIDENCE", charges),
            "undertaking": status("ACKNOWLEDGED_ONLY" if ack else "NO_ACK_EVIDENCE", ack),
            "certificate": status("ACCEPTANCE_EVIDENCE_FOR_REVIEW" if cert else "NO_ACCEPTANCE_EVIDENCE", cert),
        }
    # Both title IDs and the exact facility must match. Review permission is not release authority.
    schedules = [r for r in records if valid(r, "corrected_schedule")
                 and r.get("facility") == FACILITY and both_titles(r)]
    approvals = [r for r in records if valid(r, "funding_review_permission")
                 and r.get("facility") == FACILITY and both_titles(r)]
    funding = status("READY_FOR_SOLICITOR_REVIEW" if schedules and approvals else "EVIDENCE_INCOMPLETE",
                     schedules + approvals)
    return {"contracts": contracts, "funding": funding, "completion": "NOT_AUTHORISED_BY_CHECKER"}

def main():
    if len(sys.argv) != 2:
        raise SystemExit("Supply one synthetic evidence packet")
    try:
        doc = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
        result = screen(doc.get("records") if isinstance(doc, dict) else None)
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Invalid evidence packet: {exc}") from exc
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
