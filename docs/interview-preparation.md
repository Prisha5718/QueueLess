# QueueLess interview preparation

## Beginner

| Question | QueueLess answer |
| --- | --- |
| What does it solve? | A customer can leave the physical line after receiving a digital place in a queue. |
| Why FastAPI, React and TypeScript? | FastAPI validates API inputs. React gives the three workspaces independent state. TypeScript describes response and UI contracts. |
| Why PostgreSQL and Supabase? | Postgres enforces relationships and transactions. Supabase provides managed PostgreSQL and JWT-based sign-in. |
| What is FIFO? | The oldest waiting token for a counter's eligible service is called first. |
| What are JWT and RBAC? | The JWT proves identity after signature and claim verification. Current database roles determine actual API access. |

## Intermediate

| Question | QueueLess answer |
| --- | --- |
| How do you prevent duplicate tickets or dispatch? | The engine validates state under a PostgreSQL organization lock. Partial unique indexes enforce one active token per customer and service, and one assigned active token per counter. |
| Can an operator access an arbitrary counter? | The API checks current tenant membership, the operator role, the active branch and the counter assignment on protected operations. |
| Why SSE? | Updates travel server to browser. Mutations stay on REST, and a reconnect reads the current snapshot rather than replaying private events. |
| What keeps notification history reliable? | Creation shares the token transaction and event-kind uniqueness protects against duplicate creation. Inbox reads use the verified owner. |
| How do bookmarks and analytics filters work? | The SPA routes locally. Analytics groups one arrival cohort by reporting timezone and authorized catalog scope. |

## Advanced

| Question | QueueLess answer |
| --- | --- |
| How does the organization lock affect scaling? | It simplifies cross-service consistency and makes writer behavior predictable, but serializes one organization's work. Current snapshots rebuild history. Use the measured probe to justify future targeted queries. |
| Why repeatable read for analytics? | Membership and related aggregates are read from one snapshot without blocking queue writers. A new request observes committed revocation. |
| What happens when a worker restarts? | Database records survive. Clients reconnect and fetch current state. Stream limits and caches are per process. |
| What keeps an observation in sync with a join? | Both commit in the same transaction after capturing pre-join features. A prediction observation insert failure also rolls back token and notification writes. |
| How would you evolve the system? | Profile history size, query costs and ingress load. Reduce projection work and validate any capacity change with tenant and concurrency tests. |

## Machine learning

| Question | QueueLess answer |
| --- | --- |
| What do you predict? | Time in seconds from join to first valid call, with pre-join queue position, eligible counters, configured and typical duration, and baseline ETA. |
| Why Ridge and interactions? | Ridge controls coefficient size on correlated queue features. Fixed interactions let the effect of a waiting customer depend on capacity and duration. |
| How did you avoid leakage? | Capture features before insertion, order observations chronologically, exclude labels arriving after split cutoffs, fit scaling on training only and pick strengths on validation. |
| MAE, RMSE and coverage? | MAE is mean absolute error. RMSE emphasizes larger misses. Coverage is the eligible share where inference gave a usable estimate. Compare models and baselines on identical covered rows. |
| Why did mixed demand fail? | It underpredicted the test cohort on average and underperformed the operational baseline. The gate rejected it. |
| Why keep the operational baseline? | Quiet synthetic gains do not establish observed accuracy. It is deterministic and works without an artifact. Future promotion needs independent real-data holdouts and explicit approval. |

Practice explaining an assigned-counter race from API request to database commit, how an SSE reconnect repairs a stale display, and why a no-show may still have a first-call wait. Start with [the API](api.md), [the diagrams](architecture-diagrams.md), and [the evaluation](ml-evaluation.md).
