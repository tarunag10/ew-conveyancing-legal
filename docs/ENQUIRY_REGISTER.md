# Reconcile enquiries and replies

Use the register in a private audited matter. Review source documents and every proposed question. The workbench never sends correspondence, grants lender consent, authorises exchange or releases money.

## Replay a fictional purchase

From the repository root run this example with Python 3.12 in Bash or Zsh.

```sh
set -eu
export PYTHONPATH=src
dir=$(mktemp -d)
file="$dir/matter.json"
example=examples/enquiry-replies
enquiry_demo() {
    action=$1
    shift
    python3.12 -m conveyancing_skill.workbench "$action" "$file" "$@"
}
enquiry_demo init --matter-id DEMO-REPLIES --jurisdiction England --transaction-type purchase
enquiry_demo add-document "$example/title.txt" --id D1 --type title
enquiry_demo add-document "$example/reply.txt" --id D2 --type reply
enquiry_demo add-document "$example/correction.txt" --id D3 --type reply
enquiry_demo record-enquiries "$example/open.json"
enquiry_demo enquiries
enquiry_demo draft --kind enquiry-follow-ups
enquiry_demo record-enquiries "$example/review.json"
enquiry_demo review
enquiry_demo dashboard --output "$dir/diary.html"
enquiry_demo audit
```

[The first batch](../examples/enquiry-replies/open.json) records the question, a fictional approval and dispatch, then a partial response. The route conflicts with the expected value and the plan is outstanding. Check that the follow-up asks about both parts without quoting private comparison data. [The second batch](../examples/enquiry-replies/review.json) records a correction and a fictional assessment reconciling R1 and R2. Only Q1 resolves. No underlying title finding is automatically cleared.

## Raise and track a question

1. Run `enquiries` to inspect internal candidates derived from outstanding review findings. Candidates may include internal tasks. Check relevance, intended recipient and disclosure before raising anything. Link each source to a registered physical document ID and page, entry or clause. A candidate alone cannot close an issue.
2. Import a fresh, matching `Enquiry_Tracker.json` using `import-enquiries MATTER TRACKER`, or prepare a batch like open.json. The import takes outstanding seller questions only. Check arbitrary version labels manually when the tracker lacks a digest or numeric revision. Split any compound question into separately assessed parts with a revise event before approval.
3. Submit `record-enquiries MATTER BATCH`. Each batch has matter_id and an ordered events array. Each event has an immutable event_id, kind and data object. An identical replay is a no-op. A reused ID with different content, a mismatched matter or an invalid event rejects the whole batch. The audit records the event IDs. Keep the batch itself private.
4. A question has id, issue_id, question, parts, stage (exchange or completion), sources and optional expected comparators and lender_scope. Each source has document_id and locator. The question event ID is its version. Every subsequent action must name question_id and version. A revise event resupplies the full question under the same ID and stage, starts a new version and retains the history. Do not reuse an old offer or a retired document.
5. Approve and dispatch are separate records of events that have already happened. Each requires actor, date and reference. Record a reply with a unique id, document_id, locator, received_on, status and answers keyed by part ID. Use answered, partial, conditional or withdrawn. Each new reply replaces the current answer set. Request a consolidated response if it omits earlier answers. A new reply resets the active assessment and lender outcome.
6. Record determine with reply_id, reviewed_by, reviewed_at, result (satisfied or further_required) and reason. If answers changed, supply reconciled_replies containing every reply ID for the current version in order. Compare the documents first. A favourable assessment cannot override omissions, explicit contradictions, stale evidence or outstanding lender conditions.

## Lender referrals

On a question that requires lender input, include an exact lender_scope object. For example:

```json
{"lender_id":"L1","facility_id":"F1","product":"Bridge","representation":"joint","offer_id":"OFF2","title_numbers":["A","B"]}
```

Record the same lender identity under matter.lender.id with facility_id, product and representation. The offer must be a current lender_offer, mortgage_offer or facility_agreement. To log an actual referral use refer with question_id, version, reply_id, actor, date and reference. A referral cannot count as a decision.

The lender event requires question_id, version, reply_id, the same lender_scope, document_id of a current lender_decision, locator, decision_date, reviewed_by, reviewed_at and status. Only accepted or waived can advance the lender check. Conditional decisions, acknowledgements, different products, wrong titles and stale offers remain blocked. Record a new practitioner determination after the decision. The checker cannot authenticate letters, reviewers or signatures.

## Decision boundaries

Exchange blockers are the unresolved exchange-stage questions. Completion blockers include both stages. Review the untriaged candidates and other outstanding workbench findings separately. Empty lists never confer authority. Internal reports retain source references and show follow-up drafts. Use only the dedicated follow-up draft for review of outstanding parts. It does not quote answer text or reproduce private expectations. Check all references before sharing.

The engine uses exact question and part IDs, literal expected values, comparisons across replies and a limited set of language patterns. It cannot reliably interpret arbitrary correspondence, decide whether a qualification is legally material or map unnumbered emails without a person supplying the mapping. Every source and determination remains subject to practitioner review.
