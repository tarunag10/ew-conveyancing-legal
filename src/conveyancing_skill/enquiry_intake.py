"""Turn reviewed tracker questions into workbench inputs and offer internal triage prompts."""
import re

from .initial_enquiries import GROUPS, validate
from .matter_store import MatterError


def _current(doc):
    return (doc and doc.get("review_state") != "superseded" and not doc.get("superseded_by")
            and not doc.get("superseded"))


def _source(ref, documents, registered):
    identifier = ref["document_id"]
    declared, actual = documents[identifier], registered.get(identifier)
    if not _current(actual) or declared["status"] == "superseded":
        raise MatterError("Unknown or superseded enquiry source " + identifier)
    # Tracker versions are display labels. Only compare an explicit numeric
    # revision or vN suffix. Never treat a document date as a revision number.
    version = re.search(r"(?:^|\s)v(\d+)$", declared["version"], re.I)
    revisions = [int(version[1])] if version else []
    if "revision" in declared:
        revisions.append(declared["revision"])
    if any(type(r) is not int or r != actual.get("revision", 1) for r in revisions):
        raise MatterError("Enquiry source revision mismatch " + identifier)
    if "sha256" in declared and (not actual.get("sha256") or declared["sha256"] != actual["sha256"]):
        raise MatterError("Enquiry source digest mismatch " + identifier)
    return {"document_id": identifier, "locator": ref["locator"]}


def import_schedule(matter, schedule):
    """Import a fresh generated tracker, never decisions, internal notes or private source facts."""
    if (not isinstance(schedule, dict) or type(schedule.get("tracker_version")) is not int
            or schedule["tracker_version"] != 1 or schedule.get("review_status") != "pending"):
        raise MatterError("Expected a pending Enquiry_Tracker.json version 1")
    try:
        header, docs, issues = validate(dict(schema_version=1, matter=schedule.get("matter"),
                                             documents=schedule.get("documents"), coverage=schedule.get("coverage"),
                                             issues=schedule.get("items")))
    except ValueError as exc:
        raise MatterError(str(exc)) from exc
    if header["reference"] != matter["matter_id"] or header["jurisdiction"] != matter["jurisdiction"]:
        raise MatterError("Enquiry tracker belongs to a different matter or jurisdiction")
    if matter.get("roles") and "buyer" not in matter["roles"]:
        raise MatterError("Buyer enquiries conflict with the workbench instruction")
    registered = {doc["document_id"]: doc for doc in matter.get("documents", [])}
    if len(registered) != len(matter.get("documents", [])):
        raise MatterError("Duplicate registered document ID")
    questions = []
    ordered = sorted((i for i in issues.values() if i["recipient"] == "seller_solicitor"
                      and i["kind"] != "answered"), key=lambda i: GROUPS.index(i["subject"]))
    for number, issue in enumerate(ordered, 1):
        if (type(issue.get("enquiry_number")) is not int or issue["enquiry_number"] != number
                or issue.get("status") != "outstanding" or issue.get("sent_on") is not None
                or issue.get("assessment") is not None or any(issue.get(field) != [] for field in
                                                              ("replies", "referrals", "reviewer_decisions"))):
            raise MatterError("Only fresh outstanding tracker questions can be imported")
        sources = []
        for ref in issue["sources"]:
            source = _source(ref, docs, registered)
            if source not in sources:
                sources.append(source)
        questions.append(dict(id="Q-" + issue["id"], issue_id=issue["id"], question=issue["question"],
                              parts={"P1": issue["question"]}, sources=sources,
                              stage="completion" if header["stage"] == "exchanged" else "exchange"))
    return questions


def suggestions(matter, issues):
    """Internal triage from issue titles. Never auto-address a recipient."""
    seen = {q["issue_id"] for q in matter.get("enquiries", [])}
    docs = {d["document_id"]: d for d in matter.get("documents", []) if _current(d)}
    candidates = []
    for issue in issues:
        key = issue.get("id")
        if (not isinstance(key, str) or not key.strip() or key in seen
                or issue.get("status", "outstanding") != "outstanding"
                or key.startswith(("ENQUIRY-", "ENQ-", "LEGAL-SIGNOFF", "DIARY-"))):
            continue
        title = issue.get("title")
        if not isinstance(title, str) or not title.strip():
            continue
        sources = []
        for ref in issue.get("evidence_refs") or []:
            if isinstance(ref, str):
                parts = ref.split(maxsplit=1)
                if len(parts) != 2:
                    continue
                identifier, locator = parts
            elif isinstance(ref, dict):
                identifier, locator = ref.get("document_id"), ref.get("locator")
            else:
                continue
            if (isinstance(identifier, str) and identifier in docs and isinstance(locator, str)
                    and locator.strip() not in ("", "?")):
                source = dict(document_id=identifier, locator=locator.strip())
                if source not in sources:
                    sources.append(source)
        question = f"What evidence resolves the following issue? {title.strip()}"
        candidates.append(dict(issue_id=key, question=question, sources=sources))
        seen.add(key)
    return candidates
