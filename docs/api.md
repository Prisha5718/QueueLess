# Starter API

The API runs by default on port 8010. Swagger UI lives at `/docs` and OpenAPI at `/openapi.json`.

| Method and path | Result |
| --- | --- |
| `GET /` | App name and service links |
| `GET /api/v1/health` | Name, status, version, environment and database configuration status |
| `GET /api/v1/demo/queue` | Fictional business, waiting count, active counters and service-time assumption |
| `GET /api/v1/demo/queue/snapshot?token_id={uuid}` | Waiting count, counter count and optional token computed under one lock |
| `POST /api/v1/demo/queue/join` | 201 with a token, given a JSON body with a random UUIDv4 `participant_id` |
| `GET /api/v1/demo/tokens/{token_id}` | Current position, approximate wait and lifecycle state |
| `POST /api/v1/demo/tokens/{token_id}/cancel` | Terminal cancelled state |

Error responses include a string `detail`. Unknown tokens return 404, duplicate joins and disallowed transitions return 409, and invalid data returns 422. Cancelled tokens have null position and wait. A waiting token has a null wait if no counter is available. Demo routes exist only in development and test environments.

The snapshot takes an optional UUIDv4 query parameter. It returns a null token if the ID is absent or no longer exists. The total waiting count includes the requested token while it is waiting. Position counts only the token’s place in FIFO order. With an eligible idle counter, a zero-minute estimate can occur while the token is still waiting.

## College simulator

All paths below start with `/api/v1/demo/simulator` and are only registered in development and test mode. Swagger shows the request and response schemas. The salon routes remain available under the original paths.

| Method | Path | Result |
| --- | --- | --- |
| GET | `/dashboard` | Fictional organization and branch, services, counters, statistics and recent activity in one snapshot |
| GET | `/services` | Service catalog and queue summaries |
| GET | `/services/{service_id}/queue` | One service queue summary |
| POST | `/services/{service_id}/join` | 201 with an issued token. Body includes `participant_id` |
| GET | `/tokens/{token_id}` | Token details, lifecycle, position and estimated wait |
| POST | `/tokens/{token_id}/cancel` | Cancel a waiting or called token |
| GET | `/counters` | Counter states and assignments |
| GET | `/counters/{counter_id}` | One counter's state and assignment |
| POST | `/counters/{counter_id}/call-next` | Call the FIFO head for body `service_id`, or return JSON `null` for an empty queue |
| POST | `/counters/{counter_id}/service/{action}` | `start`, `complete`, or `no-show`. Body includes the expected `token_id` |
| POST | `/counters/{counter_id}/availability/{action}` | `pause`, `resume`, `close`, or `reopen` an eligible counter |
| GET | `/statistics` | Counts by token status and available counters |
| GET | `/events` | Up to 100 recent successful actions, newest first |

Resource identifiers are UUIDv4. Validation failures return 422, missing resources return 404, and duplicate or incompatible operations return 409. These errors have a string `detail`. Join accepts an anonymous UUID only. Requests from another browser session use the same development-process simulator data. Operator controls are unauthenticated and intended for local simulation.

## Database status

With PostgreSQL selected, health returns `storage: postgres` and `database: connected` when the database and base migration are reachable. Unavailable storage returns HTTP 503 with a safe description. The simulator dashboard includes `storage` for the UI persistence notice. Memory mode keeps the original health response and requires no credentials.

## Authenticated application

All listed routes use a verified Supabase Bearer token. The protected API is distinct from the demo endpoints. Organization-scoped paths start with `/api/v1/organizations/{organization_id}`.

| Method | Path | Access |
| --- | --- | --- |
| GET | `/api/v1/me` | Identity and effective memberships. Initializes an empty profile on first use |
| GET | `/services` | Customer organization queues or branches assigned to an operator |
| POST | `/services/{service_id}/join` | Customer joins as the verified subject |
| GET | `/tokens/{token_id}` | Customer reads their own token |
| POST | `/tokens/{token_id}/cancel` | Customer cancels their own eligible token |
| GET | `/counters` | Assigned operator counters |
| POST | `/counters/{counter_id}/call-next` | Assigned operator calls from an eligible service |
| POST | `/counters/{counter_id}/service/{action}` | Assigned operator starts or completes the specified assigned token |
| GET | `/members` | Organization admin lists members and roles |
| PUT | `/members/{user_id}` | Organization admin enables or disables a customer or operator membership |
| PUT | `/operators/{user_id}/assignments` | Organization admin enables or disables a scoped counter assignment |

See [Authentication and organization access](authentication.md) for configuration, bootstrapping and security boundaries.

## Customer dashboard snapshot

`GET /api/v1/organizations/{organization_id}/customer` requires a verified Bearer token and a customer membership in the selected private organization. It returns the organization, its active branches, services with queue availability and a prospective wait, all of the caller's active tokens, and the newest 25 terminal tokens with a `history_truncated` flag. Entries include branch and service names even if the branch was closed after issuance. Token ownership is derived from the verified subject. The response is marked `Cache-Control: no-store`.

The existing organization service-join and token cancellation routes remain the write paths. Manual refresh reads another dashboard snapshot. A prospective wait describes joining at the back of the current queue. A token's wait describes its actual position. Both are computed by the existing engine and can be unavailable when counters are closed.

## Operator and administrator workspaces

