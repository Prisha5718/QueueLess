# QueueLess development roadmap

Milestones 0 through 10 are the current approved scope. Each later milestone requires approval before work begins. For status and test results, see PROGRESS.md.

| Milestone and objective | Prerequisites | Scope and deliverables | Technologies | Acceptance and verification | Non-goals |
| --- | --- | --- | --- | --- | --- |
| 0 · Establish project foundation | Existing QueueLess checkout | Inspect environment and write contributor rules, specification, roadmap, progress and architecture decision | Git, Markdown, Mermaid | Review files against the brief and inspect Git status and diff | New remote, system-wide setup |
| 1 · Ship a working starter | 0 | Health and Swagger, landing page, development queue demo, API client, settings and tests | FastAPI, Pydantic, React, TypeScript, Vite, Tailwind, React Router, Pytest | Pass tests, typecheck and build. Verify join, position, wait, refresh and cancel in desktop and mobile Chromium | Persistence, auth, operators and deployment |
| 2 · Implement the core queue engine | 1 and approval | Complete domain models, FIFO, numbering, lifecycle rules, counter assignment, wait and position, interactive college simulator | Python, FastAPI, Pytest, React | Verify state transitions, concurrent dispatch and the browser lifecycle | Remote persistence or production operator UI |
| 3 · Persist queues safely | 2, approval and user-provisioned Supabase project | Versioned SQL, data repository, secure connection, constraints and transactional join/dispatch | Supabase PostgreSQL, SQL, Python | Test clean migrations, retries, concurrency and restart durability | Production auth or cloud launch |
| 4 · Add identity and access control | 3 and configured Supabase Auth | Registration, login/logout, profiles, token verification, role permissions and isolation | Supabase Auth, FastAPI security, React Router | Owner verified live ES256 Auth and administrator bootstrap. Automated RBAC and isolation passed. Live multi-user and private counter assignment checks are deferred | Business onboarding UI |
| 5 · Deliver the customer dashboard | 4 | Membership-scoped organizations, branch and service selection, queue information, joining, cancellation, active tokens and bounded history | React, REST, PostgreSQL | Verify customer ownership and organization boundaries and smoke-test the full private flow with local Auth fixtures | Hosted RBAC verification, operator and admin dashboards, WebSockets and QR |
| 6 · Deliver operator and administrator dashboards | 5 and approval | Assigned counter operations, private catalog, scoped membership and assignments, basic operational counts | FastAPI, React, PostgreSQL | Verify multi-role workflow and concurrent dispatch with disposable PostgreSQL and simulated Auth | Hosted onboarding, advanced analytics, QR, and live updates |
| 7 · Real-Time Updates and Smart Notifications | 6 and approval | Scoped SSE, resynchronization, durable inbox and optional browser alerts | FastAPI, React, PostgreSQL | Verify multi-role updates, ownership, deduplication and reconnect recovery | Hosted rollout, background push, QR and prediction |
| 8 · Analytics and Intelligent Wait Prediction | 7 and approval | Operational reporting and evaluated wait estimates | PostgreSQL, FastAPI, React | Compare estimates against a baseline and reconcile reports with observed outcomes | Hosted rollout |
| 9 · Final Testing, Deployment and Portfolio Preparation | 8 and approval | Readiness review, approved deployment and portfolio evidence | Pytest, Chromium, deployment tooling | Verify staging, security and the approved release workflow | Optional QR features |

| 10 · Real-world product experience | 9 and approval | Separate authentication journeys, business activation, setup and publication, catalog discovery and enrollment, local product workflow and UI redesign | React, PostgreSQL, FastAPI, Supabase Auth | Verify onboarding through completed service on isolated PostgreSQL and review desktop and mobile screenshots | Hosted rollout and approval-gated database changes |

QR generation, scanning and entry are optional future enhancements outside the required roadmap.

The Milestone 9 deliverable is a locally verified portfolio preview and deployment proposal. Hosted work and first release publication require the checkpoints in the [readiness matrix](docs/release-readiness.md).
