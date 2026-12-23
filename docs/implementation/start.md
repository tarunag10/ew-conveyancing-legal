# Builder operating instructions

Start in the repository root. The [implementation plan](../IMPLEMENTATION_PLAN.md) is the index. The [queue](queue.md) controls dependency order, the detailed specifications define behaviour and the existing 16 technical tickets supply regression detail. The [progress log](../IMPLEMENTATION_PROGRESS.md) contains historical results. Earlier ticket 01 is distinct from A1. A previous green result is evidence to rerun, not a reason to overwrite existing work.

## First 30 minutes

1. Read AGENTS.md, SKILL.md, core/OPERATING_STANDARD.md, core/EVIDENCE_AND_RISK.md and knowledge/workflows/ROUTER.md. Check the requested branch contains this plan. Record HEAD, worktree status and the exact Python interpreter. Preserve unrelated work. If the plan branch has no runtime patches, never assume a local developer copy is available.
2. Run the following with Python 3.12 in a fresh approved environment. Check the current pyproject.toml and workflows before installing extras. Use verified dependency versions and fictional documents only. Do not run unknown documents through an environment with unresolved provider advisories.

~~~sh
git status --short --branch
git rev-parse HEAD
python --version
python docs/implementation/check_plan.py
python docs/implementation/check_plan.py --ticket A1
python tools/check_release_docs.py
PYTHONPATH=src python -m conveyancing_skill.cli validate
PYTHONPATH=src python -m conveyancing_skill.workbench validate
PYTHONPATH=src python -m conveyancing_skill.agent_team validate
~~~

3. For A1 compare the current upstream base, each open PR and developer changes in isolated worktrees. Use only refs actually available. If an earlier PR merged, identify its merge or squash commit and test the current equivalent. Record branch, SHA, operating system, versions, inputs, failures and skips in the progress log. Keep the first change to observation and reproducibility. Do not silently merge PRs. Record inaccessible items as gaps. If previous local fixes are absent, use the named failure cases in A3–A5 to reproduce them independently.
4. Start the next eligible item only when its prerequisites have evidence. Use one ticket or named sub-batch per change. When blocked, record the exact unmet prerequisite and proceed to a genuinely independent eligible item. A later phase may proceed on synthetic fixtures while an unrelated release gate is blocked. No deployment follows from the plan.

## Phase map

| Phase | Scope | Tickets | Detailed specification |
|---|---|---|---|
| 01 | Baseline, dependencies, integrity and portability | A1–A5 | [Existing phase A](../IMPLEMENTATION_PLAN.md) |
| 02 | Evidence, diary, scope, finance and replay | B1–B6 | [Workflow](workflows.md) and [storage](platform.md) |
| 03 | Residential and specialist transactions | R1–R3 | [Route packs](workflows.md) |
| 04 | Commercial property, leases and tax | C4–C6 | [Route packs](workflows.md) |
| 05 | English and Welsh occupation | T1–T2 | [Form sources](forms.md) |
| 06 | Forms and precedents | F1–F2 | [Forms](forms.md) and [450 specifications](precedents.md) |
| 07 | Drafting and Word generation | G1–G2 | [Authoring contract](drafting.md) |
| 08 | Fictional data and regression suite | E1–E2 | [150 scenarios](matters.md) and [evaluation](evaluation.md) |
| 09 | Optional API and local web application | W1–W3 | [Platform](platform.md) |
| 10 | Windows and macOS packages | W4 | [Desktop](platform.md) |
| 11 | Monitored events and optional AI | J1–J2 | [Event table](workflows.md) |
| 12 | Source maintenance, independent grading and Lean | C1–C3 | [Verification](evaluation.md) |
| 13 | Firm deployment, distribution and integrations | D1–D3 | [Platform](platform.md) |
| 14 | Supervised pilot and commercial readiness | D4 | [Acceptance](../IMPLEMENTATION_PLAN.md) |

The earliest standalone demo follows A1, A3, B1, B2, B3, B4, B5, B6, E1, E2, W1 and W2. Run the full public evaluation suite and document outstanding specialist coverage before beginning the standalone application. Mark every unfinished operation unavailable with a reason. Never use a hardcoded favourable demonstration result. Keep a separate release checklist for every channel.

### Selecting a ticket without guessing

Run `python docs/implementation/check_plan.py --done` with no IDs for a new project. After A1 and A3 have recorded evidence, `python docs/implementation/check_plan.py --done A1 A3` lists the eligible work including B1. To inspect B1 while checking its prerequisites run `python docs/implementation/check_plan.py --ticket B1 --done A1 A3`. Passing only --ticket previews any ticket. The tool cannot infer work from commit messages, inspect approval evidence or change the tracker. Never list partial, skipped or blocked work as done.

