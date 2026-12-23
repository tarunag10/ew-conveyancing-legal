# Drafting engine and authoring instructions

## Build order for F2, G1 and G2

The [450 entries](precedents.md) are requested capabilities. First enumerate existing DOCX, Markdown, JSON, specialist assets and the DRAFTS mapping in matter_outputs.py. Compare substance, inputs, rights, output format and audience. Map each ID to reuse, revise, new original, conditional variant, authorised external form or manual only. Record both unique masters and supported use cases. Never count a PDF export as another precedent. Do not publish proprietary wording or an unsigned generated draft as a solicitor-approved precedent.

First complete the five demonstration bundles below as specifications with fictional inputs and expected fields. Implement the first end-to-end render in G1. Complete later bundles in G2 using the smallest five outstanding IDs in the same family per change. When an ID depends on missing specialist approval, prepare the questionnaire and tests, mark the substantive text pending and continue with eligible independent work.

| Bundle | Inputs | Produce | Contradiction to catch |
|---|---|---|---|
| Purchase RP01 | instructions, plan, filed transfer, search and offer | BUY007 title report, BUY010 deed enquiry, BUY021 initial enquiries, REG001 route sheet | A wrapper number cannot establish operative extent |
| Sale RP02 | seller authority, title, mortgage and replies | SEL006 particulars, SEL009 index, SEL021 redemption authority | A lender email acknowledging payment is insufficient to prove registration |
| Commercial CL20 | heads, superior lease, plan, guarantee and deposit instructions | CLS002 part lease, CLS036 deposit, CLS037 guarantee, CLS054 comparison | Ownership-based deposit text incompatible with trust instructions |
| Occupation EN07 and WA08 | jurisdiction, start, landlord, rent, notices and service | TEN011 assessment and NOT022 worksheet for eligible English route, independent Welsh NOT025 review | No cross-jurisdiction substitution |
| Funding LN01 | two titles, offer, security and completion figures | FIN016 conditions, FIN033 title schedule, CMP005 reconciliation | Balanced funds cannot cure a missing security title |

### Per-ID deliverables

Use proposed templates/library/FAMILY/ID/ or reference an existing canonical asset without moving it. Store manifest.json, intake.schema.json, clauses.json, drafting-notes.md and expected.json. Keep new fictional inputs in examples/precedents/ID and regression cases in tests/test_precedent_library.py with case IDs in subtests. Never create multiple copies of an approved master.

1. Editable master in DOCX where permitted, otherwise an original instruction sheet and authorised acquisition procedure.
2. Structured intake and evidence map, including required fields and conditions for showing optional fields.
3. Base clause set with stable IDs and dependencies.
4. Alternatives with explicit mutual exclusions and reasons to choose each.
5. Drafting notes for lawyer, client and internal audiences kept separate.
6. Legal basis and reference links, jurisdiction, effective period and next review trigger.
7. Commercial consequences, client choices, open risks and escalation criteria.
8. Signing capacity, witness and delivery review by party.
9. Registration, service, tax and post-completion follow-up with date basis.
10. Completed fictional demonstration and expected machine-readable field values.
11. Common mistakes with paired failing inputs.
12. Validation rules and human-only questions.
13. Repeatable document and visual regression results.
14. Version, provenance, rights, review decision, supersession and rollback record.

### Clause and field engine

Each answer has value, type, source document and revision, locator, quality, recorded-by and verification state. Distinguish absent, disputed, not applicable, zero and false. Never turn missing rent into zero. Keep original spelling for merged legal names. Compare normalised forms only for candidate matches. Use GBP pence, exact fractions and unambiguous dates. Maintain separate contract, execution, delivery, term start, rent start, review, service and registration dates.

Every clause has ID, edition, jurisdiction, instrument, purpose, input paths, inclusion predicate, required clauses, exclusive group, conflicts, authority, review status and text digest. Use a restricted declarative expression vocabulary such as all, any, equals, present and in. Reject unknown operators, unresolved symbols, recursion, contradictory selections and unapproved text. No arbitrary expression evaluation. Resolve prerequisites before numbering, then rebuild definitions, schedules and cross-references. A required unresolved choice blocks that output. A separate review sheet may show the question.

