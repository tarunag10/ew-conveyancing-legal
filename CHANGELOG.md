## [Unreleased]

- Report malformed registry, skill frontmatter, manifest and schema metadata as validation errors instead of raising on malformed entries.
- Report non-object `financials.seller_adjustments` and `post_completion` records as structured workbench refusals.
- Validate tax-estimate jurisdiction, boolean selector and date inputs with actionable messages before calculation.
- Add `--version` to the CLI entry points and check boolean `care_of` in TR1 panel 6 validation.
- Add deterministic CLI contract eval cases (`evals/cases/cli_core.json`, `tools/cli_evals.py`) and hardening regression tests.
- Add pull request template, bug/feature issue templates, code of conduct, editorconfig and CI eval step.

## 0.6.10 — 9 December 2026

- Validate OS1 panel 7 and OS2 panel 8 against evidenced register subsisting dates; add synthetic regressions.

## 0.6.9 — 9 December 2026

- Addresses outstanding code review findings across evidence handling, document preparation, specialist handoffs, execution, workbench updates and packaging.
- Prevents unreviewed evidence from feeding seller drafts and applies conservative file-publication gates.
- Keeps unsupported fields or permissions unresolved rather than creating a ready-to-use draft.

## 0.6.8 — 9 December 2026

- Adds a general supervisory evidence checklist and 15 independently fictional evaluation cases.
- Links the checklist from the core skill and specialist review roles.
- Adds native public install manifests and a host-by-host install guide.

## 0.6.7 — 9 December 2026

- Reconciles the CPSE selection, evidence and drafting workflow and purchaser enquiry review from the private plugin with the current public source.
- Retains AP1, HMLR Word drafts, the evidence-linked enquiry generator, the specialist agent team and the filed-deed title safeguards.
- Private lender materials are not part of the public source. No GitHub release is implied.

# 0.6.4 — 5 December 2026 (seller freehold workflow)

- Add the evidence-linked registered freehold seller workflow, practical form guidance, pack and completion worksheets, and synthetic test scenarios.

# 0.6.3 — 4 December 2026 (InterBay funding workflow)

Includes the Together bridging checklist and PG85 electronic-disposition review recorded below; no separate unreleased entries remain in this package.

- Add supervised InterBay specialist skill, IB01–IB16 practitioner checklist and JSON controls, funding tracker, practice guidance, acceptance scenarios and canonical routing. Verify applicability against live instructions; separate tenancy classification, diligence, dispatch, original receipt, drawdown and final financial checks. Preserve directory lookup-only status and existing runtime features. Private correspondence, banking details and proprietary forms are excluded. Synchronise package versions.

# Included in 0.6.3 — 4 December 2026 (Together funding workflow)

- Add an evidence-gated, 44-item operational checklist and fictional acceptance scenarios for Together commercial bridging, covering title and security scope, funds, ROT, searches, execution, underwriting, release and registration. Public guidance is an original practitioner aid; private case evidence, lender terms and forms are excluded. No runtime validator or legal approval is implied. Private ChatGPT distribution is maintained separately.

# 0.6.2 — 4 December 2026 (joint purchaser SDLT candidate)

- Separate per-purchaser and relevant-spouse A-D eligibility from arithmetic; require material fact evidence references and UK presence basis, prevent standard-rate fallback on missing/unsupported facts, retain worldwide interest/share-value checks and pending-sale refund warnings.
- Add client questionnaire, source verification, solicitor-review explanation, synthetic fixture and regression coverage. Preserve Wales LTT and specialist routes for nonresidence, trusts, inheritance/other exceptions, reliefs and complex cases.
- Align repository plugin candidate manifests; no installed-plugin update or tagged publication. England-specific rate check metadata refreshed without changing global/Welsh dates.
- Correct an existing TA6 regression's stale wording assertion to match the unchanged source record (“not intended for new-build”). No legal content changed for that fix.

# Included in 0.6.2 and 0.6.3 — 2 December 2026 (PG85 electronic disposition review)

- Add current PG85/PG82 and rule 54C Notice 1/2 guidance, conventional deed/Mercury/CCES/QES route distinctions, transaction-specific execution preflight, monitored legal sources and regression tests. Lender conditions and solicitor approval remain separate human-reviewed gates. This is a proposed change for review; it does not constitute a release, solicitor approval, or confirmation that a separately installed private ChatGPT plugin has been updated.

# 0.6.0 — 2 December 2026 (building safety and legal-pack assurance source sync)

- Add building safety specialist skill, 16 official-source entries, 23 rules, 2 form references, 1 workflow profile, 12 neutral correspondence precedents, evidence worksheet, tracker and fictional regression cases.
- Add separate statutory and further-agreed deadline checks, qualifying-time historical ownership review, corporate execution flags and illustrative financial protection calculations; no legal sign-off.
- Add the intervening legal-pack assurance updates 0.5.2–0.5.4: original hash and page-count ingestion, completeness audit, material contractual terms, deadlines, time-sensitive evidence, multi-unit checks and actual correspondence crosswalk. See dedicated changelogs and validator documentation.
- Synchronise package/manifest versions and registry counts. Expand actual GitHub source-watch coverage; retain existing lender, remortgage, release and other GitHub-only functionality. Private supplied lender terms remain private. Source synchronization does not publish a release tag or constitute legal approval.

