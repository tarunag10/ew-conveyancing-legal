"""Structured extraction via pdfminer.six. The legacy module path remains importable."""
from __future__ import annotations

import hashlib
import io
import importlib.util
import json
import os
import stat
import subprocess
import sys
from math import isfinite
from pathlib import Path

from .engine import LegalReviewRequired
from . import _pdf_geometry
from .structured_document import Box, Element, Page, StructuredDocument

MAX_FILE_BYTES = 40_000_000
MAX_PAGES = 250
MAX_CHARS = 2_000_000
MAX_PAGE_GLYPHS = 30_000
MAX_PAGE_GRAPHICS = 4_000
MAX_TABLE_EDGES = 400
MAX_TABLE_CELLS = 2_000
MAX_PAGE_TABLE_CELLS = 4_000
MAX_DOCUMENT_SLOTS = 100_000  # elements plus table grid slots (including empty cells)
WORKER_TIMEOUT_SECONDS = 90
WORKER_MEMORY_BYTES = 768 * 1024 * 1024


def _fingerprint(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _snapshot(path: Path) -> bytes:
    """Read a bounded regular-file snapshot, detecting ordinary concurrent writes/replacements."""
    try:
        expected = path.stat()
        if not stat.S_ISREG(expected.st_mode) or path.suffix.lower() != '.pdf':
            raise LegalReviewRequired('Provide an existing local PDF file')
        # Nonblocking open prevents a replacement FIFO from hanging on POSIX.
        fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_BINARY', 0))
        with os.fdopen(fd, 'rb') as source:
            before = os.fstat(source.fileno())
            if not stat.S_ISREG(before.st_mode) or _fingerprint(before) != _fingerprint(expected):
                raise LegalReviewRequired('PDF source changed during snapshot; retry with a stable copy')
            if before.st_size > MAX_FILE_BYTES:
                raise LegalReviewRequired('Large files require controlled manual processing (40 MB limit)')
            data = source.read(MAX_FILE_BYTES + 1)
            after = os.fstat(source.fileno())
            current = path.stat()
        if len(data) > MAX_FILE_BYTES:
            raise LegalReviewRequired('Large files require controlled manual processing (40 MB limit)')
        if (len(data) != before.st_size or _fingerprint(before) != _fingerprint(after)
                or _fingerprint(before) != _fingerprint(current)):
            raise LegalReviewRequired('PDF source changed during snapshot; retry with a stable copy')
        return data
    except OSError as exc:
        raise LegalReviewRequired('Cannot obtain stable local PDF snapshot; inspect source') from exc


def _box(coords):
    if coords is None:
        return None
    box = Box(*(float(v) for v in coords))
    if not all(isfinite(v) for v in (box.x0, box.top, box.x1, box.bottom)):
        raise LegalReviewRequired('Invalid PDF geometry; inspect original')
    if box.x0 > box.x1 or box.top > box.bottom:
        raise LegalReviewRequired('Invalid PDF geometry; inspect original')
    return box


class _Budget:
    def __init__(self, max_chars):
        self.remaining = max_chars
        self.slots = MAX_DOCUMENT_SLOTS

    def add(self, page, element):
        chars = len(element.text) + sum(len(cell or '') for row in element.rows for cell in row)
        slots = 1 + sum(len(row) for row in element.rows)
        if chars > self.remaining:
            raise LegalReviewRequired('Extracted text exceeds safe size; split document for review')
        if slots > self.slots:
            raise LegalReviewRequired('Structured output exceeds safe element/cell limit; split document for review')
        self.remaining -= chars
        self.slots -= slots
        page.elements.append(element)


def _table_geometry(cells):
    """Check grid size before extracting cell text; preserve None for merged/absent cells."""
    if len(cells) > MAX_TABLE_CELLS:
        raise LegalReviewRequired('PDF table exceeds safe cell limit; inspect original')
    columns = sorted({cell[0] for cell in cells})
    rows = sorted({cell[1] for cell in cells})
    if not rows or not columns or len(rows) * len(columns) > MAX_TABLE_CELLS:
        raise LegalReviewRequired('PDF table exceeds safe cell limit; inspect original')
    positions = {(c[0], c[1]): _box(c) for c in cells}
    if len(positions) != len(cells):
        raise LegalReviewRequired('Malformed PDF table geometry; inspect original')
    return [[positions.get((x, y)) for x in columns] for y in rows]


def _validate_table(rows, boxes, table_box):
    if len(rows) != len(boxes) or any(len(row) != len(cells) for row, cells in zip(rows, boxes)):
        raise LegalReviewRequired('Malformed PDF table row/column alignment; inspect original')
    previous_top = None
    column_starts = {}
    prior_cells = []
    for row, cells in zip(rows, boxes):
        previous_right = None
        row_top = None
        for index, (text, cell) in enumerate(zip(row, cells)):
            if cell is None:
                if text is not None:
                    raise LegalReviewRequired('Malformed PDF table missing cell geometry; inspect original')
                continue
            if (not isinstance(text, str) or not cell.x0 < cell.x1 or not cell.top < cell.bottom
                    or not (table_box.x0 <= cell.x0 < cell.x1 <= table_box.x1
                            and table_box.top <= cell.top < cell.bottom <= table_box.bottom)
                    or (previous_right is not None and cell.x0 < previous_right)
                    or (row_top is not None and cell.top != row_top)):
                raise LegalReviewRequired('Malformed PDF table cell geometry; inspect original')
            if index in column_starts and cell.x0 != column_starts[index]:
                raise LegalReviewRequired('Malformed PDF table column alignment; inspect original')
            column_starts[index] = cell.x0
            if any(cell.x0 < old.x1 and old.x0 < cell.x1
                   and cell.top < old.bottom and old.top < cell.bottom for old in prior_cells):
                raise LegalReviewRequired('Malformed PDF table overlapping cells; inspect original')
            prior_cells.append(cell)
            previous_right = cell.x1
            row_top = cell.top
        if row_top is None or (previous_top is not None and row_top <= previous_top):
            raise LegalReviewRequired('Malformed PDF table row order; inspect original')
        previous_top = row_top


def _table_candidate(cells, words, boxes, borderless, remaining):
    from bisect import bisect_left
    table_box = _box((min(c[0] for c in cells), min(c[1] for c in cells),
                      max(c[2] for c in cells), max(c[3] for c in cells)))
    # Only consider words on the current row, preserving their geometric order.
    ordered = sorted(words, key=lambda w: (w.bbox.top + w.bbox.bottom) / 2)
    midpoints = [(w.bbox.top + w.bbox.bottom) / 2 for w in ordered]
    rows = []
    for group in boxes:
        row = []
        for cell in group:
            if cell is None:
                row.append(None)
                continue
            start = bisect_left(midpoints, cell.top)
            stop = bisect_left(midpoints, cell.bottom)
            matches = [w for w in ordered[start:stop] if cell.x0 <= (w.bbox.x0 + w.bbox.x1) / 2 < cell.x1]
            text = ' '.join(w.text for w in sorted(matches, key=lambda w: (w.bbox.top, w.bbox.x0)))
            remaining -= len(text)
            if remaining < 0:
                raise LegalReviewRequired('Extracted text exceeds safe size; split document for review')
            row.append(text)
        rows.append(row)
    _validate_table(rows, boxes, table_box)
    return Element('table', bbox=table_box, rows=rows, cell_boxes=boxes,
                   detection='borderless_candidate' if borderless else 'ruled_candidate')


def _bounds(items, height):
    return _box((min(c.x0 for c in items), height - max(c.y1 for c in items),
                 max(c.x1 for c in items), height - min(c.y0 for c in items)))


def _layout_elements(layout, page, budget):
    from pdfminer.layout import LTChar, LTContainer, LTCurve, LTImage, LTTextLine
    words, headings, edges = [], [], []
    images = False
    pending = [layout]
    while pending:
        item = pending.pop()
        if isinstance(item, LTTextLine):
            run = []
            for glyph in item:
                if isinstance(glyph, LTChar) and not glyph.get_text().isspace():
                    run.append(glyph)
                elif run:
                    words.append(Element('text', ''.join(c.get_text() for c in run), _bounds(run, page.height)))
                    run = []
            if run:
                words.append(Element('text', ''.join(c.get_text() for c in run), _bounds(run, page.height)))
            text = item.get_text().strip()
            if 3 <= len(text) <= 100 and text.isupper():
                headings.append(Element('heading', text, _bounds([item], page.height), detection='uppercase_heuristic'))
        elif isinstance(item, LTImage):
            images = True
        elif isinstance(item, LTCurve):
            for (x, y), (u, v) in zip(item.pts, item.pts[1:]):
                if (x == u or y == v) and max(abs(x-u), abs(y-v)) >= 3:
                    edge = _box((min(x, u), page.height - max(y, v), max(x, u), page.height - min(y, v)))
                    edges.append((edge.x0, edge.top, edge.x1, edge.bottom))
                    if len(edges) > MAX_TABLE_EDGES:
                        raise LegalReviewRequired('PDF page exceeds safe table edge limit; inspect original')
        elif isinstance(item, LTContainer):
            pending.extend(item)
    for entries in (words, headings):
        entries.sort(key=lambda e: (e.bbox.top, e.bbox.x0))
        for entry in entries:
            budget.add(page, entry)
    return words, edges, images


def _extract_snapshot(data, file_name, max_chars, borderless_tables):
    """Worker entry point. Explicit limits apply before layout and table expansion."""
    try:
        import pdfminer
        from pdfminer.pdfpage import PDFPage
        from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
        from pdfminer.converter import PDFPageAggregator
        from pdfminer.layout import LAParams
        from pdfminer.pdfparser import PDFParser
        from pdfminer.pdfdocument import PDFDocument, PDFEncryptionError, PDFPasswordIncorrect
    except ImportError as exc:
        raise LegalReviewRequired('Install the optional structured-pdf extra') from exc

    class BoundedAggregator(PDFPageAggregator):
        glyphs = 0
        visible_chars = 0
        graphics = 0

        def render_char(self, *args, **kwargs):
            self.glyphs += 1
            if self.glyphs > MAX_PAGE_GLYPHS:
                raise LegalReviewRequired('Dense PDF page exceeds safe glyph limit; inspect original')
            result = super().render_char(*args, **kwargs)
            # Count decoded text, including multi-character glyphs, before layout grouping.
            self.visible_chars += sum(not c.isspace() for c in self.cur_item._objs[-1].get_text())
            if self.visible_chars > budget.remaining:
                raise LegalReviewRequired('Extracted text exceeds safe size; split document for review')
            return result

        def charge_graphics(self, count=1):
            self.graphics += count
            if self.graphics > MAX_PAGE_GRAPHICS:
                raise LegalReviewRequired('Dense PDF page exceeds safe graphics limit; inspect original')

        def paint_path(self, gstate, stroke, fill, evenodd, path):
            self.charge_graphics(len(path))
            return super().paint_path(gstate, stroke, fill, evenodd, path)

        def render_image(self, *args, **kwargs):
            self.charge_graphics()
            return super().render_image(*args, **kwargs)

        def begin_figure(self, *args, **kwargs):
            self.charge_graphics()
            return super().begin_figure(*args, **kwargs)

    pages = []
    budget = _Budget(max_chars)
    with io.BytesIO(data) as stream:
        try:
            pdf = PDFDocument(PDFParser(stream), caching=False)
        except (PDFEncryptionError, PDFPasswordIncorrect) as exc:
            raise LegalReviewRequired('Encrypted PDF: obtain authorised decrypted copy') from exc
        if pdf.encryption is not None:
            raise LegalReviewRequired('Encrypted PDF: obtain authorised decrypted copy')
        page_objects = []
        for obj in PDFPage.create_pages(pdf):
            if len(page_objects) == MAX_PAGES:
                raise LegalReviewRequired(f'PDF exceeds safe page limit ({MAX_PAGES}); split document for review')
            page_objects.append(obj)
        if not page_objects:
            raise LegalReviewRequired('PDF has no readable pages; inspect original')
        resources = PDFResourceManager(caching=False)
        params = LAParams(boxes_flow=None, detect_vertical=True, all_texts=True)
        for number, obj in enumerate(page_objects, 1):
            device = BoundedAggregator(resources, pageno=number, laparams=params)
            PDFPageInterpreter(resources, device).process_page(obj)
            layout = device.get_result()
            page = Page(number, float(layout.width), float(layout.height), rotation=obj.rotate)
            if not all(isfinite(v) and v > 0 for v in (page.width, page.height)):
                raise LegalReviewRequired('Invalid PDF page dimensions; inspect original')
            page.warnings.append('Text is in approximate geometric order, not verified reading order; inspect columns, headings, tables, plans, forms and annotations against the original.')
            words, edges, images = _layout_elements(layout, page, budget)
            page_cells = 0
            sources = [(False, _pdf_geometry.ruled(edges, MAX_TABLE_CELLS))]
            if borderless_tables:
                page.warnings.append('Borderless table detection enabled: candidates may omit, split, duplicate or invent rows and columns; review against the original.')
                sources.append((True, _pdf_geometry.borderless(words, MAX_TABLE_EDGES, MAX_TABLE_CELLS)))
            for borderless, candidates in sources:
                for cells in candidates:
                    boxes = _table_geometry(cells)
                    count = sum(len(row) for row in boxes)
                    page_cells += count
                    if page_cells > MAX_PAGE_TABLE_CELLS or count + 1 > budget.slots:
                        raise LegalReviewRequired('PDF page exceeds safe table cell limit; inspect original')
                    budget.add(page, _table_candidate(cells, words, boxes, borderless, budget.remaining))
            if not words:
                page.ocr_may_be_required = True
                page.warnings.append('No extractable text; inspect visually and consider separately authorised OCR. Do not assume a blank page.')
            if images:
                page.ocr_may_be_required = True
                page.warnings.append('Images present: page may contain additional scanned evidence even where text is extractable. Inspect visually; separately authorise OCR.')
            if obj.cropbox != obj.mediabox:
                page.warnings.append('Crop box differs from media box; content outside the visible crop may be included. Verify coordinates and text against the original.')
            if obj.rotate:
                page.warnings.append('Page is rotated; verify coordinates and text orientation against the original.')
            pages.append(page)
    return StructuredDocument(file_name, hashlib.sha256(data).hexdigest(), 'pdfminer.six', pdfminer.__version__, pages,
        ['Table and heading entries overlap word entries; tables are candidates, not verified facts. No OCR was performed.'])


def _from_dict(result):
    for page in result['pages']:
        for element in page['elements']:
            if element['bbox'] is not None:
                element['bbox'] = Box(**element['bbox'])
            element['cell_boxes'] = [[Box(**cell) if cell is not None else None for cell in row]
                                     for row in element['cell_boxes']]
        page['elements'] = [Element(**element) for element in page['elements']]
    result['pages'] = [Page(**page) for page in result['pages']]
    return StructuredDocument(**result)


def parse_pdf(path: str, *, max_chars: int = MAX_CHARS, borderless_tables: bool = False) -> StructuredDocument:
    if type(max_chars) is not int or not 1 <= max_chars <= MAX_CHARS or type(borderless_tables) is not bool:
        raise LegalReviewRequired('Invalid extraction options')
    p = Path(path)
    data = _snapshot(p)
    try:
        if importlib.util.find_spec('pdfminer') is None:
            raise LegalReviewRequired('Install the optional structured-pdf extra')
    except (ImportError, ValueError) as exc:
        raise LegalReviewRequired('Install the optional structured-pdf extra') from exc
    # Separate process bounds wall time and isolates provider caches. No temp files or network.
    env = os.environ.copy()
    package_root = str(Path(__file__).resolve().parent.parent)
    env['PYTHONPATH'] = os.pathsep.join(filter(None, (package_root, env.get('PYTHONPATH'))))
    try:
        completed = subprocess.run(
            [sys.executable, '-m', 'conveyancing_skill._pdf_worker', str(max_chars), str(int(borderless_tables))],
            input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=WORKER_TIMEOUT_SECONDS, check=False, env=env,
        )
    except subprocess.TimeoutExpired as exc:
        raise LegalReviewRequired('PDF extraction exceeded time limit; inspect original') from exc
    except OSError as exc:
        raise LegalReviewRequired('Cannot start local PDF extraction worker; inspect original') from exc
    if completed.returncode:
        raise LegalReviewRequired('PDF extraction worker failed or exceeded resource limits; inspect original')
    try:
        result = json.loads(completed.stdout)
        if not isinstance(result, dict):
            raise ValueError('invalid worker envelope')
        if 'error' in result:
            raise LegalReviewRequired(str(result['error']))
        document = _from_dict(result)
    except LegalReviewRequired:
        raise
    except (ValueError, KeyError, TypeError) as exc:
        raise LegalReviewRequired('Invalid PDF worker output; inspect original') from exc
    if document.sha256 != hashlib.sha256(data).hexdigest():
        raise LegalReviewRequired('PDF snapshot hash mismatch; inspect original')
    document.file_name = p.name
    return document
