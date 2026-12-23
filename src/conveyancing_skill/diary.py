"""Evidence dependencies for provisional workbench dates. Never schedules external actions."""
from copy import deepcopy

from .deadline_rules import MAX_DAYS, RULES, VERSION, ZONE, calendar_data, iso, offset, statutory
from .matter_store import MatterError, digest

TITLES = {
    "sdlt": "SDLT return and payment", "ltt": "LTT return and payment",
    "mr01": "Companies House charge registration", "priority": "OS1/OS2 priority protection",
    "completion_original": "Original contractual completion", "completion_extended": "Extended completion",
    "offer_expiry": "Mortgage offer expiry", "registration": "Recorded registration deadline",
    "notice_to_complete": "Notice to complete", "lender_cot_notice": "Latest indicative lender notice",
}
FIXED = {"completion_original": "contractual_completion", "completion_extended": "agreed_extended_completion",
         "offer_expiry": "mortgage_offer_expiry", "registration": "registration_deadline"}
BASES = dict(sdlt="hmrc_sdlt", ltt="wra_ltt", mr01="companies_house_mr01", priority="hmlr_pg12")
TRIGGERS = set(FIXED.values()) | {v[1] for v in RULES.values()} | {"auction_notice", "target_completion"}


def _text(x):
    return isinstance(x, str) and bool(x.strip())


def _evidence(dt, docs):
    entries = dt.get("evidence", {})
    if not isinstance(entries, dict) or not set(entries) <= TRIGGERS:
        raise ValueError("Invalid diary evidence trigger")
    resolved = {}
    for trigger, entry in entries.items():
        if not isinstance(entry, dict) or not set(entry) <= {"document_id", "locator", "owner", "date", "disputed"}:
            raise ValueError("Invalid diary evidence fields")
        if not all(_text(entry.get(k)) for k in ("document_id", "locator", "owner", "date")):
            raise ValueError("Record the diary document, locator, owner and date")
        iso(entry["date"])
        if type(entry.get("disputed", False)) is not bool:
            raise ValueError("Invalid dispute flag")
        doc = docs.get(entry["document_id"])
        if not doc:
            raise ValueError("Diary document must be registered")
        resolved[trigger] = dict(entry, revision=doc.get("revision", 1), sha256=doc.get("sha256"),
                                 retired=bool(doc.get("superseded_by") or doc.get("review_state") == "superseded"))
    return resolved


