# QueueLess queue feature preservation

The baseline is the salon demonstration and college queue simulator on merged Milestone 9. The correction uses the existing authenticated queue engine instead of rendering either simulation in the product. The old demo screens are available only from the Vite development server by direct developer URLs.

## Customer

All private requests below are scoped under `/api/v1/organizations/{organization_id}` and authenticated. Public discovery is under `/api/v1/businesses`.

| Original feature | Current page and operation | Verification |
| --- | --- | --- |
| Refresh and choose service | Discovery, business details and My queues. `GET /businesses/{id}` and private `GET /customer` | Browser and PostgreSQL |
| Queue availability and waiting count | Service card and authenticated queue picker. The same endpoints return current service summaries | Browser and PostgreSQL |
| Available and operating counters | Service card and authenticated queue picker | Browser and PostgreSQL |
| Join and issue a token | Public listing joins via `POST /businesses/{id}/services/{id}/enroll`. Member joins use private `POST /services/{id}/join` | Browser and PostgreSQL, including rollback and duplicate coverage |
| View token, status, position and estimated wait | My queues, private `GET /customer` and `GET /tokens/{id}` | Browser and PostgreSQL |
| Refresh, cancellation and queue progression | My queues, private `GET /customer`, `POST /tokens/{id}/cancel` and scoped customer event stream | Browser progression, PostgreSQL cancellation and reconnect |
| Customer activity after service | History and Notifications use private `GET /customer`, `GET /notifications` and read endpoints | Browser and PostgreSQL |

## Business operator

| Original feature | Current page and operation | Verification |
| --- | --- | --- |
| Choose counter and eligible service | Live queues, private `GET /operator` | Browser and PostgreSQL |
| Counter state, waiting count and assigned token | Live queues, private `GET /operator`. FIFO preview adds join time and position, with no customer identity fields | Browser and PostgreSQL |
| Call next | Private `POST /counters/{id}/call-next` with expected token | Browser and PostgreSQL, including conflicting calls |
| Start or complete | Private `POST /counters/{id}/service/{action}` bound to the assigned token | Browser and PostgreSQL |
| Mark no-show | Same service endpoint with `no-show` after confirmation | PostgreSQL |
| Pause, resume, close or reopen | Private `POST /counters/{id}/availability/{action}` | PostgreSQL and queue state tests |
| Refresh and monitor activity | Live queues uses `GET /operator` and scoped operator SSE. Administrator analytics is a separate page | Browser and PostgreSQL |

The product excludes fabricated arrivals, shared demo resets, unscoped controls and fictional catalogs. Analytics uses observed records. The public detail page calculates the rule-based estimate for bounded catalogs and displays unavailable when the estimate cannot be safely calculated while serving an anonymous request. Signed-in queues retain their existing estimate behavior.
