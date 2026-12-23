# Transaction and event specification

## Shared workflow

Use the ID and order in knowledge/workflows/stages.json. Load base profiles plus building safety supplements through engine.load. Apply overlays for role, tenure, occupation, location, funding, urgency, vulnerability and title complexity. Union evidence requirements by legal objective and scope. Never cancel a stricter requirement by adding another profile. Keep competing instructions visible. Where a matter is already exchanged start at its actual position and keep missing historical records open. A tenancy may have no exchange stage. Record the reason and reviewer, rather than pretending exchange occurred.

For each stage return ID, applicability, status, required outputs, evidence references with revision and locator, findings with risk levels, action, owner, due basis and date, authority snapshot, client instructions, lender response and human review. Unknown owner or date stays null. Persist machine analysis, professional decision and real world event separately. Use an adapter for existing schema names. A finding may carry R2 and R3 together. Preserve the five levels in core/EVIDENCE_AND_RISK.md.

| Stage | Read and compare | Produce | Stop or reopen when |
|---|---|---|---|
| intake | instructions, sale particulars, property, representation | scope, chronology and document request | client, role or jurisdiction uncertain |
| cdd | party identity, capacity, entity and signing powers | reviewed role graph | conflict, incapacity or authority gap |
| aml | provenance of funds, donors, ownership and approved screening | restricted review record | unresolved discrepancy. Keep internal material out of outward drafts |
| contract | price, consideration, conditions, deposit, dates and occupancy | redline and issue schedule | inconsistent terms or undisclosed incentives |
| title | register, plan, historic deeds, superior interests | map of title, charges, rights and remedies | missing deed or unresolved title extent |
| searches | scope, date, site, results, conditions | evidenced search report | wrong area, expiry or material adverse result |
| leasehold | grant, variations, management, arrears and consents | lease report and completion requirements | term, rights, notices or compliance unclear |
| mortgage | offer, instructions, security and facility revisions | per-condition ledger, referrals and certificate routing | lender decision missing or scope altered |
| client-report | material facts, risks, remedies and alternatives | audience-filtered report and decision record | new fact or decision outstanding |
| exchange | authority, deposit, contract version, insurance | readiness review and attendance record | outstanding prerequisite or revoked approval |
| precompletion | priority, searches, signatures, figures, undertaking scope | dated agenda and balanced schedule | expiry, changed account details or shortfall |
| completion | independent confirmation, actual funds and release evidence | time-stamped record of what occurred | only proposed or conditional event known |
| tax | extent, date, consideration and relief evidence | supported calculation or referral, return review and receipt match | uncertain route, unresolved rate period or unmatched receipt |
| registration | title set, priority, application, fees, notices and charges | application log and register comparison | receipt only, material requisition or missing entry |
| closure | register, undertakings, residual money, returns, client and lender updates | supervisor closure review and retention record | any unresolved obligation or inconsistent outcome |

### Transitions

- Requirements start outstanding. Receipt changes availability only. Record evidence review, then a separately scoped satisfaction, waiver or reasoned non-applicability decision. A conditional decision creates tracked conditions. Supersession marks affected results stale. Never delete adverse history.
- An enquiry moves from proposed to approved draft, recorded dispatch, reply received, checked, resolved or reopened. Retain one-to-many replies and conflicting answers. Reject a response assigned to another question without a reviewed mapping. Internal evidence stays private.
- A proposed, executed, delivered, submitted, acknowledged and registered document has distinct facts. Each event requires its own evidence. Record the actual event even if it occurred against advice, preserve outstanding concerns and escalate. Do not make historical facts impossible to record.
- A deadline must identify source text, triggering event, effective rule version, jurisdiction, time zone, calendar coverage, first-day rule, day unit, adjustment and calculation trace. Never infer a universal weekend rule. Service, receipt, contractual deadlines, court applications and search priority require independent calculations. Missing dates cannot default to today.