Paths below are relative to `/api/v1/organizations/{organization_id}`. All require a verified Bearer token, explicit role membership and a private active organization. Private responses use `Cache-Control: no-store`, including authorization, validation, and conflict errors.

| Method | Path | Scope and response |
| --- | --- | --- |
| GET | `/operator` | Operator. Assigned active-branch counters only, their current token, eligible services and waiting counts, up to five upcoming tokens per queue, and cumulative completed and no-show counts. |
| POST | `/counters/{counter_id}/call-next` | Assigned operator. Pass `service_id` and optionally `expected_token_id`. The dashboard always sends the displayed FIFO head. A changed head returns 409. |
| POST | `/counters/{counter_id}/service/{action}` | Assigned operator. `start`, `complete` or `no-show` with the current `token_id`. |
| POST | `/counters/{counter_id}/availability/{action}` | Assigned operator. `pause`, `resume`, `close` or `reopen` when the counter state permits it. |
| GET | `/admin` | Administrator. Catalog, current waiting/called/in-service and counter counts, cumulative terminal counts, scoped member roles and counter assignments. |
| POST / PUT | `/admin/branches` or `/admin/branches/{id}` | Administrator. Create or update `name`, `location` and `active`. Returns the branch UUID. |
| POST / PUT | `/admin/services` or `/admin/services/{id}` | Administrator. Create or update `name`, `branch_id`, `prefix`, `minutes`, `description` and `accepting`. Returns the service UUID. |
| POST / PUT | `/admin/counters` or `/admin/counters/{id}` | Administrator. Create or update `name`, `branch_id` and `service_ids`. Returns the counter UUID. |

Closing a service to new tokens allows dispatch to drain the existing queue. Branch deactivation requires all its tokens to be terminal. A service or counter stays in its original branch. Service prefixes are fixed after issuance. Counter-service links referenced by any token stay in place because the existing foreign key preserves that history. To stop using a historical link, close that counter or close the queue to new arrivals and drain it, depending on the operational goal. The API also keeps an eligible counter for a service with waiting tokens. Conflicts return 409 without a partial write.

## Live updates and customer inbox

All paths below are relative to `/api/v1/organizations/{organization_id}`. Private responses are marked `Cache-Control: no-store`.

| Method | Path | Behavior |
| --- | --- | --- |
| GET | `/events/{role}` | Bearer-authenticated SSE stream for `customer`, `operator` or `organization_admin`. Returns empty `ready` and `changed` events, heartbeat comments, and terminal `revoked` or `expired` events. |
| GET | `/notifications` | Verified customer. Latest 30 owned notifications and total unread count. |
| PUT | `/notifications/{id}/read` | Mark an owned notification as read. Foreign IDs return 404. |
| PUT | `/notifications/read-all` | Mark the caller's organization inbox as read. |

Refresh the REST snapshot after `ready` or `changed`. A connection limit returns HTTP 429. See the [live update and notification behavior](realtime.md).

## Administrator analytics

`GET /api/v1/organizations/{organization_id}/analytics` requires explicit administrator membership and uses a read-only snapshot. Optional filters are `days=1|7|30|90`, paired `start` and `end` ISO calendar dates, `timezone`, `branch`, `service` and `counter`. Unknown or foreign IDs return 404. The response includes cohort metrics, calendar arrivals, service, branch and counter aggregates, prediction monitoring, and local demonstration model metadata where enabled. See the [analytics definitions](analytics.md).

The customer dashboard preserves the current estimate fields. `prediction_method` identifies prospective baseline or synthetic demonstration estimates. `initial_wait_minutes` and `initial_prediction_method` describe the immutable join observation when available.

## Hosted health and response handling

`GET /api/v1/live` checks process liveness without database access. `GET /api/v1/health` checks the configured database and current migration ledger in hosted mode. Hosted staging and production disable the OpenAPI and interactive documentation routes. Use the development OpenAPI view for parameter and payload schemas.

Private requests use an Authorization Bearer header. For example, with an already configured local API and a fictional organization identifier, request `GET /api/v1/organizations/00000000-0000-4000-8000-000000000001/customer` using your own session in the browser. Typical failures include 401 for missing or rejected authentication, 403 for insufficient role or assignment, 404 for unavailable resources, 409 for conflicting queue actions, 422 for invalid input, 429 for SSE admission, and 503 for unavailable storage or authentication infrastructure. The generated `X-Request-ID` is safe to reference in operational troubleshooting.

## Business product routes

- `GET /api/v1/businesses` lists published active organizations. Optional filters are `q`, `location`, `category`, `open_only` and `offset`. A response contains up to 20 rows and a `more` flag.
- `GET /api/v1/businesses/{id}` returns the public catalog, with active branches and services, their public descriptions and aggregate waiting counts.
- `POST /api/v1/businesses/activation/check` verifies authenticated, email-bound code eligibility without consuming the code. It shares the redemption rate limit.
- `POST /api/v1/businesses/activation` redeems an activation code against a verified identity and creates a draft business.
- `POST /api/v1/businesses/{id}/services/{service_id}/enroll` joins a published service using an authenticated identity. The membership and token commit together.
- Under `/api/v1/organizations/{id}`, `GET/PUT /publication` and `PUT /business-profile` require current organization administrator membership. `PUT /owner-assignment` additionally requires the activation owner and an operator membership.
- `POST /api/v1/local/register` and `POST /api/v1/local/login` exist only with explicit loopback development configuration.

[Activation and enrollment rules](business-onboarding.md)
