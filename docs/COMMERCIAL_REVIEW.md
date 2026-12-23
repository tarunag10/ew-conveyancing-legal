# Commercial review

Use one subject per contract, site or lease. The [fictional examples](../examples/commercial/reviews.json) provide a clean and adverse fact object for every CA, DV, CL and TAX entry. Use the workbench evidence log for private files. The following direct call exercises the comparison alone from the checkout.

```sh
PYTHONPATH=src python3.12 - <<'PY'
import json
from pathlib import Path
from conveyancing_skill.commercial_review import review
examples = json.loads(Path("examples/commercial/reviews.json").read_text())
print(review("CA01", examples["CA01"]["adverse"], "England"))
PY
```

Results remain for human review. A clean comparison cannot establish completeness, certify a lease, authorise a notice or submit a return. The program uses structured source observations. Record document versions, page references and separate evidence for each schedule. Never copy a single source into all five schedules. Use normalised party, title, plan and unit identifiers. Money is integer pence and dates are YYYY-MM-DD.

## Acquisition and development

For CA01–15 reconcile the seller schedule with the leases, accounts, inspection and CPSE records. Supply one row per unit in each. The union of units drives the report. A missing row leaves a named issue even when all the other records agree. Record documented absence explicitly. Review vacancies and complex occupancies individually. Use separate subjects for multiple instruments on the same unit. CPSE candidates are prompts for review against the [publisher register](../skills/commercial-property-enquiries/references/PUBLISHER_REGISTER.json). The per-unit CPSE row is a focal answer. Keep other questions, attachments and unresolved enquiries separately. No publisher form is reproduced or answered.

For DV01–10 cite the authority, evidence date, plan, mapped land, services and access, then record outstanding conditions. Apply each relevant comparison to the same project separately. Retain a specialist referral for issues outside the selected checks, including environmental risk, energy standards, agricultural occupation, telecoms and rights of light.

## Lease lifecycle

CL01–20 compare the draft with heads of terms and a hierarchy starting at the freeholder and ending at the proposed immediate landlord. Supply separate consent records and authority evidence. Record the reviewed competent landlord independently of the recipient. Conflicts, unverified procedure or a failed comparison require human intervention before proceeding. A chronology check does not determine validity, service or deadlines. Review the complete protection, continuation, opposition, extension, interim rent and proceedings position in the specialist business tenancy workflow. Retain guarantees, chargees, subtenancies, earlier instruments and each material consent as separate evidence.

## Commercial arithmetic

TAX supports narrow illustrative examples with known non-residential consideration, no VAT or relief, no linked transaction, no prior lease, no debt and an empty complexities list. The supported transaction and effective dates are 1 January 2022 through 23 December 2026. This is a deliberately restricted example window. Recheck dates, rates, territory and all applicable legislation before reliance.

Freeholds use premium_pence for the price. New leases require each full rent year's known pence, including zero for whole rent-free years, with changes only at annual boundaries. Keep contractual and adjusted streams separate. The implementation discounts at 1.035 per year and uses the highest of the first five annual amounts for later years. NPV rounds once to the nearest penny. Band outputs are raw pence before statutory return rounding. No total filing amount is produced. Welsh leases with both rent and premium require separate relevant-rent review. For mixed use, assignment, rent review contingencies, overlaps, surrender and regrant, option to tax, TOGC, fixtures or any unresolved issue, include that issue in complexities. The result withholds calculation.

Official sources consulted on 23 December 2026

- [HMRC non-residential rates and £275,000 purchase example](https://www.gov.uk/stamp-duty-land-tax/nonresidential-and-mixed-rates)
- [HMRC rent methodology](https://www.gov.uk/hmrc-internal-manuals/stamp-duty-land-tax-manual/sdltm13075) and [ten-year example](https://www.gov.uk/hmrc-internal-manuals/stamp-duty-land-tax-manual/sdltm13080). Full precision gives £57,192.25 to the penny. The published summary gives £57,192 in whole pounds.
- [Welsh Revenue Authority rates](https://www.gov.wales/land-transaction-tax-rates-and-bands) and [ten-year lease example](https://www.gov.wales/land-transaction-tax-leases-technical-guidance). The worked NPV is £65,508.85. Use the dated rate table, since the illustrative £170,000 NPV example on the rates page uses an earlier threshold.
