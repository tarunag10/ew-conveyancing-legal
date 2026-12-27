"""Model-neutral, supervised conveyancing agent handoffs.

No model/network calls, external actions, or persistent matter storage are
implemented here. A trusted host supplies a runner for each isolated role.
"""
from __future__ import annotations

import argparse
import json
import re
from copy import deepcopy
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from .engine import ROOT, LegalReviewRequired
from . import __version__

PREFIX = "knowledge/agents/"
SPECIALISTS = (
    "document-ingestion", "title-investigation", "legal-research",
    "enquiry-drafting", "lender-compliance", "forms-registration",
    "tax-accounting", "completion-control",
)
TAIL = ("orchestrator", "independent-qa")
ROLES = SPECIALISTS + TAIL
SCOPES = {
    "full": SPECIALISTS,
    "completion": SPECIALISTS,
    "ingestion": ("document-ingestion",),
    "title": ("document-ingestion", "title-investigation", "legal-research"),
    "research": ("document-ingestion", "legal-research"),
    "enquiries": ("document-ingestion", "title-investigation", "legal-research",
                  "enquiry-drafting", "lender-compliance"),
    "lending": ("document-ingestion", "title-investigation", "legal-research",
                "lender-compliance", "forms-registration"),
    "registration": ("document-ingestion", "title-investigation", "legal-research",
                     "lender-compliance", "forms-registration"),
    "tax": ("document-ingestion", "legal-research", "tax-accounting"),
}
RISKS = {"R0", "R1", "R2", "R3", "R4"}
FINDING_STATES = {"evidenced", "asserted", "missing", "unverified", "conflicting"}
CHECK_STATES = {"pass", "fail", "unverified", "not-applicable"}
KEY = re.compile(r"[a-z][a-z0-9_-]*(?:\.[a-z][a-z0-9_-]*)*\Z")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\Z")

MAX_REQUEST_CHARS = 1_000_000
MAX_DOCUMENTS = 256
MAX_CONTEXT_CHARS = 200_000
MAX_HANDOFF_CHARS = 32_000
PROCESS_ONLY = {
    "orchestrator": {"scope", "handoffs", "contradictions", "blockers", "supervision"},
    "independent-qa": {"coverage", "contradictions", "unsafe_claims", "human_gate"},
}
AUTHORITY_ONLY = {"legal-research": {"authority", "currency"},
                  "independent-qa": {"authority_currency"}}


def json_size(value):
    # ASCII encoding is intentionally conservative for non-ASCII input. This is
    # a character budget; the host must independently enforce model token limits.
    return len(json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":")))


def require(condition, message):
    if not condition:
        raise LegalReviewRequired(message)


def fields(value, required, label):
    require(isinstance(value, dict) and set(value) == set(required),
            f"{label}: unexpected or missing fields")


def nonblank(value, label):
    require(isinstance(value, str) and bool(value.strip()), f"{label}: required text")


def array(value, label):
    require(isinstance(value, list), f"{label}: expected array")


def allowed(value, choices, label):
    require(isinstance(value, str) and value in choices, f"{label}: invalid choice")


def identifier(value, pattern, label):
    require(isinstance(value, str) and bool(pattern.fullmatch(value)),
            f"{label}: invalid identifier")


def iso_day(value, label):
    require(isinstance(value, str), f"{label}: expected ISO date")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise LegalReviewRequired(f"{label}: invalid ISO date") from exc
    require(parsed.isoformat() == value, f"{label}: expected YYYY-MM-DD")
    return parsed


def reference_text(relative):
    path = (ROOT / relative).resolve()
    require(ROOT in path.parents and path.is_file(), "Missing agent reference")
    return path.read_text(encoding="utf-8")


def registry():
    data = json.loads(reference_text(PREFIX + "registry.json"))
    require(data.get("version") == 1, "Unsupported agent registry version")
    rows = data["roles"]
    require(tuple(row["id"] for row in rows) == ROLES, "Agent registry order or IDs changed")
    for row in rows:
        require(bool(row["checks"]) and len(set(row["checks"])) == len(row["checks"]),
                "Duplicate or absent agent check IDs")
        for check in row["checks"]:
            identifier(check, KEY, "Check ID")
        reference_text(row["prompt"])
        for ref in row["references"]:
            reference_text(ref)
    return {row["id"]: row for row in rows}


