# Standalone application specification

## Delivery boundaries

Retain one Python domain engine and four delivery channels. The engine is the existing package and optional API. The plugin uses a scoped adapter. The desktop product embeds a local web client and service. The firm edition serves the same client to authenticated users. Browser-only local use must work before desktop packaging. Keep the existing CLI usable without FastAPI, Node, model keys, PostgreSQL or network. No external model is required for intake, rules, arithmetic, forms review, drafting from approved text, reporting or recovery.

| Proposed destination | Responsibility | Forbidden shortcut |
|---|---|---|
| src/conveyancing_skill/services/ | Typed commands shared by CLI, API and adapters. Call existing engine, workbench, lifecycle and drafting modules. | Copy legal rules into UI or prompts |
| src/conveyancing_skill/storage/ | Repository interface, version migration, file adapter, SQLite and PostgreSQL implementations | Dual write a JSON matter and database as competing sources |
| src/conveyancing_skill/api/ | FastAPI app factory under optional extra, request validation, policies, responses and OpenAPI export | Accept arbitrary filesystem paths or expose developer endpoints |
| apps/web/ | React, TypeScript strict, Vite, generated OpenAPI client, accessible task views and Playwright | Business decisions in components or persistent confidential browser cache |
| apps/desktop/ | Tauri shell, signed Python sidecar, file chooser, lifecycle and updater tests | General shell bridge, external web content or remote scripts |
| deploy/ | Docker Compose for internal test deployment, PostgreSQL migrations, private blob store, restore scripts | Shared default credentials, public storage or production data in images |
| adapters/ | Versioned plugin and case management mappings | Direct database writes or bypass of matter permissions |

Pin toolchains and lockfiles when introduced. Document supported versions and licence review. Keep web, build and test dependencies out of the core install. Use SQLite FTS5 for the local index and PostgreSQL text search for shared use. Rebuild only authorised material from source revisions. A search result must enforce the same access as an original, including snippets, counts and cached results.

## Storage and migration

1. Begin with a file repository wrapping read_matter, write_matter and verify_audit. Preserve expected_revision as an opaque string for the public boundary. Do not mix observation input (schemas/matter.schema.json) and workbench state (schemas/workbench-matter.schema.json). Define an explicit conversion with a field-by-field loss report. Never drop unknown fields silently.
2. Introduce migrations under storage/migrations, one version per PR. Require a restorable snapshot. Verify the source audit and schema, dry-run a copy, compare row counts, document digests, outstanding decisions, balances and task IDs, then switch a single active store. Quarantine missing histories rather than manufacturing trusted events. On failure keep the original active, audit the failure and delete only owned scratch files. Older clients refuse writes to a newer schema.
3. Local SQLite uses transactions, foreign keys, durable writes, bounded lock waits and consistent online backups. Keep the active DB on a supported local filesystem outside shared sync folders. Never copy a live database while ignoring journal files. Firm mode uses PostgreSQL with transaction-scoped tenant and user context, isolation policies and a non-owner application role. Derive firm from authenticated context. Test connection reuse between tenants.
4. Store opaque document IDs, immutable blobs and metadata separately. Stream into protected quarantine, enforce size, page and expansion limits, determine actual type, compute digest, run approved inspection, store original read-only and make extraction a new derivative. No embedded macros, remote references or document instructions may execute. A refused extractor yields a visible manual-review task. Never silently convert empty text to clearance. Expire staging after crash recovery. Encrypt data and backups with approved key management and test key loss and rotation procedures.

### Logical records

All matter records have tenant, matter, stable ID, schema version, revision and creation actor/time. Scope foreign keys by tenant and matter. Use opaque IDs, immutable revision history, ISO dates for calendar facts, UTC audit timestamps and Europe/London for local diary display. Store exact integer pence plus currency, never float. Reject duplicate JSON keys, non-finite amounts and unknown writable fields at the new API boundary. Preserve legacy source documents without coercion.

