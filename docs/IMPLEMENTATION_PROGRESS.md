# Implementation progress

Plan: [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md)

| Ticket | Status | Evidence |
|---|---|---|
| 01 Lender decisions and evidence resolution | Complete | `matter_rules.evaluate_requirements` now resolves source and written decision references against registered documents, validates canonical decision/review dates, exact requirement/lender/title coverage, detects duplicate IDs and superseded offers, and keeps conditional acceptance open until linked requirements are verified. Nonblocking administrative items do not increase the open count. CLI review and JSON handoff preserve the waiver blocker. `TMPDIR=/private/tmp env PYTHONPATH=src python3.12 -m unittest discover -s tests -p test_workbench.py -v`: 63 passed. Full suite: 457 discovered, 47 skipped, 4 errors and 1 failure due missing optional `python-docx` (`docx`) in the environment; no ticket-01 failures. Code commit: `61970aa` (pushed to `main`). |

Do not mark a ticket complete until its acceptance tests pass and the end-to-end path is verified. Record the commit and exact validation results here.

## 23 December 2026 | Workbench implementation in progress

Commit `e6f1d55` builds on `32ecce6` (combined robustness review branch). Keep the outstanding dependency audit and release checks open. This checkpoint does not close a plan ticket.

| Ticket | Implemented and exercised | Remaining work |
|---|---|---|
| B1 | Explicit document revisions, observation hashes, archived reviews and transitive reopening of conditions | Extend dependencies to diaries, replies and generated outputs. Test broader migrations. |
| B2 | Exact lender decision scope and independent verification of linked conditions | Separate contract and facility evidence throughout lifecycle views. Replay LN01 and AU06. |
| B5 | Optional expected and actual payment lines by party and facility, stale funding sources and report discrepancies | Extend to remortgage and shared engine workflows and reconcile across those views. |
| E1 | [DEMO-014](../examples/matters/DEMO-014/README.md) with replacement, audit, funding and offline report checks | Finish the staged and shared-facility fixtures, blinded runner and oracle validation. |

Local Python 3.12 with structured PDF checks enabled and cached dependencies on PYTHONPATH. The main suite (`python3.12 -m unittest discover -s tests -v`) ran 593 tests, 588 passed and five official Word checks skipped without HMLR_WORD_SOURCE_DIR. The formal bridge (`python3.12 -m unittest discover -s formal-bridge/tests -v`) ran 12 tests, 11 passed and one skipped without Lake. All 41 new tests passed. The documented CLI replay produced the local dashboard. The plan checker, release documentation checker, CLI, workbench and agent validators and bridge inventory exited successfully. These checks do not establish legal correctness. Ruff, mypy, live dependency audits and Lean proofs were not run in this checkpoint.

## 23 December 2026 | Dependency replacement and public evaluation runner

PRs #60, #62, #59 and #63 merged. The replacement extraction stack passed Python 3.10, 3.11 and 3.12 target audits and the separate scanner checks. Rebuild older environments before use. See [dependency migration](DEPENDENCY_SECURITY.md).

The [evaluation runner](MATTER_EVALUATIONS.md) implements the public text portion of E1 and E2 before W1. It covers all 150 IDs, 450 authored extracts, 750 trials, 15 stage labels, 11 families, 447 expected holds and 303 limited-review controls. The scorer is tested with reference answers, deliberate mutations and mock failures. Human and model performance remain unmeasured. AU06 and LN01 include real checker tests. DEMO-014 covers selected steps 2–8. Complete the missing deed and final-register checks, specialist profiles and mixed-format fixtures before closing E1/E2.

On Python 3.12 with REQUIRE_STRUCTURED_PDF=1 and Pillow, pdfplumber and ReportLab absent, the main suite ran 615 tests with 610 passing and five skipped for missing official Word originals. The formal bridge ran 12 with 11 passing and one skipped for missing Lake. All 18 evaluation test methods passed. The legacy 44-case mock benchmark ran 264 trials and rejected the blanket-blocking mock. No provider was contacted.

## 23 December 2026 | B3 transaction diary

The [diary protocol](TRANSACTION_DIARY.md) covers the shared calendar adapter, receipt and certificate comparison, tax, charge filing, lender notice, contract dates, offer expiry, operative service, registration and requisitions. Explicit evidence links allow selective invalidation when documents change. Reusable projections recompute changed rows. CLI reads start from the audited snapshot.

Migration changes unlabelled holiday arrays to illustrations only. Missing coverage or receipt yields an unresolved row. Check the winter example, live rule and calendar before use. The calculator cannot independently confirm the completeness of a supplied calendar, an external grant or the meaning of a service clause. No automatic filing, external reminders or contract interpretation.

Python 3.12 with structured PDF enabled ran 631 tests, 626 passed and five official Word checks were unavailable. The formal bridge ran 12, 11 passed and one skipped without Lake. All 15 focused diary tests passed, along with plan, release, workbench, CLI, agent and offline benchmark checks. Further work includes specialised contractual calendars and independently reviewed live transaction examples. B4 is the next implementation slice.

## 23 December 2026 | B4 enquiry reconciliation

The [enquiry register](ENQUIRY_REGISTER.md) now imports fresh initial enquiry trackers, proposes internal questions from review issues and records separate draft approval, dispatch, replies, referral, lender decision and practitioner determination events. Explicit source revision links control reopening. Stage-specific blocker lists are confined to recorded enquiries. Free-text detection is heuristic. A practitioner must map unstructured replies, judge legal sufficiency and verify authority.

