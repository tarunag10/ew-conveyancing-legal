# Private drafting and local workspace preview

Use fictional data only. The preview is a single-user development build. It has no encryption, firm identity service, access groups or managed backups. Anyone with the private session link can use the local workspace while it is running. Keep the storage directory outside Git and shared sync folders.

## Open the application

On macOS or Linux with Python 3.12, from the repository root run

```sh
PYTHONPATH=src python3.12 -m conveyancing_skill.workspace --home "$HOME/.conveyancing-demo"
```

After package installation the equivalent command is `conveyancing-workspace --home "$HOME/.conveyancing-demo"`. Use a dedicated owner-only directory. The server binds to a random port on 127.0.0.1, opens the browser and prints a private session URL. The browser removes its fragment and keeps the session token in tab storage. Stop the server with Ctrl+C. Reopen the same directory for a fresh session. The local matter JSON and audit remain on disk.

1. Create DEMO-001 as an England freehold purchase. Use a pseudonymous reference. Add a UTF-8 text source REG of type official_register saying that entry 2 refers to a transfer.
2. In Title record entry 2 against REG with required deed ID D03. Select Review and enter the diary date. The extent is unresolved.
3. Add D03 with type deed. Re-run the report. Availability changes but the title decision still needs review. Add a new revision under a fresh ID and select the old one in Replaces.
4. Open Clients and Property to record source-located observations. These do not establish identity or clear conflicts. Use the full workbench for determinations.
5. In Drafting search for BUY012, enter the instrument description and register entry, select current sources and record the reviewer. Resolve each question before reviewing the result. Use Review to download the private transaction report.
6. Open the private URL in a second window and change the same file. A later submission using the older revision must be refused. Reopen the matter and reconcile changes before resubmitting.

The Python service shares storage, ingestion, observations, revisions, deed tracking, drafting and transaction review with the CLI. It uses a small standard-library HTTP adapter and a static browser client. POSTs require a request ID and existing files require the quoted current digest. Writes are checked again under the matter lock. The current prototype supports text evidence only. Other formats remain in the CLI. It does not implement the planned generated OpenAPI client, complete screen set, immutable run archive, distributed jobs, signed installer or multi-user service.

## Working texts

The three files in templates/library contain 450 original texts across 90 family batches. The 150 letter entries are editable correspondence passages. The 187 review entries are internal working notes. The 87 deed and 26 notice intakes gather instructions and identify unresolved points. They do not reproduce prescribed forms, execute instruments or establish rights. Existing Word masters stay separate. Every new entry is pending professional review. The library records the ID, family, input names, edition, text digest, purpose, check, instrument exclusion where applicable and any linked master.

```sh
conveyancing-workbench library --code BUY012
conveyancing-workbench residential matter.json --intake
conveyancing-workbench precedent matter.json BUY012 --answers answers.json --output review.json
conveyancing-workbench precedent matter.json BUY012 --answers answers.json --word-bundle private-copy
```

Use an existing private workbench matter. Copy each current document's physical ID, revision and digest from its ingestion record. For BUY012 the answer object requires instrument_description and register_entry. Each entry uses this shape with the actual citation substituted.

```json
{
  "value": "transfer of the rear garden",
  "type": "text",
  "document_id": "REG",
  "revision": 1,
  "sha256": "REPLACE_WITH_DOCUMENT_SHA256",
  "locator": "Property Register entry 2",
  "quality": "primary",
  "recorded_by": "Demo reviewer",
  "verification": "reviewed"
}
```

The browser filters the English TEN001, TEN002, TEN011, TEN012, NOT021 and NOT022 routes and the Welsh TEN026 through TEN035 and NOT025 routes by matter jurisdiction. The drafting engine also blocks mismatches. Other entries still require a separate applicability check.

Supported CLI value types are text, ISO date, boolean and integer pence. Evidence quality is primary or corroborated. Omitted, disputed, stale or invalid answers suppress the entire draft. A supplied review label cannot authenticate the reviewer or establish accuracy. Inspect the original and disclosure permissions separately. The browser uses text fields. The optional documents extra creates review.docx and evidence-log.json together in a fresh directory under an owner-only private parent. The Word copy includes the title and prepared body. The separate log contains internal information. Keep both private, especially where the body is an intake or review sheet. No approval, filing or sending occurs.

## Regression evidence

Run `PYTHONPATH=src python3.12 tools/replay_library.py` for the 150-brief structured comparison suite. The 25 residential cases use independent clean, adverse and restored clean fixtures. The other 125 apply revised snapshots, check the stale state, retry each event and then supply a correction. The 450 comparisons count the final state of each step once. Routing labels describe the fixture inventory and do not establish every profile combination. This complements the separate 750-trial grader self-test in tools/matter_evals.py. Neither is live model scoring or professional review.

Run unittest discovery for test_precedent_library.py and test_workspace.py. The former checks coverage and every text with valid, absent and superseded sources. It also checks audience separation, the worked commercial deposit comparison and representative Word output. The latter checks the application boundary, refusal responses, stale writes, two-window behaviour and report parity. Linux Chrome adds a browser startup check. Retain the full data directory and matching application version for rollback. Avoid hand-editing audited files.
