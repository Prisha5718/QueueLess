# Starter API

The API runs by default on port 8010. Swagger UI lives at `/docs` and OpenAPI at `/openapi.json`.

| Method and path | Result |
| --- | --- |
| `GET /` | App name and service links |
| `GET /api/v1/health` | Name, status, version, environment and database configuration status |
| `GET /api/v1/demo/queue` | Fictional business, waiting count, active counters and service-time assumption |
| `POST /api/v1/demo/queue/join` | 201 with a token, given a JSON body with a random UUIDv4 `participant_id` |
| `GET /api/v1/demo/tokens/{token_id}` | Current position, approximate wait and lifecycle state |
| `POST /api/v1/demo/tokens/{token_id}/cancel` | Terminal cancelled state |

Error responses include a string `detail`. Unknown tokens return 404, duplicate joins and disallowed transitions return 409, and invalid data returns 422. Cancelled tokens have null position and wait. A waiting token has a null wait if no counter is available. Demo routes exist only in development and test environments.
