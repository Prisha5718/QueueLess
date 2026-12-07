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

Review the pull request before merging. Milestone 3 awaits separate approval.

## Milestone 3 checkpoint

PR #2 was merged at `823b38a` before this milestone. The PostgreSQL adapter, private schema, checksum-tracked migrations, repeatable fictional seed and Windows integration guide are implemented. Milestone 3 awaits live Supabase verification.

- **Python:** 26 non-database tests and five PostgreSQL integration tests passed. The full suite also passed on Python 3.11.9. Ruff and Python syntax compilation passed. The existing HTTPX TestClient deprecation warning remains.
- **Database:** The five integration tests used a disposable loopback PostgreSQL 16.2 instance in Cloud. They covered migration and seed repeatability, schema isolation, lifecycle and FIFO, two independent connection races, rollback after an event write failed, and persistence from a fresh backend process.
- **Frontend:** TypeScript, Vite build and 390 px / 1440 px Chromium flows passed with the same local PostgreSQL instance. An HTTP token snapshot also retained its token and position across a Uvicorn restart.
- **Live gate:** The Supabase Session pooler has no verified native TCP route from Cloud. Windows TLS authentication, isolated integration tests, and the live restart check remain pending. No Supabase credentials or schema changes were used in Cloud.


### Windows ARM64 dependency follow-up

- PyPI has no non-yanked Windows ARM64 wheel for `psycopg-binary`. Native Windows ARM64 now selects the pure-Python Psycopg 3 distribution and uses an externally provided ARM64 libpq. Linux and conventional Windows x64 keep the bundled driver.
- The Windows guide documents the native MSYS2 client package, a credential-free DLL import check, and a separate x64 emulation fallback. Cross-target wheel resolution and Linux runtime testing verify parts of the setup. A successful native installation on the owner's Windows laptop and live Supabase verification are pending.
