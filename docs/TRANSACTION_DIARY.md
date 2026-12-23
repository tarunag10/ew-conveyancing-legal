# Transaction diary

This is an offline, provisional calculation and evidence register. It does not establish that a document was served, a payment arrived or an application was registered. Check the operative transaction, jurisdiction, current rule, instrument and banking or portal cut-off. Dates are civil dates in Europe/London. No date defaults to today.

## Reproduce a calculation

From the repository root, run the following with Python 3.12.

```sh
PYTHONPATH=src python3.12 -m conveyancing_skill.cli deadline os1 2026-12-01 --holidays examples/diary/winter-calendar.json
```

With the [winter calendar](../examples/diary/winter-calendar.json) the provisional expiry is 15 January 2027. The first day counted is 2 December. Weekends and 25 December, 28 December and 1 January are excluded. The separate delivery target is noon on 15 January. Verify the original certificate, method of delivery, any interruption and actual day-list entry. A priority period does not establish a general registration deadline.

The calendar records an inclusive window, region, source, version, verification date and complete holiday list for that window. The [official calendar](https://www.gov.uk/bank-holidays) was checked on 23 December 2026. Refresh it when the government announces changes. The calculator validates structure and coverage. It cannot authenticate a claimed verification or detect an omitted holiday inside an otherwise valid window. An explicit empty list inside a labelled, checked window is permitted. A legacy list alone yields an illustration with no usable due date. A missing or exhausted calendar leaves the row unresolved. Never supply both formats.

## Rule boundaries

The rule snapshot is dated 23 December 2026. It supports ordinary current cases only. Obtain independent review of historical transitions, exceptional filings and service rules.

| Item | Trigger and count | Source |
| --- | --- | --- |
| SDLT in England | 14 calendar days after the effective date for ordinary notifiable transactions | [HMRC return and payment](https://www.gov.uk/guidance/how-to-send-a-stamp-duty-land-tax-return) |
| LTT in Wales | 30 calendar days after the effective date for ordinary notifiable transactions | [WRA LTTA/6010](https://www.gov.wales/land-transaction-tax-returns-and-payments-technical-guidance) and [payment](https://www.gov.wales/pay-land-transaction-tax) |
| Company or LLP charge | 21 days after creation. Confirm the entity and the applicable filing form | [Companies House](https://www.gov.uk/guidance/register-a-charge-mortgage-for-a-limited-company) |
| OS1 and OS2 | 30 working days after receipt of the search application. Keep register search-from, actual receipt, certificate and delivery separate | [HMLR PG12 section 5.2](https://www.gov.uk/government/publications/official-searches-and-outline-applications/practice-guide-12-official-searches-and-outline-applications) |
| Requisitions | Use the recorded due date. Require an actual grant reference and a later date before using an extension | [HMLR PG50 section 3](https://www.gov.uk/government/publications/requisition-and-cancellation-procedures/practice-guide-50-requisition-and-cancellation-procedures) |

The calculator applies no general weekend adjustment to calendar-day periods. The lender calculation counts backwards from target completion using the recorded minimum. Confirm the offer, lender-specific day definition and live instructions before reliance. Unspecified units stay unresolved. The contract notice calculation supports only an explicitly selected service or receipt trigger and exclusive counting. If the clause instead uses clear days, a different calendar or a time-specific rule, keep the point unresolved and review separately.

## Workbench example

Register the fictional contract as D1 before applying this example via the workbench update-data command. The dates object replaces the whole previous date section. Keep required triggers and all existing evidence links. To add working-day calculations include the contents of the calendar file as dates.calendar.

```json
{
  "dates": {
    "contractual_completion": "2026-12-18",
    "agreed_extended_completion": "2027-01-08",
    "extension_confirmed": false,
    "required_triggers": ["mortgage_offer_expiry", "registration_deadline"],
    "auction_notice": {
      "origin": "received_on",
      "served_on": "2026-12-18",
      "received_on": "2026-12-21",
      "days": 10,
      "unit": "calendar_days",
      "counting_convention": "exclusive_start",
      "service_disputed": true
    },
    "evidence": {
      "contractual_completion": {"document_id":"D1","date":"2026-12-18","locator":"condition 4","owner":"Reviewer A"}
    }
  }
}
```

The original completion date remains visible. The proposed extension, disputed notice and missing offer and registration dates are unresolved. For an agreed extension, supply the original date, a later date, a matching current document and locator under evidence.agreed_extended_completion and explicit confirmation. For a notice, link evidence.auction_notice to the selected trigger date and verify the service terms. Never use a request as confirmation.

The optional evidence map is keyed by trigger. Each entry records the date, document ID, exact locator, owner and optional disputed flag. The projection binds it to the registered document revision and SHA-256. Replacing a linked document, conflicting dates or a dispute withholds that due date. Unlinked dates cannot be invalidated from document changes. For priority, supply priority_search_receipt, optional priority_certificate_expiry and priority_interrupted. For mortgage expiry and other registration obligations supply mortgage_offer_expiry and registration_deadline separately. The registration date is recorded from the file and is never inferred from priority. Requisitions stay in registration.requisitions.

Use the deadlines command for the counted and excluded days. Review, report-md, dashboard, handoff and post-completion use the same calculations. In-process callers may reuse a Diary instance across matter edits. It hashes each row's inputs, recomputes changed rows and returns independent copies. CLI invocations recalculate from the audited file. No live calendar is updated.
