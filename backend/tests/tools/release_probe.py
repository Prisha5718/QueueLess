"""Linux-only performance and two-process probe against isolated loopback PostgreSQL."""
import asyncio
import os
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import get_context
from statistics import median, quantiles
from time import perf_counter, sleep, time
from uuid import uuid4

import httpx
import jwt
import uvicorn
from cryptography.hazmat.primitives.asymmetric import ec
from psycopg import sql

from app.auth.access import Role, change_assignment, change_membership, initialize_profile
from app.main import Settings, create_app
from app.persistence.database import Database, is_loopback_dsn
from app.persistence.migrations import migrate, seed
from customer_catalog import fixture_catalog

ORIGIN = "https://auth.example.invalid"
PORTS = (8120, 8121)


def server(database, port, jwk):
    def fetch(client):
        data = {"keys": [jwk]}
        client.jwk_set_cache.put(data)
        return data

    jwt.PyJWKClient.fetch_data = fetch
    app = create_app(Settings(environment="test", storage_mode="postgres", database_url=database.dsn,
                              auth_mode="jwks", supabase_url=ORIGIN), database_schema=database.schema)
    uvicorn.run(app, host="127.0.0.1", port=port, access_log=False, log_level="warning")


def wait_ready(port):
    for _ in range(50):
        try:
            if httpx.get(f"http://127.0.0.1:{port}/api/v1/live", timeout=0.2, trust_env=False).is_success:
                return
        except httpx.HTTPError:
            sleep(0.1)
    raise RuntimeError("Local worker did not start.")


def benchmark(client, endpoint, auth, history):
    for _ in range(3):
        client.get(endpoint, headers=auth).raise_for_status()
    samples = []
    for _ in range(20):
        started = perf_counter()
        client.get(endpoint, headers=auth).raise_for_status()
        samples.append((perf_counter() - started) * 1000)
    print(f"{history:>5} history  {endpoint.rsplit('/', 1)[-1]:<14} n=20 p50={median(samples):6.1f} "
          f"p95={quantiles(samples, n=20, method='inclusive')[-1]:6.1f} ms errors=0")


def loopback(port):
    return f"http://127.0.0.1:{port}"


async def prove_sse(root, customer, join, joining_customer):
    async with httpx.AsyncClient(timeout=12, trust_env=False) as client:
        async with client.stream("GET", loopback(PORTS[1]) + root + "/events/customer", headers=customer) as stream:
            stream.raise_for_status()
            lines = stream.aiter_lines()
            assert "event: ready" == await anext(lines)
            result = await client.post(loopback(PORTS[0]) + join, headers=joining_customer)
            assert result.status_code == 201
            async for line in lines:
                if line == "event: changed":
                    return
    raise RuntimeError("No cross-process invalidation.")


def main():
    dsn = os.getenv("QLS_TEST_DATABASE_URL", "")
    if not is_loopback_dsn(dsn):
        raise SystemExit("Use an explicitly configured disposable loopback database.")
    database = Database(dsn, f"queueless_test_{uuid4().hex}")
    workers = []
    try:
        migrate(database)
        seed(database)
        catalog = fixture_catalog(database)
        key = ec.generate_private_key(ec.SECP256R1())
        jwk = jwt.algorithms.ECAlgorithm.to_jwk(key.public_key(), as_dict=True)
        jwk.update(kid="release-probe", alg="ES256")

        def issue(subject):
            return {"Authorization": "Bearer " + jwt.encode({
                "sub": str(subject), "iss": ORIGIN + "/auth/v1", "aud": "authenticated",
                "iat": int(time()), "exp": int(time()) + 600, "role": "authenticated",
            }, key, algorithm="ES256", headers={"kid": "release-probe"})}

        users = {name: uuid4() for name in ("customer", "other", "operator", "admin")}
        with database.transaction() as conn:
            for name, role in (("customer", Role.CUSTOMER), ("other", Role.CUSTOMER),
                               ("operator", Role.OPERATOR), ("admin", Role.ADMIN)):
                subject = users[name]
                initialize_profile(conn, subject)
                change_membership(conn, catalog.organization, subject, role, True)
            change_assignment(conn, catalog.organization, users["operator"], catalog.main.branch,
                              catalog.main.counter, True)
        auth = {name: issue(subject) for name, subject in users.items()}
        for port in PORTS:
            worker = get_context("fork").Process(target=server, args=(database, port, jwk))
            worker.start()
            workers.append(worker)
            wait_ready(port)
        root = f"/api/v1/organizations/{catalog.organization}"
        join = root + f"/services/{catalog.main.service}/join"

        def post(port, path, headers, body=None):
            return httpx.post(loopback(port) + path, headers=headers, json=body, timeout=8, trust_env=False)

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(post, port, join, auth["customer"]) for port in PORTS]
            outcomes = [future.result() for future in futures]
            assert sorted(item.status_code for item in outcomes) == [201, 409]
            issued = next(item.json()["id"] for item in outcomes if item.status_code == 201)
            call = root + f"/counters/{catalog.main.counter}/call-next"
            payload = {"service_id": str(catalog.main.service), "expected_token_id": issued}
            futures = [pool.submit(post, port, call, auth["operator"], payload) for port in PORTS]
            outcomes = [future.result() for future in futures]
            assert sorted(item.status_code for item in outcomes) == [200, 409]
        asyncio.run(asyncio.wait_for(prove_sse(root, auth["customer"], join, auth["other"]), 16))
        with httpx.Client(base_url=loopback(PORTS[1]), timeout=8, trust_env=False) as client:
            inbox = client.get(root + "/notifications", headers=auth["customer"]).json()
            assert sum(item["kind"] == "called" for item in inbox["notifications"]) == 1
            for action in ("start", "complete"):
                path = root + f"/counters/{catalog.main.counter}/service/{action}"
                assert post(PORTS[0], path, auth["operator"], {"token_id": issued}).status_code == 200
            endpoints = [(root + "/analytics", auth["admin"]), (root + "/customer", auth["customer"]),
                         (root + "/operator", auth["operator"]), (root + "/admin", auth["admin"]),
                         (root + "/notifications", auth["customer"]), ("/api/v1/health", {})]
            for path, credentials in endpoints:
                benchmark(client, path, credentials, 0)
            with database.transaction() as conn:
                conn.execute(
                    """INSERT INTO tokens (id,number,ordinal,participant_id,organization_id,branch_id,service_id,
                         status,created_at,cancelled_at)
                       SELECT gen_random_uuid(),'LOAD-'||n,1000+n,gen_random_uuid(),%s,%s,%s,'cancelled',
                              now()-n*interval '45 seconds',now()-n*interval '45 seconds'
                       FROM generate_series(1,10000) AS n""",
                    (catalog.organization, catalog.annex.branch, catalog.annex.service),
                )
            for path, credentials in endpoints:
                benchmark(client, path, credentials, 10_000)
        workers[1].terminate()
        workers[1].join(timeout=5)
        restarted = get_context("fork").Process(target=server, args=(database, PORTS[1], jwk))
        restarted.start()
        workers.append(restarted)
        wait_ready(PORTS[1])
        recovered = httpx.get(loopback(PORTS[1]) + root + f"/tokens/{issued}",
                              headers=auth["customer"], timeout=8, trust_env=False)
        assert recovered.json()["status"] == "completed"
        print("Two processes: duplicate join, dispatch conflict, cross-process SSE, notifications and restart passed.")
    finally:
        for worker in workers:
            if worker.is_alive():
                worker.terminate()
            worker.join(timeout=5)
        with database.transaction() as conn:
            conn.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(database.schema)))


if __name__ == "__main__":
    main()
