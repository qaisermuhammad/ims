# Extended verification report — 15 November 2026

**All nine local gates passed** via `npm run check`. Machine timestamp: 2026-11-15T06:53:35.051087+00:00. This supersedes the earlier seven-gate report.

| Gate | Result |
|---|---|
| Dependency audits | Passed: both npm services and 30 Python runtime packages |
| PostgreSQL API | 143 passed, including concurrent last-unit sales and identical retries |
| SQLite API | 141 passed; 2 PostgreSQL-only tests skipped here, executed above |
| Focused API security | 67 passed; overlaps API counts |
| Python lint | Passed |
| Frontend unit/component integration | 31 passed |
| Worker unit | 12 passed |
| Production builds | Next.js and TypeScript worker passed |
| Browser system | 34 passed, zero retries: Chromium 12, Firefox 11, WebKit 11 |

Counts overlap across database runs and category selections. The browser suite has 12 scenarios; its API performance scenario runs once.

## Coverage and findings

[The catalog](catalog.md) maps smoke, regression, E2E, exploratory, performance, security, usability and compatibility modules to exact commands. It also maps manual/automated execution and black-box, white-box and gray-box techniques. Unit, integration, system and automated acceptance checks are separate layers. Shared fixtures and isolated PostgreSQL helpers support repeatability.

- Corrected POS contrast failures in change totals, recent-sale controls and empty-state text. Final populated POS main-area axe scans found zero serious/critical A/AA violations in all three engines.
- WebKit exposed login input loss before React initialization. Fields and submit now wait for initialization; real sign-in/reload passes in every engine.
- A standalone Windows WebKit probe imported a Strict synthetic cookie and read it back as None. Setup verifies actual server Set-Cookie headers for Strict/HttpOnly. All engines check JavaScript isolation and missing-CSRF rejection; Chromium/Firefox also check restored SameSite metadata. The WebKit fixture limitation is explicit in the catalog.
- Interactive exploration corrected an invalid regression assumption about the unknown-code message and lookup completion boundary.
- Existing cookie checkout, weighted quantity and mobile layout fixes remain covered.

## Performance and manual evidence

Local Next development proxy → Django Testing → PostgreSQL: 5 warmups, 40 samples, concurrency 4. p50 26.15 ms, p95 45.13 ms, max 47.24 ms, errors 0, short-sample throughput 105.56 requests/s. Provisional p95 <1000 ms passed. This is not production SLO, sustained load, soak, stress or capacity proof.

[Agent-operated manual exploratory observations](manual/exploratory-2026-11-15.md) were recorded separately. Human participant usability and owner/cashier UAT remain pending. Automated accessibility cannot certify WCAG compliance; security tests and advisory audits are not an external penetration test. Browser engines on this host do not establish physical device/OS compatibility.

## Evidence and boundaries

- [Machine summary](../../reports/testing/summary.json), logs and JUnit under `reports/testing/`.
- [Browser HTML](../../reports/testing/browser-report/index.html), PNG, axe JSON and performance JSON under `reports/testing/browser-artifacts/`.
- [Advisory summary](../../reports/security/current/summary.json).
- [Acceptance checklist](acceptance.md); [cleanup manifest](../../reports/cleanup.txt).

Synthetic accounts and disposable databases were used. No matching test containers remained after the final run. Operational data/configuration were preserved. CI is configured, not executed remotely in this session. Real scanner/printer/scale, live Redis/Azurite, notification delivery, worker deployment, backup/restore, production traffic and human acceptance remain unverified.