def _specs(m, lender):
    dt = m.get("dates", {})
    if not isinstance(dt, dict):
        raise ValueError("Dates must be an object")
    if "calendar" in dt and "bank_holidays" in dt:
        raise ValueError("Supply only one calendar")
    calendar = dt.get("calendar", dt.get("bank_holidays"))
    if "bank_holidays" in dt and not isinstance(calendar, list):
        raise ValueError("Expected a list of bank holidays")
    if "calendar" in dt and not isinstance(calendar, dict):
        raise ValueError("Expected labelled calendar")
    calendar_data(calendar)
    for flag in ("priority_interrupted", "extension_confirmed"):
        if type(dt.get(flag, False)) is not bool:
            raise ValueError("Expected a boolean " + flag)
    docs = {doc["document_id"]: doc for doc in m.get("documents", [])}
    evidence = _evidence(dt, docs)
    required = dt.get("required_triggers", [])
    if not isinstance(required, list) or not all(_text(t) and t in TRIGGERS for t in required):
        raise ValueError("Unknown required diary trigger")
    if len(set(required)) != len(required):
        raise ValueError("Duplicate required diary trigger")
    land = m.get("jurisdiction")
    if land not in ("England", "Wales"):
        raise ValueError("Unknown land jurisdiction")
    tax = "sdlt" if land == "England" else "ltt"
    triggers = {tax: "tax_effective_date", "priority": "priority_search_receipt",
                "notice_to_complete": "auction_notice", "lender_cot_notice": "target_completion", **FIXED}
    if m.get("specialist", {}).get("uk_company_or_llp_borrower") is True or "company_charge_created" in required:
        triggers["mr01"] = "company_charge_created"
    if dt.get("priority_certificate_expiry") is not None:
        iso(dt["priority_certificate_expiry"])
    for key, trigger in triggers.items():
        priority = key == "priority"
        proof = evidence.get(trigger)
        if (trigger not in dt and trigger not in required and not proof
                and not (priority and ("priority_certificate_expiry" in dt or dt.get("priority_interrupted")))
                and not (key == tax and m.get("registration", {}).get("tax_return_required") is True)
                and not (key == "mr01" and m.get("specialist", {}).get("uk_company_or_llp_borrower") is True)):
            continue
        raw = dt.get(trigger)
        spec = dict(key=key, trigger=trigger, jurisdiction=land, evidence=proof, version=VERSION)
        working = priority
        if key == "notice_to_complete":
            if raw is not None and not isinstance(raw, dict):
                raise ValueError("Notice must be an object")
            notice = raw or {}
            if set(notice) - {"served_on", "received_on", "origin", "days", "unit", "service_disputed",
                              "counting_convention"}:
                raise ValueError("Unknown notice field")
            for name in ("served_on", "received_on"):
                if notice.get(name) is not None:
                    iso(notice[name], name)
            if type(notice.get("service_disputed", False)) is not bool:
                raise ValueError("Invalid service status")
            origin = notice.get("origin")
            raw = notice.get(origin) if origin in ("served_on", "received_on") else None
            spec.update(notice=notice, days=notice.get("days"), unit=notice.get("unit"))
        elif key == "lender_cot_notice":
            terms = (lender or {}).get("notice") or {}
            spec.update(days=terms.get("minimum"), unit=terms.get("unit"), lender=(lender or {}).get("lender"))
        elif priority:
            spec.update(certificate=dt.get("priority_certificate_expiry"), interrupted=dt.get("priority_interrupted"))
        elif key == "completion_extended":
            spec.update(confirmed=dt.get("extension_confirmed", False), original=dt.get("contractual_completion"))
        if raw is not None:
            iso(raw, trigger)
        if key == "notice_to_complete" and spec.get("days") == 0:
            raise ValueError("Notice period must be positive")
        if "days" in spec and spec["days"] is not None:
            if type(spec["days"]) is not int or not 0 <= spec["days"] <= MAX_DAYS:
                raise ValueError("Invalid diary day count")
        if working or spec.get("unit") in ("working_days", "business_days"):
            spec["calendar"] = calendar
        yield dict(spec, on=raw)
    requisitions = m.get("registration", {}).get("requisitions", [])
    if not isinstance(requisitions, list):
        raise ValueError("Requisitions must be a list")
    ids = set()
    for index, request in enumerate(requisitions, 1):
        if not isinstance(request, dict):
            raise ValueError("Expected requisition record")
        rid = request.get("id", f"REQ-{index}")
        if not _text(rid) or rid in ids:
            raise ValueError("Invalid or duplicate requisition ID")
        ids.add(rid)
        if request.get("status") in ("closed_confirmed", "cancelled"):
            continue
        due, warnings = requisition_date(request)
        if request.get("owner") is not None and not _text(request["owner"]):
            raise ValueError("Invalid requisition owner")
        yield dict(key="requisition-" + rid, trigger="requisition", jurisdiction=land,
                   on=due.isoformat() if due else None, request=request, warnings=warnings,
                   evidence=None, version=VERSION)


def requisition_date(request):
    def read(key):
        return iso(request[key], key) if request.get(key) is not None else None
    original, extended, issued = read("deadline"), read("extension_confirmed_to"), read("issued_on")
    notes = []
    valid = (_text(request.get("extension_approval_ref")) and extended
             and (not original or extended > original) and (not issued or extended >= issued))
    due = extended if valid else original
    if not _text(request.get("actual_requisition_ref")):
        notes.append("Original HMLR requisition/reference not provided.")
    if (extended or request.get("extension_requested")) and not valid:
        notes.append("Extension not evidenced as granted or inconsistent. Check the original deadline.")
    if not due or issued and due < issued:
        notes.append("Missing or inconsistent response date. Check the actual requisition.")
        due = None
    return due, notes


