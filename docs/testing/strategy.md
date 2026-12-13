# Test strategy

## Scope and gates

| Level | Evidence | What it establishes |
|---|---|---|
| Unit | Storefront `tests/unit`; worker `tests/unit`; API validator/serializer tests | Arithmetic, precision, input validation, role mapping, workflow decisions with dependency doubles |
| Integration | API `tests` against a migrated isolated database; storefront `tests/integration` | Routes, permissions, persistence/rollback, ledger reconciliation, idempotency; UI state and API-adapter contracts |
| System | Storefront `tests/system/` | Chromium/Firefox/WebKit → Next.js proxy → Django → disposable PostgreSQL, session cookies/CSRF, sales/stock/receipts, responsive layout |
| Acceptance | Automated UAT-labelled system scenarios plus `acceptance.md` | Objective business criteria; final human usability and hardware approval remains required |

## Repeatability

From the repository root, install the API dev extra and both npm lockfiles, then run:

```powershell
npm --prefix services/ijaz-co-storefront exec -- playwright install chromium firefox webkit
npm run check
```

Docker Desktop/Engine and the `postgres:17-alpine` image are required for the PostgreSQL gate. The runner executes all gates, captures logs and exit codes, and fails if any gate fails. Browser runs retain traces/screenshots on failure and write HTML/JUnit reports under `reports/testing/`. View with `npm --prefix services/ijaz-co-storefront exec -- playwright show-report ../../reports/testing/browser-report`. CI runs the same runner. Do not run a second frontend build/dev server concurrently: Next.js shares `.next` output.

API tests load `config.test_settings` before Django initializes. The live-system launcher never loads `.env`, forces Testing, binds loopback, uses disposable PostgreSQL, runs migrations, and seeds synthetic `.test` accounts. Fixture credentials work only in this disposable harness; they are not application defaults. Fixtures and logs contain no operational customer records. Test-only CSRF origins match the loopback frontend; production security settings are unchanged.

The browser harness raises general request limits to avoid fixture traffic exhausting them. Real auth/CSRF middleware stays active; dedicated API tests check rate-limit failures. Tests use zero retries so failures remain visible. Fix failures and rerun affected suites before the final complete run.

## Limits

The PostgreSQL gate runs the API suite in a fresh loopback-only PostgreSQL 17 container and tests simultaneous sales of the last unit and concurrent retries of the same sale. The container has no mounted volumes and is removed afterward. SQLite alone does not establish row-lock behavior. The browser gate also uses PostgreSQL. Redis/Azurite are not live dependencies of these system tests, and worker ports use test doubles. This pass must not be described as production infrastructure validation, load testing, penetration testing, verified notification delivery, or complete business acceptance. Backup/restore, SMTP/SMS, scheduled worker infrastructure, serial printer/scale, and owner/cashier usability sign-off remain release gates.

## Repository organization

Source and migrations remain with their services. Tests are grouped by scope where practical. Shared contracts remain at the root. Historical reviews moved to `docs/reviews`; the design reference moved to `docs/design`; historical audit JSON and its requirements inventory moved to `reports/security/baseline`. The cleanup manifest is `docs/testing/cleanup-history.txt`. Only known reproducible caches/obsolete build backups were removed. `.env`, worker local settings, dependency lockfiles, migration history, and the worker's intentionally shipped `dist` were retained.

See [test catalog](catalog.md) for functional/non-functional modules, manual/automated methods, visibility techniques and limits.
