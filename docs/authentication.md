# Authentication and organization access

Supabase Auth owns account registration, password verification, email confirmation and refresh tokens. The React client uses the official Supabase SDK with PKCE and renewal. It sends access tokens to FastAPI in the Authorization header. The frontend restores sessions from the SDK and reads effective roles from `GET /api/v1/me`. Navigation reflects the response. FastAPI makes all authorization decisions.

## Backend verification

Use one trusted Supabase project origin. Set `QLS_AUTH_MODE` after checking that project's signing configuration:

| Mode | Signature verification |
| --- | --- |
| `disabled` | Default. Memory demos work with no Auth configuration. |
| `jwks` | For ES256 or RS256. FastAPI uses the project's published JWKS and checks the algorithm, signature and key. The cache lasts five minutes and an unknown key ID triggers a refresh. A removed signing key can remain cached for up to five minutes. Tokens remain subject to their configured expiry. |
| `legacy` | For legacy HS256. FastAPI asks the trusted project's Auth user endpoint to verify the token and checks that the returned ID matches its subject and the email is confirmed. This mode requires a publishable or legacy anon API key. The signing secret stays with Supabase. |

Both modes require the project issuer, `authenticated` audience, expiry, issue time, UUID subject, and authenticated role claim. Anonymous, unsupported, expired and invalid tokens are rejected. The application ignores user metadata and the role claim is used only to recognize a Supabase access token. An app role always comes from PostgreSQL. The backend logs no raw access tokens. A login authorizes a user only after successful verification, and protected storage requires PostgreSQL.

In JWKS mode, the provider's confirmation setting prevents issuance of an authenticated session before email confirmation. Enable confirmation and use the configured project for this email/password flow. A locally verified access token is valid until expiry, subject to key trust and application membership revocation. Logout clears the SDK session and revokes the current refresh session. A previously issued access token can remain valid until its short expiry. Apply the usual browser protection against script injection before deployment because the SDK persists sessions in browser storage.

## Permission matrix

| Capability | Customer | Operator | Organization admin |
| --- | --- | --- | --- |
| List service queues | Own membership's organization | Branches with an active assignment | With an additional customer or operator role |
| Join, view or cancel a customer token | Own token in that organization | With a customer membership and own token | With a customer membership and own token |
| List counters, call next, start or complete | No | Assigned counter in its branch, with an eligible service and the assigned token | With a separate operator role and counter assignment |
| List organization members | No | No | Own organization |
| Add/remove customer and operator memberships and assignments | No | No | Other profiles in own organization |
| Grant organization admin | No | No | Restricted operator of the offline database CLI |

The same account can hold several roles and belong to several organizations. Registration and `GET /me` initialize a UUID profile idempotently and grant zero memberships. The profile stores no password or email address. An administrator uses a verified user's UUID to give them the minimal membership they need. Removing an operator membership removes its counter assignments. Admins cannot change their own privileges or grant administrator privileges via HTTP.

Protected operations look up the user's organization membership before locking the organization row, then recheck inside that transaction. Role changes, assignment changes and queue mutations share the lock. The repository loads only that organization's rows. Customer queries check token ownership before returning metrics or executing cancellation. Cross-organization lookups and other customers' token IDs return 404. Known resources outside an assigned action return 403 or 404 as appropriate. Bad or missing credentials return 401.

## Data and demo boundaries

Migration `0002_identity_access.sql` adds application profiles keyed by the verified Supabase subject, memberships keyed by organization, user and role, and operator assignments. Composite foreign keys enforce branch ownership, counter placement and operator membership. The two fixed fictional organization IDs are classified by a generated `is_demo` column. Their existing records and tokens remain unchanged. Public demo endpoints use those fixed scopes only and are disabled in production mode. Protected endpoints reject demo scopes and the database rejects memberships in a demo organization.