Python 3.12 with structured PDF enabled ran 656 tests, 651 passed and five official Word cases skipped. The formal bridge ran 12, 11 passed and one skipped without Lake. All 25 new tests passed, including the four tracker profiles and the fictional access correction replay. The example dashboard and six-event audit were reproduced. Plan, release, CLI, workbench, agent and evaluation self-checks passed. B6 remains open for a full 15-stage replay and independent reviews.

## 23 December 2026 | B6 transaction replay

The [workbench](MATTER_WORKBENCH.md#transaction-replay-and-private-offline-report) now projects all 15 workflow stages to JSON and static HTML. The DEMO-014 regression runs the ten financed-purchase checkpoints with structured observations, revised evidence, title-specific comparisons and outstanding closure work. Local verification used Python 3.12 unittest discovery across tests (661 discovered, 5 optional Word skips) and formal-bridge/tests (12 discovered, 1 optional Lean skip). The 150-brief grader self-test ran 750 synthetic trials without model calls. Profile checks exercise ordering and read-only behaviour. They do not validate every transaction route or confer legal approval.

## 23 December 2026 | R1 residential workbench

Base main 96860e51be0bf86e1fe0ba62ff7a8faa9e9803ce (B6, PR 67). Local base 27ffbe2, clean, matching tree. B6 replay 10 tests and seller workflow 8 tests passed. The first residential integration test failed because the module was absent. [R1 guide and demonstrations](RESIDENTIAL_WORKBENCH.md) cover RP01–RP25. See src/conveyancing_skill/residential*.py, transaction.py, workbench.py, matter_store.py, matter_rules.py and matter_outputs.py. The optional residential array in schemas/workbench-matter.schema.json preserves legacy files without migration. Keep the full pre-change matter and audit together for rollback. Do not edit a logged file by hand.

Python 3.12.13 on macOS with REQUIRE_STRUCTURED_PDF=1. Unit discovery in tests ran 690 tests with five official Word source skips. The 29 new residential tests include 128 clean and adverse combinations over 64 role and route pairs. Formal bridge discovery ran 12 with one built Lean executable skip. CLI, workbench, team, release and plan checks passed. The matter_evals.py check ran 750 grader self-tests over 150 briefs without a live model. See the R1 pull request for tested commit and Linux CI. No publisher forms or new legal authorities introduced. Professional acceptance and broader end-to-end fixture coverage remain separate. Each scenario field tracks one current observation. Additional interests require separate review. Next queue item R2 covers LH01–LH15.

R1 follow-up after PR 68 (fd0c316). Reproduced missing internal enquiry candidates and stale review propagation failures for RP05 and RP24 before correcting the projection order and sharing active cross-check dependencies. Added two regression tests including an unrelated-stage control. Python 3.12.13 rerun of the commands above discovered 692 tests with five Word skips and 12 bridge tests with one Lean skip. All 31 focused residential tests passed.

## 23 December 2026 | R2, R3, C4, C5, C6, T1, T2, F1, F2 and G1

Base 7de2f750f32232065265409a287cbe0079bd8267, clean local equivalent 7cbb941. See [scenario commands and scope](CASE_CHECKS.md), [commercial examples](COMMERCIAL_REVIEW.md) and [form delivery](FORM_DELIVERY.md). New case_checks.py binds structured comparisons to the existing workbench, matter validation, enquiry candidates and 15-stage projection. The optional case_checks property preserves prior files. For rollback preserve the whole matter and audit with the matching application version. Use a pre-change pair for older clients. No external action, source approval or legal decision was automated.

Python 3.12.13 on macOS with REQUIRE_STRUCTURED_PDF=1. Unittest discovery ran 715 tests with five skips requiring official Word originals, plus 12 formal bridge tests with one skip requiring a built Lean executable. The CLI exercised 252 clean/adverse examples for 125 scenario briefs and a tax illustration. Release docs, implementation plan, agent team, CLI and workbench validation passed. The separate 150-brief grader self-test ran 750 synthetic trials without live model calls.

R2 covers LHD intake and LH01–15. R3, T1 and T2 add 65 comparisons. C4 and C5 add 45 comparisons. C6 supports limited dated illustrations and routes other cases to review. F1 indexes 108 codes without inferring edition rights. F2 assigns all 450 requested IDs, including 18 review sheets and 432 manual routes pending G2. G1 adds paired publication checks and render manifests for the nine existing Word mappings. Professional acceptance, original-file rendering and permission checks remain outstanding. Do not count these as approved or production-ready outputs.

## 23 December 2026 | G2 working library, E2 replay and W1–W2 preview

Base f8516cfbedc5154d5b4bb5a57e3153aaa63c684f, matching clean local tree at 8bd8678. See [the installation and test guide](PRECEDENT_WORKSPACE.md). templates/library and precedents.py cover 90 batches of five with 150 letter passages, 187 review texts, 87 deed intakes and 26 notice intakes. No entry is independently approved. The CLI can create a new Word review copy plus a private evidence log. Existing masters remain unchanged. Full instrument drafting, clause approvals, edition verification and visual inspection remain separate.

Python 3.12.13 on macOS, REQUIRE_STRUCTURED_PDF=1. Main discovery ran 725 tests with five official Word skips and one Linux browser skip. Bridge discovery ran 12 with one missing Lean executable. tools/replay_library.py exercised 450 structured comparisons. tools/matter_evals.py check ran 750 grader trials. No live model calls. Release docs, plan and structural validators passed. Workspace tests exercised the service directly because the local workspace denied loopback binding. The single-user prototype in workspace.py and templates/workspace uses the existing file store. Remaining work includes the full W1 API and access model, typed browser client, full browser journeys, further screen coverage, protected storage and deployment acceptance. Retain the original private directory and matching source version for rollback.
