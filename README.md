# Ijaz & Co Management System

Ijaz & Co combines a public shop website with a private business system for sales, stock, customers, supplier purchases, and customer credit (Udhaar).

## Public portfolio deployment

This repository contains the full application source and tests. A Vercel deployment of the Next.js service alone is a **static project showcase**, not a working POS or online shop. The Django API, PostgreSQL, Redis, and scheduled worker need separate hosting for live business functions. Do not use a portfolio deployment to accept real sales, payments, or customer details.

To publish the showcase from GitHub on Vercel:

1. Import the GitHub repository as a new Vercel project and set **Root Directory** to `services/ijaz-co-storefront`.
2. Add the environment variable `PORTFOLIO_MODE=true` for the deployment environments you use.
3. Keep `API_PROXY_TARGET` and `NEXT_PUBLIC_API_BASE_URL` unset for this showcase. Deploy the project using the detected Next.js framework.

Portfolio mode renders an API-free overview at `/` and redirects application pages to it. It shows an **illustrative** terminal preview with sample data; no sale is submitted. The actual product, login, and POS screens run only in the full local stack or a separately hosted production stack. To verify the portfolio build locally, run `PORTFOLIO_MODE=true npm --prefix services/ijaz-co-storefront run build` in a POSIX shell, or in PowerShell set `$env:PORTFOLIO_MODE='true'` before running the build and remove it afterward.

Before creating a public GitHub repository, review the files staged by Git. `.env`, local settings, database data, receipts, generated test/security reports, local Azure plans, and the third party POS design reference are excluded by `.gitignore`. Do not add them with `git add -f`. Never claim live payment processing or completed business acceptance: the current implementation and test limits are documented below.

## Who uses the system?

There are two kinds of accounts:

- **Customers** can browse the public shop and create their own customer account. This does not give them access to business or staff screens.
- **Employees** are added by the owner. Each employee gets an individual account and can only use the parts of the system allowed by their assigned role.

### Who assigns employee roles?

**The super-user decides.** When adding an employee in **User Management**, choose the role that best matches that person's job. Only the Django super-user has owner-level access to every workspace and staff-management controls. The super-user can change an employee's role or deactivate their account later. Employees cannot grant themselves access or create other staff accounts.

| Choose this role for... | Access provided |
|---|---|
| **Cashier** — the person serving customers at the counter | POS sales, barcode/SKU lookup, customer lookup, and read-only stock information |
| **Inventory** — the person responsible for product records and stock counts | Product setup, stock viewing, and reasoned stock corrections |
| **Procurement** — the person ordering goods and receiving supplier deliveries | Supplier records, invoice receiving, and adding received goods to stock |
| **Accountant** — the person handling accounts and payments | Customer Udhaar and payments, plus supplier balances and payments |
| **Customer** — a shopper | Public shop and their own customer account; no staff screens |
| **Owner** — the business owner | Full system access, including managing employee accounts and roles |

For example, make the counter operator a **Cashier**, the stock-counting employee **Inventory**, and the person recording Udhaar or supplier payments **Accountant**. Give each employee their own account; never share the super-user login. These are fixed role templates, not individually editable permissions. Each employee currently has one staff role. If one person genuinely needs duties from multiple roles, assign the role that fits their main job and have the super-user perform the other restricted work; combining roles is not currently supported.

Customers use **Create account** on the public website. Do not use customer registration for employees: the owner creates employee accounts from **User Management** after signing in.

## Start the local system

Requirements: Docker Desktop with the Linux engine, Python 3.13+, Node.js, and npm. Run commands from `D:\ims`. On first setup, run `Copy-Item .env.example .env`, then replace the placeholders in `.env` before starting services. `DATABASE_URL` must use the same PostgreSQL credentials as `POSTGRES_USER` and `POSTGRES_PASSWORD`. Set a stable random `DJANGO_SECRET_KEY` and a matching RSA PEM key pair in `AUTH_PRIVATE_KEY` and `AUTH_PUBLIC_KEY` (encode PEM newlines as literal `\n` in `.env`). Placeholder signing keys will prevent the API from starting. Keep `.env` private; do not overwrite an existing local `.env`.

1. Start PostgreSQL and supporting services:

   ```powershell
   Set-Location D:\ims
   docker compose up -d
   ```

2. In an API terminal, load `.env`, install dependencies, and apply migrations:

   ```powershell
   Set-Location D:\ims
   Get-Content .env | ForEach-Object {
     if ($_ -match '^\s*([^#=\s]+)\s*=\s*(.*)\s*$') {
       [Environment]::SetEnvironmentVariable($matches[1], $matches[2].Trim('"', "'"), 'Process')
     }
   }
   python -m pip install -e "services\ijaz-co-api[dev]"
   python services\ijaz-co-api\manage.py migrate
   ```

   For the first setup, create the owner with `python services\ijaz-co-api\manage.py createsuperuser`. Optionally add illustrative products with `python services\ijaz-co-api\manage.py seed_demo_products`. Then start the API in this terminal:

   ```powershell
   python services\ijaz-co-api\manage.py runserver 8000
   ```