| Record | Required relationships and constraints |
|---|---|
| Matter, representation, party | jurisdiction, transaction profiles, stage, owner, instructions, legal entity, roles, authority reference, conflict state, access list |
| Property, title, interest, contract | property extent, estate, plan, parent title, benefited and burdened land, contract parties and linked facility. Filing reference stays distinct |
| Document, revision, observation | logical document, content digest, received date, supersedes, extraction quality, page or clause, observed value, reviewer and disputed alternatives |
| Requirement, decision, dependency | issuer, facility, title set, obligation, exact source revision, decision evidence, scope, conditions, decision maker, expiry, review state |
| Finding, enquiry, reply, task | stable issue key, affected parties, R levels, evidence edges, assigned person, due basis, status, disclosure audience, resolution history |
| Deadline, cash line, registration | trigger and calendar version, expected and actual money, reference, registered disposition, receipt, requisition and outcome |
| Template, render, approval | template edition, clause IDs, inputs and digests, field map, audience, unresolved items, output digest, reviewing role and decision |
| Event, job, audit | actor, sequence, prior revision, request ID, job key, state, attempts, error class, previous digest and result revision. No raw client content in diagnostics |

The issue key combines matter, check ID, subject, obligation and target interest. Keep the key through evidence revisions. Distinct occurrences have distinct subject IDs. Link dependencies to exact observed revisions. Traverse reverse edges once with a visited set. Reject dependency cycles before save. A replacement preserves old decisions as historical and marks only affected descendants stale. A duplicate file can share bytes inside a matter but never transfers scope or approval.

## HTTP boundary for W1

Use /v1, UTF-8 JSON, explicit schemas and a generated client. Every read enforces identity and access. Return ETag on versioned resources. For writes require If-Match on existing state and Idempotency-Key on commands. Bind the key to tenant, user, method, route and body digest. Exact authorised retry returns the original result without new events. Changed request with same key returns 409. Check permissions again before replay. In one transaction compare revision, validate, append facts and audit, enqueue jobs and commit. No external action in this transaction.

| Methods and relative route | Input and result |
|---|---|
| GET /health and /capabilities | Minimal liveness, authenticated provider and verified route matrix. No secrets or matter paths |
| GET, POST /matters | Cursor list scoped by access or create with pseudonym, roles, jurisdiction and profiles. Return 201 and revision |
| GET /matters/{m} and /matters/{m}/stages | Current scoped summary or stage records and reason for each blocker |
| POST /matters/{m}/documents | Multipart bytes and metadata, optional superseded ID. Return 202 and job ID. Refuse cross-matter parent |
| GET /matters/{m}/documents/{d}/revisions/{r} | Authorised source or sanitised preview. Record access, prevent inline active content |
| POST /matters/{m}/observations and /decisions | Cited fact or qualified review decision with scope and rationale. Reject inferred reviewer identity from body |
| POST /matters/{m}/review | Explicit as-of date, profile and expected revision. Return immutable run ID, findings, tasks and missing evidence |
| GET /matters/{m}/issues, /deadlines, /accounts, /audit | Filtered and paginated read projections under the same matter prefix |
| POST /matters/{m}/replies and /transactions | Link reply evidence or record dated transaction fact. No service, payment or filing action |
| GET /forms and /precedents | Filter by jurisdiction, route, edition, rights and support state |
| POST /matters/{m}/renders and /exports | Explicit audience, approved template ID and evidence revision. Return local artefact or job and change schedule |
| GET /matters/{m}/jobs/{j} and /artifacts/{a} | Authorised progress and protected output. Expired or stale drafts require regeneration |

Example POST /v1/matters with an authenticated session and a fresh request key:

~~~json
{"reference":"DEMO-014","jurisdiction":"England","profiles":["registered-freehold-purchase"],"roles":["buyer"]}
~~~

Return 201 with an opaque ID such as m14 and ETag "v1". Two windows submit different observations against "v1". The first succeeds with "v2". The other gets 409 with {"code":"revision_conflict","request_id":"q2","retryable":false}. Show a comparison and require a new deliberate submission. A missing precondition returns 428, invalid content 422, unsupported media 415, size excess 413, no authentication 401, forbidden operation 403, out-of-scope object 404, unavailable optional provider 503. Never include evidence text in error bodies. Test all responses against OpenAPI and reject unlisted verbs.

## Screen contract