### First coding slice after A1

When A2 needs an external package, choose A3 if eligible. Begin with a synthetic, audited matter and no user documents. Read tests/test_workbench.py and inspect both the read and write paths. Write a test that initializes a matter, changes roles on disk without touching the audit and attempts review to a new path. Assert a nonzero CLI result, no output and unchanged evidence. Also require audit to return a failing process status. Control case reads an untouched file. Verify interrupted writes still recover correctly under the same lock. Commit this behaviour separately from private export publication. If the current checkout already passes, cite the existing regression by name and move to the next missing A3 condition.

## Work packet for every change

- **Select.** Use python docs/implementation/check_plan.py --ticket ID to print the prerequisites, start paths, first test and gate. Read those files, the relevant specification, current callers, adjacent tests and matching example. Search for existing equivalents before adding modules. Never delete a public API to simplify a new path.
- **Slice.** If a row covers multiple screens, documents or families, take the lowest remaining ID within the indicated batch. Work on one service boundary, one route, one screen with its real API, up to five related precedents or one complete fixture packet. List remaining IDs in the progress log. A sub-batch cannot close the parent.
- **Demonstrate.** Add one positive, one adverse and one altered-input test. Confirm the adverse case fails for the expected reason before fixing. For documentation and inventory changes use consistency checks instead. For a new interface write the expected input, output and failure contract first.
- **Implement.** Keep domain decisions in the shared engine. Add schema, migration and rollback tests before changing persistent data. Additive fields are optional for legacy readers. Absent evidence cannot imply an affirmative answer. Preserve every source and professional decision. Avoid broad refactors and extra dependencies.
- **Verify.** Run the selected stem, all new tests, the full supported suite and appropriate specialised checks. Rerun direct CLI and a second consumer where they exist. Compare bytes or parsed fields, not screenshots alone. Never reduce assertions, silently skip unsupported platforms or treat a green mock as a live test.
- **Handoff.** Append a dated record below the historical table in docs/IMPLEMENTATION_PROGRESS.md. Include exact paths, evidence and the next eligible task. Record actual status, not a planned result. Keep reviewer acceptance distinct from automated verification.

~~~text
Ticket and sub-batch | status | owner | UTC date | base and tested SHA
Prerequisites and evidence | changed paths | API or schema impact
Reproduction and prior result | fixture IDs | expected and actual delta
Commands | environment | pass/fail/skip by reason | unexecuted checks
Professional questions | source dates | rights | residual risks
Rollback and restore evidence | reviewer decision | remaining IDs | next task
~~~

### Commands after implementation

~~~sh
python docs/implementation/check_plan.py
python tools/check_release_docs.py
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python -m conveyancing_skill.cli validate
PYTHONPATH=src python -m conveyancing_skill.agent_team validate
python -m unittest discover -s formal-bridge/tests -v
python formal-bridge/leanconvey_bridge.py inventory
git diff --check
~~~

Use REQUIRE_STRUCTURED_PDF=1 in a prepared provider environment. Follow the actual CI matrix for Ruff, mypy, wheel installation, audit and original-form tests. W1 must add API schema and consumer contract checks. W2 must add locked npm ci, typecheck, unit, accessibility, build and Playwright commands to apps/web and its CI. W4 must add native packaging and install/uninstall smoke jobs. D1 must exercise an isolated PostgreSQL service. Until a command exists, record it as pending. Do not report a planned command as run.

## Escalation rules

Keep unknown legal choices open with the precise question and evidence needed. Resolve legal content only from applicable current authority and recorded review. No inferred external authority, unattended filings, live funds, client communication, publication, private plugin replacement or change of licence. Use approved synthetic data exclusively in public materials. Maintain rollback for each change. Stop the affected path on rights issues, irreconcilable data, missing source evidence, audit disagreement or an unreviewed destructive migration. An unrelated route may continue under its own tested contract.

### Reusable prompt

> Read AGENTS.md, docs/IMPLEMENTATION_PLAN.md and docs/implementation/start.md. Run the plan checker and inspect docs/IMPLEMENTATION_PROGRESS.md. Choose the first eligible unfinished queue item unless I identify one. State the ticket, smallest testable slice and exclusions. Read its specification and callers, reproduce the failing case, implement, test and record results. Preserve unresolved matters and external action boundaries. Do not invent legal content, approvals, skipped test outcomes, package versions or credentials. Return changed paths, evidence, limitations, rollback and the next eligible slice. End at a reviewable change.
