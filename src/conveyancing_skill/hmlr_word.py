"""Populate evidenced fields in hash-verified HMLR Word review copies."""
from collections import Counter
import hashlib
from typing import NamedTuple

from .ap1_word import _convert, _positions
from .engine import load
from .form_outputs import render_manifest


class TextTarget(NamedTuple):
    table: int
    row: int
    label: str
    paragraph: int = 1
    cell: int = 2


# Paragraph 0 appends to an existing label. All other destinations must be blank.
_SERVICE = "Transferee’s intended address(es) for service for entry in the register:"
_TITLE = "Title number(s) of the property:"
_TRANSFEREE = "Transferee for entry in the register:"
_AUTHORITY = "Local authority serving the property:"
_SEARCH = "I apply for a search of the individual register of a registered title"

TEXT_TARGETS = {
    "TR1": {
        "1.title_number": TextTarget(0, 2, _TITLE),
        "2.property": TextTarget(0, 3, "Property:"),
        "4.transferor": TextTarget(0, 5, "Transferor:"),
        "5.transferee": TextTarget(1, 0, _TRANSFEREE),
    },
    "TP1": {
        "1.parent_title": TextTarget(1, 0, "Title number(s) out of which the property is transferred:"),
        "2.other_titles": TextTarget(
            1, 1, "Other title number(s) against which matters contained in this transfer are to be registered or noted, if any:"
        ),
        "3.property": TextTarget(1, 2, "Property:"),
        "3.attached_plan_extent": TextTarget(1, 2, "Property:", 7),
        "3.title_plan_extent": TextTarget(1, 2, "Property:", 10),
        "5.transferor": TextTarget(1, 4, "Transferor:"),
        "5.company_number": TextTarget(1, 4, "Transferor:", 5),
        "6.transferee": TextTarget(2, 0, _TRANSFEREE),
        "6.company_number": TextTarget(2, 0, _TRANSFEREE, 5),
        "7.service_address": TextTarget(2, 1, _SERVICE),
    },
    "CH1": {
        "1.title_number": TextTarget(1, 0, _TITLE),
        "2.property": TextTarget(1, 1, "Property:", 0),
        "4.borrower": TextTarget(1, 3, "Borrower:"),
        "4.company_number": TextTarget(1, 3, "Borrower:", 6),
        "5.lender": TextTarget(1, 4, "Lender for entry in the register:"),
        "5.company_number": TextTarget(1, 4, "Lender for entry in the register:", 7),
        "6.service_address": TextTarget(1, 5, "Lender’s intended address(es) for service for entry in the register:", 0),
    },
    "DS1": {
        "1.title_number": TextTarget(1, 0, _TITLE),
        "2.property": TextTarget(1, 1, "Property:"),
        "4.charge_date_and_entry": TextTarget(1, 3, "Date of charge:", 0),
        "5.lender": TextTarget(1, 4, "Lender:"),
        "5.company_number": TextTarget(1, 4, "Lender:", 6),
        "7.facility_letter_date": TextTarget(1, 6, "Date of Land Registry facility letter (if any):"),
    },
    "OS1": {
        "1.local_authority": TextTarget(2, 0, _AUTHORITY),
        "2.title_number": TextTarget(2, 1, "Title number of the property:"),
        "3.property": TextTarget(2, 2, "Property:"),
        "8.applicant": TextTarget(3, 5, "The applicant:"),
    },
    "OS2": {
        "1.local_authority": TextTarget(2, 0, _AUTHORITY),
        "2.title_number": TextTarget(2, 1, "Title number:"),
        "6.property": TextTarget(3, 4, "Property to be searched:"),
        "7.applicant": TextTarget(3, 5, "The applicant:"),
    },
    "FR1": {
        "1.local_authority": TextTarget(1, 0, _AUTHORITY),
        "2.property": TextTarget(1, 1, "Property:", 0),
        "3.attached_plan_extent": TextTarget(1, 4, "the attached plan and shown:", 0),
        "6.applicant": TextTarget(1, 19, "The applicant:"),
        "6.company_number": TextTarget(1, 19, "The applicant:", 7),
        "7.sender_name": TextTarget(2, 2, "Name:", 0),
        "7.sender_address": TextTarget(2, 2, "Name:", 2),
        "8.service_address": TextTarget(2, 6, "the following address(es):"),
        "10.chargee": TextTarget(2, 11, "Name and address(es) for service for the proprietor of any charge to be entered in the register:"),
        "10.chargee_service_address": TextTarget(
            2, 11, "Name and address(es) for service for the proprietor of any charge to be entered in the register:", 2
        ),
    },
    "AS1": {
        "1.title_number": TextTarget(1, 0, _TITLE),
        "2.property": TextTarget(1, 1, "Property:"),
        "4.deceased_proprietor": TextTarget(1, 3, "Name of deceased proprietor:"),
        "5.personal_representative": TextTarget(1, 4, "Personal representative of deceased proprietor:"),
        "5.company_number": TextTarget(1, 4, "Personal representative of deceased proprietor:", 6),
        "6.transferee": TextTarget(2, 0, _TRANSFEREE),
        "6.company_number": TextTarget(2, 0, _TRANSFEREE, 6),
        "7.service_address": TextTarget(2, 1, _SERVICE),
    },
}

