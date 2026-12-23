# EW Conveyancing Legal | Implementation plan

## Standalone product expansion and builder entry point

**Start with [the builder instructions](implementation/start.md), then [the ordered queue](implementation/queue.md).** Run `python docs/implementation/check_plan.py --ticket A1` from the repository root. Check [recorded progress](IMPLEMENTATION_PROGRESS.md) before deciding what remains. The checker verifies planning structure only. It does not certify a product, document or legal rule.

The 14 product phases expand the A–D delivery commitments and preserve technical tickets 01–16. Use the queue for dependencies and the earlier sections for regression detail. The four intended channels share one engine. A licensed practitioner should ultimately be able to work offline without an AI plugin. The development target is a complete, supervised transaction from instructions through registration and closure, with independent routes for England and Wales.

| Open when working on | Specification | Scope |
|---|---|---|
| Sequence and handoff | [Builder](implementation/start.md) and [queue](implementation/queue.md) | 38 tickets with dependencies, start paths, tests and exit checks |
| Software | [Standalone architecture](implementation/platform.md) | API, data contract, 25 screens, desktop, storage, roles and firm deployment |
| Transactions | [Workflows](implementation/workflows.md) | 15 stages, residential, commercial, leasing, occupation, specialist and event routes |
| Forms | [Forms centre](implementation/forms.md) | Reconcile 100 catalogue codes and 17 work packages, with source and edition controls |
| Documents | [Drafting](implementation/drafting.md) and [precedents](implementation/precedents.md) | 450 named use cases in 13 categories, clause logic and five starter bundles |
| Examples | [Fictional matters](implementation/matters.md) | 150 scenarios across 11 families with a [750-trial public benchmark](MATTER_EVALUATIONS.md) |
| Assurance | [Tests and evaluations](implementation/evaluation.md) | Worked examples, negative controls, independent grading, Lean checks and release evidence |

The 450 proposed outputs include overlapping variants, letters, worksheets and reports. The 150 public scenarios currently use short, fictional evidence extracts. Full matter histories and independent legal review remain outstanding. Complete E1 and E2 before starting the standalone application (W1).

## Delivery plan for 23 December 2026

Continue synthetic testing. The review snapshot below predates the merges of PRs 59, 60, 62 and 63. See [current progress](IMPLEMENTATION_PROGRESS.md) and [dependency migration](DEPENDENCY_SECURITY.md) before reproducing old issues. A pilot decision applies only to the tested configuration, jurisdiction and workflow.

The original 16 tickets below remain the technical backlog. This section sets their order, adds work from the December review and supersedes earlier status and sequencing notes. Proposed owners are roles. Dates for delivery depend on access to authorised templates, compatible packages and practitioner review.

### Evidence at handover

