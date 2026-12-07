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
