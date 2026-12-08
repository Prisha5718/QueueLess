# Business activation, publication, and discovery

Customer and operator sign-in identify the person. The workspace shown after login depends on database-backed roles. A new operator login has no organization roles until assigned by an administrator or after successful business activation. An activated owner receives administrator and operator roles in the newly created organization. Assignment to a counter is explicit. The dedicated owner-assignment action checks the original activation record, current administrator and operator roles, and branch ownership. The existing assignment revocation protection applies.

## Trusted activation commands

Run from `backend` with the appropriate project interpreter and an explicitly approved database connection.

~~~text
python -m app.db issue-activation --email owner@example.test --hours 24
python -m app.db activation-status --code-id <uuid-before-the-dot>
python -m app.db revoke-activation --code-id <uuid-before-the-dot>
~~~

The CLI prints the activation code once. Share it with the intended recipient through a private channel. It stores a SHA-256 digest of a random 256-bit secret. The recipient proves email ownership with Supabase before redemption, or uses explicitly enabled loopback identity during local development. Activation attempts are limited to five per account per minute. A row lock serializes concurrent redemption. Workspace creation and initial memberships commit together. Retrying a redeemed code from the same account returns the original workspace while other accounts are rejected. The code can be revoked before redemption.

## Publication and enrollment

Owners create a draft and use the existing private catalog editor to configure their branches, services and counters. Publication requires an active branch, an accepting service and an eligible counter. Public enrollment is a separate publication setting. Existing private organizations keep their existing memberships and remain absent from discovery until provisioned for the product flow.

Discovery returns at most 20 businesses per page and searches published, active catalogs by business, branch, location or service. Public details contain branch location, services, availability and aggregate waiting counts. The authoritative wait estimate appears in the authenticated customer workspace and digital token.

Public join verifies the active listing inside the same organization transaction that creates the membership, token, observation and notifications. Only the customer role is eligible for self-enrollment. Closing public enrollment leaves prior tokens and history available and stops new joins by self-enrolled customers. An administrator can revoke a public membership or grant a normal private customer membership. Revoked self-enrollees need an explicit administrator grant to rejoin that business.

## Hosted setup dependency

The activation API additionally requires the backend's Supabase publishable or legacy anon key in `QLS_AUTH_PUBLISHABLE_KEY` for verified-email lookup. A hosted redirect allowlist must permit the approved frontend's customer login, operator login and reset-password callbacks, including their required query strings. There was no hosted rollout or hosted verification of these flows. Hosted migration `0005_business_activation.sql` needs separate approval. [Database recovery procedure](database-recovery.md)

Business registration asks for the activation code and the individual's personal credentials. With local sign-in, an authenticated check runs before setup. If email confirmation is required by Supabase, the setup form asks for the code again after confirmation. The code is kept only in memory between authenticated screens, never in session or local storage. The existing customer and operator email callback paths remain available. Catalog and publication settings now open on separate business pages.