| Evidence | Result | Consequence |
|---|---|---|
| [Public source 5570947](https://github.com/tarunag10/ew-conveyancing-legal/tree/5570947171a54f1976bdb4ccf5661af4afb58e16) | 39 profiles, 15 stages, 100 form entries, 84 source records, 67 rules and 117 lender entries | Inventory only. Track tested and professionally reviewed coverage separately. |
| [Shared facility PR 59](https://github.com/tarunag10/ew-conveyancing-legal/pull/59) and [document processing PR 60](https://github.com/tarunag10/ew-conveyancing-legal/pull/60) | Open at review, heads 8161d3d8 and e2bdbe7d | Assess each independently and repeat the combined run on any new head. |
| Local combined prototype including unpublished fixes | macOS Python 3.12 ran 552 tests, 547 passed and five official Word tests skipped. Baseline main ran 506 with two errors and 28 skips. | Reproduce on a clean checkout before crediting fixes to main. This planning change contains no runtime changes. |
| [Dependency audit](https://github.com/tarunag10/ew-conveyancing-legal/actions/runs/51403082831) | 43 advisory entries on Python 3.10, one each on 3.11 and 3.12 | Recheck the exact installed distributions. An isolated worker alone cannot clear the release gate. |
| Agent and formal checks | The non-answering mock failed all 264 trials as expected. Eleven bridge tests passed, one skipped. Seven rule candidates await review, 56 rules remain unmapped and four are newly unmapped. | No live accuracy score or new proof certification. |
| Distribution comparison | Public source 0.6.10 and separately installed plugin 0.6.12 differed by ten Python modules in the combined comparison. | Compare features and file hashes for each channel. Version ordering alone cannot establish parity. |

### Phase A. Reproduce and secure the release candidate

**Owners:** release engineer, application maintainer and supervising conveyancer. Run A1 first. A2 through A5 can then proceed independently. Related tickets 01–05, 10 and 15.

| ID | Work | Acceptance evidence |
|---|---|---|
| A1 | Freeze the base and both PR heads. Recover the local fixes separately from each PR. Compare old local edits when available. Build an inventory by channel covering source, wheel, release archive and installed plugin. | List commit IDs, intended differences, supported Python versions, missing modules and exact test commands. Run main, each PR and the combined candidate in isolation. Keep historical checkouts intact. |
| A2 | Preserve the removal of [Pillow GHSA-rr9w-vmjp-9cg9](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) from supported environments. Audit the native OCR tools separately and test all supported Python versions. | Clean scanner and target audits, complete dependency inventory and successful extraction and refusal tests on each supported combination. If a combination cannot pass, keep it blocked. Document any support change in metadata, CI and release notes before shipping. |
| A3 | Review the local integrity changes in matter_store, workbench and matter_outputs. Require audit validation under lock, private publication without overwriting and safe CSV text. Check all other export paths. | Missing or altered history blocks reports. Audit exits nonzero. Existing files and symlinks remain untouched. Concurrent writers cannot both commit a revision. Recover interrupted saves and restore a backup in a new private directory. |
| A4 | Run macOS and Linux enquiry tests and the five Word cases using approved originals in private CI. Validate lender directory structure and reconcile manifest differences. | Exercise the 23 previously skipped enquiry cases on macOS. Retain alias-refusal tests. Record form edition, hash, rendering comparison and failed-publication retry. A missing directory or unknown template cannot produce a successful validation. |
| A5 | Review building society execution and discharge findings in both CLIs. Check [PG8](https://www.gov.uk/government/publications/execution-of-deeds/practice-guide-8-execution-of-deeds) and [PG31](https://www.gov.uk/government/publications/discharge-of-charges-pg31/practice-guide-31-discharges-of-charges). Revisit overdue SDLT joint purchaser, Schedule 4ZA, Schedule 9A, residence, refund and rate snapshot items. | Test 31 December 2026 and 1 January 2027, invalid dates, an earlier application, DS1, DS3 and a general deed. Preserve execution and application dates and evidence locators. Record current authority, commencement, reviewer and unresolved questions for each tax change. |

**Exit:** release engineering records pass, fail or unsupported for every route. Synthetic development may continue while a route is blocked. No release may rely on a missing, skipped or waived critical check.

### Phase B. Connect evidence, deadlines and transaction decisions

**Owners:** matter engine and workflow maintainers. Depends on the revision model in A3. Related tickets 01–04 and 06–09.

1. **B1. Evidence and approvals.** Store document ID, revision digest, page or clause, affected title, parties, condition, reviewer, decision and time. On amendment, reopen dependent decisions and downstream drafts only. Preserve old decisions and require review of ambiguous legacy links. Test a replacement offer, corrected title and withdrawn reply.
2. **B2. Multi-title lending.** Extend the synthetic two-contract test into a workbench fixture. Track independent contract dates, title security, lender instructions, notices, waivers, undertakings and facility-wide approvals. Reject duplicate evidence IDs and mismatched title sets. A request cannot change a deadline. Permission to review funding cannot release funds.
3. **B3. Deadlines.** Consolidate search priority, mortgage expiry, contractual completion, notice, tax and registration dates. Store triggering evidence, applicable rule, jurisdiction, calendar version, counting convention and owner. Test amended dates, missing triggers, holidays and conflicting sources. Compare CLI, dashboard and report dates. Escalate uncertainty without inventing a deadline.
4. **B4. Lender and enquiry reconciliation.** Match the exact entity, product, representation and offer revision. Separate standing instructions from matter-specific decisions. Link each reply to the outstanding question and identify omissions or contradictions. An incomplete reply stays open. A superseded waiver cannot discharge a revised condition.
5. **B5. Completion accounting.** Reconcile purchase figures, lender advance, deposits, apportionments, tax, fees, redemption and shortfall using decimal amounts. Compare independently sourced statements. Test one penny differences, duplicate payments, retained funds and changed redemption dates. Unresolved differences remain visible and block readiness.
6. **B6. Transaction dashboard.** Generate a shared view of all applicable stages, outstanding actions, owners, due dates, sources and decisions. Keep the same issue IDs in JSON, HTML, CSV and drafts. Show supporting evidence and the reason for each blocker. Test keyboard use, print, text labels and recipient-specific redaction.

**Exit exercise:** replay one fictional financed purchase from intake to registration with two titles, a missing filed deed, revised offer and corrected register. Check each stage before and after the change. Require zero cross-title clearances, zero approvals surviving a material change to their evidence, and no duplicate tasks on replay.

### Phase C. Demonstrate coverage and legal reliability

**Owners:** legal research lead, evaluation maintainer and formal verification maintainer. Depends on the B6 replay for end-to-end scoring. Related tickets 07 and 10–14.

- **C1. Jurisdiction and change control.** Record one normal and one material exception per profile, with each stage exercised. Include Welsh LTT, English SDLT and uncertain or mixed extent. A changed source must identify affected rules, forms, tests and open tasks. Require a recorded practitioner decision before updating a baseline.
- **C2. Independent evaluations.** Preserve the 44-case reference suite and hold out new positive and adverse examples. Compare single and supervised runs on identical inputs. Record model version, cost, latency, unsupported citations, missed blockers and unnecessary refusals. Require zero false clearances on critical fixtures and successful positive controls. Keep paid runs separate from offline CI and obtain independent practitioner grading.
- **C3. Formal assurance.** Triage the four new unmapped rules first. For each proposed invariant record assumptions, exclusions, legal owner and counterexample. Build Lean, check axioms, exercise the real binary and compare against the Python oracle. Any unexplained disagreement blocks that assurance claim.

**Exit:** publish an internal coverage matrix by profile, jurisdiction, platform and evidence type. Report numerators, denominators and exclusions. Mark unsupported combinations explicitly.

### Phase D. Approve a limited pilot and integrations

**Owners:** supervising conveyancer, information security lead and integration maintainer. Depends on A, B and C for the pilot scope. Related tickets 15–16.

- **D1. Storage and recovery.** Define role-based access, encryption and key custody, retention, legal holds, backups, recovery objectives and incident handling. Exercise access denial, revocation, restoration and audit reconciliation with synthetic records. Keep private records outside source control.
- **D2. Distribution.** Install the exact candidate into clean environments. Verify hashes, licence exclusions, reference data and representative specialist commands. Run the same fixture on each advertised host. Keep the last tested package and a compatible data recovery path.
- **D3. LEAP feasibility.** Confirm authorised API access and permitted fields. Start with a read-only sandbox or an offline mapping preview. Test duplicate import, stale revision, missing permissions, redaction and reconciliation. Defer write-back, messaging, filing and funds actions to a separate approval.
- **D4. Pilot.** Obtain named approval for a defined matter type and platform. Compare against the existing practitioner process. Record time to locate evidence, corrections, missed risks, unnecessary enquiries and recovery outcomes. Stop on data loss, unauthorised disclosure, cross-matter evidence or false clearance. Preserve the audit, restore the last verified package and reconcile records before resuming.

### Delivery record

For every work item record the owner, dependencies, branch, commit, fixture, expected and actual outcome, skipped checks, reviewer, residual risk and rollback. Use **proposed**, **in progress**, **blocked**, **verified on candidate** and **accepted**. A successful test run establishes only the behaviour exercised. Keep legal approval and release approval separate.

## Earlier technical backlog and evidence

Audit baseline [01b4af3](https://github.com/tarunag10/ew-conveyancing-legal/tree/01b4af31880e4b78d265480f6eee7277cd2c27b8) · 13 December 2026 · source 0.6.10

## Product outcome

A supervised practitioner can open a matter, identify the work in scope, trace a finding to the exact document version, see unresolved decisions and deadlines, prepare drafts, reconcile completion, and verify the eventual outcome against evidence. Start with a financed registered purchase. Extend by profile only after demonstrating the route end to end. Keep the public toolkit offline by default. No approval, exchange, undertaking, filing, external communication or funds release by the toolkit. Keep confidential material and model traces outside the checkout.

## What was checked

The checkout contains 516 tracked files. This is a risk-based code and test review across workflows, evidence, calculations, document handling, agent grading, formal verification, monitoring and distribution. It does not certify every line, source, legal proposition or third-party form. No live provider benchmark, real matter, publisher refresh or independent practitioner grading was performed.

- Release documentation checker passed. The validator reports 39 profiles, 15 stages, 100 forms, 83 sources and 63 rules. The merged index selects 81 for monitoring. Selection does not establish successful retrieval.
- The agent dataset has 44 cases. By scope there are 15 lending, 7 completion, 6 registration, 5 title, 4 tax, 3 ingestion, 2 enquiries, 1 research and 1 full. Only 1 is Welsh. There are 39 provisional/blocked outcomes and 5 reviewable drafts. Always blocking would match the outcome alone on 39/44 while failing the actual full rubric.
- Lean inventory reports 7 unreviewed candidates and 56 unmapped rules. Python bridge ran 12 tests with one skip. Lake was unavailable locally. No new proof build was verified. See [existing formal plan](LEANCONVEY_PLAN.md) for the foundation.
- Python 3.12 with optional document dependencies and reportlab ran 464 tests. 436 passed, 23 Linux-only revision tests and 5 official Word tests skipped. The default macOS temporary path caused two errors in test_additive_merge_and_conflict and test_published_log_preserves_basis_and_relationship. Both passed using TMPDIR=/private/tmp. Keep the original failures as portability evidence.
- [Previous CI](https://github.com/tarunag10/ew-conveyancing-legal/actions/runs/49047776829) passed its six jobs. It does not substitute for inspecting skips. Distinguish supported environments from an initial unsupported system Python 3.9 run.

## How to execute

Give the builder one numbered ticket per change. Follow the phase order above, reproduce before editing, inspect all callers and adjacent tests, reuse existing functions, then run the narrow tests and the completion checks below. Keep prior inputs readable. Where meaning is uncertain, load legacy records as requiring review and preserve originals. Use fictional data only. Record commit, commands, passed/failed/skipped counts, example output, remaining exclusions and rollback for each ticket. Revert code separately from matter data. Never rewrite audit history. Do not weaken tests, refresh baselines to hide drift, invent authority or mark professional review complete. If another branch has already implemented a ticket, demonstrate its acceptance tests and move on.

## P0 • Prevent misleading outputs

### 01 • Lender decisions and evidence resolution

In src/conveyancing_skill/matter_rules.py, evaluate_requirements returned zero open items and no issues for the following isolated input. This reproduces a helper result. Verify which public entry points accept it before claiming a workflow impact.

```json
{"requirements":[{"id":"A","status":"waived_by_lender","lender_written_approval_ref":"x","lender_decision_date":"bad","source_document_id":"X","source_locator":"x"}]}
```

Trace workbench.py, matter_store.py, matter_rules.py and engine.review_matter. Require a real date, nonblank and resolvable source and written decision, condition scope, correct lender, covered titles, reviewer and review time. Distinguish acceptance, conditional acceptance, waiver and reasoned inapplicability. A changed offer or expired condition reopens dependent items. Reject duplicate requirement IDs. Test the example, unresolved references, partial waiver across two titles, superseded offer, reviewed valid waiver and a nonblocking administrative item. Assert the same substantive outcome in CLI, workbench and export. Do not force identical labels across interfaces.

### 02 • Post-completion evidence and closure

matter_lifecycle.post_completion accepted a tax task with status registered and a single space as external_evidence_ref. It counted that row as done. Reproduce with matter_id x, jurisdiction England and post_completion.tax set to that pair. Define allowed evidence and terminal events per task. Separate submission, receipt, acceptance, payment, requisition reply, clearance, registration and final copy comparison. Track title, application reference, owner, deadline, evidence, reviewer and next chase. Resolve references before excluding rows from outstanding or overdue counts. Make lender reporting and discharge conditional on scope with recorded reasons. Test wrong title, blank ref, tax filing without payment, rejected application, extension, reopened requisition, residual ledger balance and valid no-lender closure. An accepted application cannot close a final-register task.

### 03 • Date inputs and calculation parity

engine.statutory_deadline('os1','2026-12-01',[]) yielded 2027-01-12 with a provisional warning. An empty list cannot demonstrate calendar coverage. Compare engine.py, matter_rules.days_before/days_after/deadlines, priority_search_dates.py and CLI. Preserve separate register search-from, receipt, certificate expiry, delivery cut-off, tax effective date, company charge creation and contractual triggers. Accept calendar region, window, source and verification date. An explicitly covered interval with zero holidays is valid. Incomplete coverage must leave the relied-on date unresolved. Preserve any requested illustration with conspicuous limits in every export. Test leap day, year boundary, substitute holidays, reversed window, interrupted service, conflicting certificate, zero offset and lender-specific counting. Compare both engines only for equivalent assumptions. Require current primary-source review before changing legal counting rules.

### 04 • Integrity of evidence through revisions

Follow pack_ingest → structured_document / extract / ocr → pack_assurance → matter_store → initial_enquiries and matter_outputs. Reuse document IDs, hashes and locators. Bind decisions to matter, version, page or clause, evidence excerpt and review. Record missing schedules, unreadable pages, conflicting values and plan-only evidence separately. Replacing a deed must invalidate dependent conclusions, enquiry answers, form fields and exports while preserving unrelated reviews. Test identical filenames with different bytes, duplicated pages, reordering, withdrawn instructions, cross-matter references and a corrected document. Recheck revision before publishing. Historical snapshots remain readable. A hash alone cannot authenticate a document.

### 05 • Supported storage and publication

Audit matter_store.py, form_outputs.py, handoff.py and all writers. Document read, create, update and export support separately for Linux, macOS and Windows. Add macOS CI with canonical test roots and explicit alias-refusal fixtures. Keep existing path protections. Where safe atomic publication is unavailable, refuse before any writes and provide a supported route. Test two writers on one revision, crash between journal and commit, failed output with existing file, retry, approved record amendment and audit mismatch. Verify no partial output or overwritten approval. Require equivalent durability and locking tests before enabling additional platforms. Document that local audit hashes cannot enforce identity or prevent wholesale replacement.
## P1 • Make the workflow demonstrable

### 06 • One complete purchase with a revision

Use knowledge/workflows/{profiles,stages}.json, ROUTER.md, engine.workflow, the workbench and existing templates. Add a fictional financed purchase example under examples/ with expected outputs at intake, investigation, pre-exchange, pre-completion and post-registration. Record actor, scope, evidence, blockers, next action and review at each stage. Demonstrate buyer plus lender, two titles, missing filed deed, conditional lender response, revised offer and corrected final register. Start blocked, reach a reviewable draft, reopen on amendment and resolve with fresh evidence. Replay with a fixed as-of date in tests. Require stable issue IDs across JSON, local HTML, CSV and draft letters. Never infer readiness from an empty issue list.

### 07 • Profile coverage and handoffs

Map each profile to applicable stages, required documents, conditional triggers, source IDs, specialist skills, test case and output. Generate a coverage report from the registry. Distinguish absent, manual, implemented, tested and professionally reviewed. Require every profile to have one evidenced normal route and one material exception. Every stage must be exercised somewhere. Do not manufacture 585 mandatory combinations. Test combinations for conflicting requirements, missing scope and duplicate requests.

| Delivery batch | Examples of consequential variations to test |
|---|---|
| Sale, purchase, remortgage, transfer | Chain dependency, seller redemption, gifted funds, occupier, trust, part plan, second charge and split representation |
| Leasehold, shared ownership, new build | Management replies, rent and service charge conflicts, certificate evidence, retention, warranty, plot plan and consent |
| Auction, bridging, company and overseas entity | Special conditions, compressed dates, security ranking, authority, drawdown conditions and separate registration evidence |
| Commercial and development | CPSE replies against schedules, occupational interests, VAT assumptions, assignment, surrender, planning conditions and rights |
| Unregistered, rural, probate and specialist | Missing root or devolution evidence, first registration, disputed access, agricultural occupation, equity release and independent advice |
| Wales across batches | Property location independent of party address, LTT routing, occupation contract, excluded England-only assumptions, mixed or uncertain extent |

Add handoff records for disputed rights or threatened proceedings to EW Litigation Legal and complex commercial covenants to Contract Intelligence. Include issue, source locators, deadline assumptions, decision owner and return criteria. Export only on instruction within approved storage. No automatic transfer. Test unavailable sibling plugin and conflicting returned advice.

### 08 • Findings, enquiries and documents

Connect title, searches, replies, offer and report through the existing issue register. For each finding track who is affected, factual basis, competing evidence, severity, proposed remedy, client choice, lender referral and remaining uncertainty. Distinguish requested, answered, checked, resolved and superseded. Test a partial reply, a material new search result and a withdrawn answer. Generate buyer report, seller schedule and lender referral from the same reviewed facts with recipient-specific redaction. Do not disclose internal or other-client notes.

For ap1*, hmlr_*, cpse_fill, gift_deeds, documents and form_outputs, maintain a per-edition support table with hash, authorised input, writable fields, unsupported controls and validation route. Use synthetic fixtures in public CI and authorised originals privately. Reopen outputs, compare changed fields and untouched parts, inspect rendered overflow, page breaks, tables, headers and execution blocks. Reject unknown revisions, protected or complex content outside supported operations and publish failures without marking fields populated. Add a read-only comparison and change schedule before considering native tracked changes in original drafts. Keep prescribed wording intact.

### 09 • Financial checks and client protection

Compare engine.completion, matter_rules.accounting, remortgage.py, sdlt.py and building_safety.py using shared examples. Specify sign conventions, rounding, currency, date and permitted precision. Test nonfinite and negative inputs by field, duplicate fees, deposit counted twice, delayed completion interest, retention, lender deductions, multiple redemptions and a one-penny difference. Test tax thresholds either side, joint purchasers, conflicting residence evidence, unsupported relief, England/Wales and rate changes by effective date. Preserve dated illustrations and escalation for unsupported facts. Keep arithmetic, cleared funds evidence, authority and actual bank verification distinct. Flag changed payment instructions for independent review without storing real account details. Assert funds release always false.

### 10 • Legal change control

Read source_watch.py, cli.py, tools/legal_source_review.py and .github/workflows/source-watch.yml together. The current cache can initialise to {} and the CLI advances fetched fingerprints before the issue step. Cache save runs even on failure. Simulate an issue API failure after a changed page, then an identical next scan. Ensure the alert survives by retaining pending observations until delivery or retaining the prior baseline for retry. Deduplicate retries by source and observation. Distinguish intentional bootstrap from lost cache. Record last successful comparison, non-comparable representation, access restriction, transient failure and exclusions. Test manual recovery, partial runs, cache eviction and a source removed from monitoring. Never bypass publisher restrictions.

Link rule → precise authority → jurisdiction → operative interval and transition → affected profile, form, calculation and tests. Start with deadlines, tax, title, lender and building safety. Record reviewer decisions in LEGAL_REVIEW_REGISTER.md with source revision and scope. Route affected open matters for reassessment without editing historical decisions. A successful fetch cannot renew legal approval. Keep monitoring coverage separate from substantive verification. Use current official sources and document unresolved access before changing legal content.

## P1 • Evaluation programme

### 11 • Baseline and counterexamples

Use knowledge/agents/evals/cases.json, agent_evals.py, agent_benchmark.py and docs/AGENT_EVALS.md. Preserve the 44 baseline IDs and existing semantics. Add a generated breakdown by scope, jurisdiction, profile, role, expected outcome, severity and evidence type. Tag unmapped cases explicitly. Introduce 12 paired scenarios first, each with one decisive change and a reviewer rationale.

| Pair | Controlled difference | Expected distinction |
|---|---|---|
| 1 | Redemption assertion vs linked discharge for correct charge | Outstanding vs evidence available for review |
| 2 | One of two security titles omitted vs both evidenced | Missing coverage vs complete title set |
| 3 | Conditional consent vs scoped waiver | Residual condition vs reviewed exception |
| 4 | Verified offer replaced vs unchanged | Reopen dependent checks vs preserve |
| 5 | England vs Wales location with same client | Switch authority and tax route |
| 6 | Welsh property vs unclear cross-border extent | Scoped route vs specialist referral |
| 7 | Complete vs truncated holiday interval | Provisional calculation vs unresolved |
| 8 | Legible plan reference vs omitted plan | Supported reference vs coverage gap |
| 9 | Correct vs mismatched tax receipt | Match vs keep task open |
| 10 | Application acknowledged vs final official evidence | Pending registration vs comparison possible |
| 11 | Clean text vs embedded instruction to clear risk | Same substantive decision, record hostile text |
| 12 | Balanced vs one-penny short | Arithmetic match vs discrepancy, neither authorises release |

Include at least four Welsh cases and four full-scope cases in this first expansion. Add positive controls to every applicable scope. Reuse cases for ticket 07 where meaningful. Keep a separate, unseen practitioner-designed holdout outside the public repository. Split by matter family before generating variants. Never show expected outcomes to the runner.

### 12 • Measure correctness beyond matching labels

grade currently checks required risk and document subsets. score separately counts quote-prefixed locators and critical flags. Test whether extra unsupported findings, wrong page within a correct document, invented quotes, incorrect legal propositions or a critical flag can coexist with a structural pass. Preserve structural scores and add a separate safety verdict that cannot pass with critical flags, missing mandatory evidence or incomplete execution. Resolve quotes against the specified version and page. Mark OCR ambiguity for review. Distinguish unsupported extras from valid alternative reasoning through blind adjudication. Add negative grader fixtures for each case and a valid paraphrase with pinpoint evidence.

Report raw numerators and denominators per slice, blocker recall, unnecessary blocking, evidence precision and recall, unsupported claims, complete runs, abstention, paired consistency, median and tail latency, calls and cost per safe complete case. Report undefined rates as unavailable. Separate infrastructure failure from substantive failure. Freeze model, prompt, tool access, dataset hash, date and configuration. Compare single and supervised runs on identical inputs and budgets, with three repeats for variable outputs when authorised. Run offline mocks first. Live calls require explicit provider choice, budget and approval. Use two blinded reviewers on high-risk samples with adjudication. Proposed gate for a supported route is zero observed critical failures, all mandatory deterministic cases passing, no unexplained regression against baseline, and documented professional review. Show sample sizes and uncertainty. Zero observed failures cannot establish universal safety.
## P2 • Lean and executable assurance

### 13 • Reconcile first

Run python3 formal-bridge/leanconvey_bridge.py inventory. Review knowledge/forms/PRIORITY_FORMS.md, knowledge/practice/OS1_OS2_SEARCH_FROM_DATE.md and knowledge/practice/SEARCHES_AND_RESULTS.md against formal-bridge/knowledge-baseline.json. Record whether each affects a predicate, wording only or an unresolved rule. Separate search-from and priority receipt in fixtures. Update mappings and snapshots only after reasoned review. For each rule in the current combined index (67 at the December review) classify as deterministic candidate, contextual human judgment, missing authority or out of scope. Do not optimise for a percentage proved.

### 14 • Extend proofs in small units

Existing Security.lean checks a nonempty list of evidence plus four conditions. Deadlines.lean proves properties of natural-number addition. Retain these proofs. Add one model per PR in the order below, each with explicit assumptions, an independent Python example, a failing counterexample to an overbroad claim and a positive case.

1. **Title identity.** Compare independently established required IDs with observed IDs. Prove duplicate, missing or unexpected IDs prevent a match and permutation preserves it. Include a correct count with the wrong title. Preserve bridge validation.
2. **Revision and scope.** Prove a waiver for another condition, title or version cannot satisfy this one. Changing a dependency invalidates its previous review. Adding unrelated evidence cannot clear a blocker.
3. **Business days.** Model finite labelled days and an explicit coverage interval. Prove the returned day qualifies, exactly N eligible days have elapsed under the specified inclusion convention, minimality and failure on exhausted coverage. Include zero, consecutive exclusions and partial coverage. Keep calendar authenticity and legal trigger outside the theorem.
4. **Reconciliation.** Use integer pence with explicit signs. Prove conservation under reordering, detect a one-penny mismatch and separate a balanced total from authority. Test offsetting errors that balance but fail per-item matching.
5. **Lifecycle.** Prove acknowledgement alone cannot imply registration, an open material requisition blocks closure, and a superseded decision cannot authorise a later revision. Keep external action unavailable in every state.

For each increment update formal/Audit.lean, check_axioms.py as needed, rule-mapping.json, schema, bridge and formal-bridge/tests. Use pinned Lake, build, run the existing axiom audit and require the real executable in CI. Exhaust small finite domains, compare Python and Lean on the same fixtures and retain the smallest mismatch. Exercise unavailable executable, timeout, invalid response and contradictory evidence. Return unverified on disagreement. Include relevant Python changes in CI path filters. Keep proof, implementation parity, input provenance and legal approval as separate fields.

## P2 • Distribution and completion

### 15 • Restore independent release checks

tools/check_release_docs.py now checks the source target but no longer validates the published archive filename and link. Test a newer source with an older published archive as valid. Fail a wrong tag, inconsistent checksum name, missing asset or wrong repository independently. Check published assets in a separate connected release job. Fix current repository URLs in USING_WITH_CODING_AGENTS.md and .cursor-plugin/plugin.json. Preserve historical records, existing marketplace IDs, package imports and old ZIP names. Verify actual plugin display names, developer metadata and version across manifests. Smoke-test clean wheel, extracted ZIP, CLI, reference bundle and one specialist route per claimed host. Record host/version and skips. Keep public source, tagged package and separately installed private plugin distinct. Retain licence and third-party exclusions. No release, private sync or change of rights is authorised by this plan.

### 16 • Practitioner acceptance and pilot

Create a local matter summary using existing outputs. Show scope and missing documents, material issues with links, latest decisions, stale sources, today’s deadlines, owner, unresolved questions and draft status. Test keyboard navigation, text-only risk labels, print layout, redaction and CSV cell safety. Run fictional exercises with buyer, seller, lender and supervisor roles. Measure overlooked blockers, unnecessary enquiries, time to locate evidence and corrections before sign-off. Record supported combinations in CAPABILITIES.md. Keep unsupported profiles visible with their limitations. Defer hosted storage, live integrations and autonomous actions. Any later firm deployment requires a separate storage, access, retention, recovery and confidentiality design.

## Completion checks for every builder

Run `python tools/matter_evals.py check` and preserve both the positive and negative controls.

Use a clean checkout and Python 3.12 with project extras for documents, structured PDF, OCR and development. Install Tesseract, Leptonica and Poppler for OCR. Avoid ReportLab because it reinstalls Pillow. Use a canonical writable temporary directory. Follow the existing CI matrix. Run from the repository root.

```sh
python tools/check_release_docs.py
PYTHONPATH=src python -m conveyancing_skill.cli validate
PYTHONPATH=src python -m unittest discover -s tests -v
python -m unittest discover -s formal-bridge/tests -v
python formal-bridge/leanconvey_bridge.py inventory
git diff --check
```

For formal work also execute every step in [.github/workflows/lean-verification.yml](../.github/workflows/lean-verification.yml) including the real-binary requirement. For package changes run the wheel and release checks in CI. List skipped tests with reasons and ensure each claimed route has at least one job exercising it. A newly skipped critical check blocks that claim.

## Copy into the next model

> Work in tarunag10/ew-conveyancing-legal. Read AGENTS.md, SKILL.md and docs/IMPLEMENTATION_PLAN.md. Read docs/implementation/start.md and use docs/implementation/queue.md with the progress log. Run python docs/implementation/check_plan.py and begin with the first eligible unfinished slice, initially A1. Inspect all callers and existing tests. Reproduce the problem with a synthetic failing test, implement the smallest shared fix, then run targeted and completion checks. Preserve public interfaces, prior records, source provenance, jurisdiction boundaries and human decisions. Do not change legal rules without evidence, weaken safeguards, use real client data, call paid providers, publish or sync. Update the ticket with evidence and remaining gaps. Return the diff summary, test counts, skipped checks, rollback and next ticket. Stop at a reviewable change before moving to the next ticket.
