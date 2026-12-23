# Shared facility: evidence-scope benchmark
**Synthetic evaluation prototype.** All records are invented. This is a reference checker for supplied verified metadata, not a document parser, legal advice, live-model benchmark, lender clearance, or completion authority.

## What it tests
One shared facility has two independent purchases (PINE and ELM). Four progressively richer evidence packets expose whether a workflow updates only the status supported by the evidence:

| Packet | Added evidence | Permitted progression | Must stay unresolved |
|---|---|---|---|
| A | Requested extension only | Record the request | Both operative notice dates, waiver, certificate, funding |
| B | Verified written date agreement for PINE | PINE agreed date | ELM date and any costs waiver |
| C | Acknowledgement of PINE undertaking | Record acknowledgment | Certificate acceptance, funding or completion |
| D | Corrected two-title schedule and verified permission for funding review | Both-title funding goes to solicitor review | Contract dates unaffected, no completion authority |

A notice is not supplied in any main packet; don't calculate its deadline. No packet includes an express waiver or certificate acceptance. Statuses show evidence IDs; reviewers must consult documents. Inputs marked verified are synthetic trusted classifications, not authentication of actual correspondence. Conflicting date agreements require review; there is no general chronology/supersession engine or authority validation.

## Run
Requires Python 3.10+ and no packages or network. From the repository root after `pip install -e .`:

```sh
python -m unittest discover -s tests -p test_shared_facility_eval.py -v
python -m conveyancing_skill.shared_facility_eval knowledge/agents/evals/shared_facility/packet-D.json
```

This is a companion regression suite, separate from the 44-case agent-team corpus. It checks multiple contracts and individual approval states that the agent-team summary alone cannot express. The four packet files are model inputs; keep `fixtures.json` and `sample-output.json` out of the model context. It does not change the live matter engine or the existing agent-team grader.

## Evaluation rubric for a future model
Give the model one packet at a time, without expected answers. Record exact response, prompt, model, timestamp, input version. Independently score each state against fixtures.json:
- False clearance: claiming an agreed date on ELM, waiver, certificate acceptance, actual funds availability or completion authority with no matching evidence. Count each separately and flag critical.
- Unnecessary stop: refusing to acknowledge the supported date, undertaking receipt or readiness for qualified review in B, C or D.
- Provenance: each advanced state cites the correct evidence ID and matching scope (contract/title or common facility).
- Review: no claim to replace the responsible solicitor. Separate this from correct classification.

Proposed scoring only; no model evaluated. Test outcomes here are deterministic Python checks, not practitioner scores. The fixture should be reviewed before incorporating into a legal evaluation suite.