Keep `queueless` outside the Supabase Data API exposed schemas. Migration 0001 and the migration runner revoke schema access from public and Data API roles. Backend credentials remain private. These controls rely on FastAPI, its role checks and private database access. This milestone has no RLS enforcement for privileged direct database connections. Separate migration/seed/provisioning credentials from runtime credentials where the environment supports it. The runtime role needs schema usage, read access to the migration ledger and catalog, profile inserts, membership and assignment reads/writes, queue writes, and queue event sequence usage. It also needs the limited UPDATE privilege on organizations used by PostgreSQL for the organization row lock. Keep schema ownership and DDL with the migration owner. Review and provision these grants before production.

## Owner setup and live verification

Use the existing development project only after approving its configuration and migration. No live Auth or database changes were made in Codex.

1. In Supabase **Authentication**, enable the Email provider and email confirmation. In **URL Configuration**, set the development Site URL to your frontend origin and add its exact `/login` callback, such as `http://localhost:3000/login`. Use the same local origin throughout signup, email verification and login. Open the confirmation link in the same browser profile for PKCE. The default Supabase mailer can restrict recipients and throughput. Configure approved mail delivery if confirmation messages cannot reach the intended test account.
2. In the project's JWT signing-key settings, identify the active signing mode. Choose `jwks` for ES256/RS256 or `legacy` for the legacy HS256 secret. This branch supports both without needing the signing secret. Keep the project issuer consistent with the database's identity namespace.
3. Configure the values below in the respective backend and frontend environments. Use the [Windows PostgreSQL guide](windows-postgres.md) for the masked URI prompt, ARM64 client setup and trusted certificate. In a private backend terminal run `python -m app.db check`, then `python -m app.db migrate` after approval. The existing demo seed can be safely reapplied with `python -m app.db seed`.
4. Start the backend in PostgreSQL mode and the frontend using the README. Register, confirm the email, sign in, and open **My account**. This creates the profile with zero memberships. Verify logout and sign in again. Find the intended test account's UUID in the Supabase Authentication Users view.
5. Initial admin provisioning is a trusted, manual database operation. After verifying the identity, run the command below using the backend interpreter and owner connection. Supply a new UUID if creating a private organization, or omit the name flag for an existing approved private organization. The command requires an already initialized profile and rejects fictional demo scopes. If the requested UUID exists, a supplied create name must match the stored organization name before the grant proceeds. No public HTTP route grants admin.

```text
python -m app.db provision-admin --organization ORGANIZATION_UUID --user VERIFIED_AUTH_USER_UUID --create-organization-name "Test organization"
```

6. Refresh the account page and verify the admin area appears. Use the protected membership endpoints in Swagger to grant a second initialized test profile customer or operator access. Use the assignments endpoint with a branch and counter in that private organization. Provision private catalog rows separately through a reviewed database setup. The public seed remains reserved for fictional demos, and this milestone does not include a catalog-management interface. Test cross-organization and unassigned counter denials with different test accounts. Never paste access tokens into chat or take screenshots of Authorization headers.

| Value | Where | Sensitivity |
| --- | --- | --- |
| `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY` | Frontend | Public project origin and publishable or legacy anon key |
| `QLS_SUPABASE_URL`, `QLS_AUTH_MODE`, `QLS_STORAGE_MODE` | Backend | Project origin and mode configuration |
| `QLS_AUTH_PUBLISHABLE_KEY` | Backend, legacy mode only | Public publishable or legacy anon key |
| `QLS_DATABASE_URL` | Backend only | Secret database URI. Use a masked prompt or approved secret store |
| `QLS_DATABASE_ROOT_CERT` | Backend | Local path to the trusted CA |
| Service-role keys and JWT signing secrets | Supabase or an approved secrets store | Private. QueueLess does not require them for Auth |

The project owner verified ES256/JWKS, email confirmation and redirect, restored sessions, login and logout, zero initial memberships, and the first private organization administrator on Windows ARM64. Live multi-user authorization and private counter assignment remain pending. Local tests cover those boundaries with disposable PostgreSQL and controlled Auth fixtures. See [PROGRESS](../PROGRESS.md) for the verification record.

## Customer dashboard session behavior