## Route packs

Use [the matter IDs](matters.md) for both regression fixtures and demonstrations. Extend existing profiles by reference. Add new profiles only for distinct routes with evidence, outcome, tests and reviewer. The current 39 profiles do not imply support for every activity below.

### Residential and specialist

- **RP01–RP25.** Branch on freehold, leasehold, registration and buyer, seller or separate lender. Buyer imports offer, title, contract, seller replies and searches. Compare seller authority, price, names, occupation, restrictions and plan. Seller assembles disclosure, signing, redemption and vacancy evidence. Keep confidential seller advice out of replies. Prepare BUY, SEL, CMP and REG drafts. For new builds reconcile developer plan revisions, adoption, planning conditions, warranty and longstop. For shared ownership verify retained share, resale restrictions, nomination, staircasing and provider approval. Route right to buy, equity release, commonhold and prior assistance separately.
- **LH01–LH15.** Trace every lease, plan, variation, transfer covenant, management party, insurance, remaining term, ground rent, services, arrears, major works, reserve and apportionment. Produce separate prerequisites for licence, covenant, certificate, membership and service. Route potential building safety cases by location and building evidence. Use specialist review for extension, enfranchisement and management rights. Keep valuation, eligibility, service and deadline decisions distinct.
- **AU01–AU10.** Freeze the catalogue, special conditions, addenda and exchange status. Calculate a line-by-line additional cost schedule. Before bidding report missing evidence. After exchange identify existing obligations and potential remedies. Track notices, waiver, withdrawal, extension, interest and costs independently for each contract. Never infer permission to delay from correspondence.
- **LN01–LN15.** Distinguish borrower, guarantor, security owner, lender, charge holder and adviser. Reconcile offer, facility, security, debenture, guarantees, rankings and drawdown conditions. Cover remortgage redemption and simultaneous releases, bridge timing, corporate filing and development milestones. Each title must be within the intended security. Review Interbay and Together workflows only when matched to actual instructions.
- **XT01–XT10 and PS01–PS05.** Separate title number on a wrapper from operative land. Trace first registration, missing title, possession, assent, powers, trusts, matrimonial order, part transfer, easement, boundary, indemnity and historic covenants. Compare probate and authority evidence with each signatory. Preserve dispute evidence and refer limitation or litigation questions through reviewed handoff.

### Commercial acquisition, disposal and development

For CA01–CA15 produce a unit matrix with title, extent, tenant, written and actual occupation, term, current rent, review date, concessions, side letters, deposits, arrears, guarantees, insurance, service charge, options and breaks. Compare against the seller schedule, accounts and physical occupation. Flag missing rows in either direction. For example three marketed shops and two leases yield an unresolved third unit, never presumed vacancy. Select CPSE by facts, then link each answer to evidence and additional enquiries.

For portfolio matters store contract dependencies and the all-or-part completion rule from instructions. For sale and leaseback compare rent, conditions, timing and VAT on both legs. For business purchases allocate assets, occupiers, warranties, service contracts and employee issues to named specialists. Require an explicit basis for mixed-use and price allocations.

For DV01–DV10 check access, services, retained rights, title plans, option exercise, minimum consideration, promotion costs, overage triggers, security, notice diary, planning, section 106 obligations, CIL, adoption, roads, drainage and bonds. Add site-specific environmental, asbestos, EPC, energy standards, business rates, permitted use, agricultural occupation, party wall, telecoms and rights of light referrals. Identify responsible authority, evidence date and outstanding conditions. Report unmapped land or a missing plan instead of calculating from an approximation.

C6 requires separate reviewed rule tables for SDLT and Welsh LTT. Preserve effective date, transaction and notification dates, property extent, linked transactions, premium, stepped rent, rent-free periods, term, review events, consideration, debt, VAT, relief and rounding. Keep rent NPV and premium results separate. Test one penny below, at and above each verified boundary, leap dates, uncertain rent, prior leases, overlaps, surrender and regrant, residential and non-residential combinations. Compare with dated official worked examples. Refer unsupported treatment, option to tax, going concern, fixtures and section 198 allocations. Do not turn an illustrative calculation into a return.

