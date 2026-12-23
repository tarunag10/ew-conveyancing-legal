# Dependency security review: CVE-2026-137940

**Status on 23 December 2026: BLOCKED for release, unpatched public dependency.**
The changes accompanying this note are containment and audit-coverage changes,
not a fix for the vulnerable dependency. Do not use the affected optional
document-processing environments for untrusted live matter files until a
verified remediation is available and the full audit is clean. Synthetic
fixtures only for interim testing. Never waive the audit or rename a locally
patched build to an unreleased version to obtain a green check.

## Evidence and dependency paths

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
- Keep the ordinary 3.12 audit check name. Audit all configured extras plus
  test-only ReportLab, separately check 3.10/3.11, and gate release packaging
  on an unmodified pip-audit invocation. The extra audit checks must become
  required checks; ensure there is no merge override.

## Remediation decision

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

## Exit criteria

A released or otherwise formally approved remediation, reproducible dependency
resolution, unchanged audit with no vulnerability findings for all supported
profiles, installed-wheel tests, synthetic OCR (PNG/JPEG/TIFF/PDF) and
structured-PDF (table, rotated/cropped, encrypted, scan and budget) tests,
upstream regression tests, and native OS package review. Keep the full
audit/release blocked until these conditions are met. PR #59 is logically
independent but must not bypass the repository security gate.
