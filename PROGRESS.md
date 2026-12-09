# QueueLess progress

Milestones 0 through 2 are implemented as of 7 December 2026. Milestones 0 and 1 were merged in GitHub PR #1 at `5c259a6`. The project owner reviewed Milestone 2 in Cloud Desktop, manually tested its customer and operator workflows, and approved publishing Milestone 2 with the 2.1 refinements. The feature branch targets `main` for review.

## Delivered

- Preserved the responsive landing page, salon demo and original API endpoints. The salon adapter now uses the core engine.
- Added independent service queues, multi-organization and branch catalog support, counter reservations and the complete six-state token lifecycle.
- Added a heap-based wait estimate, bounded recent activity, status counters and service sessions.
- Added a development-only college simulator with customer, operator and monitoring views.
- Refined the shared token card, customer service selection, operator actions, monitoring, and responsive spacing. Added a single salon snapshot so the waiting total and token position describe the same point in time.
- Documented the state machines, queue and counter APIs, estimates, transaction boundary and database migration plan.

## Verified

| Check | Result |
| --- | --- |
| Baseline | All 12 existing tests passed and remain unchanged. |
| Backend | All 24 tests passed, including the new salon snapshot regression. Ruff and syntax compilation passed. Starlette still supports the installed HTTPX test client and emits a deprecation warning recommending a different package. Test dependencies remain pinned. |
| Frontend | TypeScript and the Vite production build passed. |
| Cloud Chromium | At 390, 768, 1024 and 1440 px, verified landing navigation, two independent queues and counters, full service lifecycle, no-show, cancellation, counter availability controls, live monitoring, token refresh, invalid operations, empty queues and unavailable API handling. |
| Compatibility | At all four widths, the salon demo verified join, cancellation, heading spacing, and a live position #1 with two waiting customers and a zero-minute estimate. The simulator also verified keyboard selection, visible focus, confirmation dismissal, and the unavailable estimate with no eligible counter operating. |

## Preview and limitations

- In Cloud Desktop Chromium, open `http://localhost:3000/simulator`. The frontend proxies `/api` to one FastAPI worker on port 8010.
- Demo state is shared within the process and resets at restart. Operator controls are unauthenticated and excluded from production. Use fictional data.
- The estimate assumes currently operating shared counters will work on the selected service after finishing their existing assignments.
- Supabase, persistent concurrency guarantees, authentication and WebSockets are future milestones.

Milestones 2 and 2.1 were merged in PR #2 at `823b38a`.

## Milestone 3 closure review

PostgreSQL persistence, versioned migrations, repeatable fictional seed data and Windows ARM64 support are implemented. PR #3 is prepared for owner review and merge approval.

### Project owner verification on Windows and Supabase

- Native Windows ARM64 with Python 3.11.9, Node.js 24.19.0 and PowerShell 5.1. The owner confirmed MSYS2 CLANGARM64 installation, the PostgreSQL client package, Python dependency installation, `pip check` and native Psycopg import.
- The Mumbai Supabase Session pooler passed the secure connection check using native ARM64 libpq and the separately stored `prod-ca-2021.crt` trust root. TLS verification remained enabled.
- The owner ran `.\.venv\Scripts\python.exe -m pytest -m postgres` and reported exactly `5 passed, 26 deselected, 1 warning in 26.04s` against live Supabase. The warning is Starlette's deprecation of HTTPX with TestClient. A test-client migration is a non-blocking maintenance item.
- Migration reported `Applied migrations: 1.` and seeding reported `Fictional demo catalogs are ready.`
- The homepage and Northfield College simulator loaded through React on port 3000 and FastAPI in PostgreSQL mode on port 8010. The owner joined Admission enquiries, called the token and started service. After restarting the backend and refreshing, the owner saw the persisted queue data and completed service.

### Codex closure checks