def plan(scope):
    allowed(scope, SCOPES, "Scope")
    return list(SCOPES[scope] + TAIL)


def validate_request(request):
    fields(request, ("matter_id", "jurisdiction", "as_of", "scope", "synthetic",
                     "task", "documents"), "Request")
    identifier(request["matter_id"], ID, "Matter ID")
    allowed(request["jurisdiction"], {"england", "wales"}, "Jurisdiction")
    require(iso_day(request["as_of"], "As of") <= datetime.now(timezone.utc).date(),
            "Future as-of date cannot establish current authority")
    plan(request["scope"])
    require(type(request["synthetic"]) is bool, "Synthetic flag must be boolean")
    nonblank(request["task"], "Task")
    array(request["documents"], "Documents")
    require(len(request["documents"]) <= MAX_DOCUMENTS, "Document count exceeds the safe limit")
    seen = set()
    for doc in request["documents"]:
        fields(doc, ("document_id", "state", "text"), "Document")
        identifier(doc["document_id"], ID, "Document ID")
        require(doc["document_id"] not in seen, "Duplicate document ID")
        seen.add(doc["document_id"])
        allowed(doc["state"], {"available", "partial", "unreadable"}, "Document state")
        require(isinstance(doc["text"], str), "Document text must be a string")
        if doc["state"] == "available":
            nonblank(doc["text"], "Available document")
    require(sum(len(doc["text"]) for doc in request["documents"]) + len(request["task"])
            <= MAX_REQUEST_CHARS and json_size(request) <= MAX_REQUEST_CHARS,
            "Request exceeds the safe size limit")
    return request


def validate_evidence(evidence, request):
    array(evidence, "Evidence")
    docs = {doc["document_id"]: doc for doc in request["documents"]}
    supported = []
    for item in evidence:
        fields(item, ("document_id", "locator"), "Evidence reference")
        identifier(item["document_id"], ID, "Evidence document ID")
        require(item["document_id"] in docs, "Evidence references an unknown document")
        nonblank(item["locator"], "Evidence locator")
        doc = docs[item["document_id"]]
        locator = item["locator"]
        if locator == "document":
            supported.append(False)  # Presence/gap only; never claim support for a fact.
        else:
            require(locator.startswith("quote:"), "Use an exact quote or the gap-only document locator")
            quote = locator.removeprefix("quote:")
            require(bool(quote.strip()) and len(quote) <= 500 and quote in doc["text"],
                    "Evidence quote not present in the supplied document")
            supported.append(doc["state"] == "available")
    return bool(supported) and all(supported)


def validate_authorities(authorities, request):
    array(authorities, "Authorities")
    current = False
    for item in authorities:
        fields(item, ("url", "pinpoint", "jurisdiction", "checked_on", "status"), "Authority")
        nonblank(item["url"], "Authority URL")
        try:
            uri = urlsplit(item["url"])
            valid = (uri.scheme == "https" and bool(uri.hostname)
                     and uri.username is None and uri.password is None
                     and not any(ch.isspace() for ch in item["url"]))
        except ValueError:
            valid = False
        require(valid, "Authority must be an HTTPS URL without credentials")
        nonblank(item["pinpoint"], "Authority pinpoint")
        allowed(item["jurisdiction"], {"england", "wales", "england-and-wales"},
                "Authority jurisdiction")
        allowed(item["status"], {"verified", "unverified"}, "Authority status")
        if item["checked_on"] is not None:
            checked = iso_day(item["checked_on"], "Authority checked date")
            require(checked <= iso_day(request["as_of"], "As of"), "Future authority check")
        if item["status"] == "verified":
            require(item["checked_on"] == request["as_of"], "Authority not checked on as-of date")
            require(item["jurisdiction"] in {request["jurisdiction"], "england-and-wales"},
                    "Verified authority jurisdiction mismatch")
            current = True
    return current