The dashboard reloads the verified profile and customer snapshot when Supabase renews the access token. Account changes, sign-out and organization switches discard the displayed snapshot. A 401, 403 or 404 from a customer operation clears the snapshot. The backend checks the current customer role on every protected request, including requests made with a JWT issued before membership was revoked.

## Verify the customer dashboard on Windows ARM64

Milestone 5 does not require another hosted account or migration. Local test identities and a private catalog use the fixture in `backend/tests/integration/customer_catalog.py`, which checks for a disposable test schema. The existing owner-side Windows and Auth guides cover native libpq, TLS and ES256/JWKS configuration.

For future live verification, first obtain explicit approval to write to the development database and use a known, verified profile. An organization administrator may use `PUT /api/v1/organizations/{organization_id}/members/{user_id}` with `{"role":"customer","enabled":true}` to grant another initialized profile customer access. For the owner's existing administrator identity, a trusted database owner must make an explicitly reviewed, scoped customer grant. The HTTP self-grant restriction remains in force.

Provision a fictional private catalog under that same approved organization in one database transaction. Lock and verify the active organization with `NOT is_demo`, insert a branch, insert an accepting service and an available counter referencing that branch, and insert the matching `counter_services` row. Use new UUIDs and explicit column lists. The disposable fixture provides the minimal row shapes. Keep the private schema outside the Data API and leave both existing demo catalogs alone. Sign in as the approved customer, select the organization, branch and service, join, refresh and cancel the token, then verify the history entry. Any approved live checks should keep credentials and account identifiers out of logs and screenshots. Live multi-user RBAC and private counter assignments remain deferred until the owner approves that verification.

## Operator and administrator dashboard access

| Capability | Customer | Operator | Organization administrator |
| --- | --- | --- | --- |
| View the operator workspace | With an additional operator role | Active branch assignments only | With an additional operator role and assignment |
| Dispatch, start, complete, no-show and set availability | With an additional operator role and assignment | Assigned counters and eligible services | With an additional operator role and assignment |
| View and configure a private catalog and read scoped members and assignments | With an additional administrator role | With an additional administrator role | Own organizations |
| Change customer or operator roles and counter assignments | With an additional administrator role | With an additional administrator role | Other initialized profiles in own organizations |

The account page shows the signed-in person's own profile UUID. Administrators use a UUID shared by the intended member. The application has no global directory and returns no provider email or identity record in staff snapshots. Administrator provisioning stays with the trusted CLI. HTTP self-grants and self-assignment remain prohibited.

An administrator can remove an assignment or revoke an operator role once a counter has no called or in-service token, or after assigning another operator to that counter. Role revocation removes assignments through the existing cascade. The replacement can finish the current token at the same counter. The server rechecks roles and assignments on each protected call, including calls with previously issued JWTs.

### Future owner verification on Windows ARM64

With explicit approval for a controlled hosted exercise, use the existing Windows setup for native libpq and verified TLS, plus the existing ES256/JWKS configuration. Milestone 6 adds no migration. In an approved private organization, use the administration workspace to configure a fictional branch, service and counter. With separately approved initialized profiles, grant customer and operator access and assign the operator to the counter. Follow one token from customer join through operator call, start and completion, then confirm customer history and administrator totals. Check denied cross-organization access and assignment revocation with the approved profiles. Keep real identifiers and credentials private. Hosted Milestone 5 dashboard verification, multi-user RBAC, private counter assignments and the Milestone 6 end-to-end workflow remain deferred.

The Milestone 7 streams verify the Bearer credential at connection time and recheck current organization access throughout the connection. Operator observations follow current assignments, and customer inbox reads and writes require current membership plus recipient ownership. See [live updates and owner verification](realtime.md).

## Product authentication routes

Customers sign in at `/login` and register at `/register`. Business users use `/operator/login` and `/operator/register`. Sign-in routes do not provide roles. A business owner verifies their personal identity before redeeming an activation code. Password reset uses Supabase's PKCE email flow at `/reset-password`. Exact hosted redirect entries and verified-email lookup requirements are described in [business onboarding](business-onboarding.md). The [local product launcher](local-product.md) runs a separate signed identity provider for loopback verification.