- On Python 3.11.9, 32 tests passed, including six disposable PostgreSQL 16.2 integration tests. The sixth verifies migrations with Windows or Unix line endings, including previously recorded Windows checksums. Actual SQL edits still fail the checksum check. The original migration file was preserved.
- Ruff lint, Python compilation, TypeScript, Vite and Git whitespace checks passed. The Ruff format check flagged 18 files, with 12 already flagged on `main`. Repository-wide formatting was kept out of this milestone.
- Fresh Chromium checks verified the salon and college flows at 390 px and 1440 px against disposable PostgreSQL. Previous Cloud verification also checked that the same HTTP token snapshot survived a Uvicorn restart.
- Local PostgreSQL grants verification confirmed that PUBLIC and simulated Supabase API roles cannot use or create objects in the application schema. Keep `queueless` out of Supabase's Data API exposed schema settings. Live Supabase results above were supplied by the owner.

### Remaining limitations

The repository loads an organization's history and serializes its operations under one lock. That suits demo-sized datasets. Targeted queries, more granular locks, least-privilege database roles, authentication and RBAC remain future work. Operator endpoints are development-only. Milestone 4 awaits separate approval.

## Milestone 4 closure review

Milestone 3 merged in PR #3 at `dd10d39d`. Milestone 4 adds Supabase Auth, PostgreSQL organization roles, and protected queue operations. PR #4 merged at `f524e6c`.

### Owner-verified on Windows ARM64 and live Supabase

- Installed backend Auth and frontend dependencies, verified PostgreSQL connectivity, and applied migration `0002_identity_access.sql`.
- Configured ES256/JWKS, registered a real user, confirmed the verification email and verified the authentication redirect and automatic session. Verified session restoration after refresh, logout and manual email/password login.
- Verified zero initial organization memberships. Created a private test organization, bootstrapped its first administrator using the trusted CLI, and confirmed HTTP 200 from `GET /api/v1/me` and the protected Organization admin page.

### Verified independently in Codex

- All 39 tests passed on Python 3.11.9, including ten disposable PostgreSQL integration tests. Local Auth fixtures covered signed JWT validation and key rotation. Role tests covered customer token ownership, assigned counters and branch restrictions, administrator permissions, cross-organization denial, demo isolation, and Milestone 3 migration compatibility.
- Closure fixed an administrator provisioning edge case. A create request with an existing organization UUID and a different name now fails before granting access. The existing organization and its memberships stay intact.
- Ruff lint, Python compilation, TypeScript checking, production builds and Git whitespace checks passed. There is no frontend lint script. Chromium passed at 390 px and 1440 px using an intercepted Auth provider and the disposable API and database. Both public demos passed.
- The Starlette HTTPX TestClient deprecation remains. One run also emitted a Pydantic alias metadata warning during a concurrent FastAPI test.

Live multi-user RBAC and private counter assignment remain pending. These are covered by automation only. The owner chose to defer further hosted test accounts. The live database remains owner-managed.

## Milestone 5 customer dashboard

- Customers can select an organization, branch and service, see queue availability and estimates, join, refresh their digital tokens, confirm cancellation while waiting, and browse recent history.
- The dashboard uses verified customer membership and token ownership. All active tokens and up to 25 terminal tokens appear for the selected organization. Switching organizations or signing out clears the displayed data.
- All 41 backend tests passed on Python 3.11.9, including 12 disposable PostgreSQL integration tests. These covered customer role and token ownership, organization boundaries, queue restrictions, estimate and position changes, cancellation, and bounded history. Starlette emitted the existing HTTPX TestClient deprecation warning.
- Chromium verified customer and demo flows at 390 px and 1440 px against the local API and disposable PostgreSQL with a simulated Auth provider. The checks exercised selection, closed queues, joining, refreshing, cancellation, history, role restrictions, and organization and account switching.
- The dashboard uses manual refresh. Live customer dashboard verification, live multi-user RBAC and private counter assignment remain pending. No migration is required for Milestone 5.

### Milestone 5 closure review

