# QueueLess progress

Milestones 0 through 2 are implemented as of 7 December 2026. Milestones 0 and 1 were merged in GitHub PR #1 at `5c259a6`. Milestone 2 is a local feature branch awaiting visual review and publication approval.

## Delivered

- Preserved the responsive landing page, salon demo and original API endpoints. The salon adapter now uses the core engine.
- Added independent service queues, multi-organization and branch catalog support, counter reservations and the complete six-state token lifecycle.
- Added a heap-based wait estimate, bounded recent activity, status counters and service sessions.
- Added a development-only college simulator with customer, operator and monitoring views.
- Documented the state machines, queue and counter APIs, estimates, transaction boundary and database migration plan.

## Verified

| Check | Result |
| --- | --- |
| Baseline | All 12 existing tests passed and remain unchanged. |
| Backend | All 23 tests passed. Ruff and syntax compilation passed. Starlette emitted one HTTPX TestClient deprecation warning. |
| Frontend | TypeScript and the Vite production build passed. |
| Cloud Chromium | At 1440px and 390px, verified landing navigation, two independent queues and counters, full service lifecycle, no-show, cancellation, counter availability controls, live monitoring, token refresh, invalid operations, empty queues and unavailable API handling. |
| Compatibility | The original salon demo passed the desktop and mobile join, wait, refresh, cancellation and unavailable-API checks. |

## Preview and limitations

- In Cloud Desktop Chromium, open `http://localhost:3000/simulator`. The frontend proxies `/api` to one FastAPI worker on port 8010.
- Demo state is shared within the process and resets at restart. Operator controls are unauthenticated and excluded from production. Use fictional data.
- The estimate assumes currently operating shared counters will work on the selected service after finishing their existing assignments.
- Supabase, persistent concurrency guarantees, authentication and WebSockets are future milestones.

Review the simulator before approving publication. Milestone 3 awaits separate approval.
