# Release security review

This is a code, configuration and regression review. It covers the local release candidate.

| Finding | Severity | Result |
| --- | --- | --- |
| Hosted settings permitted memory storage and disabled authentication | High configuration risk | Staging and production now require PostgreSQL, JWKS and exact HTTPS frontend origins. |
| Cross-origin hosted frontend lacked configured CORS | High deployment blocker | Allowed origins, request headers and methods are explicit. Credentials mode is disabled. |
| Python dependency advisories | High dependency risk, applicability varies | Updated PyJWT and pydantic-settings within the same major versions. Re-audited the installed dependency set. |
| Hosted UI advertised endpoints that are disabled there | Medium | Hosted build shows a local-demo explanation. Development keeps both demos. |
| No verified hosted ingress limits or grants inspection | Release gate | Verify throttling, request sizes, TLS, SSE proxy behavior, private schema grants and Data API exposure before public access. |

Backend endpoint checks enforce the verified subject, active organization membership, role, and ownership or current counter assignment where applicable. Token capacity and assignment remain protected by PostgreSQL constraints and the organization transaction lock. Notification and analytics queries check the tenant before reading. Analytics uses parameterized SQL and a bounded date range. The current SQL interpolation is restricted to fixed application fragments, not supplied identifiers. Supabase Auth supplies the browser session, and its storage is cleared on sign-out. React renders text through normal escaping.

Hosted mode disables interactive docs, the schema endpoint, public mutable demos, and synthetic models. Private APIs return no-store. The API attaches a generated request ID and sanitizes unexpected errors. The proposed hosted process suppresses access URLs, and app diagnostics omit request headers, bodies and exception text. Detailed administrator audit history and external uptime and alerting remain future work.

PostgreSQL uses verify-full for remote hosts. The schema migration revokes public roles in the application schema, and the owner must verify Data API exposure and actual grants before hosted use. Keep the owner/DDL role separate from runtime where practical. There is no formal security certification. SSE stream counts are per process and are not general-purpose ingress throttling.

## Dependency review

npm audit reported zero known findings. The first pip-audit run flagged PyJWT 2.12.1 and pydantic-settings 2.14.1. The settings advisory concerns a nested secret-directory source which the app does not configure. PyJWT is on the trusted authentication path, so the upgrade was prioritized regardless of individual advisory applicability. The final audit of 30 installed Python packages reported zero known findings after PyJWT 2.15.1 and pydantic-settings 2.14.2. Audits cover the consulted advisory databases and resolved local dependencies.

A targeted Git history scan for private-key blocks, common credential prefixes and password-bearing database URLs found no matching paths. This scan cannot rule out unconventional credentials or secrets in systems outside the repository.

## Milestone 10 additions

Business activation requires authenticated email ownership and a high-entropy, single-use code. Publication and settings require current administrator membership. Owner assignment requires the original activation owner and live administrator and operator permissions. Public search projects only active, published catalog information. Self-enrollment records customer membership provenance and commits it with the token. Private and product API responses use `Cache-Control: no-store`. Local identity requires development, dedicated loopback PostgreSQL and a separate signing key. [Operational details](business-onboarding.md)
