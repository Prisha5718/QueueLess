# QueueLess

QueueLess lets people take a digital place in a walk-in queue and follow their turn. Customers see position and estimated wait, operators serve assigned queues, and administrators configure services and inspect historical demand.

**Status:** locally verified portfolio preview. A hosted deployment and current hosted database migration require separate owner approval.

![QueueLess landing page with a fictional digital token](docs/assets/landing-1440.webp)

## How it works

| Workspace | Workflow |
| --- | --- |
| Customer | Choose an authorized organization and service, join, track a digital token, receive updates, and review notification history. |
| Operator | Work from assigned counters, call the next eligible ticket, start or complete service, and manage availability. |
| Administrator | Configure branches and services, grant scoped memberships, assign counters, and compare demand, outcomes and observed waits. |

FastAPI verifies Supabase Auth JWTs and checks current organization roles and counter assignments. PostgreSQL transactions serialize queue mutations within an organization and prevent duplicate active tokens and double dispatch. Server-Sent Events prompt the browser to reload authorized snapshots after committed changes. A reconnect recovers the current state from REST. [Architecture and ER diagrams](docs/architecture-diagrams.md)

## Run locally

Use Python 3.11 and Node 24. From the repository root:

~~~sh
cd backend
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --port 8010
~~~

In a second terminal:

~~~sh
cd frontend
npm ci
npm run dev
~~~

Open `http://localhost:3000`. With the default memory backend, `/demo` and `/simulator` run fictional interactive queues. Memory state resets with the backend. The Vite dev server proxies relative API requests to port 8010. For Windows ARM64, use the existing virtual environment's `python.exe` and `npm.cmd`. [Windows ARM64 setup and verification](docs/windows-postgres.md)

For private local workflows, configure Postgres and Auth with [the backend example](backend/.env.example) and [the frontend example](frontend/.env.example). Use an approved database and verified TLS for remote PostgreSQL. Run the migration CLI explicitly from `backend` with the project interpreter. Seed fictional demos only on a suitable local database.

~~~sh
python -m app.db check
python -m app.db migrate
python -m app.db seed
~~~

Hosted database changes follow the [migration and recovery runbook](docs/database-recovery.md). Keep all database credentials on the backend. Browser builds use only a public Supabase key and public URLs.

## Engineering evidence

- **Verification:** 71 backend tests passed, including 26 disposable PostgreSQL tests. Chromium covered mobile, tablet, and desktop widths using simulated Auth. [Testing guide](docs/testing.md)
- **Analytics:** reports group arrivals by a selected date range and timezone. Counter workload reflects observed sessions. [Metric definitions](docs/analytics.md)
- **Prediction:** the operational ETA comes from the queue engine. A mixed-demand synthetic Ridge model failed the gate. A separate quiet-demand model is eligible for an explicitly configured local demonstration. [Evaluation report](docs/ml-evaluation.md)
- **Release preparation:** staged configuration, dependency audit, two-process probe, migration recovery rehearsal and owner approval checkpoints. [Readiness matrix](docs/release-readiness.md)

![Administrator analytics for a fictional queue](docs/assets/analytics-1440.webp)

[More screenshots](docs/screenshots.md) · [API](docs/api.md) · [Deployment and rollback](docs/deployment.md) · [Security review](docs/security-review.md) · [Portfolio case study](docs/portfolio-case-study.md)

The application uses React, TypeScript, Vite, Tailwind CSS, Lucide, FastAPI, Python, PostgreSQL, and Supabase Auth. Hosted SSE, multi-user hosted workflows, physical-device alerts and the latest Windows ARM64 execution remain pending. As organization history grows, snapshot reconstruction becomes more costly. QR is optional future work.