def validate_handoff(result, role, request, definitions=None):
    validate_request(request)
    definitions = definitions if definitions is not None else registry()
    allowed(role, definitions, "Agent ID")
    fields(result, ("agent_id", "matter_id", "state", "findings", "checks", "actions"),
           "Handoff")
    require(result["agent_id"] == role, "Wrong agent ID")
    require(result["matter_id"] == request["matter_id"], "Wrong matter ID")
    allowed(result["state"], {"draft", "partial", "blocked"}, "Handoff state")
    for prop in ("findings", "checks", "actions"):
        array(result[prop], prop)
    keys = set()
    for item in result["findings"]:
        fields(item, ("key", "kind", "status", "value", "risk_levels", "evidence",
                      "authorities"), "Finding")
        identifier(item["key"], KEY, "Finding key")
        require(item["key"] not in keys, "Duplicate finding key")
        keys.add(item["key"])
        allowed(item["kind"], {"fact", "legal", "issue", "recommendation"}, "Finding kind")
        allowed(item["status"], FINDING_STATES, "Finding status")
        nonblank(item["value"], "Finding value")
        array(item["risk_levels"], "Risk levels")
        require(bool(item["risk_levels"]), "Finding requires a risk classification")
        for risk in item["risk_levels"]:
            allowed(risk, RISKS, "Risk")
        require(len(set(item["risk_levels"])) == len(item["risk_levels"]), "Duplicate risk")
        primary = validate_evidence(item["evidence"], request)
        current = validate_authorities(item["authorities"], request)
        if item["status"] == "evidenced":
            pure_research = (role == "legal-research" and not request["documents"]
                             and item["kind"] == "legal" and current)
            require(primary or pure_research, "Evidenced finding requires available document evidence")
            if item["kind"] == "legal":
                require(current, "Evidenced legal finding requires current authority")
    expected = set(definitions[role]["checks"])
    actual = set()
    for item in result["checks"]:
        fields(item, ("id", "status", "basis", "evidence", "authorities"), "Check")
        identifier(item["id"], KEY, "Check ID")
        require(item["id"] in expected and item["id"] not in actual,
                "Unknown or duplicate role check")
        actual.add(item["id"])
        allowed(item["status"], CHECK_STATES, "Check status")
        nonblank(item["basis"], "Check basis")
        primary = validate_evidence(item["evidence"], request)
        current = validate_authorities(item["authorities"], request)
        if item["status"] == "pass":
            process_check = item["id"] in PROCESS_ONLY.get(role, set())
            authority_check = (item["id"] in AUTHORITY_ONLY.get(role, set())
                               or (role == "legal-research" and not request["documents"]
                                   and item["id"] in {"jurisdiction", "applicability"}))
            require(primary or (current and authority_check) or process_check,
                    "Passing check needs available matter evidence or the applicable authority")
        mandatory = {"orchestrator": set(definitions["orchestrator"]["checks"]),
                     "independent-qa": {"coverage", "contradictions", "unsafe_claims", "human_gate"}}
        require(item["status"] != "not-applicable" or item["id"] not in mandatory.get(role, set()),
                "Mandatory coordination or assurance check cannot be inapplicable")
    require(actual == expected, "Required role checks omitted")
    if result["state"] == "draft":
        require(bool(result["findings"]), "Draft must contain at least one finding")
        require(any(item["status"] == "pass" for item in result["checks"]),
                "Draft cannot consist solely of unresolved or inapplicable checks")
    action_keys = set()
    for item in result["actions"]:
        fields(item, ("key", "action", "owner", "deadline"), "Action")
        identifier(item["key"], KEY, "Action key")
        require(item["key"] not in action_keys, "Duplicate action key")
        action_keys.add(item["key"])
        nonblank(item["action"], "Action")
        if item["owner"] is not None:
            nonblank(item["owner"], "Action owner")
        if item["deadline"] is not None:
            iso_day(item["deadline"], "Action deadline")
    return result