- A conflicting join or cancellation now reloads authoritative queue and token state. An authorization denial clears the displayed snapshot and any prior success message.
- All 42 backend tests passed, including 13 disposable PostgreSQL integration tests. The new regression test checks that an already-issued JWT loses customer snapshot, join, refresh and cancel access after membership revocation, even if its user still holds the administrator role. Ruff, compilation, TypeScript, the production build and Git whitespace checks passed. The existing Starlette TestClient deprecation warning remains.
- Chromium at 390 px and 1440 px passed with simulated Auth and disposable PostgreSQL. The closure checks covered reload and session renewal, keyboard service selection and focus, cancellation conflict recovery, authorization failure and retry, organization and account switching, and both public demos.
- The live Milestone 4 results above came from the owner. Hosted Milestone 5 verification, multi-user RBAC and private counter assignment remain deferred. Draft PR #5 awaits owner approval.

## Milestone 6 operator and administrator dashboards

Milestone 5 merged in PR #5 at `583e0a4`. Milestone 6 adds private staff workspaces, manual refresh, operator dispatch and availability, organization configuration, scoped membership and assignment management, and operational counts.

- The operator workspace shows active branch assignments, eligible queue counts and up to five upcoming tokens. Dispatch checks the expected FIFO head under the organization lock. Token transitions confirm the currently assigned token. The response carries no account emails or participant identifiers.
- The administrator workspace preserves token history and rejects changes that would strand active work. A used counter-service link remains in place to satisfy the existing historical foreign key. The last operator cannot be removed from a counter with a called or in-service token until a replacement is assigned or the work ends.
- No migration or hosted change is required. Owner-verified live Milestone 4 remains separate from Milestone 6 local verification. Live Milestone 5, multi-user RBAC, private counter assignments and the Milestone 6 hosted workflow remain deferred.

Verified with 44 backend tests, including 15 disposable PostgreSQL tests. Ruff, Python compilation, TypeScript, Vite production build and Git whitespace checks passed. The suite emitted the Starlette TestClient deprecation and an intermittent Pydantic alias warning in an existing concurrent test. No frontend lint script is configured.

Chromium passed at 390 px and 1440 px with simulated Auth and disposable PostgreSQL. It exercised administration and catalog setup, member grants and assignments, customer join, operator dispatch and service, customer history, administrator totals, cancellation, no-show, availability, role denial, assignment revocation and both public demos. It also checked organization and account changes, access-denial recovery, keyboard focus, overflow and console errors.

### Milestone 6 closure review

- Separated catalog create and update routes so a create request cannot select an existing row through its query string. Private errors now carry the same no-store header as successful private responses.
- Staff workspaces reset when the role changes and suppress follow-up reads and feedback after cancellation. The verified profile remains the access-token boundary.
- The complete suite passed with 46 tests, including 17 disposable PostgreSQL integration tests. Added coverage for private error caching, catalog route separation, and handing off an in-service token while revoking assignment and operator access from a user who retains the customer role.
- Fresh Chromium runs at 390 px and 1440 px repeated the complete local three-role workflow and both demos. Additional checks exercised a delayed response during organization switching, session renewal on reload, and preserving form values after a conflict. Hosted verification remains deferred.

## Milestone 7 real-time updates and smart notifications

Milestone 6 merged in PR #6 at `73d76e7`. Milestone 7 adds protected SSE invalidations for the customer, operator and administrator workspaces. REST remains authoritative. The browser reconnects, reloads missed state and shows sync time, connection state and a manual fallback. Existing queue transitions and operator concurrency protections are preserved.

Migration `0003_realtime_notifications.sql` adds a committed organization revision and an ownership-constrained customer inbox. Lifecycle events and approaching-turn alerts commit with tokens. Read state persists, the inbox returns up to 30 records, and browser alerts require explicit permission. QR is optional and outside the remaining roadmap.

- All 50 backend tests passed, including 21 disposable PostgreSQL tests. Tested upgrades from Milestone 6, notification lifecycle and ownership, deduplication, read state, rollback, heartbeat, expiry, scope, revocation and cleanup. Ruff, Python compilation, TypeScript, the Vite production build and Git whitespace checks passed. Starlette emitted its TestClient deprecation warning, and an existing concurrency test emitted an intermittent Pydantic alias warning.
- Chromium at 390 px and 1440 px passed with simulated Auth and disposable PostgreSQL. Separate contexts exercised admin setup, four customers, live operator and admin updates, approaching and called alerts, offline recovery, session renewal on reload, notification read state, assignment revocation and both demos. Supplemental checks verified manual fallback, denied browser-alert permission and same-tab account isolation. Browser-alert delivery used a simulated Notifications API.
- Hosted Supabase was untouched. Live Milestone 5 verification, multi-user RBAC, private counter assignments, hosted Milestone 6 and live Milestone 7 remain deferred. See [connection behavior, limits and future verification](docs/realtime.md).

