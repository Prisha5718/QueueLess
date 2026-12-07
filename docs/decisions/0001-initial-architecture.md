# ADR 0001 — Build a modular application with a separate frontend

**Status** Accepted for Milestones 0 and 1.

Python and FastAPI provide type hints, validation and OpenAPI for the service boundary. React, TypeScript and Tailwind CSS provide a responsive browser interface. Vite's proxy makes frontend development requests same-origin. Supabase PostgreSQL is the planned transaction and persistence layer, and Supabase Auth is planned for sign-in.

The demo stores state in memory so students can trace a request from click to domain method. A process-local lock protects mutations within that process. The PostgreSQL milestone will add shared transaction guarantees. Local Python and Node processes keep setup small, so Docker and distributed infrastructure are deferred outside the approved stack.