# 0.5.1 — 29 November 2026 (property category regression and distribution reconciliation)

- Updated the existing exact profile-count regression assertion from 28 to 38 following the v0.5.0 expansion; no earlier assertions were removed.
- Aligned the portable and compatibility plugin manifests, Python package/runtime versions, README and feature inventory. Private ChatGPT and GitHub source distribution are separate from the public release ZIP.

# 0.5.0 — 29 November 2026 (specialist property categories)

- Added ten profiles, preserving all previous 28 profiles and the existing 15 stages; mapped the requested 15 property categories including separate equity release and remortgage.
- Added a dedicated specialist skill, router entry, detailed practice playbook, blank evidence and statutory event review worksheet and focused tests.
- Added source pointers and point-of-use jurisdiction, commencement, lender, prescribed-form and human review gates; no new blanket legal verification or sign-off is claimed.

# 0.4.11 — 29 November 2026 (unreleased: TR1 panel 6 validation)

- Expanded the 23 November HM Land Registry TR1 panel 6 clarification with the complete address combinations, official rule references and verified current Word/PDF attachment hashes.
- Added a per-transferee structural validator and CLI, a dedicated panel 6 checklist, and registration/completion preflight prompts.
- Recorded that the update clarifies the existing Rule 198 framework; no legislative amendment or transitional measure was identified.
- Added source review and regression coverage for care-of postal addresses, the postal minimum, the three-address cap, UK DX confirmation and permitted combinations. Legal approval and GitHub issue closure remain separate human decisions.

# 0.4.10 — 29 November 2026 (lender requirements review and distribution release)

- Reconciled Python and local plugin package manifests at 0.4.10; corrected README release/installation guidance and added release-time manifest checks. The private ChatGPT plugin is a separate distribution.
- Updated HM Land Registry TR1 form/guidance records for the 23 November 2026 panel 6 clarification that a care-of address may be used as an address for service.
- Rechecked UK Finance's official handbook homepage and FAQ: participation is voluntary; Parts 1 and 2 are the general and lender-specific instructions; Part 3 applies to separate lender representation in England and Wales and is read with Parts 1 and 2.
- Added the 28 November source-backed lender requirements review and a transaction checklist for priority searches, environmental reports, search indemnity, CoT/RoT, separate representation, advance deductions, second-charge consent, delayed completion, post-completion work and bespoke bridging.
- Added lender-specific public examples for Santander and Together with explicit product scope and access limits. Individual lender instructions remain subject to current offer/case confirmation; no qualified solicitor approval is recorded.
- Added regression tests. Existing remortgage reconciliation implementation and synthetic tests are unchanged.
- Published the versioned GitHub package with a SHA-256 checksum. Package publication is not legal verification or qualified solicitor approval.

# 0.4.9 — 27 November 2026 (TA6/TA7 applicability refinements)

- Tightened TA6/TA7 edition wording to use the solicitor instruction date and the publisher's already-used condition for pre-cutoff matters.
- Clarified that TA7 is leasehold information for all or part leasehold property; recorded the recommendation to share TA6 explanatory notes separately from any mandatory Protocol step.
- Added transaction-specific applicability prompts across the catalogue, form references, leasehold and sale-pack workflows while preserving the Law Society's new-build, part-exchange and auction suitability limits.
- Recorded that public guidance was reviewed while the licensed form binaries remain unverified and no qualified solicitor approval is recorded.

# 0.4.8 — 27 November 2026 — Law Society TA form guidance verification

- Confirmed the TA6 sixth edition / TA7 fifth edition CQS requirement and clarified the already-used older-form transition condition.
- Added TA6 new-build, part-exchange and auction suitability limits to the catalogue and practice modules; linked the official guidance.
- Added a source verification record and regression tests. Licensed form binaries, question-level provisions and final 2026 Conveyancing Protocol wording remain unverified; no legal reviewer approval is recorded.

# 0.2.0 — 20 November 2026 (matter workbench supervised beta)

- Added standalone, importable evidence-led matter record and tamper-evident local event history; a firm-controlled database, encryption or real legal approval is **not** provided.
- Added conservative PDF/Word/text candidate extraction, cross-document inconsistency detection and old/new text comparison with source locators.
- Added lender condition/waiver audit, security and second-charge triage, specialist leasehold/tenancy/Company/unregistered/commercial/probate checks and execution and HMLR registration preflight.
- Added exact-decimal provisional completion reconciler, controlled auction extension and lender notice dates, SDLT/LTT/MR01/priority deadline helpers; linked dated official sources and explicit legal exceptions.
- Added 12 solicitor draft types (not sent), accessible offline HTML, Markdown review and CSV/JSON manual work-item exports.
- Added `conveyancing-workbench` separate CLI and package entry point, matter JSON schema, anonymised examples, skill routing, reference documentation and regression tests.
- Kept existing lender directory, gift deed and legacy CLI unchanged; no actual live Microsoft/HMLR/lender/case software integrations, filings, client-money access or lawyer sign-off were implemented.
- This is a **working supervised beta**, not a production-certified all-in-one conveyancing or autonomous legal practice system. Existing reference law and lender conditions require live point-of-use confirmation.