def summarise(request, results, *, _scoped=None):
    """Recompute mechanical gates; do not trust model-reported readiness."""
    validate_request(request)
    definitions = registry()
    array(results, "Results")
    order = plan(request["scope"])
    seen, blockers, facts = [], [], {}
    for result in results:
        require(isinstance(result, dict), "Result must be an object")
        role = result.get("agent_id")
        allowed(role, order, "Planned agent")
        require(role not in seen, "Duplicate agent handoff")
        require(not seen or order.index(role) > order.index(seen[-1]), "Out-of-order handoff")
        validate_handoff(result, role, (_scoped or {}).get(role, request), definitions)
        seen.append(role)
        if result["state"] != "draft":
            blockers.append(f"{role}: {result['state']} handoff")
        for check in result["checks"]:
            if check["status"] in {"fail", "unverified", "not-applicable"}:
                blockers.append(f"{role}: {check['id']} {check['status']}")
        for item in result["findings"]:
            if "R4" in item["risk_levels"] or item["status"] == "conflicting":
                blockers.append(f"{role}: {item['key']} unresolved")
            # A role cannot clear an unresolved issue by lowering its risk label.
            if item["status"] in {"missing", "unverified", "asserted"}:
                blockers.append(f"{role}: {item['key']} not established")
            if item["kind"] == "fact" and item["status"] == "evidenced":
                norm = " ".join(item["value"].split()).casefold()
                facts.setdefault(item["key"], set()).add(norm)
    missing = [role for role in order if role not in seen]
    blockers.extend(f"{role}: missing handoff" for role in missing)
    conflicts = sorted(key for key, values in facts.items() if len(values) > 1)
    blockers.extend(f"{key}: conflicting evidenced facts" for key in conflicts)
    return {
        "status": "BLOCKED_OR_PROVISIONAL" if blockers else "DRAFT_FOR_SOLICITOR_REVIEW",
        "planned_agents": order, "received_agents": seen, "missing_agents": missing,
        "conflicting_keys": conflicts, "blockers": sorted(set(blockers)),
        "human_approval_required": True, "external_action_authorised": False,
        "limitation": "Structural evidence and consistency checks only; not legal verification.",
    }


def instruction_paths(role, definitions):
    definition = definitions[role]
    paths = ["SKILL.md", "core/OPERATING_STANDARD.md", "core/EVIDENCE_AND_RISK.md",
             "core/SOURCE_POLICY.md", PREFIX + "PROTOCOL.md", PREFIX + "ISSUE_KEYS.md", definition["prompt"]]
    paths.extend(ref for ref in definition["references"] if ref not in paths)
    return paths


def instructions_for(role, definitions):
    return "\n\n".join(f"Reference: {path}\n{reference_text(path)}"
                        for path in instruction_paths(role, definitions))


def private_plan(request, roles, scopes):
    """Validate host-approved minimized tasks, evidence and handoff access."""
    fields(scopes, roles, "Private role scopes")
    docs = {doc["document_id"]: doc for doc in request["documents"]}
    scoped, handoffs = {}, {}
    for i, role in enumerate(roles):
        spec = scopes[role]
        fields(spec, ("task", "document_ids", "prior_handoff_ids"), "Private role scope")
        for item in ("document_ids", "prior_handoff_ids"):
            array(spec[item], "Private scope IDs")
            require(all(isinstance(x, str) for x in spec[item])
                    and len(set(spec[item])) == len(spec[item]), "Invalid private scope IDs")
        require(set(spec["document_ids"]) <= docs.keys(), "Unknown private scope document")
        require(set(spec["prior_handoff_ids"]) <= set(roles[:i]), "Unknown or later private handoff")
        if role == "legal-research":
            require(not spec["document_ids"] and not spec["prior_handoff_ids"],
                    "Private legal research cannot receive matter documents or handoffs")
        for source in spec["prior_handoff_ids"]:
            source_ids = {doc["document_id"] for doc in scoped[source]["documents"]}
            require(source_ids <= set(spec["document_ids"]), "Private prior handoff exceeds document scope")
        scoped[role] = validate_request({**request, "task": spec["task"], "documents": [
            docs[doc_id] for doc_id in spec["document_ids"]]})
        handoffs[role] = set(spec["prior_handoff_ids"])
    return scoped, handoffs


