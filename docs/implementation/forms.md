# Forms centre and edition control

## Baseline reconciliation for F1

These are catalogue codes from the reviewed branch. Load engine.load('knowledge/forms/catalogue.json') so the building safety supplement is included. Snapshot all 100, preserve access to historical records, reconcile duplicate publisher aliases and report additional items separately. Do not infer binary availability from a link. The application must resolve a search for CPSE.7 through the specialist register even though it does not appear in the generic list.

- **HM Land Registry** (64) ACD, ADD, ADV1, ADV2, AN1, AP1, AS1, AS2, AS3, CH1, CH2, CH3, CIT, CS, CT1, DB, DI, DJP, DL, DS1, DS2, DS2E, DS3, FR1, HC1, HR1, HR2, HR3, HR4, ID1, ID2, ID3, ID5, JO, OC1, OC2, OS1, OS2, OS3, PN1, PN1ID, RX1, RX2, RX3, RX4, RXC, SEV, SIM, ST1, ST2, ST3, ST4, ST5, TP1, TP2, TR1, TR2, TR4, TR5, UN1, UN2, UN3, UN4, UT1.
- **HMLR Land Charges** (15) K1, K2, K3, K4, K6, K7, K8, K9, K11, K12, K13, K15, K16, K19, K20.
- **Law Society licensed / professional enquiries** (10) TA4, TA6, TA7, TA10, TA13, LPE1, FME1, CPSE1, CPSE2, CPSE3.
- **Companies House security** (3) MR01, MR04, MR05.
- **Tax return/certificate** (6) SDLT1, SDLT2, SDLT3, SDLT4, SDLT5, LTT-RETURN.
- **Building safety (England)** (2) BSA-LDOC, BSA-LC.

## Work packages

For each package first produce a routing worksheet and verified publisher link. Then implement an edition-specific field map only if permissions and original files are available. Candidate codes are discovery prompts. Check whether a publisher has withdrawn, renamed, digitised or replaced the route. Never invent a code, version, deadline, fee or entitlement.

| ID | Extend or reconcile | Decision and regression pair |
|---|---|---|
| FM01 | AP1, FR1, DL, transfers, assents, part transfers, mortgagee transfers and additional panels | Registered vs first registration, whole vs part, sale vs assent. Wrong extent blocks output |
| FM02 | CH and DS families, electronic discharge alternatives, additional and substituted security | Full vs partial release, correct charge but wrong title. Preserve receipt separately |
| FM03 | OC1, OC2, SIM, OS1–3, PN1, index and plan products, copies of filed deeds | Wrong beneficiary, stale search basis, missing part plan or parent title. Verify the actual result |
| FM04 | RX, UN, AN, HR, identity, adverse possession, statements of truth, death and severance routes | Match applicant capacity, interested party, notice type and restriction wording. Distinguish cancellation and withdrawal |
| FM05 | Land Charges K series, personal and company names, registration, cancellation, bankruptcy and searches | Name variants, historic ownership periods, unresolved hits, missing search period |
| FM06 | LLC1, CON29, CON29O, drainage, water, highways, environmental, flood, mining, chancel and site-specific enquiries | Route to the correct provider and locality. Test excluded road, late result and adverse entry |
| FM07 | TA4, TA6, TA7, TA10, TA13, applicable current new build, leasehold summary and professional completion material, LPE1, LPE2 and FME1 | Confirm current issuer, licence and edition for each. A leasehold supplement cannot substitute for general information |
| FM08 | GN/CPSE, CPSE.1–7, RQ, STER and SCR | Use specialist publisher records, preserve legacy aliases. Test occupied sale, grant, assignment, surrender, residential occupiers and inadequate agreed short form |
| FM09 | SDLT1–5, amendment, repayment, linked schedules and certificate matching. Welsh LTT transaction, further return, correction and refund routes | Distinguish return, supplementary information and evidence of receipt. England, Wales and cross-border variants |
| FM10 | Companies House MR01, MR02, MR04, MR05 and applicable LLP equivalents, evidence of corrected or late filings | Match entity type, company number, instrument and actual event. Partial satisfaction, property release and new security are separate decisions |
| FM11 | Leaseholder deed, landlord certificate, evidence request and remediation pack | Property, jurisdiction, building and capacity evidence before route selection |
| FM12 | Business tenancy worksheets 01–17, renewal, opposition, counter-notice, interim rent, extension, contracting-out and surrender schedules | Check live form title, enabling provision, parties and service sequence. An ordinary declaration and a statutory declaration are distinct routes |
| FM13 | English assured tenancy forms including 3A and 4A, prior editions, written information and relevant demand particulars | Check landlord and tenancy type, commencement, historic service, current regime, ground and prescribed wording. Do not default to a legacy notice |
| FM14 | Welsh model statements and applicable RHW notices for rent, variation, termination, possession and abandonment | Select by actual occupation contract, ground and date. English notice rejected. Missing model edition blocks population |
| FM15 | Section 20 consultation, lease extension, collective enfranchisement, right to manage, transfer and charge notices, consent and compliance applications | Verify property-specific recipient, authority, current commencement, notice and response sequence |
| FM16 | Local licensing, HMO, selective licensing, planning evidence, building control, CIL and infrastructure records | Determine authority by property, not office location. No national form assumed where local rules differ |
| FM17 | Property court and tribunal handoff including renewal, possession, leasehold tribunal, charge extension and contested registration routes | Identify forum, jurisdiction, urgency and live procedure. Export an evidence index and decision sheet only. Do not select a claim form solely by dispute label |