# Inline labels in the same paragraph as the destination.
_INLINE = {
    "proprietor_surname_or_company": (2, "SURNAME/COMPANY NAME:"),
    "proprietor_forenames": (3, "FORENAME(S):"),
    "second_proprietor_surname_or_company": (4, "SURNAME/COMPANY NAME:"),
    "second_proprietor_forenames": (5, "FORENAME(S):"),
}
_INLINE_TARGETS = {}
for code, proprietor_panel, sender_panel, search_panel in (("OS1", 4, 6, 7), ("OS2", 3, 5, 8)):
    _INLINE_TARGETS[code] = {
        f"{proprietor_panel}.{name}": TextTarget(2, proprietor_panel - 1, label, index)
        for name, (index, label) in _INLINE.items()
    }
    _INLINE_TARGETS[code].update({
        f"{search_panel}.search_from_date": TextTarget(3, 4 if code == "OS1" else 6, _SEARCH, 1),
    })
    TEXT_TARGETS[code].update({
        f"{sender_panel}.sender_name": TextTarget(3, 2, "Name:", 0),
        f"{sender_panel}.sender_address": TextTarget(3, 2, "Name:", 2),
    })
_INLINE_TARGETS["OS2"].update({
    "6.plot_number": TextTarget(3, 4, "(i) the plot number(s) is/are", 4),
    "6.estate_plan_approval_date": TextTarget(3, 4, "(ii) the date of approval of the estate plan is", 5),
    "6.attached_plan_extent": TextTarget(3, 4, "(b) The property is shown", 8),
    "6.title_plan_extent": TextTarget(3, 4, "(c) The property is shown", 11),
    "6.plan_title_number": TextTarget(3, 4, "on the title plan of", 12),
})

_SEARCH_MODE = {"registered_title": "Check19", "pending_first_registration": "Check20"}
_SEARCH_REASON = {"purchase": "Check16", "lease": "Check17", "registered_charge": "Check18"}
CHECK_TARGETS = {
    "TP1": {
        "3.plan": {"attached": "Check1", "title_plan": "Check2"},
        "10.title_guarantee": {"full": "Check6", "limited": "Check7"},
    },
    "CH1": {"7.title_guarantee": {"full": "Check1", "limited": "Check2"}},
    "OS1": {"7.search_mode": _SEARCH_MODE, "9.reason": _SEARCH_REASON},
    "OS2": {"8.search_mode": _SEARCH_MODE, "9.reason": _SEARCH_REASON},
    "FR1": {
        "3.plan": {"attached": "Check1", "property_address": "Check3"},
        "4.title_class": {
            "absolute_leasehold": "Check4", "absolute_freehold": "Check5", "good_leasehold": "Check6",
            "possessory_freehold": "Check7", "possessory_leasehold": "Check8",
        },
        "8.service_address_option": {"property_address": "Check13", "other": "Check14"},
    },
    "AS1": {"9.title_guarantee": {"full": "Check6", "limited": "Check7"}},
}

# A supplied extent or date cannot be placed against a different selected route.
DEPENDENCIES = {
    "TP1": {"3.attached_plan_extent": ("3.plan", "attached"), "3.title_plan_extent": ("3.plan", "title_plan")},
    "OS1": {"7.search_from_date": ("7.search_mode", "registered_title")},
    "OS2": {"8.search_from_date": ("8.search_mode", "registered_title")},
    "FR1": {"3.attached_plan_extent": ("3.plan", "attached"), "8.service_address": ("8.service_address_option", "other")},
}
PAGE_COUNTS = {"TR1": 4, "TP1": 5, "CH1": 3, "DS1": 2, "OS1": 2, "OS2": 3, "FR1": 7, "AS1": 4}


def _insert_text(document, target, field, value, inline):
    if any(ch.isspace() and ch != " " or ord(ch) < 32 for ch in value):
        raise ValueError(f"{field}: use one line of plain text")
    table, row, label, index, cell = target
    paragraphs = document.tables[table].rows[row].cells[cell].paragraphs
    destination = paragraphs[index]
    append = inline or index == 0
    anchor = destination if append else paragraphs[0]
    if not anchor.text.strip().startswith(label) or (not append and destination.text.strip()):
        raise ValueError(f"{field}: unexpected form structure")
    destination.add_run((" " if append else "") + value)