### Milestone 7 closure review

- Stream admission is released when the client disconnects before headers, stalls a send, or loses database access. Added time-bounded coverage for the failure paths. The three-second scoped read remains suitable for the tested small datasets. Projection cost and total connections should be measured before staging scale-up.
- Workspaces flag a stale snapshot even when SSE is connected and retain a mutation receipt if the follow-up read fails. Browser notifications detect new inbox IDs without depending on clock synchronization and continue to use cross-tab deduplication.
- All 51 backend tests passed, including 22 disposable PostgreSQL tests. Ruff, compilation, TypeScript, Vite and Git whitespace checks passed. The existing Starlette TestClient deprecation and intermittent Pydantic alias warnings remain. Migration 0003 and earlier migration SQL are unchanged from their reviewed revisions.
- Fresh Chromium runs at 390 px and 1440 px repeated the local multi-context workflow and both demos. Added checks for deduplication across two tabs sharing browser storage, a simulated fast device clock, a failed snapshot while SSE remains live, and manual fallback. Browser-alert delivery used a simulated Notifications API.

## Milestone 8 analytics and intelligent wait prediction

Milestone 7 merged in PR #7 at `bbd04a1`. Administrators can query historical arrival cohorts by date, timezone, branch, service and counter. Reports return demand, actual first-call wait, service duration, outcomes and workload aggregates from PostgreSQL. Migration 0004 adds the cohort index and immutable join snapshots. Earlier migration SQL is unchanged.

The default estimator remains the queue engine. Mixed synthetic demand rejected the validation-selected interaction Ridge candidate (23.950 min MAE against 22.808 min baseline). In a separately defined quiet synthetic simulation it beat the baseline (0.902 min against 1.955 min MAE) and passed the isolated demonstration gate. Operational deployment remains baseline-only. The evaluation report documents chronological splitting, label cutoffs, prediction coverage and scenario limitations.

- 57 backend tests passed, including 25 disposable PostgreSQL tests. Ruff, Python compilation, TypeScript, Vite and Git whitespace checks passed. The existing Starlette TestClient deprecation and intermittent Pydantic alias warnings remain.
- Chromium passed at 390 px and 1440 px with simulated Auth and disposable PostgreSQL. It exercised private catalog setup, customer issuance, operator service, live updates, notifications, analytics filters, empty periods, demonstration opt-in, ordinary estimate fallback and both public demos.
- A 10,000-token disposable benchmark measured a median 28.3 ms for the local 90-day aggregate, connection setup and response-model construction. Hosted Supabase was untouched. Hosted Milestones 5–8, live multi-user RBAC, private counter assignments, hosted SSE, multi-worker deployment and physical-device notifications remain deferred.

### Milestone 8 closure review

- The evaluation now shows paired ML-only versus baseline errors on covered rows, plus fallback-inclusive errors on all eligible rows. The closure replay preserved the split, candidate selection and quality thresholds. Mixed demand remains rejected. Quiet demand remains a local synthetic demonstration.
- Fixed the local-only gate to examine effective libpq host settings, added an inference failure fallback, and reject service and counter combinations from different branches. New cases cover daylight-saving transitions, malformed and expired artifacts, and equivalent metric populations.
- All 61 tests passed, including 26 disposable PostgreSQL integration tests. Migration checks, Ruff, Python compilation, TypeScript, Vite and Git whitespace checks passed. Both Chromium widths verified analytics, synthetic estimates, baseline behavior, the live workflow and the public demos. Hosted verification remains deferred.

## Milestone 9 release readiness and portfolio

Milestone 8 merged in PR #8 at `9f123a6`. Milestone 9 prepares a local portfolio preview and an owner approval checkpoint for hosted work.