def run_team(request, runner, *, approved_private_runtime=False, private_scopes=None,
             context_budget_chars=MAX_CONTEXT_CHARS):
    """Call a trusted host adapter with a frozen request and bounded role inputs.

    Live calls require independently approved per-role scopes and an isolated
    adapter. The adapter still owns model permissions, tool and network limits,
    time/token limits and storage; this module cannot prove those controls.
    """
    request = validate_request(deepcopy(request))
    require(callable(runner), "A trusted model runner is required")
    require(type(context_budget_chars) is int and 0 < context_budget_chars <= MAX_CONTEXT_CHARS,
            "Invalid context budget")
    definitions = registry()
    roles = plan(request["scope"])
    if request["synthetic"]:
        require(private_scopes is None, "Private scopes are for approved live execution only")
        scoped = {role: request for role in roles}
        prior_access = {role: set(roles[:i]) for i, role in enumerate(roles)}
    else:
        require(approved_private_runtime is True, "Live matter requires an explicitly approved private runtime")
        scoped, prior_access = private_plan(request, roles, deepcopy(private_scopes))
    results, trace = [], []

    def failed(role, code):
        trace.append({"agent_id": role, "status": "failed", "failure_code": code})

    for role in roles:
        access = prior_access[role]
        payload = {"request": deepcopy(scoped[role]),
                   "prior_handoffs": [deepcopy(row) for row in results if row["agent_id"] in access],
                   "prior_failed_agents": [item["agent_id"] for item in trace
                                           if item["status"] == "failed" and item["agent_id"] in access]}
        instructions = instructions_for(role, definitions)
        if len(instructions) + json_size(payload) > context_budget_chars:
            failed(role, "input_budget")
            continue
        try:
            result = runner(role, instructions, payload)
        except Exception:
            failed(role, "adapter_error")
            continue
        try:
            if json_size(result) > MAX_HANDOFF_CHARS:
                failed(role, "output_budget")
                continue
            validate_handoff(result, role, scoped[role], definitions)
        except (LegalReviewRequired, ValueError, TypeError, RecursionError):
            failed(role, "invalid_handoff")
            continue
        results.append(deepcopy(result))
        trace.append({"agent_id": role, "status": "accepted"})
    return {"results": results, "trace": trace, "summary": summarise(request, results, _scoped=scoped)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    p = sub.add_parser("plan")
    p.add_argument("scope", choices=sorted(SCOPES))
    sub.add_parser("validate")
    sub.add_parser("eval-list")
    p = sub.add_parser("eval-case")
    p.add_argument("case_id")
    p.add_argument("--as-of")
    p = sub.add_parser("grade")
    p.add_argument("case_id")
    p.add_argument("results", type=Path)
    p.add_argument("--as-of")
    args = parser.parse_args(argv)
    try:
        if args.command == "list":
            result = list(registry().values())
        elif args.command == "plan":
            result = {"scope": args.scope, "agents": plan(args.scope)}
        elif args.command == "validate":
            result = {"status": "PASS", "agents": len(registry()), "scopes": len(SCOPES)}
        else:
            from .agent_evals import cases, case_request, grade
            if args.command == "eval-list":
                result = [{"id": item["id"], "description": item["description"]}
                          for item in cases().values()]
            elif args.command == "eval-case":
                result = case_request(args.case_id, args.as_of)
            else:
                # The CLI is for public synthetic evals only, never live matter logs.
                bundle = json.loads(args.results.read_text(encoding="utf-8"))
                result = grade(args.case_id, bundle, args.as_of)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 1 if args.command == "grade" and result["status"] != "PASS" else 0
    except (LegalReviewRequired, OSError, ValueError):
        # Do not print possibly confidential input or exception details.
        parser.exit(2, "Agent team: invalid input or unavailable reference; inspect privately.\n")


if __name__ == "__main__":
    raise SystemExit(main())