def _check_box(document, name):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    # Name comes exclusively from the revision-specific map above.
    matches = document.element.xpath(f".//w:ffData[w:name/@w:val='{name}']/w:checkBox")
    if len(matches) != 1 or matches[0].find(qn("w:checked")) is not None:
        raise ValueError(f"Unexpected checkbox structure for {name}")
    checked = OxmlElement("w:checked")
    checked.set(qn("w:val"), "1")
    matches[0].append(checked)


def populate_word(source, result, folder):
    """Fill mapped fields in an unsigned review copy and verify rendering."""
    try:
        from docx import Document
    except ImportError as exc:
        raise ValueError("Install the documents extra for Word review copies") from exc

    code = result["form"]
    data = source.read_bytes()
    reference = load("knowledge/forms/COMMON_HMLR_SOURCES.json")[code]
    if hashlib.sha256(data).hexdigest() != reference["word"]["sha256"]:
        raise ValueError(f"{code} Word binary differs from the verified source")

    profile = folder / "profile"
    original = folder / "official.doc"
    original.write_bytes(data)
    blank = _convert(original, folder, profile, "docx")
    baseline = folder / "baseline"
    baseline.mkdir()
    before = _positions(_convert(blank, baseline, profile, "pdf"))
    document = Document(blank)
    fields = result["fields"]
    excluded = set()
    if code == "OS2":
        routes = (
            ("6.plot_number", "6.estate_plan_approval_date"),
            ("6.attached_plan_extent",),
            ("6.title_plan_extent", "6.plan_title_number"),
        )
        if sum(any(fields.get(key, {}).get("status") == "draft_value" for key in route) for route in routes) > 1:
            excluded.update(key for route in routes for key in route)
            excluded.add("6.property")
    inline = _INLINE_TARGETS.get(code, {})
    text_targets = TEXT_TARGETS[code] | inline
    check_targets = CHECK_TARGETS.get(code, {})
    dependencies = DEPENDENCIES.get(code, {})
    inserted = []
    manual = []
    requested = Counter()
    for field, entry in fields.items():
        if entry["status"] != "draft_value":
            continue
        if field in excluded:
            manual.append(field)
            continue
        if field in dependencies:
            related, required = dependencies[field]
            allowed = required if isinstance(required, tuple) else (required,)
            if fields.get(related, {}).get("status") != "draft_value" or fields[related].get("value") not in allowed:
                manual.append(field)
                continue
        value = entry["value"]
        if field in text_targets:
            _insert_text(document, text_targets[field], field, value, field in inline)
            requested.update(value.split())
        elif field in check_targets:
            box = check_targets[field].get(value)
            if box is None:
                manual.append(field)
                continue
            _check_box(document, box)
        else:
            manual.append(field)
            continue
        inserted.append(field)

    draft = folder / "draft.docx"
    document.save(draft)
    after = _positions(_convert(draft, folder, profile, "pdf"))
    if len(before) != PAGE_COUNTS[code] or len(after) != len(before) or any(a - b for a, b in zip(before, after)):
        raise ValueError(f"{code} layout check failed. Generate the evidence log alone and complete Word manually")
    rendered = Counter()
    for a, b in zip(before, after):
        for (word, _, _), count in (b - a).items():
            rendered[word] += count
    if requested - rendered:
        raise ValueError(f"Some {code} text did not render in full")
    from copy import deepcopy
    original_result = result
    result = deepcopy(result)
    fields = result["fields"]
    for field in inserted:
        fields[field]["status"] = "populated"
    for field in manual:
        fields[field].update(status="manual_review", word_note=(
            "Conflicting OS2 panel 6 routes; select one before completion" if field in excluded
            else "Unmapped option, unmet dependency or manual field; verify and complete manually"
        ))
    result["word_review"] = (
        f"Review copy generated from the verified {code} .doc. "
        "Rendered prescribed text positions checked against the converted blank. "
        "Compare with the current publisher form before use."
    )
    result["word_source_sha256"] = reference["word"]["sha256"]
    result["word_manual_fields"] = manual
    data = draft.read_bytes()
    result["render_manifest"] = render_manifest(blank.read_bytes(), data, result, len(after))
    original_result.update(result)
    return data


def tr1_word(source, result, folder):
    """Retain the original TR1-only helper for existing callers."""
    if result["form"] != "TR1":
        raise ValueError("The TR1 helper requires a TR1 evidence record")
    return populate_word(source, result, folder)
