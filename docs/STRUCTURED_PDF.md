# Local structured PDF experiment

This opt-in API does not alter the existing extractor or pack inventory. Install `pip install -e '.[structured-pdf]'` and call `parse_pdf` from `conveyancing_skill.pdfplumber_adapter`. `parse_pdf(path, borderless_tables=True).to_dict()` enables experimental text-alignment table candidates. The default remains off. The structured document schema is in `structured_document.py`. Keep output in approved private matter storage.

See [the dependency security review](DEPENDENCY_SECURITY.md) before using this feature on untrusted matter files. The adapter captures and hashes a checked local PDF snapshot, runs no OCR, makes no network requests, and rejects encrypted PDFs. All pages require visual inspection. It flags image-containing pages, including mixed text-and-image pages, and pages with no extractable text for possible separately authorised OCR. Image flags are not a reliable scan detector: vector-drawn text or pictures, obscured text, broken encodings and misleading OCR layers can evade detection. Missing extracted text does not establish the absence of a provision.

Text elements are words ordered approximately by page geometry, not a reliable column-aware reading sequence. Heading entries are uppercase candidates; table and heading entries overlap words. Table entries are estimates. Ruled tables use default pdfplumber detection. Experimental borderless candidates use text alignment and can produce false tables, spurious blank rows, missed cells and truncated values. The adapter extends the last cell across words cut by its right edge where detectable, but this does not guarantee complete or correctly aligned data. Cell boxes are estimates. Never treat candidate order or a table as a verified reconstruction.

Coordinates are pdfplumber's top-origin PDF-point page coordinates. Crop-box discrepancies and rotation are explicitly flagged. Check them against the original, and check forms, annotations, headers, plans, signatures, hidden content and text boxes separately. Provider output is unverified evidence, not legal advice or proof of legal effect.

## Validation

Run `REQUIRE_STRUCTURED_PDF=1 PYTHONPATH=src python -m unittest discover -s tests -p test_structured_document.py -v` with `pdfplumber`, `pypdf`, `reportlab` and Pillow installed. The synthetic tests exercise multi-column ordering warnings, ruled and borderless tables, a 90-degree page checked against rendered pixels, crop-box discrepancy, mixed selectable text and scanned imagery, image-only and blank pages, hashing and encrypted-file refusal. The test examples are deliberately small and cannot establish performance or accuracy on real legal packs. Other rotations, different crop offsets, merged cells, complex borderless tables, plans and inaccurate OCR layers remain unvalidated. No claim is made that resource use has been measured on an M1 Mac.

## Resource limits and stable source snapshots

The structured parser now refuses the entire document rather than returning partial evidence when a limit is reached. The limits are conservative engineering defaults, not performance measurements on an M1 MacBook Air.

| Control | Limit / behaviour |
| --- | --- |
| Source file | 40,000,000 bytes; local regular PDF only |
| Pages | 250 actual pages, counted before creating pdfplumber page layouts; the PDF's declared page count is not trusted |
| Extracted characters | 2,000,000 by default and as the maximum; callers can lower `max_chars` to a positive integer. Each word, heading and non-null table cell counts separately, even if duplicate text. Fixed metadata and warnings are not extracted text. |
| Per-page glyphs | 30,000 rendering calls; decoded non-whitespace characters are additionally checked against the remaining text budget during rendering, before word grouping |
| Per-page graphics | 4,000 path segments, image and figure events (conservative accounting) |
| Table complexity | 400 edges per page or detected candidate set; 2,000 grid slots per candidate; 4,000 grid slots across candidates on one page |
| Structured output | 100,000 elements and table grid slots combined, including empty cells |
| Worker wall time | 90 seconds per document (after snapshot read); killed on timeout |
| Worker address space | 768 MiB Linux only, or existing lower hard limit; macOS/Windows do not have an enforced memory ceiling here |

Snapshot reading checks the identity, length, modification and change timestamps of an open file descriptor before and after a bounded read, and checks that the path still refers to that same revision. Ordinary concurrent in-place writes, growth and atomic replacement during reading are refused. The exact captured bytes are sent to a one-shot local Python worker over stdin, not reopened by path. The worker hashes those bytes and the caller independently verifies the hash. The basename is attached by the caller. The worker does not create a temporary PDF or make network requests. This is change detection, not an atomic filesystem snapshot or protection against a hostile writer or a filesystem that does not reliably expose changes. Pause syncing/editing and use an immutable, approved private copy when possible.

The layout guard counts glyphs and graphics before expensive grouping. Exact extracted-character accounting happens when output elements and table cells are produced. Early checks are deliberately conservative (for example, multiple glyphs may normalize to less text); a document can be refused even if a hypothetical final output would fit. A table's grid dimensions are bounded before cell text extraction; each cell's text is checked against the remaining budget as it is extracted. Cell coordinates and row/column shape are checked for internal consistency, not factual correctness. Borderless candidates may still have blank separator rows, missed or merged cells, or convincing but false alignments.

The wall-clock timeout limits parser work even where a PDF has unusual compressed streams or malformed internal objects. On Linux the worker also has an address-space limit; the macOS/Windows worker can still consume significant memory before being killed. These guards are not a security sandbox and do not prove a PDF safe to parse. In particular, file I/O before worker launch, PDFMiner stream decoding, font loading and table inference can be costly. Do not run multiple large parsers concurrently on an 8 GB machine. On refusal, inspect the original, preserve its hash and page mapping, and split a private working copy into smaller independently identified files if appropriate. Never treat a refusal as evidence a provision is absent.

## CI and regression checks

The parser uses pdfplumber layout and table extension points and requires pdfplumber 0.11.9 or newer in the 0.11 series. Standard CI on Python 3.10/3.11/3.12 and release testing install the structured-PDF extra and test-only ReportLab. `REQUIRE_STRUCTURED_PDF=1` makes missing test imports fail rather than skip the suite. The wheel job checks a base install without extras and then runs the structured suite against the installed wheel with extras. Minimal installs continue to support the rest of the toolkit and return a controlled optional-dependency error if structured parsing is requested.

Run:
```sh
python -m pip install -e '.[documents,ocr,structured-pdf]' reportlab
REQUIRE_STRUCTURED_PDF=1 PYTHONPATH=src python -m unittest discover -s tests -p test_structured_document.py -v
```

Synthetic adverse fixtures cover an under-size PDF with more than 250 pages and a falsified declared count, the exact page-count boundary, dense glyphs and graphics, cumulative character budgets including duplicated headings and tables, same-size in-place rewrite and path replacement during snapshot reads, file growth, replacement after snapshot capture (the worker must use captured bytes), malformed/oversized sparse table grids, absent optional dependencies, and worker timeout. Borderless schedule assertions compare actual cells and their ordered coordinates, not flattened text. Existing visual checks and mandatory original-document inspection continue to apply.
