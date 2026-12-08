# Release verification

Run from the checkout with Python 3.11 and Node 24. Use a disposable PostgreSQL endpoint on loopback for local integration work. The test fixtures migrate unique schemas and remove those schemas after each test.

~~~sh
cd backend
python -m pip install -r requirements.txt
python -m ruff check app tests
python -m compileall -q app tests
QLS_TEST_DATABASE_URL=postgresql://qls_test@127.0.0.1:55432/postgres python -m pytest -q
QLS_TEST_DATABASE_URL=postgresql://qls_test@127.0.0.1:55432/postgres python -m pytest -q -m postgres
cd ../frontend
npm ci
npm run typecheck
npm run build
~~~

The fresh base run passed 61 tests. The final run passed 71, including 26 disposable PostgreSQL tests. The existing Starlette HTTPX TestClient deprecation remains. There is no configured frontend lint script.

Chromium exercised the landing page, login and registration forms, owner/admin catalog configuration, customer issue and tracking, operator call/start/complete, notifications, offline recovery, analytics filters and empty state, baseline and local-only synthetic estimates, authorization denial, and both public demos at 390, 768 and 1440 px. Auth was simulated with signed test tokens. Backend data came from disposable PostgreSQL. Keyboard navigation and focus were checked along the tested paths. Axe found zero violations in the scanned landing and administrator analytics states at all three widths. These checks do not establish complete accessibility compliance, physical-device behavior or coverage of another browser engine.

The GitHub Actions workflow uses native disposable PostgreSQL and a read-only checkout permission. It tests a normal and a fictional hosted frontend build. No hosted credentials are used.

The local deployment smoke served the actual hosted bundle with its generated CSP. Chromium verified simulated Supabase sign-in, an authorized API response from disposable local PostgreSQL, the stream request under the allowlist, SPA deep links and hosted demo guards. The stream frame was simulated for the CSP check. Separate local multi-role tests used the real SSE endpoint.
