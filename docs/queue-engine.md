# Core queue engine

The simulator seeds Northfield College, its Main Campus branch, four services and four counters. Each service has an independent FIFO. The catalog can store multiple organizations and branches. A counter can serve several configured services within its branch, with the operator selecting one service before calling next.

## Domain and storage

| Record | Responsibility |
| --- | --- |
| Organization, branch, service | Catalog hierarchy, active flags, queue admissions, token prefix and default duration |
| Counter | Supported services, lifecycle state and current token |
| Token | UUID, queue-scoped display number, anonymous participant UUID, catalog references, assigned counter and lifecycle timestamps |
| Service session | Start, completion and actual duration |
| Queue event | Successful transitions, timestamp and safe references for the activity feed |
| MemoryStore | Catalog, queue indexes, tokens, sessions, recent duration samples and process lock |

Domain records are immutable dataclasses. The engine replaces records under its storage lock. API responses omit participant UUIDs. Time is recorded in UTC. Display numbers are unique within a service for the process lifetime. For example, `DOC-001` is the first document-collection token.

## Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Waiting: Join
    Waiting --> Called: Call next
    Waiting --> Cancelled: Cancel
    Called --> InService: Start
    Called --> NoShow: Mark no show
    Called --> Cancelled: Cancel and release
    InService --> Completed: Complete and release
    Cancelled --> [*]
    NoShow --> [*]
    Completed --> [*]
```

```mermaid
stateDiagram-v2
    [*] --> Available
    Available --> Reserved: Call next
    Reserved --> Busy: Start
    Reserved --> Available: No show or cancellation
    Busy --> Available: Complete
    Available --> Paused: Pause
    Paused --> Available: Resume
    Available --> Closed: Close
    Paused --> Closed: Close
    Closed --> Available: Reopen
```

A participant can hold one active token per service. A called token reserves a counter. Start, complete and no-show requests include the expected token ID, so a delayed request cannot act on a replacement assignment. A repeated or invalid transition returns a conflict and records no new event. An empty call-next returns a successful empty result. Terminal tokens retain their history, and the customer may join again.

## Scheduling and estimates

Joining appends to a deque. Call-next takes the head under the same lock that reserves the counter and updates the token. Cancel removes a waiting token from the deque or releases the reservation of a called token. Position is the one-based deque index.

For an estimate, build a min-heap of eligible operating counters' next availability in seconds. An available counter contributes zero. A reserved counter contributes the expected full duration of its assigned service. A serving counter contributes the expected duration minus elapsed time, bounded at zero. Paused and closed counters are excluded.

Walk the waiting positions ahead of the target. Each position adds its service's expected duration to the earliest available counter. The smallest remaining time, rounded up to a whole minute, is the target token's estimated wait. Without an operating counter, return an unknown estimate. An estimate uses the default service duration until three positive completed sessions are available, then uses the arithmetic mean of up to ten recent positive durations for that service.

For example, if two document desks will be free in 2 and 4 minutes and one customer is ahead, the customer ahead goes to the first desk at minute 2. With a five-minute service time, that desk becomes free at minute 7. The target can use the second desk at minute 4. A reserved counter can have a longer real wait if a called customer delays arrival. The estimate assumes shared counters serve the selected queue after their current assignment and omits competing future queues, queue policy delays and operator response times. The estimate is approximate.

## Complexity and concurrency

Let `n` be the service queue length, `k` the number of eligible counters and `a` the number of waiting tokens ahead of the target.

| Operation | Time |
| --- | --- |
| Token dictionary lookup, duplicate set check, FIFO append or pop | Average or amortized O(1) |
| Join and waiting-token read including position and estimate | O(n + k + a log(max(2, k))) |
| Call-next, service transitions and counter changes | Average O(1) |
| Cancel a waiting token | O(n) |
| Recent-duration mean | O(1) with a fixed ten-sample window |

The heap takes O(k) extra space. Storage is linear in retained tokens and sessions plus the catalog and its service-to-counter mappings. Event history is bounded to 100 entries. Token and session history remains in memory until restart.

One process lock protects multi-record writes and consistent snapshots. Selection, assignment, state changes, statistics, and event recording occur in one critical section with no async I/O. Run a single Uvicorn worker. For Milestone 3, move the transaction boundary into PostgreSQL and enforce active-token uniqueness, tenant relationships, counter ownership and queue ordering with constraints and transactional operations. The in-memory repository gives these changes a clear boundary while retaining the domain lifecycle policy.
