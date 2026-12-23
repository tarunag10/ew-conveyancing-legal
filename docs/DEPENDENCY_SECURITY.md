# Removing Pillow from document processing

The original audit on [PR 60](https://github.com/tarunag10/ew-conveyancing-legal/actions/runs/51437985649) flagged CVE-2026-137940 on Python 3.12 and additional advisories on 3.10. The [upstream advisory](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) describes an application crash in particular ImageMath integer operations. We found no calls to those operations in the extraction paths. A package finding does not establish a breach.

## Replacement and verification

- OCR uses the local Leptonica library for format, dimension and decode checks in a time-limited worker. Install Tesseract, Poppler and Leptonica using your operating system package manager. The worker must locate leptonica or lept. Missing libraries stop OCR. The input and hash come from the same private snapshot. Multi-frame TIFF and animated PNG need separate pages. Use standard single-image JPEG, PNG or classic TIFF. BigTIFF is unsupported.
- Structured PDF extraction uses pdfminer.six directly and local geometry heuristics. The old Python module path remains for callers. Review table and word order against originals after migration. Test fixtures use pypdf, PDFium and Poppler.
- Create a fresh environment. Installing over the previous one may retain obsolete packages. Follow [maintenance](MAINTENANCE.md) for the isolated target and scanner commands. The target rejects Pillow, pdfplumber and ReportLab and requires both PDF providers for the full checks. No CVE exclusions are used.
- Keep all three Python audit jobs, wheel checks and regression tests required. The Python inventory does not audit native system tools. Maintain those separately with the OS vendor. Continue to treat uploaded files as untrusted and run extraction with limited permissions. Worker resource limits are not a sandbox.

## Historical investigation before replacement

### Original dependency paths

- [Failed audit job](https://github.com/tarunag10/ew-conveyancing-legal/actions/runs/51319315365/job/158538176742):
  Python 3.12 resolved pdfplumber 0.11.11, Pillow 13.0.0, pdfminer.six
  20260107 and pypdfium2 5.16.0. Only Pillow was reported by pip-audit, with
  no fix version. The other five workflow jobs passed.
- [Upstream advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9)
  and [OSV](https://osv.dev/vulnerability/GHSA-rr9w-vmjp-9cg9) mark all
  releases through 13.0.0 affected; no patched PyPI release is listed.
  [PyPI](https://pypi.org/project/pillow/) lists 13.0.0 as latest, requiring
  Python 3.11 or later. The [upstream source fix](https://github.com/python-pillow/Pillow/commit/f1d7ae17507a9131ee5f7599dd045a6ef4d40e08)
  exists but is not a released upgrade.
- OCR directly requires Pillow. Structured PDF requires pdfplumber, which
  requires Pillow even when rendering is unused. ReportLab (CI fixture
  generation only) also requires Pillow. Removing the OCR extra, omitting
  ReportLab, or using an older pdfplumber will not resolve the full audit.
- The bug is a native integer arithmetic exception in ImageMath, with
  availability impact when vulnerable arithmetic is performed on specially
  formed image data. OCR uses Image.open/verify, not ImageMath. Structured
  parsing uses pdfminer-backed layout and pdfplumber table detection, not
  raster arithmetic. This limits observed reachability but is not proof of
  package-wide safety. Both workers now reject imports of the two ImageMath
  modules; the OCR probe is also moved to a timeout-bounded subprocess with
  Linux-only address-space limits. An unexpected provider error or worker
  termination must refuse extraction. This is not a security sandbox;
  subprocesses retain user permissions, filesystem and network access.
- Keep the ordinary 3.12 audit check name. Audit all installed supported extras plus
  test-only ReportLab, separately check 3.10/3.11, and gate release packaging
  on a fail-closed scan. The extra audit checks must become required checks;
  ensure there is no merge override. See the toolchain follow-up below.

### Earlier containment decision

1. Prefer a published upstream fixed release. Confirm the affected/fixed
   range against GitHub, OSV, PyPI and the actual installed wheel on every
   supported interpreter. Do not assume a 13.x release supports 3.10.
   If the 3.10 line receives no fixed release, retain core Python 3.10
   support but migrate the optional OCR/structured-PDF environments to a
   supported, audited interpreter after explicit approval. Revise package
   metadata, CI and docs together; refuse unsupported optional workflows
   clearly, rather than silently skipping them.
2. A controlled source backport may be evaluated while waiting. Use the
   exact upstream commit above against a hash-verified 13.0.0 sdist, build
   an internal wheel on an approved build host with all codec and native
   dependencies verified, record source, patch, wheel, compiler and
   dependency hashes, run upstream regression and codec tests, and
   separately test project workflows on each intended platform. Preserve
   version/provenance and do not suppress the audit. A lab-only rebuilt
   extension is not a releasable wheel. No custom backport is bundled here.
3. The ordinary base or documents-only install excludes both optional
   features and does not need Pillow; keep those features separated from
   matter processing until a separately approved secure environment exists.
   Do not treat a clean core audit as a clean full audit.
4. Alternative providers: making pdfplumber's raster support truly optional
   upstream may avoid Pillow for structured text/table extraction, but
   upstream packaging and imports must change; never install pdfplumber
   with --no-deps. A pdfminer.six-only replacement requires substantial
   table/geometry parity testing; PyMuPDF requires separate licence review
   for this proprietary project. Replacing Pillow's OCR image probe with a
   native image-metadata/decoding tool would need independent format,
   frame-count, corrupt-file and resource-limit tests and still would not
   remove the structured-PDF dependency. No speculative provider rewrite.

### Original exit criteria

A released or otherwise formally approved remediation, reproducible dependency
resolution, unchanged audit with no vulnerability findings for all supported
profiles, installed-wheel tests, synthetic OCR (PNG/JPEG/TIFF/PDF) and
structured-PDF (table, rotated/cropped, encrypted, scan and budget) tests,
upstream regression tests, and native OS package review. Keep the full
audit/release blocked until these conditions are met. PR #59 is logically
independent but must not bypass the repository security gate.

### Follow-up: audit toolchain and additional findings

[PR #60 CI run 51400873818](https://github.com/tarunag10/ew-conveyancing-legal/actions/runs/51400873818)
confirmed that the 3.10 audit reported 90 entries (44 FileLock 4.1.0,
43 Pillow 12.3.0, three Setuptools 79.0.1 entries including a duplicate);
3.11 reported four entries (Pillow 13.0.0 and three Setuptools entries);
3.12 reported the single unreleased Pillow CVE. These are scanner reports,
not necessarily unique independently validated CVEs. PyPI metadata and the
advisory ranges were rechecked on 23 December 2026.

- FileLock is only introduced by pip-audit via CacheControl[filecache].
  All reported FileLock fixes are in 4.2.1, 4.2.12 or 4.3.0; these releases
  require Python 3.11+. PyPI's 4.7.0 has no reported findings at review.
  Do not install an old FileLock on Python 3.10 to run the auditor.
- Setuptools 79.0.1 is a runner/bootstrap dependency, not the project's
  isolated build backend resolution. PYSEC-2026-3447 is fixed in 83.0.0,
  GHSA-xmj3-9gf7-h52w in 84.1.0. Both 84.1.0 and latest 84.2.1 support
  Python 3.10+. Require >=84.1.0 for isolated builds and development,
  upgrade the CI bootstrap, and check actual installed versions.
- All additional Pillow 12.3.0 advisories list 13.0.0 as fixed; it requires
  Python 3.11+. CVE-2026-137940 remains listed on 13.0.0, latest on PyPI.
  No safe public release exists for the full optional workflow. On Python 3.11+ the explicit package metadata floor is Pillow 13.0.0 and pdfplumber 0.11.11 to prevent downgrading to the already identified older advisory range. On Python 3.10 retain the current resolved minimum Pillow 12.3.0 and pdfplumber 0.11.10 pending a compatibility decision. Both are still blocked; these floors do not represent a secure version.
- Separate the scanner from the target: install requirements/audit.txt
  using Python 3.11+ in its own virtual environment, build the deployment
  profile in a separate target virtual environment with its actual Python
  version, and run tools/audit_environment.py. The tool audits its own
  installed packages and all metadata paths of the target using
  pip-audit --path with JSON reconciliation against the complete installed inventory; it rejects every unexpected skip, missing or mismatched version, and runs strict audit of the scanner itself. It runs pip check in both environments. The target uses explicit completeness validation because pip-audit --strict also rejects the expected local editable-project exclusion.
  There is no CVE exclusion, skipped dependency or green full audit
  while a supported profile reports a vulnerability. Only the local,
  editable project itself is excluded from registry vulnerability lookup.
- The former dev extra no longer installs pip-audit. It is a separate
  toolchain by design. Installing the scanner on 3.10 is unsupported.
  The source build uses patched Setuptools independently of the scanner.

Sources: [FileLock 4.7.0 metadata](https://pypi.org/pypi/filelock/4.7.0/json),
[representative FileLock advisory](https://github.com/advisories/GHSA-2g95-wg33-c5x2),
[Setuptools 84.2.1 metadata](https://pypi.org/pypi/setuptools/84.2.1/json),
[PYSEC-2026-3447](https://osv.dev/vulnerability/PYSEC-2026-3447),
[GHSA-xmj3-9gf7-h52w](https://github.com/advisories/GHSA-xmj3-9gf7-h52w),
[pip-audit usage](https://github.com/pypa/pip-audit).
