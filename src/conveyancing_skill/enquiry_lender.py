"""Match recorded lender decisions to one enquiry reply, without granting authority."""
from datetime import date

FIELDS = ("lender_id", "facility_id", "product", "representation", "offer_id")
OFFER_TYPES = ("lender_offer", "mortgage_offer", "facility_agreement")


def _text(value):
    return isinstance(value, str) and bool(value) and value == value.strip()


def _titles(value):
    if isinstance(value, list) and value and all(map(_text, value)):
        unique = frozenset(value)
        if len(unique) == len(value):
            return unique
    return None


def _date(value):
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed.isoformat() == value else None


def _valid(scope):
    return (isinstance(scope, dict) and set(scope) == {*FIELDS, "title_numbers"}
            and all(_text(scope[k]) for k in FIELDS) and bool(_titles(scope["title_numbers"])))


def _matches(scope, record):
    """Additional metadata, if recorded, must not contradict the decision."""
    return (all(record[k] == scope[k] for k in FIELDS if k in record)
            and ("title_numbers" not in record or _titles(record["title_numbers"]) == _titles(scope["title_numbers"])))


def _document(matter, identifier, types):
    docs = matter.get("documents")
    if not _text(identifier) or not isinstance(docs, list):
        return None
    matches = [d for d in docs if isinstance(d, dict) and d.get("document_id") == identifier]
    if len(matches) != 1:
        return None
    doc = matches[0]
    if (doc.get("document_type") not in types or doc.get("superseded_by") or doc.get("superseded")
            or doc.get("review_state") in ("superseded", "withdrawn", "rejected")
            or any(isinstance(d, dict) and d.get("supersedes") == identifier for d in docs)):
        return None
    return doc


def assess_lender(matter, question, reply, decision):
    """The offer ID refers to a physical document revision, never the logical family ID."""
    scope = question.get("lender_scope")
    if scope is None and decision is None:
        return {"status": "not_required", "flags": []}
    if not _valid(scope):
        return {"status": "blocked", "flags": ["lender_scope_invalid"]}
    flags = []
    lender = matter.get("lender")
    if (not isinstance(lender, dict) or lender.get("id") != scope["lender_id"]
            or not all(k in lender for k in ("facility_id", "product", "representation"))
            or not _matches(scope, lender)):
        flags.append("lender_instructions_mismatch")
    offer = _document(matter, scope["offer_id"], OFFER_TYPES)
    if not offer or not _matches(scope, offer):
        flags.append("lender_offer_missing_or_stale")
    if decision is None:
        return {"status": "blocked" if flags else "pending", "flags": flags + ["lender_decision_pending"]}
    if not isinstance(decision, dict):
        return {"status": "blocked", "flags": flags + ["lender_decision_invalid"]}
    if (not _text(question.get("id")) or decision.get("question_id") != question["id"]
            or not isinstance(reply, dict) or not _text(reply.get("id"))
            or reply.get("question_id", question["id"]) != question["id"]
            or decision.get("reply_id") != reply["id"]):
        flags.append("lender_reply_mismatch")
    recorded = decision.get("lender_scope")
    if not _valid(recorded) or not _matches(scope, recorded):
        flags.append("lender_decision_scope_mismatch")
    document = _document(matter, decision.get("document_id"), ("lender_decision",))
    if not document or not _text(decision.get("locator")) or not _matches(scope, document):
        flags.append("lender_decision_evidence_invalid")
    elif any(document[k] != decision.get(k) for k in ("question_id", "reply_id", "decision_date") if k in document):
        flags.append("lender_decision_evidence_mismatch")
    if (decision.get("status") not in ("accepted", "waived")
            or any(decision.get(k) for k in ("superseded", "withdrawn", "conditional", "conditions"))):
        flags.append("lender_decision_outstanding")
    decided, reviewed = _date(decision.get("decision_date")), _date(decision.get("reviewed_at"))
    if not decided or not reviewed or reviewed < decided or not _text(decision.get("reviewed_by")):
        flags.append("lender_review_invalid")
    return {"status": "blocked" if flags else "recorded", "flags": flags}
