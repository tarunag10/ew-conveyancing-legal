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
