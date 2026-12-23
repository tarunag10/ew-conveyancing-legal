# A revised offer on a fictional purchase

Run from the repository root with Python 3.12. Use a fresh temporary directory for each replay. The example has fictional names, titles and review entries. The zero tax and costs fields isolate the payment comparison and have no tax significance.

```sh
set -eu
export PYTHONPATH=src
demo=$(mktemp -d)
matter="$demo/matter.json"
inputs=examples/matters/DEMO-014/input
demo_workbench() {
    python3.12 -m conveyancing_skill.workbench "$1" "$matter" "${@:2}"
}
demo_workbench init --matter-id DEMO-014 --jurisdiction England --transaction-type purchase
demo_workbench add-document "$inputs/contract.txt" --id D1 --type contract
demo_workbench add-document "$inputs/offer-1.txt" --id D4 --type lender_offer
demo_workbench add-document "$inputs/charge.txt" --id D5 --type charge
demo_workbench update-data --patch "$inputs/patch.json"
demo_workbench review
demo_workbench add-document "$inputs/offer-2.txt" --id D4b --type lender_offer --supersedes D4
demo_workbench review
demo_workbench audit
demo_workbench dashboard --output "$demo/review.html"
echo "$demo/review.html"
```

The £400,000 purchase has a £40,000 deposit. A £300,000 advance and £60,000 client contribution cover payments of £210,000 and £150,000. Initially the recorded lines reconcile. Swapping only the actual payees preserves the totals but triggers FUNDS-RECON.

The second offer changes the advance to £290,000, adds a valuation requirement and mentions a £10,000 retention. Expect six audit events. COND7 reopens, PRICE keeps its separate review and FUNDS-STALE identifies D4. Two new text candidates need triage. The software does not infer a net advance from the wording. If a reviewer records £280,000 net, the remaining gap is £20,000 with all other amounts unchanged.

Run `PYTHONPATH=src python3.12 -m unittest discover -s tests -p test_evidence_workbench.py -v` to exercise both variations. The example stops before approval, exchange or payment.

The [transaction replay](../../../tests/test_matter_eval_vectors.py) extends these inputs through ten checkpoints using synthetic temporary documents. See [the CLI and record format](../../../docs/MATTER_WORKBENCH.md#transaction-replay-and-private-offline-report). The review remains open after the corrected register.
