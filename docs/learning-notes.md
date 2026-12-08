# Milestones 0 and 1 learning notes

When someone clicks Join demo queue, the React `Demo` sends a generated UUID to FastAPI. Pydantic validates the JSON and `DemoQueue.join` appends the token ID. The API returns a human-readable number and a separate random UUID for lookup. `TokenCard` renders the response.

A deque stores FIFO order. The dictionary provides average O(1) lookup and the set gives average O(1) duplicate detection. The deque append is O(1), while locating a waiting token to calculate position and removing a cancelled token are O(n). Tokens use O(n) memory relative to all tokens issued since startup, including cancelled ones. A lock gives coherent reads and writes within one process.

The first two customers can be served immediately in the demo's two-counter model. With three people ahead, integer division puts a customer one eight-minute service batch away. The model assumes idle counters at the start, equal service times and no operators calling tokens. If no counter is open, the estimate is unknown.

```mermaid
stateDiagram-v2
    [*] --> Waiting: join
    Waiting --> Cancelled: cancel
    Cancelled --> [*]
```

Run the checks in the README to see how domain tests and API tests complement each other. In an interview, explain why a set and deque coexist, why positions change when someone cancels, why a public ticket number differs from an internal UUID, and why a thread lock cannot enforce uniqueness across servers. The planned database will move cross-process guarantees into constraints and transactions.

## Milestone 2

Follow a call-next request from the React operator view to the Vite proxy and FastAPI route. After validating identifiers, the engine reads the first deque entry, reserves the counter, changes the token to called, updates monitoring counts and records an event under one lock. The route sends a token snapshot back to the browser. A refresh reads the latest backend state for every token saved in that tab.

The state machine answers whether an action is legal. The lock makes the answer and the resulting write indivisible across backend threads. Both are required. With only a state check, two requests could see the same available counter before either writes a reservation. With only a lock, the engine could still perform illegal transitions in sequence.

For interview practice, explain why a deque is a good fit for removing the oldest customer, why it still needs a scan for arbitrary cancellation, and how a heap chooses the next counter without sorting the full counter list for each waiting customer. Then explain how PostgreSQL transactions and unique constraints could preserve those guarantees after adding more workers.

Domain diagrams, a worked heap example and complexity details are in [Core queue engine](queue-engine.md).

## Milestone 5 — One customer snapshot

The customer screen reads a single organization snapshot so the catalog, waiting counts and token cards describe the same transaction. The backend derives identity from the Bearer token and includes only that subject's token records. Estimates reuse the queue engine's calculation with the number of people already waiting when previewing a new join. The active feed includes waiting, called and in-service tokens. Completed, cancelled and no-show tokens move to a newest-first history with a 25-record response limit.

The repository still loads organization history to recreate the engine, so the response limit does not bound the underlying database work. Index-backed pagination and targeted reads can follow when real usage calls for them.

## Milestone 6 — Staff commands and configuration

The operator snapshot shows the first five eligible waiting tokens. Sending the observed FIFO head with call-next gives the server a precondition it can recheck under the organization lock. A concurrent request either sees the same head and dispatches it, or observes the changed head and refreshes. Start, complete and no-show validate the assigned token in the same transaction.

Catalog updates share that lock. PostgreSQL links each dispatched token to its counter-service relationship, so removing a used relationship would damage history. Keep that link and manage availability through queue acceptance and counter state. Admin and operator metrics show all-time terminal counts plus current queue and availability counts. The repository still rebuilds organization state for each request, so bounded FIFO previews limit the response size while underlying work grows with organization history.

## Milestone 7 — Invalidation and durable notifications

SSE lets the server say that an authorized view changed while REST still owns reads and writes. Reconnecting clients fetch the latest snapshot, which avoids a durable stream cursor. The notification inbox uses a different durability rule. It records a token event in the same PostgreSQL transaction and deduplicates it by token and event kind, so transaction failure and reconnect cannot create spurious alerts.

## Milestone 8 — Cohorts and prediction evaluation

A report grouped by arrival date follows the same set of tokens through their eventual outcomes. Splitting records by prediction time preserves the conditions available when a deployment would have made a forecast. Labels that arrive after a split boundary cannot inform the earlier fit. Ridge regression is a small model suited to a handful of operational features. Comparing it to the existing queue estimator exposed weak performance under congestion. Synthetic data demonstrates the pipeline and fallback. It cannot measure how the model will behave for real customers.

## Milestone 9 — What local verification proves

The release probe showed two Python processes can share queue locks and committed revisions. Its p95 measurements grew with organization history, which helps prioritize smaller projections. Local verification covers application behavior. Hosted providers add HTTPS routing, buffering, limits, cold starts, credential management and database privileges. Those controls need a separate approved staging smoke test.
