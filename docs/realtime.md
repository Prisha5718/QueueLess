# Live updates and queue notifications

Private customer, operator and administrator dashboards use authenticated Server-Sent Events. Browser mutations remain REST requests and REST snapshots remain authoritative. A stream carries only `ready`, `changed`, `revoked` or `expired` with an empty JSON object, plus heartbeat comments. The request uses the existing Bearer header. There are no JWTs in URLs, cursors with tenant data, or private records in event frames.

## Committed change detection

Migration `0003_realtime_notifications.sql` adds a transactional organization revision and the customer inbox. Triggers bump the revision for relevant queue, catalog, role and assignment changes in the same commit as those changes. Once every three seconds, a short read-only transaction rechecks current membership and observes the latest revision. On change, the server compares the authorized projection. Customers see their own tokens and scoped queue information, operators see their assigned active branches and eligible queues, and administrators see their organization. An assignment removal changes or empties the operator projection. A membership removal closes its stream. JWT expiration is enforced by the verified expiry and rechecked before delivery.

Per process, the application admits 32 browser streams, up to four per user, with at most four concurrent observation reads. Database connections are short-lived and close before events are emitted. The normal revocation window is one observation interval plus a database read. Delayed or failed database checks produce no new private projection. Connection and statement timeouts apply. A server under broader load also needs ingress connection and rate limits. There is no event backlog. A write that stalls for 15 seconds ends the response and releases its admission slot. Reconnecting browsers read a fresh snapshot.

This uses committed SQL reads instead of session-level LISTEN/NOTIFY. It needs no dedicated listener connection or broker and fits the existing Session pooler setup. Processes can read the same committed database revision independently. Limits are per process, and multi-worker deployment and throughput have not been verified. Larger datasets will need fewer repeated projections and more targeted queries. The existing repository still reconstructs organization state when a projection changes.

## Client lifecycle

The browser coalesces invalidations and fetches authorized snapshots. It reconnects with capped exponential backoff and jitter after temporary failures, reconnects on network return, and rechecks on visibility changes. A missing heartbeat times out the stream after 25 seconds. On connection establishment it fetches an authoritative snapshot to recover missed changes. It stops retrying on authorization denial or token expiry and waits for refreshed credentials or a new workspace. Account, role, token and organization changes cancel obsolete requests. Active submissions take precedence over background snapshots. Admin forms keep mounted input fields during background updates. Concurrent edits to a catalog record continue to use the existing last-accepted-write behavior.

Manual refresh remains available. Each workspace shows the connection state and last successful snapshot time. Queue position and estimates still come from the queue engine.

## Customer inbox and alerts

The repository writes the inbox in the same transaction as token changes. A joined, called, in-service, completed, cancelled or no-show transition creates one record per token and event kind. One approaching-turn record is created the first time a waiting token is among the first three FIFO entries, including on join. A unique constraint deduplicates alerts. Existing historical tokens are preserved and receive notifications for future transitions. Approaching checks examine only the first three waiting entries of affected services.

The inbox returns the latest 30 records and the total unread count. Individual and bulk read actions are idempotent. Ownership is constrained to the token's organization and authenticated profile. Losing customer membership removes inbox access even with a previously issued JWT. The records are retained without automatic pruning in this milestone. Closing or reopening the browser does not reset read status.

Browser alerts are opt-in from the notification panel and use the standard Notifications API in secure contexts. The browser must grant permission. The application opt-out works independently of that permission. Alerts carry a generic message. The first inbox snapshot establishes which notifications the browser has already seen. Later snapshots detect new IDs independently of the device clock. A bounded local record and Web Locks deduplicate alerts across tabs where available. Delivery is best effort while the page is open. Browser background delivery and delivery after closing the app are unsupported.

## Future owner verification on Windows ARM64

Use the existing Windows ARM64 setup, Session pooler, verified TLS and ES256/JWKS instructions. With explicit owner approval, back up the approved development database, confirm the existing migration ledger, then run `.\.venv\Scripts\python.exe -m app.db migrate` from `backend`. Confirm the migration succeeded and start the existing backend and frontend. Use approved separate test profiles and a private catalog to observe live queue positions, operator updates, alerts and inbox persistence. Verify disconnect and recovery before testing an HTTPS staging proxy. Proxy buffering must be disabled for SSE, and its idle timeout must allow heartbeats. Use a reviewed backup or forward migration if recovery is needed. Do not edit previously applied SQL.

The owner's Milestone 4 authentication checks are the live evidence to date. Live Milestone 5, multi-user RBAC, private assignments, hosted Milestone 6 and live Milestone 7 remain deferred. Physical-device browser alerts and hosted SSE behavior have not been verified.

Milestone 9 verified cross-process invalidation and restart recovery on two local Uvicorn processes sharing disposable PostgreSQL. Admission limits are per process. The proposed initial deployment uses one worker. Hosted SSE, hosted multi-worker operation and physical-device browser alerts remain pending. See [the local process probe](performance.md).
