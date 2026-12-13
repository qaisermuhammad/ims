# Test catalog and execution guide

Tests have orthogonal labels. A single scenario can be smoke, automated, and black-box at the same time. Labels do not imply independent coverage and execution counts must not be added as unique scenarios.

## Functional and non-functional modules

| Category | Module / execution | Scope |
|---|---|---|
| Smoke | `tests/system/smoke/`; API `test_route_smoke.py`; `npm run test:smoke` | Login/reload and nine owner workspaces; script exceptions and HTTP 5xx fail the browser smoke test |
| Regression | Retained API/frontend/worker tests; browser `@regression`; `npm run test:regression` | Existing contracts plus cookie checkout, stock/receipt replay, queue preservation, fractional-pack rejection |
| E2E | `tests/system/e2e/`; `npm run test:e2e` | Real browser → Next proxy → Django → PostgreSQL; cash, Udhaar, partial cash, retained excess, weighted sale, keypad/search and draft cancellation |
| Exploratory | `tests/system/exploratory/`; `manual/exploratory-2026-11-15.md`; `npm run test:exploratory` | Interactive charter observations and scripted reproductions; these are reported separately |
| Performance | `tests/system/performance/api.spec.ts`; `npm run test:performance` | Chromium-only loopback API baseline, 5 warmups, 40 samples, concurrency 4, zero HTTP errors and provisional p95 <1000ms budget |
| Security | `tests/system/security/`, API `security` marker, `scripts/audit_dependencies.py`; `npm run test:security` / `npm run audit` | Cookie flags, JS session isolation, CSRF, roles, revocation, login/customer-search injection literals, bounded rate-limit and request-size probes, counter outage and current advisories |
| Usability | `tests/system/usability/`; `npm run test:usability` | Keyboard scanner/payment interactions, responsive overflow, serious/critical axe WCAG A/AA checks scoped to the POS main area |
| Compatibility | Chromium / Firefox / WebKit Playwright projects; `npm run test:compatibility` | All browser scenarios run on all engines except the API performance baseline; layout test checks 1440px and 390px |

Paths beginning `tests/system` are relative to `services/ijaz-co-storefront`. Every category command starts its own isolated database/servers; do not run them concurrently. Authentication states are generated once per suite and test contexts remain isolated. Synthetic records and discarded drafts are never operational business records.

## Execution method

- **Automated:** pytest, Vitest, Playwright, axe, advisory audits, Ruff, and production builds. `npm run check` is the full gate; `.github/workflows/tests.yml` runs the same gate in CI.
- **Interactive/manual:** `npm run test:manual` starts a five-minute disposable session; the operator follows a charter and records observations rather than replaying an assertion script. The completed agent-operated charter is in `manual/exploratory-2026-11-15.md`. Human participants have not performed a usability study or signed UAT.

The manual launcher expires automatically and normally removes its servers/container. Forced termination can prevent Python cleanup; inspect the exact `ijaz-test-*` container created by the session before stopping it. Never stop unrelated containers. Use the five-minute expiry for normal cleanup.

## Code visibility

| Technique | How used | Command |
|---|---|---|
| Black-box | Observable browser controls, HTTP status, visible receipts and accessibility tree without inspecting application internals | `npm run test:blackbox` |
| White-box | Direct arithmetic/validator/serializer paths and worker decision boundaries with controlled ports; no claim of exhaustive branch coverage | `npm run test:whitebox` |
| Gray-box | API behavior verified against persisted stock/payment/ledger state, controlled failure dependencies, and PostgreSQL concurrency | `npm run test:graybox`; browser `@graybox` E2E |

API markers are registered in `pyproject.toml` and assigned centrally in `tests/conftest.py`. Browser tags are in scenario titles. Frontend `tests/unit` and `tests/integration` remain the unit/component/API-adapter layers. Shared browser fixtures are in `tests/system/fixtures`; shared infrastructure is in `scripts/testing/postgres.py`.

## Evidence and stopping rules

The gate fails on any failed assertion, audit error/advisory policy failure, build/lint failure, nonzero command or command timeout. Browser retries are zero. The runner caps each gate at ten minutes; API/PostgreSQL tests and browser per-test timeouts are bounded separately. Performance has a finite request count; no flood/stress traffic is sent. The full run writes gate logs, JUnit, browser HTML/trace/PNG artifacts, axe JSON and performance JSON under `reports/testing`. Current advisory reports go to `reports/security/current`.

Performance results reflect this host, a development frontend, Testing middleware, elevated general test throttles and PostgreSQL. They are not production SLO validation, sustained load, soak, stress, or capacity proof. Forty samples give only a rough p95 baseline. Browser projects do not certify actual Windows/macOS/iOS/Android combinations, physical mobile devices, or branded Safari/Chrome/Edge releases. WebKit on Windows is an engine compatibility test.

Automated accessibility checks cannot certify WCAG compliance or replace screen-reader and human usability testing. Security checks are not an external penetration test. Live Redis/Azurite, notifications, scheduled-worker deployment, payments, printer/scale, backup/restore and human UAT remain outside this completed automated scope.

### WebKit fixture limitation

A standalone Windows WebKit probe imported a synthetic cookie with `sameSite: Strict` and read it back as `None`. The suite therefore verifies actual login `Set-Cookie` headers for `HttpOnly` and `SameSite=Strict` in global setup, checks HttpOnly/JavaScript isolation and missing-CSRF rejection in every engine, and checks restored SameSite metadata in Chromium/Firefox. WebKit imported-cookie metadata does not establish browser enforcement of SameSite. API tests retain the server-side attribute checks.
