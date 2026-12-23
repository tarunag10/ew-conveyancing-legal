# Specialist and occupation checks

Use the [workbench commands](CASE_CHECKS.md) with the [65 fictional examples](../examples/specialist/routes.json). Each entry gives its jurisdiction and two fact objects. The following example runs an auction check without writing a matter.

```sh
PYTHONPATH=src python3.12 - <<'PY'
import json
from pathlib import Path
from conveyancing_skill.case_checks import assess
case = json.loads(Path('examples/specialist/routes.json').read_text())['AU06']
print(assess('AU06', case['adverse'], case['jurisdiction']))
PY
```

- AU01–10 compare the auction record, revisions, exchange, expenses and contract-specific dates. AU06 keeps the original date for each contract without a later agreed date. Confirm actual authority and diary evidence separately.
- LN01–15 compare facility, security, parties, conditions, authority and funding. Record separate cases for distinct facilities. No result confirms lender approval.
- XT01–10 and PS01–05 compare operative estate, chains, instruments and authority. A cover reference cannot establish the land conveyed. Use the original plan and refer unresolved issues.
- EN01–15 compare English occupation classification and route-specific dates, notices, terms and money. Revisit the transition and exceptions before using any edition. Service before 1 May 2026 is referred for historic review in the relevant notice checks. Compare the actual instrument and publisher edition with [official English forms](https://www.gov.uk/guidance/assured-tenancy-forms).
- WA01–10 keep Welsh transactions, occupation contracts and forms separate. Consult the [Welsh form index](https://www.gov.wales/renting-homes-forms-landlords) and [model statements](https://www.gov.wales/renting-homes-model-written-statements). RHW syntax and matching supplied identifiers alone cannot establish the correct form or validity. Ambiguous location requires separate review before tax selection.

English and Welsh form indexes consulted on 23 December 2026. Recheck the operative version, exclusions and evidence at the time of use. Date and edition comparisons rely on the supplied observations. No automatic service, court prediction, tax filing or legal sign-off occurs. Keep each comparison tied to its own subject and retain the full original documents in approved storage.
