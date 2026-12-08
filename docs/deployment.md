# Deployment proposal and rollback

QueueLess is a repository release candidate with verified local workflows. There is no approved public deployment. The proposed setup keeps the browser static and sends HTTPS requests directly to FastAPI. SSE bypasses static-host functions and proxy rewrites.

| Layer | Candidate | Fit and verification |
| --- | --- | --- |
| Frontend | Netlify static hosting | Proposed. Supports static asset publish, SPA rewrites and per-route headers. The local hosted build produced the required header file. Verify the current account plan, credit costs, billing requirements and preview settings before linking the repository. |
| Frontend alternative | Vercel static Vite deployment | Viable with an equivalent SPA rewrite and response policies. Do not route authenticated streams through Vercel Functions. Verify Hobby eligibility, bandwidth limits and automatic preview behavior before choosing it. |
| Backend | Render Python web service | Proposed. Its official FastAPI example uses native Uvicorn and the provider's PORT. Confirm free service, current charges, billing requirements, sleep, memory, bandwidth and streaming proxy behavior with the account before provisioning. |
| Backend alternative | A continuously running Python host | Prefer an always-on service if free-tier sleep disrupts the demonstration. Check the actual limits and cost before committing to a tier. |

The environment reached Render's official GitHub FastAPI example. Direct provider documentation requests returned 403, so current prices, card requirements and HTTP stream limits could not be independently confirmed. No provider account or resource was created. A nominal zero-cost target is conditional on the account's current plan. Local screenshots and the local simulator are the available portfolio fallback.

Sources: [Render FastAPI example](https://github.com/render-examples/fastapi), [Render free service](https://render.com/docs/free), [Render web services](https://render.com/docs/web-services), [Netlify plans](https://www.netlify.com/pricing/), [Netlify rewrites](https://docs.netlify.com/manage/routing/redirects/rewrites-proxies/), [Vercel limits](https://vercel.com/docs/limits).

## Proposed configuration after separate approval

1. Complete the [database readiness checkpoint](database-recovery.md). Confirm the project and approved usage. Use a staging database deliberately and document any decision to share the existing development database.
2. Review `render.yaml`. Backend root is `backend`, Python 3.11.9, and install uses `python -m pip install -r requirements.txt`. Run Uvicorn on the assigned host port with one worker and access logs disabled. Auto-deploy is off. Configure secret settings through provider secret storage.
3. Set `QLS_ENVIRONMENT=staging`, `QLS_STORAGE_MODE=postgres`, `QLS_AUTH_MODE=jwks`, exact `QLS_FRONTEND_ORIGINS` JSON, the existing Supabase HTTPS origin, verified Session pooler URI and trusted certificate path. Stage and production reject disabled Auth, missing storage, synthetic model settings and non-HTTPS frontend origins. Health readiness requires the current migration ledger.
4. Review `netlify.toml`. Frontend root is `frontend`, Node 24.19, install with `npm ci`, build with `npm run build:hosted`, and publish `dist`. Configure only `VITE_API_BASE_URL` ending in `/api/v1`, `VITE_SUPABASE_URL`, and the Supabase browser publishable or anon key. Switch off automatic public previews and deploy the reviewed commit explicitly. Browser variables are embedded at build time.
5. Approve the exact frontend HTTPS login callback in Supabase only after checking the existing redirect allowlist. Verify TLS on both origins, the readiness endpoint, allowed/denied CORS, deep links, docs/demo blocking, and a real authorized stream. Test buffering, an idle heartbeat, offline reconnect and API restart. Rate-limit by endpoint at ingress and confirm request/body limits before wider access. Configure and verify HSTS through the HTTPS provider after deciding the domain and subdomain policy.

The generated Netlify policy permits connections to the configured API and Supabase origins. Inline CSS is allowed for the dynamic chart widths. No script inline allowance is needed. Interactive salon and simulator endpoints are development-only. Hosted routes show an explanation and local screenshots cover the portfolio workflows. Keep all private role access individual.

## Rollback and troubleshooting

- Record both deployed commit IDs and configuration before an approved deployment. Roll frontend back to its prior deployment and backend back only to a version compatible with the migrated schema. Verify the readiness path and one authorized request immediately after rollback.
- A readiness failure means verify Postgres and migration access, the Session pooler host, CA, role and ledger. Use `GET /api/v1/live` to check process responsiveness independently.
- A browser 401 calls for an issuer/key and token check. A 403 can indicate an incorrect origin, role or counter assignment. An SSE 429 indicates the per-process or per-subject admission limit. When a stream reconnects, inspect buffering and idle timeouts before changing application behavior.
- Do not revert SQL by redeploying an old commit. Use the [recovery runbook](database-recovery.md) if data recovery is required.

## Consolidated owner checkpoint

Review the PR and confirm the exact hosted project, approved database scope and provider terms before approving any rollout. Migration work needs separately verified backup and restore access. Provisioning, Auth redirect changes, public exposure, billing, merge, tagging, and release publication each require owner approval. Any deployment that reuses the existing development database shares its data and access policies.