- Hosted modes now require PostgreSQL, verified JWKS configuration and exact HTTPS frontend origins. Mutable demos, OpenAPI and synthetic inference stay outside hosted mode. Added liveness, request IDs, sanitized failure diagnostics, a guarded hosted frontend build, and proposed native Render and Netlify configurations. No historical migration was edited.
- Fresh baseline was 61 tests. The final local suite passed 71, including 26 disposable PostgreSQL integrations. Ruff, Python compilation, TypeScript, both Vite builds and Git whitespace checks passed. The Starlette TestClient deprecation remains. Updated PyJWT and pydantic-settings. Final npm and resolved Python dependency audits found zero known vulnerabilities.
- Chromium passed at 390, 768 and 1440 px, including cancellation, no-show, counter availability, authorized analytics, local synthetic demonstration and standard ETA. Axe scans of the landing and analytics views found no violations in the selected WCAG rule tags. A local hosted-build smoke test exercised its CSP, deep-link fallback, simulated Auth, authorized API requests and SSE fetch.
- Two Uvicorn processes shared disposable PostgreSQL and passed join and dispatch conflicts, cross-process SSE, durable notifications and restart. The 10,000-token probe measured customer snapshot p50/p95 of 204.3/365.8 ms for the sampled run. A disposable logical backup and restore recovered a token and its migration ledger.
- Hosted Supabase was untouched. No hosted migration, external deployment, Git tag or release was performed. Hosted 0003/0004, native Windows ARM64 execution of this revision, hosted Auth and private workflows, live SSE and physical-device notifications remain deferred. See the [release readiness and proposed release notes](docs/release-readiness.md).

## Milestone 10 · Product experience

- Replaced the prototype homepage with product discovery and separate customer and business sign-in. Developer demos remain under direct local-only routes.
- Added single-use business activation, draft setup, publication, public catalog search and atomic customer enrollment. Existing private catalogs and assignment rules are preserved.
- Added the isolated Windows ARM64 launcher and a loopback-only local sign-in provider for exercising the same product routes and role checks.
- Hosted migrations, Supabase callbacks and native Windows execution of the new launcher require separate verification. [Local product guide](docs/local-product.md) · [Activation and publication](docs/business-onboarding.md) · [Product screenshots](docs/product-screenshots.md)
- Chromium passed the business activation, catalog setup, assignment, publication, discovery, customer registration, queue issuance, role denial, call/start/complete, live history and analytics workflow at 390 px and 1440 px. Each evidence page passed the horizontal overflow assertion at both widths.
- Backend verification passed 83 tests, including 30 disposable PostgreSQL integration tests. Ruff, compilation, TypeScript, Vite, hosted build validation with fictional endpoints and Git whitespace checks passed. Pytest reported the existing Starlette TestClient deprecation and a Pydantic field-metadata warning.

## Milestone 10 · Product correction

The correction keeps the existing Windows launcher and makes the staff live queue and customer ticket the focus of the application. The public homepage has two role entries. Customer, business, and administration pages have task-specific navigation. Business registration captures a personal name and an activation code. Authenticated code preflight leaves activation unconsumed and confirms eligibility before local setup. The activation transaction still checks the code at redemption. An additive migration preserves existing local accounts and gives new accounts a display name. [Design review](docs/product-design.md) · [Queue feature preservation matrix](docs/product-feature-matrix.md)

Rendered Chromium workflows covered 390 px, 768 px and 1440 px with isolated PostgreSQL and separate signed owner and customer sessions. The original physical Windows launcher verification came from the owner. The corrected Linux preview applied only migration 0006 to the prior local database and repeated the migration successfully with zero changes. Hosted environments were untouched.

## Milestone 10 · Required entry and employee workflows

The landing page and both authentication journeys now use the requested direct routes and form controls. The isolated local system can atomically register a new business owner using a privately configured credential. Existing businesses enroll additional staff with email-bound, one-time invitations, and administrators assign their operational counters. Staff queue events record the employee who performed the action. Migration 0007 is additive. The Windows launcher retains its existing workflow, and hosted Supabase is untouched.