# 0.1.12 (20 November 2026) - Lender CoT / RoT directory and workflow

- Added the `lender-certificates` specialist skill and linked it into the existing supervised conveyancing and lender modules.
- Added 117 England and Wales lender/brand lookup records with dated official URLs, evidence level, portal/document route, lender contacts and a notice period only when sourced. Entries explicitly distinguish verified delivery method from a downloadable document or panel presence.
- Added common UK Finance (new 2026 site), LMS, Lender Exchange, Smoove, lender-site and Together separate-representation workflow, including key brand/product distinctions and late-2026 Lloyds source-change alert marked pending live confirmation.
- Added an editable lawyer-only CoT/RoT routing/submission checklist and source-reverification instructions; no automated legal certification, signing, submission, funds movement or lender conditions approval.
- Existing core, tax, form and title rules unchanged; do not construe 117 records as exhaustive of all lenders/loan products or ever-present current instructions. Primary evidence baseline checked 20 November 2026.

# 0.1.6 (9 November 2026)

Repair installed-package validation and missing synthetic test inputs; harden evidence flags, malformed input, money, Word replacement and source watching; package reference data in wheels; clarify priority delivery guidance and source freshness; add company charge remedy triage. See docs/REVIEW_2026-11-09.md for scope and limitations.

# Changelog

## 2 November 2026 — development 0.1.5

- Expanded the remaining workflow stages with evidence-led tasks, review prompts and escalation triggers.
- Added a document matrix, matter and source review records, and priority form navigation; these do not certify forms or approve legal rules.
- No new general legal research baseline or form binary validation is claimed.


## 2 November 2026 — unreleased 0.1.4 stages 4–7

- Expanded contract-pack, title-investigation, searches/enquiries, and leasehold/estate-management stages with targeted task lists, review prompts and escalation triggers and stage-specific deliverables.
- Added conditional-task applicability records so irrelevant work is explicitly assessed with a rationale rather than silently skipped.
- Bumped development package metadata to 0.1.4. No legal rules or source research were updated; the latest published ZIP remains v0.1.0.

## 2 November 2026 — unreleased 0.1.3 workflow outputs

- Added stage-specific expected deliverables and a fillable work record to each of the 15 workflow stages.
- Outputs include evidence references, findings, outstanding actions and owner/deadline fields, client instructions, lender reporting and a pending human-review record.
- All stages remain outstanding until a human reviewer records supported work; no client or lender approvals are inferred.
- Bumped development package metadata to 0.1.3. Latest published ZIP remains v0.1.0 pending a release.

## 2 November 2026 — unreleased 0.1.2 maintenance

- Removed all date-only refusals from tax illustrations. Missing, stale or passed verification/review reminder dates and dates outside the stored schedule now carry an explicit `live_confirmation_required` warning.
- Kept substantive specialist-complexity refusals and input validation in place.
- Recorded the local ChatGPT desktop plugin marketplace and installation status without claiming workspace or public-directory publication.
- Bumped development package metadata to 0.1.2. Latest published ZIP remains v0.1.0 pending a release.

## 28 October 2026 — distribution and documentation update (v0.1.0)

- Published the versioned ZIP and SHA-256 checksum as the `v0.1.0` GitHub release.
- Clarified download, installation, validation and app-use timeline guidance.
- Hardened the release workflow against overlapping duplicate uploads.
- This update records packaging and workflow changes; it does not claim a refresh of the legal research. The research baseline remains 27 October 2026.

## 0.1.0 — 27 October 2026

- Initial research-backed, supervised England and Wales conveyancing skill foundation.
- Canonical SKILL.md and adapters for Claude Code, ChatGPT Projects and ChatGPT desktop plugin, OpenAI Codex, Cursor and Gemini CLI; the local ChatGPT plugin install is CLI-confirmed, while UI availability is unverified.
- Added 51 authoritative source references, 33 tagged propositions/acts with reviewer-approval flags, 98 form and filing references (mostly provider-level verification), 15 universal task stages and 28 transaction profiles.
- Added nine practical title/auction/leasehold/lender/tax/registration/completion modules, editable-document templates, source watch and structured issue review.
- Added dated restricted tax calculation, deterministic completion reconciliation, selected deadlines and no automatic completion or legal sign-off.
- Added fictional stress tests and GitHub Actions workflows; repository is public and connected to its GitHub remote.
- Known restrictions are in `docs/VALIDATION_AND_LIMITATIONS.md`.
