# Scenario checks in the private workbench

Use the existing [workbench](MATTER_WORKBENCH.md) with a separate file per represented side. Keep all live material in approved private storage. These comparisons use structured human observations. They do not authenticate the underlying evidence, issue documents or make legal decisions.

## Try a fictional comparison

Run from the repository root with Python 3.12 and the workbench dependencies.

```sh
PYTHONPATH=src python3.12 -m conveyancing_skill.workbench scenario LHD --jurisdiction England --input examples/leasehold/intake.json
PYTHONPATH=src python3.12 -m unittest discover -s tests -p test_case_checks.py -v
```

Use the clean or adverse object for one code as the input file. The standalone command is a preview and does not update any matter. The tests replay both variants of 126 comparisons through that command, then separately test lease intake and recorded corrections.

| Ticket | Codes and examples | Key review |
|---|---|---|
| R2 | [LHD intake](../examples/leasehold/intake.json) and [LH01–15](../examples/leasehold/routes.json) | Lease chain, management pack, finances, consent, service and building safety |
| R3 | [AU01–10, LN01–15, XT01–10 and PS01–05](../examples/specialist/routes.json) | Auction, finance, title and authority overlays |
| C4 | [CA01–15 and DV01–10](COMMERCIAL_REVIEW.md) | Compare the union of units in all schedules and reconcile development conditions |
| C5 | [CL01–20](COMMERCIAL_REVIEW.md) | Compare heads, draft, superior interests, consent, authority and notice records |
| C6 | [TAX](COMMERCIAL_REVIEW.md) | Limited non-residential examples only. Unsupported circumstances go to specialist review |
| T1 and T2 | [EN01–15 and WA01–10](SPECIALIST_REVIEW.md) | Separate country, classification, evidence, transition and edition comparisons |
| F1, F2 and G1 | [Form discovery and delivery](FORM_DELIVERY.md) | Edition records, precedent register, five demonstration packs and Word evidence logs |

## Record evidence and replay

Register each source with add-document. Copy its document_id, revision and sha256 from the ingestion result. For every top-level fact supply one citation. For a composite schedule identify the precise rows in the locator and retain supporting records separately. Use one stable pseudonymous subject per unit, contract, lease or instruction. Choose a separate subject for each obligation. The following illustrates a missing receipt using only a notice. Replace the digest and ID before use.

```json
{
  "id": "evt-001",
  "code": "LH15",
  "subject": "flat-001",
  "previous": null,
  "facts": {"notice": "NOT-001"},
  "sources": {
    "notice": {
      "document_id": "NOT-001",
      "revision": 1,
      "sha256": "REPLACE_WITH_DOCUMENT_DIGEST",
      "locator": "paragraph 1"
    }
  }
}
```

```sh
conveyancing-workbench record-check matter.json --input check.json
conveyancing-workbench case-checks matter.json --output checks.json
conveyancing-workbench transaction matter.json --profile leasehold-purchase --as-of 2026-12-23 --format html --output review.html
conveyancing-workbench audit matter.json
```

Choose the correct diary date and profile. Each correction is a **full snapshot** with a fresh event ID and previous set to the latest event ID for that code and subject. An omitted required field reopens the question. Repeating an identical submission has no effect. A changed submission under an old ID or a correction based on a stale event fails. Superseding any cited document withdraws that snapshot's calculation or comparison until a fresh record is supplied. Prior events remain in the matter. Open concerns appear in the transaction stages and internal enquiry candidates. Review all private output before any authorised disclosure.

## Leasehold evidence

Start with LHD. Compare the register's expected instruments with actual grants and variations. Check each date, plan, operative clause, party and extent. Reconcile every related interest separately. Then select all relevant LH scenarios. Each output ID is a link to the [production register](implementation/precedents.md), not a generated legal instrument. Missing evidence stays open. Use integer pence and ISO dates. LH03 illustrates a whole-year term from an inclusive start through the day before its anniversary. Check the actual wording and refer ambiguous dates. LH11 routes Welsh cases separately and accepts optional England building_safety data with notice or history for the existing provisional preflight. No certificate or funding conclusion follows.

For the following independent events register each original with --type equal to the field name. Its fact value must be the document ID. Repeated bytes cannot satisfy independent events. Keep a combined original for manual review when separate event evidence is unavailable.

| Route | Separate records |
|---|---|
| LH08 | licence_request, consent, covenant, certificate |
| LH09 | licence_request, consent |
| LH10 | membership, share_certificate |
| LH11 | fire_assessment, landlord_certificate, leaseholder_certificate |
| LH12 | notice, service |
| LH15 | notice, service, receipt |

Use [residential review](RESIDENTIAL_WORKBENCH.md) for the underlying represented party. Scenario selection and applicability remain with the reviewer. The software cannot infer an omitted instrument from an incomplete schedule, resolve legal eligibility or verify an uncited source.
