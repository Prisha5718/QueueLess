# Milestone 9 release readiness

**Decision candidate: ready for portfolio preview with disclosed limitations.** The portfolio preview comprises this repository, local demonstrations and fictional screenshots. A hosted deployment requires separate approval and evidence.

| Area | Status | Evidence or remaining work |
| --- | --- | --- |
| Public site, salon and college demos | Verified locally | Chromium at 390, 768 and 1440 px. Hosted mode disables mutable demos. |
| Auth, roles and isolation | Verified locally | Signed fixture JWTs and explicit RBAC regression tests. The owner verified Milestone 4 live earlier. Current hosted Auth and private workflows remain deferred. |
| Customer, operator and administrator workspaces | Verified locally | Disposable local multi-role workflow and backend integration suite. |
| Queue engine, persistence and concurrency | Verified locally | Disposable tests and two-process join/dispatch/restart probe. |
| Migrations and recovery | Verified locally; hosted blocked by approval | Fresh migration, upgrade, reapplication and logical backup/restore rehearsal. Hosted 0003/0004 pending. |
| SSE and notifications | Verified locally | Cross-process change observation, disconnect recovery and suite. Hosted SSE, physical-device alerts and provider limits remain deferred. |
| Analytics and prediction observations | Verified locally | Scope, date/timezone, data integrity and rollback tests. |
| ML evaluation | Verified offline | Mixed synthetic candidate rejected, quiet candidate local demonstration only, no real-data validation. |
| Hosted deployment configuration | Implemented; hosted blocked by approval | Hosted build and CORS tests. Provider terms, ingress limits, TLS, domain and live smoke tests still need verification. |
| Security | Reviewed locally; hosted blocked by approval | Dependency scans and app controls. Review hosted grants, Auth redirects and exposure before release. |
| Accessibility | Implemented and partly verified | Keyboard and automated landmark/contrast scope on tested states. Real assistive technology and cross-browser testing remain pending. |
| Native Windows ARM64 | Blocked by environment | Owner procedure documented. Latest build and live workflows were not run on the physical device. |
| Documentation and portfolio | Verified locally | README, diagrams, testing, screenshots and portfolio preparation. |
| QR, production ML and new hosted resources | Outside the current approved work | Optional future enhancement or separate approval. |

## Release checklist

- [x] Local tests pass and migration recovery was rehearsed.
- [x] Baseline prediction remains operational. Hosted configurations disallow the synthetic model.
- [x] No known critical authorization bypass or cross-tenant disclosure was found in the reviewed paths.
- [ ] Verify the hosted database backup, role grants and migration prerequisites after approval.
- [ ] Confirm provider terms, isolated database choice, HTTPS, CORS, redirects, ingress limits and SSE behavior after approval.
- [ ] Obtain explicit approval to merge, deploy or publish a tag and release.

## Proposed release notes

QueueLess adds an end-to-end digital queue workflow, authenticated role workspaces, transactional dispatch, live updates, durable notifications and historical operations analytics. Milestone 9 hardens hosted configuration, adds CI and prepares a documented portfolio preview. Historical migrations remain intact. Rule-based waiting estimates stay active. The evaluated synthetic model is an optional local demonstration. The hosted environment and outstanding owner verification remain pending. No version tag or release has been published.