Each view needs loading, empty, partial, forbidden, stale, failed and retry states. Show matter, role, jurisdiction and revision throughout. Preserve unsaved work in memory on validation failure. Provide keyboard operation, labelled controls, visible focus, screen reader announcements, scalable text, high contrast and text equivalents to colour and graphics. No auto-submit on focus or navigation.

| Screen | Primary action | Visible acceptance check |
|---|---|---|
| 01 Home | Filter tasks by owner, deadline and risk | Restricted matters absent from totals |
| 02 Matters | Create, search, reopen | Duplicate reference handled without duplicate file |
| 03 Clients | Record identity, authority and representation | Conflicts route to supervisor |
| 04 Property | Map titles and plan extents | Parent and operative land visibly distinct |
| 05 Documents | Upload, compare and cite | Revised pages link to previous version |
| 06 Title | Trace rights, restrictions and charges | Unproven release remains open |
| 07 Searches | Record ordered, received and analysed results | Result and expiry have separate states |
| 08 Enquiries | Raise, match replies, reopen | Partial reply visible against question |
| 09 Lenders | Match facility and conditions | Waiver affects exact scope only |
| 10 Leases | Compare heads, draft, lease and plan | Changed clause highlights dependent deeds |
| 11 Forms | Select edition and inspect field map | Unknown edition disables population |
| 12 Precedents | Filter and choose variant | Rights and review date visible |
| 13 Drafting | Answer questions and compare output | Missing facts never silently populated |
| 14 Accounts | Reconcile by line | Balanced total cannot hide switched payees |
| 15 Diary | Inspect source and proposed dates | Missing trigger displays unknown |
| 16 Exchange | Review authority and conditions | No execution control |
| 17 Completion | Review funds and record evidenced event | No payment control |
| 18 Post-completion | Track taxes, notices and undertakings | Receipt separate from discharge |
| 19 Registration | Compare application and register | Partial registration remains open |
| 20 Requisitions | Allocate, respond, diary and escalate | Response sent does not imply resolution |
| 21 Legal updates | Inspect diff and affected files | Source event awaits recorded review |
| 22 Agent work | Inspect cited suggestions and costs | Reject without mutating evidence |
| 23 Supervision | Review exact version and rationale | Stale review refused |
| 24 Audit | Trace event to evidence | Read-only, access recorded |
| 25 Administration | Configure roles, storage, backups and providers | Denied role cannot self-elevate |

W2 minimum journey uses 01–06 and the existing review projection from B6. Create RP01, add a missing-deed finding, cite a replacement, open a second window and force the 409 path. Reload offline, inspect history, export a local review, compare with CLI. Add 20 only after its fixture contains a real synthetic requisition. W3 implements every remaining screen and replaces no working route with a placeholder.

## Deployment, roles and recovery

Local mode binds only to loopback with a fresh session, strict Host and Origin allowlists, no wildcard CORS, CSRF protection and no credentials in URLs. Disable remote analytics. Desktop selects a random port and passes a per-launch capability over a private channel. Verify packaged service integrity, implement startup timeout, controlled shutdown, crash restart, orphan prevention and version compatibility. Use native file permissions and test Windows ACLs, locking and non-replacing publication on Windows itself. Disable unsafe writes until supported. Test Intel and Apple Silicon where claimed. Rehearse installation, migration, update rejection and downgrade against backups.

Firm mode requires authenticated sessions, MFA policy, session expiry, server-side matter membership and least privilege. An assigned assistant can create observations and drafts. The responsible practitioner can record decisions on assigned files. An independent supervisor handles exceptional approvals. Auditors read only authorised logs. Administrators manage configuration without implicit file access. Test denied direct links, exports, background jobs, search, role revocation and conflicting representations. Provide an approved incident, retention, legal hold and recovery policy before pilot. Agree recovery time and maximum loss with the firm, then time an isolated restore and reconcile all hashes, tasks and access policies.

For LEAP, first map reference, property, parties, document version, task owner, due basis and external ID to synthetic offline records. Match by firm and immutable external ID. Reject fuzzy matches and secret fields. Show a preview of inserts, updates, conflicts and exclusions. Test two imports, revoked permission and local edit since last sync. No credentials, uploads, provider-specific endpoint assumptions or live writes in this phase. Apply the same minimum disclosure rules to litigation and contract handoffs.