### Publisher review starting points

Use [HMLR forms](https://www.gov.uk/government/collections/hm-land-registry-forms), [prescribed clauses guidance](https://www.gov.uk/government/publications/prescribed-clauses-leases/practice-guide-64-prescribed-clauses-leases), [Law Society transaction forms](https://www.lawsociety.org.uk/Topics/Property/Tools/Transaction-forms), the [specialist CPSE register](../../skills/commercial-property-enquiries/references/PUBLISHER_REGISTER.json), [business tenancies legislation](https://www.legislation.gov.uk/ukpga/Eliz2/2-3/56/part/II), [assured tenancy forms](https://www.gov.uk/guidance/assured-tenancy-forms), [Welsh landlord resources](https://www.gov.wales/renting-homes-landlords), [HMRC leases](https://www.gov.uk/guidance/stamp-duty-land-tax-leasehold-purchases) and [WRA](https://www.gov.wales/land-transaction-tax). These are discovery links. Check the actual edition, provision, amendment, commencement, transition, licence and scope at implementation and point of use. If a source cannot be accessed, record the limitation and retain manual review.

## Data contract

Propose a separate editions registry beside the existing catalogue and an additive resolver in hmlr_form_catalogue.py or a shared forms module. Do not overwrite the historical catalogue during a download. Record each of the following groups separately.

- Identity includes internal ID, issuer, canonical code, aliases, title, purpose, category, jurisdictions, legal character and eligible role.
- Validity includes edition, publication date, applicable date basis, effective interval, transition conditions, supersession, official URL, authority pinpoints, checked timestamp and reviewer. A publication date alone cannot determine applicability.
- Rights include access mode, licensing evidence reference, permitted storage, modification and redistribution. Default to link-only if unknown. Keep licensed binaries outside Git and distribution archives unless expressly cleared.
- Capability includes indexed, source available, download allowed, original hash verified, fill supported, validation supported, render tested, professional review status, pending change and withdrawal. Display independent flags and reasons. No single verified boolean.
- Mapping includes template hash, section/panel, stable control locator, expected label, source path, type, length, selection rule, dependencies, formatter, blank behaviour and cross-checks. Preserve official language, numbering and layout. A mapped checkbox must prove that mutually exclusive alternatives remain unselected.

Example synthetic mapping for a transfer fixture, with no authority to fill an official file:

~~~json
{"edition":"TEST-TRANSFER-1","mode":"fixture_only","field":"transferee_address","source":"parties.buyer.addresses","evidence":["D4@1:p2"],"validator":"validate_tr1_panel6","on_conflict":"manual_review","publish_original":false}
~~~

Resolve in order by canonical publisher, jurisdiction, transaction and role, operative date and transition, edition and hash, then licence, field support and human decision. Zero or multiple eligible matches produce a reasoned refusal. Never silently fall back to the closest edition. Regression fixtures must include wrong publisher, old/new boundary, changed bytes under identical name, an unavailable link and missing permission.

For each supported edition test a populated copy against an authorised original, reopen, compare all changed and unchanged parts, render every page and inspect overflow, signature panels, dates, plans, page breaks, headers and tables. Pair evidence log with output in one private publication. Reject existing destinations. Verify failed render plus retry never changes the source or marks a field completed. Keep official Word tests in private CI with HMLR_WORD_SOURCE_DIR. Report skipped cases by name.
