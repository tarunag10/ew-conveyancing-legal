# Legal change monitoring and release controls

**Owner:** property practice legal-editor; **technical owner:** source/CI maintainer; **approver:** designated qualified conveyancer. Source checks are NOT legal approvals.

## Sources and cadence

- Daily/manual when an active matter requires it: official legislation, actual lender instructions, HMLR prescribed form/current application guide, tax rates and rules.
- Suggested scheduled watch: weekly official source pages for legislation, HMLR collections, HMRC/WRA, SRA, UK Finance, Companies House, building safety and forms. Website hashes detect possible alterations but cannot alone establish a legal change.
- Following a Budget or announced reform: targeted monitoring with documented commencement dates, transitional rules, territorial application and statutory instruments.
- Subscriptions to official notifications and a human legal-news review are recommended. No monitoring is assumed active until configured.

## Four-stage promotion gate

1. **Detect:** run `conveyancing source-watch --allow-network --output audit.json`. Save the old/new URL, retrieval date and ETag/hash; log in a legal-change issue. Pages may change for cosmetic reasons.
2. **Research and interpret:** inspect actual amended provision, commencement and saving law, geographic scope, HMLR practice guide wording, authority hierarchy and affected workflows/forms/calculators. Record when law came into force, not merely publication/Royal Assent. Mark as `awaiting_legal_review`.
3. **Approve:** legal reviewer confirms binding/guidance/lender/contractual status, effective and transitional dates, cross-references, test cases, rate schedules, application to in-flight matters and copyright. Record reviewer name, date, source and materiality in PR; **do not automatically write to canonical rules**.
4. **Publish:** bump package version and `CHANGELOG.md`, record superseded historical entries without destroying them, run Python tests and cross-platform smoke tests, and make a signed, peer-reviewed release. Notify users of breaking changes.

## Special change types

- Land Registry form edits: download genuinely official current form, record filename, published date, SHA256, guidance and whether old editions accepted; do not redistribute restricted binaries.
- SDLT/LTT: confirm actual effective date, chargeable consideration, special rates and user jurisdiction. Keep check/review reminder dates as advisory metadata; missing or passed dates trigger a live-confirmation warning, never a date-only stop. Recheck calculations against official examples when rates are deliberately updated. No implicit rate rollover.
- UK Finance Handbook: record lender name, handbook platform/edition and relevant Part 1/2/3 section reference and date. Lender-specific terms are **not** republished here unless licensing permits.
- Cases/judgments: establish official citation, court, precedential status, pending appeal, geographical scope and relevance before adding to rules; do not invent holdings.
- Leasehold reforms: distinguish provisions enacted, commenced, scheduled, repealed or stayed; carry transitional cases separately.

## GitHub Actions

- `.github/workflows/checks.yml`: runs on every push, pull request and manual dispatch. It runs the release-document check, the test suite on Python 3.10, 3.11 and 3.12, the registry validator, ruff, mypy, separate `pip-audit` toolchain and installed-target audits, and a wheel build/install check. All actions are pinned to commit SHAs.
- `.github/workflows/codeql.yml`: CodeQL Python analysis on push and pull request to `main`, plus a weekly schedule.
- `.github/workflows/source-watch.yml`: weekly check with `workflow_dispatch`; reports informational output/artifacts and flags changes; cannot merge anything or approve legal changes.
- Keep the watcher read-only. Never give it client materials or repository write tokens.
- Browser/network access to primary-source sites must comply with publisher terms and reasonable request limits. For blocks, manual verification is the correct fallback.

## Incident response

If a source is found stale or a calculator wrong, mark the rule `suspended`, disable the affected feature, add a failing regression case, investigate all released decisions depending on it, have solicitor review impact on active matters and release a corrected version with dated note. Never silently replace the old legal position.

## Persistent technical snapshot in GitHub Actions

`source-watch.yml` restores the latest cached public URL SHA256 fingerprints, compares them against current publisher pages, emits a complete JSON artifact and fails the job if changed page contents require legal review. It saves the next **technical** fingerprints after a successful or changed run; this is never approval or silent rewriting of legal propositions. On a first run the baseline is `{}` and no comparison is possible until the following run. Failures to fetch retain the previous fingerprint. Cache expiration or eviction can reset detection continuity, so review the artifact and retain audit records in approved storage. CI alert delivery depends on the GitHub account's Actions notification configuration; nothing has been enabled remotely.

### Run the dependency audit locally

Use a supported Python for the target and a separate Python 3.11+ interpreter
for the audit tool. Never install the audit tool in the target on 3.10.

```bash
python3.12 -m venv .audit-venv
.audit-venv/bin/python -m pip install --upgrade pip -r requirements/audit.txt
python3.12 -m venv .target-venv
.target-venv/bin/python -m pip install --upgrade pip 'setuptools>=84.1.0'
.target-venv/bin/python -m pip install -e '.[documents,dev,ocr,structured-pdf]'
.audit-venv/bin/python tools/audit_environment.py --target-python .target-venv/bin/python
```

The audit fails for unresolved findings. See [dependency security review](DEPENDENCY_SECURITY.md).

### Refresh a local Codex plugin

After a verified merge, use a clean checkout with the matching Git tree. Run `python3.12 tools/sync_local_plugin.py` from the repository root or launch `tools/update_conveyancing_plugin.command` on macOS. This updates only the Codex marketplace named conveyancing-legal-skill. It does not publish to a personal cloud plugin or another marketplace.

For a separate local installation use `python3.12 tools/sync_local_plugin.py --home ../.conveyancing-codex`. The script copies only committed regular files, keeps a copy of an existing same-version cache, uses the Codex marketplace and install commands, and compares every installed file with Git. It refuses to replace an unrelated existing marketplace directory. An obsolete missing local source can be repointed to the committed snapshot. Verify the returned tree against `git rev-parse HEAD^{tree}`. Reopen Codex or start a fresh session after updating. An isolated home is separate from the default installation.