def _calculate(s):
    key, on, evidence = s["key"], s["on"], s["evidence"]
    reasons = []
    row = dict(key=key, title=TITLES.get(key, "HMLR " + key), trigger=s["trigger"], event_date=on, rule_version=VERSION,
               timezone=ZONE, jurisdiction=s["jurisdiction"], owner=(evidence or {}).get("owner"),
               basis=BASES.get(key), official_source=None, evidence=evidence, trace=[], due_date=None,
               unit="recorded_date", first_day="not_counted", adjustment="none", calendar=None)
    notes = "Confirm the recorded date, applicable terms and source with the supervising conveyancer."
    if evidence:
        if evidence["retired"]:
            reasons.append("superseded_evidence")
        if evidence.get("disputed") or evidence["date"] != on:
            reasons.append("conflicting_evidence")
    if not on:
        reasons.append("missing_trigger")
    if s["trigger"] == "requisition":
        request = s["request"]
        row.update(due_date=on, owner=request.get("owner"), basis="hmlr_pg50",
                   original_deadline=request.get("deadline"), reference=request.get("actual_requisition_ref"),
                   extension_reference=request.get("extension_approval_ref"),
                   official_source="https://www.gov.uk/government/publications/requisition-and-cancellation-procedures/"
                                   "practice-guide-50-requisition-and-cancellation-procedures")
        notes = " ".join(["Check the actual HMLR response date and grant of any extension.", *s["warnings"]])
    elif key in RULES:
        row.update(source=RULES[key][3], official_source=RULES[key][4])
        if on:
            result = statutory(key, on, s.get("calendar"))
            notes = result.pop("warning")
            result.pop("jurisdiction")
            result.pop("legal_status")
            row.update(result)
            if result["reason"]:
                reasons.append(result["reason"])
        if key == "priority":
            row["certificate_expiry"] = s["certificate"]
            if s["interrupted"]:
                reasons.append("service_interruption")
            if s["certificate"] and row["due_date"] and s["certificate"] != row["due_date"]:
                reasons.append("certificate_conflict")
    elif key in FIXED:
        row["due_date"] = on
        if key == "completion_extended":
            if not evidence or not s["confirmed"] or not s["original"] or on and on <= s["original"]:
                reasons.append("extension_not_established")
    else:
        reverse = key == "lender_cot_notice"
        if reverse:
            row["lender"] = s["lender"]
            notes = "Directory minimum only. Check current instructions, cut-off, day definition and portal acceptance."
        else:
            notice = s["notice"]
            notes = "Check operative clause, service evidence, time of day and contractual exclusions."
            row["origin"] = notice.get("origin")
            if notice.get("service_disputed"):
                reasons.append("disputed_service")
            if notice.get("counting_convention") != "exclusive_start" or not evidence:
                reasons.append("unverified_service_or_counting")
        if s["days"] is None or s["unit"] not in (
                "calendar_days", "working_days", "business_days"):
            reasons.append("counting_terms_missing")
        elif on and not reasons:
            row.update(offset(iso(on), s["days"], s["unit"], s.get("calendar"), -1 if reverse else 1))
            if row["reason"]:
                reasons.append(row["reason"])
    if reasons:
        row.update(due_date=None, delivery_by_noon_date=None)
        notes += " Unresolved. " + ", ".join(r.replace("_", " ") for r in reasons) + "."
    if not evidence and s["trigger"] != "requisition":
        notes += " Trigger evidence and owner not linked."
    row.update(status="unresolved" if reasons else "provisional_requires_case_check", reasons=reasons,
               notes=notes, reason=reasons[0] if reasons else None)
    return row


class Diary:
    """A single caller's in-memory projection. No shared client cache or persisted computed dates."""
    def __init__(self):
        self._rows = {}

    def project(self, matter, lender=None):
        fresh = {}
        try:
            for spec in _specs(matter, lender):
                key = spec["key"]
                stamp = digest([matter.get("matter_id"), spec])
                prior = self._rows.get(key)
                fresh[key] = prior if prior and prior["input_digest"] == stamp else dict(
                    _calculate(spec), input_digest=stamp)
        except ValueError as exc:
            raise MatterError(str(exc)) from exc
        self._rows = fresh
        rows = sorted(fresh.values(), key=lambda r: (r["due_date"] or "z", r["key"]))
        dt = matter.get("dates", {})
        return dict(deadlines=deepcopy(rows), date_engine="Provisional dates for supervised review",
                    holidays_supplied="calendar" in dt or "bank_holidays" in dt,
                    sources_checked_on=VERSION, timezone=ZONE)