3. In a second terminal, start the website:

   ```powershell
   Set-Location D:\ims
   npm --prefix services\ijaz-co-storefront install
   npm --prefix services\ijaz-co-storefront run dev
   ```

Open [the website](http://localhost:3000). The API health endpoint is [localhost:8000/api/health](http://localhost:8000/api/health); the API root is not the website. Use the owner's email and password to sign in. Customer registration is for shoppers; the owner creates staff accounts in User Management.

### Super-user credential practices

`createsuperuser` is a one-time local bootstrap command, not a source of default credentials. It prompts you to set the owner email, phone number, name, and password; the project does not ship with a shared username or password. Use a unique owner account and a long, unique password stored in an approved password manager. Never share the owner account or put its password in source code, `.env`, or chat.

In larger organizations, administrator access is normally tied to each person's identity through a central identity provider, with multi-factor authentication, least-privilege role assignments, audited access, and a separately protected emergency ("break-glass") account. This project currently uses local email/password authentication and role-based permissions; it does not yet provide enterprise SSO or MFA. Do not treat its local super-user as an enterprise identity-management solution.

Use a separate, individually assigned owner account for administration and a restricted staff account for routine work. Store owner credentials in an access-controlled password manager, limit who can run administration commands on the API host, and review privileged activity. Enterprise deployments should integrate a central identity provider with phishing-resistant MFA, time-limited privileged access, and monitored emergency access. These are deployment requirements, not features supplied by `createsuperuser`. See [Microsoft privileged account guidance](https://learn.microsoft.com/en-us/security/privileged-access-workstations/privileged-access-accounts) and [emergency access guidance](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access).

All **login accounts** require email and phone, including those created with `createsuperuser`. The command validates email and phone, normalizes the phone to international format (Pakistan is the default country), and enforces password strength even if Django's interactive weak-password warning is bypassed. Database constraints also reject blank email and phone values on login accounts. Staff-created customer records require a phone but may omit email; these records are not necessarily login accounts. Sign-in uses email plus password; a phone number is contact/recovery information, not a sign-in identifier. Creating an owner does not mark either contact as verified.

## Important security notes

- Public registration creates **customer** accounts only. Only a Django super-user can create, change, or deactivate employee accounts or access every workspace.
- Every new customer or staff account must have a unique email address and phone number. Phone numbers are selected with a country code (Pakistan is the default); local Pakistani numbers may be entered with the leading `0`.
- New accounts receive an email verification code. Sign in and open **Contact verification** to verify the phone with a second code. Unverified contact details are clearly marked; changing an email or phone requires verifying the new value.
- Every account can reset its own password from **Forgot your password?** using a code sent to its verified email or registered phone. Phone reset verifies phone ownership as part of the process. Reset codes expire after ten minutes and require a strong password of at least 8 characters.
- For local development, email verification codes are printed in the API terminal when `EMAIL_HOST` is blank. Phone codes are logged there when Twilio is not configured. This behavior is Development-only; do not rely on terminal delivery in production.
- Before deploying, configure SMTP using `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, and `DEFAULT_FROM_EMAIL`. Configure phone delivery with the Twilio `SMS_TWILIO_ACCOUNT_SID`, `SMS_TWILIO_AUTH_TOKEN`, and `SMS_TWILIO_FROM_NUMBER` settings. Keep these values private.
- Use a strong password of at least 8 characters for each account.
- If you forget the local super-user password, use the login page's password-reset flow with the super-user's email or registered phone. For direct local administration, run `python services\ijaz-co-api\manage.py changepassword owner@example.com` with the super-user's email address; enter the new password at the prompts.
- Keep `.env` private. Do not share or commit it, and do not use local development secrets in production.
- Deactivating an employee removes their access while keeping their business records.
- Role checks are enforced by the API as well as the website. Still, review each employee's access and deactivate accounts promptly when they leave.

## Products and inventory

Inventory staff and the owner can use **Products & inventory** to add, edit, and delete products. Product details include description, SKU, barcode, prices, opening/current quantity, reorder point, and an optional product photo URL. Use an HTTPS photo link; the catalog displays a local category illustration when no photo is supplied. These illustrations are generic representations, not photographs of a specific brand or package.

Stock corrections require a reason and reject stale edits if stock changed after the editor was opened. Products sold in packs, bottles, tins, cans, or individual units use whole quantities; weighted products such as rice support four decimal places. Deleting a product removes it from the active catalog while retaining inventory and transaction history. Product units cannot be changed after creation.

Orders and POS sales aggregate repeated product lines and check authoritative stock under database row locks. Insufficient stock rejects the transaction; stock cannot become negative. Browser stock hints are snapshots, so the API performs the final check when a sale or order is submitted.

## Developer checks

Run these from the project folder:

```powershell
npm --prefix services\ijaz-co-storefront test
npm --prefix services\ijaz-co-storefront run build
python -m pytest services\ijaz-co-api\tests
python -m ruff check services\ijaz-co-api
```

The API contract and interactive documentation are available at `/api/openapi.json` and `/api/docs` when the API is running.

### Counter checkout

The POS accepts barcode/SKU entry and item search. Scanning packaged items adds one unit; scanning weighed items selects the product for a measured quantity. Packaged units must be whole numbers; measured quantities support four decimal places. Cart quantities are editable and cannot exceed the stock snapshot, with a final atomic stock check by the API.

For cash, the cashier explicitly chooses what happens to the difference between tender and sale total:

- **Return change:** the normal cash sale. On a PKR 1,000 sale with PKR 2,000 tendered, PKR 1,000 is returned.
- **Add unpaid amount to Udhaar:** requires a registered customer with an eligible credit account. On a PKR 1,000 sale with PKR 600 collected, PKR 400 becomes Udhaar. The API locks the account and checks the remaining credit limit.
- **Keep excess as customer credit:** requires a registered customer. On a PKR 1,000 sale with PKR 2,000 collected, PKR 1,000 is recorded as stored customer funds and no change is returned.

The customer detail panel shows outstanding Udhaar, stored funds, available borrowing limit, and signed net balance separately. The receipt records the cash collected and the amount assigned to Udhaar or stored funds. Stored funds are recorded separately from the borrowing ledger; **spending stored funds at checkout is not implemented yet**. Full Udhaar sales require a selected registered customer and pass the server-side credit-limit and blocked-account checks. Electronic payments, including bank transfers, are unavailable. The displayed total is submitted as an expectation so changed prices reject checkout for review.

Sales are saved to a queue scoped to the signed-in user before submission. Network retries reuse their idempotency keys. Offline sales remain pending; they are not final receipts or guaranteed stock reservations. Rejections remain visible for correction. Keep browser data until all saved sales have synced. Confirmed receipts use server-recorded prices, amounts, cashier identity, customer, and receipt number. Recent sales is grouped by business day, with an All cashiers/My sales filter; receipt JSON is archived under year and month folders. Browser receipt printing and an optional kg scale are available from the terminal controls.

The current implementation does not include card processing, tax rules, discounts, returns, or cash-drawer shift accounting.

## Project layout

- `services/ijaz-co-api/`: Django domain models, services, migrations, and API tests.
- `services/ijaz-co-storefront/`: Next.js UI; tests grouped under `unit`, `integration`, and `system`.
- `services/ijaz-co-credit-worker/`: scheduled credit workflow and unit tests.
- `contracts/openapi/`: shared API specification.
- `docs/architecture/`, `docs/security/`: blueprint and security guidance. The local third party POS reference image is excluded from the public repository.
- `docs/reviews/`: historical reviews; their results describe the date of each review.
- `docs/testing/`: test strategy, catalog, current results, cleanup history, and business acceptance checklist.
- `scripts/`: repeatable checks and a disposable system-test API.
- `reports/security/`: generated dependency audit evidence (ignored).
- `reports/testing/`: generated logs, XML results, browser traces, and screenshots (ignored).

## Quality checks

Install service dependencies using the setup steps above, then install the test browser once:

```powershell
npm --prefix services/ijaz-co-storefront exec -- playwright install chromium firefox webkit
npm run check
```

`npm run check` runs the dependency audit, disposable PostgreSQL tests (Docker required), API and security tests, Ruff, frontend/worker tests, production builds, and Chromium/Firefox/WebKit system tests. Every gate produces a log under `reports/testing`; any failed gate returns a nonzero exit code. Browser tests start their own loopback servers on ports 18765/18766 and use synthetic data. Do not run another build or development server for this frontend simultaneously.

The [12 December 2026 test record](docs/testing/results-2026-12-12.md) reports passing local API, security, frontend, worker, lint, type, and build checks. PostgreSQL/browser gates were blocked because Docker's Linux engine was unavailable; the advisory audit could not reach PyPI through the configured proxy. Browser E2E, performance, compatibility, current manual testing, and owner/cashier acceptance must be rerun before claiming those checks passed.

See [testing strategy](docs/testing/strategy.md) and [UAT checklist](docs/testing/acceptance.md). Business acceptance remains pending until the owner/cashier approves the workflow and reference-image fidelity.

See the [test catalog](docs/testing/catalog.md) for smoke, regression, E2E, exploratory, performance, security, usability and compatibility commands.
