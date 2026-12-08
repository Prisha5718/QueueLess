# QueueLess

Intelligent real-time virtual queue management platform that reduces physical waiting through digital tokens, live queue tracking and smart waiting-time estimation.

People in physical queues often have to stay nearby without knowing when they will be served. QueueLess gives them a digital place in line. The original salon demo shows the customer workflow. The college simulator adds independent service queues, counter operations and monitoring.

## Current implementation

- React, TypeScript, Vite and Tailwind CSS render the landing page and interactive demo.
- FastAPI validates requests and serves the Python queue engine with in-memory or opt-in PostgreSQL storage. The Vite development and preview servers proxy `/api` to the backend.
- The demo can join, look up, refresh and cancel digital tokens. Refresh retrieves the current server state on demand.
- The shared digital token card shows the service, lifecycle status and relevant instructions. Waiting tokens show position, customers ahead and an approximate wait.
- The salon reads the total waiting count and customer token in one snapshot. The total includes all waiting tokens, including the current customer; position #1 and an estimated wait of zero are valid when an eligible counter is idle.
- The college simulator serves four fictional services with four counters and supports calling, starting, completing, cancelling and marking a no-show. Monitoring displays live backend counts and activity on manual refresh and after actions.
- [Core queue engine](docs/queue-engine.md), [Architecture](docs/architecture-overview.md), [API](docs/api.md), [learning notes](docs/learning-notes.md), [product spec](PROJECT_SPEC.md), [roadmap](ROADMAP.md) and [progress](PROGRESS.md).

## Repository structure

```text
QueueLess/
├── backend/
│   ├── app/         FastAPI routes, settings, schemas and salon adapter
│   │   └── engine/  Domain models, catalog, storage and queue algorithms
│   ├── tests/       Domain and HTTP tests
│   └── .env.example
├── frontend/
│   ├── src/         Landing page, salon demo, college simulator and API clients
│   ├── .env.example
│   └── package-lock.json
├── docs/            Architecture, API, learning and decisions
├── AGENTS.md
├── PROJECT_SPEC.md
├── ROADMAP.md
└── PROGRESS.md
```

## Run locally

Use Python 3.11+ and a Vite 8 compatible Node release such as Node 24. Run the API and frontend in separate terminals from the repository root.

**Backend on Windows (PowerShell)**

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8010
```

**Backend on Linux or macOS**

```sh
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --reload --port 8010
```

**Frontend in the second terminal**

On Windows PowerShell, use `npm.cmd ci` and `npm.cmd run dev`.

```sh
cd frontend
npm ci
npm run dev
```

Open the landing page at `http://localhost:3000`, the live demo at `http://localhost:3000/demo`, the college simulator at `http://localhost:3000/simulator`, or Swagger UI at `http://localhost:8010/docs`. The health endpoint is at `http://localhost:8010/api/v1/health`.

Use a single backend worker in memory mode. Wait times are estimates and may change as counters or queues change. Defaults work for local development. For overrides, copy each app's `.env.example` to `.env` in that app's directory. `VITE_API_BASE_URL` is exposed to the browser and must contain only a public path or URL. Change `QLS_API_PROXY_TARGET` if the backend uses another address. Use localhost or HTTPS for the demo because the browser generates cryptographically random UUIDs.

## Customer dashboard

Sign in and open **Customer** from your account, or visit `/account/customer`. An organization customer membership is required. Choose an organization, branch and service, then join, refresh or cancel your token. The dashboard separates active tokens from the latest 25 previous tokens. Updates are manual, and the dashboard reloads queue and token state after a join or cancellation conflict. See the [customer verification procedure](docs/authentication.md#verify-the-customer-dashboard-on-windows-arm64).

## Accounts and organization access

Supabase Auth supplies email/password identities. QueueLess uses private PostgreSQL memberships and counter assignments to authorize protected endpoints. Public demos continue working without credentials. See [authentication and organization access](docs/authentication.md) for setup, role permissions and the live verification gate.

## PostgreSQL mode

The default is credential-free memory mode. Set `QLS_STORAGE_MODE=postgres` and supply `QLS_DATABASE_URL` securely to enable persistence. Run the explicit migration and seed commands before using the demos in PostgreSQL mode. See [database architecture](docs/database.md) and [Windows and Supabase verification](docs/windows-postgres.md) for TLS, setup and isolated tests. The project owner verified native Windows ARM64 and live Supabase persistence. See [progress](PROGRESS.md) for the evidence.

## API endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/` | Application name and service links |
| GET | `/docs` | Swagger UI |
| GET | `/api/v1/health` | Application, environment and database configuration status |
| GET | `/api/v1/demo/queue` | Demo queue and counter summary |
| GET | `/api/v1/demo/queue/snapshot` | Queue summary and optional customer token from the same snapshot |
| POST | `/api/v1/demo/queue/join` | Join using a random participant UUID and receive a token |
| GET | `/api/v1/demo/tokens/{token_id}` | Refresh token state, queue position and estimated wait |
| POST | `/api/v1/demo/tokens/{token_id}/cancel` | Cancel a waiting token |

See the [API reference](docs/api.md) for simulator routes and payloads.

## Run checks

From `backend/` on Windows:

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m compileall -q app tests
.\.venv\Scripts\python.exe -m ruff check app tests
```

On Linux or macOS, replace the interpreter path with `.venv/bin/python`. From `frontend/`, run `npm run typecheck` and `npm run build`.

## Current limitations

In memory mode, queue data resets when the backend restarts. PostgreSQL mode retains records after restart and currently loads an organization-scoped snapshot per operation. Wait times are approximate. Full operator and administrator dashboards, real-time WebSocket updates and machine learning are future work. The demo accepts a random participant UUID and runs only in development or test mode. Use fictional data. See the roadmap for the order of implementation.

## Next milestone

Milestone 3 merged through PR #3. Milestone 4 has passed local closure checks and owner verification of live Auth and initial administrator provisioning. Live multi-user RBAC and private counter assignment remain pending. PR #4 has merged. Milestone 5 is implemented and awaiting owner review. See the [roadmap](ROADMAP.md).

### Private operator and administration workspaces

Use **Operator** or **Organization admin** from **My account**. Operators need an active counter assignment. Administrators can configure branches, services, and counters and manage scoped customer and operator memberships. Share a profile UUID directly with the intended administrator to request membership. Staff workspaces use manual refresh. See the [staff API](docs/api.md#operator-and-administrator-workspaces) and [owner verification procedure](docs/authentication.md#future-owner-verification-on-windows-arm64).

### Live queue updates and notifications

Private dashboards update automatically over authenticated SSE and retain manual refresh. Customers can open their notification inbox, persist read status, and opt into browser alerts. Apply migration 0003 only to an approved database before running this version with PostgreSQL. See the [real-time guide](docs/realtime.md).

### Analytics and advisory predictions

Administrators can open **Analytics** in a private organization to inspect historical demand, outcomes, wait times, workload, and recorded prediction accuracy. The ordinary engine remains the default estimator. Migration 0004 adds join observations and the analytics cohort index. See [metric definitions](docs/analytics.md), [training and local configuration](docs/ml-prediction.md), and the [offline evaluation](docs/ml-evaluation.md).
