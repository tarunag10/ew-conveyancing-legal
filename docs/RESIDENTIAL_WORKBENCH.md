# Residential review in the local workbench

Use one private matter file and one set of access permissions for each represented side. The workbench checks structured observations entered against registered sources. It cannot decide representation, read the legal effect of a deed, confirm live lender instructions or grant permission to act. Use firm-approved storage outside the checkout. Anyone with file access can read the private record. Role checks do not encrypt or segregate the filesystem.

## Run a fictional example

From the repository root with Python 3.12 and the usual workbench dependencies, run

```sh
PYTHONPATH=src python3.12 examples/residential/replay.py RP01 buyer adverse --draft BUY
PYTHONPATH=src python3.12 examples/residential/replay.py RP02 seller adverse
PYTHONPATH=src python3.12 examples/residential/replay.py RP04 lender adverse --draft REFERRAL
PYTHONPATH=src python3.12 examples/residential/replay.py RP21 buyer clean --draft REG
```

Each command creates synthetic documents and a temporary audited matter, reads it back and then removes the temporary directory. RP01 leaves a missing transfer open. RP02 keeps a payment annotation separate from discharge evidence. RP04 requests instructions on inconsistent cashback evidence. RP21 calls for the unregistered title chain. A clean result still awaits human review.

## Start a private file

Run the installed commands in a new private directory. First confirm the role, extent, funding and title route. For an English registered freehold purchase with a filed transfer issue, create a file named scope.json containing

```json
{
  "id": "scope-001",
  "role": "buyer",
  "tenure": "freehold",
  "registration": "registered",
  "financed": true,
  "routes": ["RP01"],
  "observations": {}
}
```

```sh
conveyancing-workbench init matter.json --matter-id FILE-001 --jurisdiction England --transaction-type purchase
conveyancing-workbench record-residential matter.json --input scope.json
conveyancing-workbench residential matter.json
conveyancing-workbench add-document matter.json register.txt --id REG-001 --type official_register
conveyancing-workbench residential matter.json --intake --output sources.json
```

Use the actual supported electronic original in place of register.txt. Intake lists registered IDs, revisions, SHA-256 values, recognised source types, core fields and all scenario requirements. No registered document is treated as a reviewed answer. For a subsequent batch, keep the scope fields, set a new ID such as obs-002 and replace the observations object with entries like this one. Substitute the digest, revision, ID, value and locator from the actual source.

```json
{
  "register_transfer_id": {
    "document_id": "REG-001",
    "revision": 1,
    "sha256": "REPLACE_WITH_64_HEX_CHARACTERS",
    "locator": "Property Register entry 2",
    "value": "TR-01"
  }
}
```

Save the full batch as observations.json. Only cite a reviewed source for the actual comparison. A document ID and hash bind the stored observation to a revision. They cannot establish what a document says. A missing answer remains open. Use normalised identifiers for the same parties, land and plans across documents. Keep filing references distinct from operative extent. Amounts use integer pence, shares use basis points and dates use YYYY-MM-DD.

```sh
conveyancing-workbench record-residential matter.json --input observations.json
conveyancing-workbench residential matter.json --output review.json
conveyancing-workbench residential matter.json --draft BUY --output purchase.md
conveyancing-workbench transaction matter.json --profile registered-freehold-purchase --as-of 2027-01-13 --format html --output stages.html
conveyancing-workbench audit matter.json
```

The diary date above is fictional. Choose the intended date and workflow. Use a fresh destination on each export. Correct an observation by appending the replacement under a new batch ID. Repeating an identical batch is harmless. A reused ID with different content fails. For a revised document use add-document with a fresh ID and --supersedes OLD_ID, then cite the new digest and revision. An old observation stays visible as superseded until replaced. Earlier batches remain in the matter. Adding a route retains outstanding work from previous batches.

## Scope and evidence

| Role | Independent core records | Private working drafts |
|---|---|---|
| buyer | title, contract, authority, instructions, replies, searches and offer if financed | BUY, CMP, REG |
| seller | title, contract, authority, instructions, disclosure, signing, vacancy and redemption if charged | SEL, CMP, REG |
| lender | title, contract, separate mandate, offer and security schedule | CMP, REG |

Use financed for a buyer mortgage or seller charge. The separate lender file requires financing. Use freehold, leasehold or commonhold and registered or unregistered. Leasehold adds core_lease, commonhold adds core_community and unregistered adds core_chain. Cross-check additional applicable routes explicitly. An unselected scenario is outside the assessment. The first batch locks scope. If the retainer changes, preserve the earlier file and audit and open a newly scoped file with independently reviewed sources.

Use [core.json](../examples/residential/core.json) for complete examples of the structured value of each core source. For instance, core_contract includes estates, plan, sellers, buyers, price_pence, restrictions, possession, contract_id and completion_date. Register separate sources for the core records. Reusing identical bytes across core categories leaves them unresolved. For a composite pack obtain the individually identifiable instruments. One physical document may support multiple scenario observations with distinct locators.

The [scenario examples](../examples/residential/routes.json) give clean and adverse values for every [RP brief](implementation/matters.md). Run residential --intake for applicable roles, actions and exact field names. The examples represent focused comparisons. The caller must identify all affected interests. A flat scenario key has one current observation per matter. Do not overwrite one occupier, charge or deed with another to simulate a schedule. Keep separate comparisons for additional items and reconcile them under supervision. The core lists support multiple estates and charges.

| Briefs | Review focus |
|---|---|
| RP01–05 | Operative transfer and plan, discharge scope, joint instructions, incentives and chain dates |
| RP06–10 | Plot, warranty, longstop, roads, adoption, shared ownership, nomination, consent and discount |
| RP11–15 | Consideration, court order and mortgage release, remortgage identities, letting permission and possession sale |
| RP16–20 | Donor terms, separate representation, occupiers, boundary evidence and insurance timing |
| RP21–25 | Title continuity, first registration extent, capacity referral, assistance repayment and community documents |

The shared ownership price comparison uses simple pro rata arithmetic. Investigate adjustments manually. Consideration comparisons flag questions for review. They do not determine tax liability. Review jurisdiction, live authorities, dated originals, lender requirements, disclosure permissions and remaining transaction gates separately.

BUY, SEL, CMP and REG are original private Markdown working papers containing source references. REPLY creates a blank seller response and REFERRAL creates a blank RP04 question for the buyer or lender workflow. Neither receives the private record. Complete and approve any communication separately. No external action occurs. Do not distribute the internal JSON, HTML or private drafts.
