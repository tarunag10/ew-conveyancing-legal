"""Create a supervised field-level evidence log for common HMLR forms."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import re

from .engine import load
from . import __version__
from .form_outputs import publish, safe_output
from .hmlr_word import CHECK_TARGETS, TEXT_TARGETS, _INLINE_TARGETS, populate_word, tr1_word as tr1_word
from .priority_search_dates import search_from_date_issue

# These panels contain prescribed wording, operative dates, or human declarations.
RESERVED = {
    "TR1": {3, 7, 12}, "TP1": {4, 8, 13}, "CH1": {3, 10}, "DS1": {3, 6, 8},
    "OS1": {10}, "OS2": {10}, "FR1": {12, 13, 14, 15, 16, 17}, "AS1": {3, 8, 12},
}


def prepare(record):
    code = record["form"]
    manifests = load("knowledge/forms/COMMON_HMLR_SOURCES.json")
    source = manifests.get(code)
    if source is None:
        raise ValueError("Unsupported HMLR form")
    evidence = record.get("evidence", {})
    rows = record.get("fields", {})
    fields = {}
    if code in {"OS1", "OS2"}:
        rows = dict(rows)
        date_key = "7.search_from_date" if code == "OS1" else "8.search_from_date"
        rows.setdefault(date_key, {"value": None, "evidence": []})
    mapped = TEXT_TARGETS[code] | _INLINE_TARGETS.get(code, {}) | CHECK_TARGETS.get(code, {})
    for key, entry in rows.items():
        if not re.fullmatch(r"[1-9][0-9]*\.[a-z][a-z0-9_]*", key):
            raise ValueError(f"Invalid field ID: {key}")
        panel = int(key.split(".")[0])
        if panel > source["panels"]:
            raise ValueError(f"{code} has no panel {panel}")
        value = entry.get("value")
        if value is not None and not isinstance(value, str):
            raise ValueError(f"{key}: expected a text value or null")
        refs = entry.get("evidence", [])
        if not isinstance(refs, list) or not all(isinstance(ref, str) for ref in refs):
            raise ValueError(f"{key}: expected a list of evidence IDs")
        issue = None
        if panel in RESERVED[code] or (code == "CH1" and panel == 7 and key != "7.title_guarantee"):
            status = "reserved"
        elif not value or not value.strip():
            status = "blank"
        elif key not in mapped:
            status = "unsupported"
        elif refs and all(evidence.get(ref, {}).get("status") == "reviewed"
                          and all(isinstance(evidence[ref].get(key), str) and evidence[ref][key].strip()
                                  for key in ("document", "locator"))
                          for ref in refs):
            status = "draft_value"
        else:
            status = "unsupported"
        # OS1 panel 7 / OS2 panel 8 must be exactly the documented subsisting-entries date,
        # not a day before or a date inferred from title edition/download.
        # Missing or inconsistent evidence stays blank for human review.
        if code in {"OS1", "OS2"} and key == ("7.search_from_date" if code == "OS1" else "8.search_from_date"):
            issue = search_from_date_issue(record, entry)
            if issue:
                status = "manual_review"
        fields[key] = {"status": status, "value": value if status == "draft_value" else None,
                       "evidence": refs}
        if issue:
            fields[key]["issue"] = issue
    for panel in range(1, source["panels"] + 1):
        if not any(key.startswith(f"{panel}.") for key in fields):
            fields[f"{panel}.review"] = {"status": "reserved" if panel in RESERVED[code] else "blank",
                                         "value": None, "evidence": []}
    report = {
        "form": code, "reference_revision": source["revision"],
        "status": "DRAFT — SUPERVISING SOLICITOR APPROVAL REQUIRED",
        "fields": dict(sorted(fields.items(), key=lambda item: int(item[0].split(".")[0]))),
        "evidence": evidence,
    }
    if code in {"OS1", "OS2"}:
        for key in ("search_from_basis", "pending_first_registration", "parent_title_relationship"):
            if key in record:
                report[key] = record[key]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path, help="New JSON log path, or new bundle directory with --official-word")
    templates = parser.add_mutually_exclusive_group()
    templates.add_argument("--official-word", type=Path, help="Optional hash-verified official Word original")
    templates.add_argument("--official-tr1", type=Path, help="Legacy spelling for a TR1 Word original")
    args = parser.parse_args()
    try:
        record = json.loads(args.input.read_text(encoding="utf-8"))
        result = prepare(record)
        output = safe_output(args.output)
        document = None
        source = args.official_word or args.official_tr1
        if args.official_tr1 and result["form"] != "TR1":
            raise ValueError("--official-tr1 requires a TR1 evidence record")
        if source:
            if any(row.get("value") and result["fields"][key]["status"] != "draft_value"
                   for key, row in record.get("fields", {}).items()):
                raise ValueError("Resolve unsupported or protected inputs before generating Word")
            with TemporaryDirectory(prefix=".hmlr-form-", dir=output.parent) as scratch:
                document = populate_word(source, result, Path(scratch))
            if result.get("word_manual_fields"):
                raise ValueError("Conflicting or unsupported Word fields require manual review")
        publish(output, result, document)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError) as exc:
        parser.exit(2, f"Form review log failed: {exc}\n")


if __name__ == "__main__":
    main()