### Commercial leases and business tenancy procedure

For CL01–CL20 create a hierarchy of freeholder, superior landlords, intermediate interests, occupational tenant, subtenants, guarantors and chargees with terms and consents. Determine whether instructions concern a new letting, renewal, variation, assignment, underletting, alterations, rent review, break, surrender, enforcement or dispute. Check the proposed arrangement against superior title, actual occupation and occupation history.

Build a decision record for Part II of the 1954 Act, protection and exclusions, contracting out, continuation under section 24, competent landlord, sections 25, 26 and 27, opposition grounds, section 29B agreement, interim rent and proceedings. Record the controlling provision, facts, counterparty authority, service evidence, calculation and practitioner decision. Never derive the recipient from the rent demand alone. Track superior consent separately. An intermediate lease expiring before the proposed renewal requires a hierarchy and competent landlord review. A common director requires separate authority and conflict review for both parties. An application to consent cannot double as consent.

For renewals create a comparison of old and proposed demise, term, rent, repair, insurance, alienation, guarantee and security. For break and enforcement record the exact clause, preconditions, address, service method, dates, arrears, acts after notice and dispute route. For dilapidations compare condition evidence, covenant, proposed works, duplicated cost and mitigation issues. Export only professionally approved schedules for further review.

### England and Wales occupation

Maintain separate route registries backed by the links in [forms.md](forms.md). Inputs include location, landlord class, actual occupation, resident landlord facts, contractual parties, start and conversion dates, historic notices, deposit, rent changes, licensing, safety evidence, service and proceedings dates.

- **EN01–EN15.** Distinguish assured periodic, transition, company letting, lodger, licence, excluded and social routes. Verify regime and timing before choosing a written agreement, information pack, rent increase or possession worksheet. Track guarantor scope, replacement, surrender, access, repair, arrears, HMO and local licensing. Compare inventory, check-in and check-out. Keep disputed deductions separate.
- **WA01–WA10.** Route Welsh matters independently, distinguishing periodic standard, fixed term standard, secure and converted contracts. Check required terms, written statement, variation, fitness, deposit, rent, landlord or agent registration and licensing, service and ending procedure. English forms cannot be used as substitutes. Property location controls initial routing even if the client lives elsewhere. Unclear extent requires escalation.

## Background events

Use an outbox committed with the revision. Each event has event ID, matter, type, source revision, actor and time. Key each job by event ID, handler version and affected subject. Claim atomically with an expiring lease. Retry temporary failures at most three times, then require manual review. Permanent errors never loop. Recheck scope and current revision before applying results. Drop stale proposed outputs while retaining an audit entry. Test crash before and after commit, duplicates, reversed order, revoked access and offline restart for each handler.

| Event | Proposed internal work | Never infer |
|---|---|---|
| Offer replaced | diff special conditions and reopen dependent decisions | prior consent extends |
| Official copies received | compare parties, restrictions, charges and extent | all entries cleared |
| Lease revised | clause diff and stale ancillary deeds | acceptance |
| Replies received | match question, evidence and residual gaps | complete response |
| Search received | flag scope, adverse result and expiry | clean search from empty extraction |
| Completion date revised | recompute dependent proposals and flag collisions | contractual extension |
| Lender decision changed | update exact facility and title tasks | global waiver |
| Redemption updated | compare figure, validity and charge | discharge |
| Completion evidenced | create tax, filing and undertaking tasks | registration |
| Requisition received | classify, diary, prepare response | submission |
| Register returned | compare actual entries to intended outcomes | file closure |
| Legal publication changed | list affected sources, rules, templates and matters | new legal position approved |
