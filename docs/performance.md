# Local performance and process reliability

Run from `backend` on Linux with the project dependencies and disposable PostgreSQL:

~~~sh
QLS_TEST_DATABASE_URL=postgresql://qls_test@127.0.0.1:55432/postgres PYTHONPATH=.:tests/integration python tests/tools/release_probe.py
~~~

The probe uses separate Uvicorn processes on loopback ports 8120 and 8121, signed local test identities and a UUID-suffixed disposable schema. It warms each endpoint three times, then sends 20 sequential HTTP requests per endpoint and history size. It also races two requests across the processes for each of duplicate join and call-next. The timed requests include local HTTP, authorization, short database connections and JSON serialization. Testing used Linux x86_64, three visible AMD EPYC CPUs, Python 3.11.9 and PostgreSQL 16.2. This was a development-scale probe, without a browser, production ingress or hosted latency.

| GET | Near-empty history p50 / p95 ms | 10,000 historical tokens p50 / p95 ms |
| --- | ---: | ---: |
| Analytics, seven days | 8.5 / 21.2 | 36.2 / 67.6 |
| Customer snapshot | 14.3 / 56.3 | 204.3 / 365.8 |
| Operator snapshot | 12.8 / 62.8 | 137.7 / 391.5 |
| Admin snapshot | 19.2 / 75.9 | 125.1 / 179.2 |
| Notifications | 9.2 / 13.4 | 6.3 / 13.8 |
| Readiness | 3.0 / 5.4 | 2.7 / 5.0 |

All 240 timed requests succeeded. The 10,000-row history consists of fictional cancelled tokens. Concurrent join and dispatch each returned one success and one expected 409. A second process observed an SSE change committed by the first, read the committed notification, and recovered a completed ticket after restart. Mutation and SSE latency distributions, high concurrency, peak pooled connection use and live provider behavior were outside this measurement.

Reconstructing organization history dominates dashboard reads as history grows. The approval candidate starts with one worker. Each process admits 32 streams, up to four per subject, and four concurrent observation reads. These limits multiply with workers. Each process owns its JWKS cache and optional model. PostgreSQL revisions are shared, while development in-memory demo state is per process. This probe does not establish horizontal scalability or a production capacity limit.
