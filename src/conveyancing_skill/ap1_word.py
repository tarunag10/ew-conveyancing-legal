"""Populate a review copy derived from the known HMLR Word binary."""
from collections import Counter
from copy import deepcopy
import hashlib
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from .ap1 import CHECK_FIELDS, TEXT_FIELDS, WORD_SHA256
from .form_outputs import publish, safe_output, render_manifest


def _convert(source, target, profile, kind):
    try:
        subprocess.run(
            ["soffice", f"-env:UserInstallation={profile.as_uri()}", "--headless",
             "--convert-to", kind, "--outdir", str(target), str(source)],
            check=True, capture_output=True, timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("LibreOffice conversion failed") from exc
    path = target / f"{source.stem}.{kind}"
    if not path.is_file():
        raise ValueError("LibreOffice did not produce the expected document")
    return path


def _positions(pdf, *, full=False):
    try:
        completed = subprocess.run(
            ["pdftotext", "-bbox", str(pdf), "-"], check=True, capture_output=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("Poppler PDF layout check failed") from exc
    root = ElementTree.fromstring(completed.stdout)
    if full:
        return [
            Counter((word.text, *(round(float(word.attrib[coord]), 1)
                                  for coord in ("xMin", "yMin", "xMax", "yMax")))
                    for word in page.findall("{*}word"))
            for page in root.iterfind(".//{*}page")
        ]
    return [
        Counter((word.text, round(float(word.attrib["xMin"]), 1),
                 round(float(word.attrib["yMin"]), 1)) for word in page.findall("{*}word"))
        for page in root.iterfind(".//{*}page")
    ]


def _target(field):
    if field in TEXT_FIELDS:
        return TEXT_FIELDS[field]
    application = re.fullmatch(r"4\.application\.([1-4])\.(wording|value|fee)", field)
    if application:
        column = {"wording": 3, "value": 4, "fee": 7}[application[2]]
        return 6 + int(application[1]), column, 0, ""
    document = re.fullmatch(r"5\.document\.([1-9])", field)
    if document:
        row, column = divmod(int(document[1]) - 1, 3)
        return 16 + row, (3, 5, 9)[column], 0, ""
    raise ValueError(f"No Word mapping for {field}")


def _fill(doc, fields):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    table = doc.tables[1]
    additions = Counter()
    selected = []
    for field, record in fields.items():
        if record["status"] != "draft_value":
            continue
        value = record["value"]
        if field in CHECK_FIELDS:
            name = CHECK_FIELDS[field][value]
            matches = doc.element.xpath(f".//w:ffData[w:name/@w:val='{name}']/w:checkBox")
            if len(matches) != 1 or matches[0].find(qn("w:checked")) is not None:
                raise ValueError(f"Unexpected checkbox structure for {field}")
            checked = OxmlElement("w:checked")
            checked.set(qn("w:val"), "1")
            matches[0].append(checked)
            selected.append(name)
        else:
            row, col, index, prefix = _target(field)
            cell = table.rows[row].cells[col]
            paragraph = cell.paragraphs[index]
            # A conservatively wide estimate prevents unbroken tokens being drawn
            # across a cell border even if prescribed text does not move.
            width = cell.width
            if width is None or max(map(len, value.split()), default=0) * 10 > max(0, width.pt - 14):
                raise ValueError(f"{field}: value may overflow its form cell; complete manually")
            if paragraph.text.strip() != prefix:
                raise ValueError(f"Unexpected form structure for {field}")
            paragraph.add_run((" " if prefix else "") + value)
            additions.update(value.split())
        record["status"] = "populated"
    return additions, selected


def _overlaps(a, b):
    """Ignore tiny font-boundary intersections, but reject material text overlap."""
    common_height = min(a[4], b[4]) - max(a[2], b[2])
    minimum_height = min(a[4] - a[2], b[4] - b[2])
    return min(a[3], b[3]) - max(a[1], b[1]) > 0.75 and common_height > 0.3 * minimum_height


def populate_word(source, output, result):
    """Publish only after the official source and rendered review copy pass checks."""
    try:
        from docx import Document
    except ImportError as exc:
        raise ValueError("Install the documents extra to populate the Word review copy") from exc

    source = source.resolve(strict=True)
    output = safe_output(output)
    if any(row.get('status') == 'unsupported' for row in result['fields'].values()):
        raise ValueError('Resolve unsupported AP1 evidence before generating Word')
    prepared = deepcopy(result)
    original = source.read_bytes()
    if hashlib.sha256(original).hexdigest() != WORD_SHA256:
        raise ValueError("The Word binary differs from the verified AP1 revision; refresh the form mapping")

    with TemporaryDirectory(prefix=".ap1-", dir=output.parent) as scratch:
        private = Path(scratch)
        profile = private / "profile"
        official = private / "official.doc"
        official.write_bytes(original)
        base = _convert(official, private, profile, "docx")
        baseline = _positions(_convert(base, private, profile, "pdf"), full=True)
        doc = Document(base)
        additions, checks = _fill(doc, prepared["fields"])
        draft = private / "draft.docx"
        doc.save(draft)
        rendered = _positions(_convert(draft, private, profile, "pdf"), full=True)
        if len(baseline) != 7 or len(rendered) != len(baseline) or any(
            before - after for before, after in zip(baseline, rendered)
        ):
            raise ValueError("Rendered prescribed text moved; use manual completion or continuation sheet")
        extra = Counter()
        for before, after in zip(baseline, rendered):
            inserted = list((after - before).elements())
            for index, word in enumerate(inserted):
                if any(_overlaps(word, other) for other in before) or any(
                    _overlaps(word, other) for other in inserted[:index]
                ):
                    raise ValueError("Inserted text overlaps form content; complete manually")
                extra[word[0]] += 1
        if additions - extra:
            raise ValueError("Some inserted text was not rendered in full; complete manually")
        check_doc = Document(draft)
        for name in checks:
            if not check_doc.element.xpath(f".//w:ffData[w:name/@w:val='{name}']//w:checked[@w:val='1']"):
                raise ValueError("A selected checkbox was not retained")
        prepared["word_review"] = {
            "file": "review.docx",
            "source_sha256": WORD_SHA256,
            "render_check": "Seven pages; prescribed text and positions retained against the converted blank.",
            "status": "Converted from the official .doc for review. Verify visually before any use.",
        }
        document = draft.read_bytes()
        prepared['render_manifest'] = render_manifest(base.read_bytes(), document, prepared, len(rendered))
        publish(output, prepared, document)
        result.update(prepared)