~~~json
{
  "id":"TEST-DEPOSIT-OWNER","edition":"fixture-1",
  "when":{"equals":["deposit.structure","landlord_ownership"]},
  "requires":["TEST-DEPOSIT-AMOUNT"],"exclusive_group":"deposit.structure",
  "conflicts":["TEST-DEPOSIT-TRUST"],"fields":["deposit.pence","parties.landlord"],
  "state":"fixture_only"
}
~~~

For the example set deposit.pence to 1500000 and structure to trust. Assert the owner clause is absent. Without a reviewed trust alternative, block the deposit deed and display the reason. Leave unrelated outputs available for review. A model may suggest amendments with citations but cannot mark a clause reviewed or write a new canonical version.

## Commercial lease worked build

Inspect templates/COMMERCIAL_LEASE_MASTER.docx, RENT_DEPOSIT_DEED_MASTER.docx and STATUTORY_DECLARATION_1954_MASTER.docx in templates, the commercial lease skill and the contracting-out schedules. Read commercial lease tests before changing any text. Preserve the existing master. Build the following interview one page at a time.

| Section | Capture | Derived check |
|---|---|---|
| Parties | full names, numbers, addresses, advisers, capacity, guarantor, superior interests | correct entity, authority and conflicts |
| Property | whole or part, plan version, premises, exclusions, structural parts, rights, shared facilities, parking | all rights located, plan present, extent consistent |
| Economics | term, commencement, premium, annual rent, payment dates, free periods, review basis, caps, VAT, deposit | one rent schedule and agreed rounding used throughout |
| Premises | permitted use, repair standard, condition schedule, alterations, reinstatement, insurance, damage and service charge | check against heads, superior lease and plan |
| Dealings | assignment, underletting, sharing, guarantee, authorised guarantee, consent and costs | no dependent permission treated as obtained |
| Exit | party-specific breaks, notice windows, conditions, renewal, security of tenure and surrender | classify route and trigger before dates |
| Formalities | prescribed clauses applicability, parties, restrictions, tax route, delivery and application evidence | execution blocks reflect actual parties and capacities |

**Example.** Fictional tenant Example Unit Ltd takes Unit 2 only. Heads state five years, £60,000 annual rent payable quarterly, three complete months free, a tenant break at year three and £15,000 held on trust. Draft says whole building, £65,000, mutual break and landlord ownership of deposit. Require four separate findings and a missing plan finding if Plan 1 is absent. Calculate £15,000 per equal ordinary quarter before adjustments. Do not determine the first invoice, tax or break deadline without operative dates, conditions and confirmed schedule. After correction change only rent. Expect the rent schedule, rent-linked deposit if any, linked guarantee, tax review and client report to reopen. A separately fixed deposit amount does not automatically change.

Compare heads against lease, deposit deed, guarantee, side letter, rent schedule, notice pack and registration particulars using canonical facts. Keep alternative proposed language in a redline or change schedule. Check prescribed clauses, contents, bookmarks, page fields, attached plans, definitions, schedule numbering and execution blocks after selection. Test companies, individuals, attorneys and mixed signature arrangements. Never output a simulated signature.

## Correspondence and output quality

Generate at least an internal issue note, client explanation, counterparty enquiry and lender referral from one reviewed issue. For RP01 the internal record cites title A entry 2 and missing transfer D3. A suitable outward request reads “Please supply the transfer referred to in entry 2 of the Property Register, including its complete plan.” Do not insert a date or party omitted from the evidence. Exclude internal risk scores, financial screening notes and other-client information. A follow-up is a new revision linked to the original question.

For editable output preserve Word styles across split runs, tables, headers, footers, numbering, bookmarks, fields, content controls and Unicode. Test dates, currency, negative sums, conditional punctuation, long company names, blank optional fields and repeated schedules. Reject unsupported fields rather than stripping their instructions. Compare unmodified XML relationships, section layout and visible page count. Use a pinned offline renderer in a controlled worker for preview and human inspection of representative Word output. Remove hidden comments, tracked deletions and metadata only under the applicable disclosure policy on a derivative copy. If safe redaction cannot be demonstrated, block outward export. Store input digests, selected variants, changed locations, render version, preview, unresolved items and reviewer decision. Export creates no email, filing, service or completion event.
