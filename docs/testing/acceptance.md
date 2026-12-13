# Business acceptance record

Status: **pending owner/cashier sign-off**. Automated tests are evidence, not a substitute for the intended operator accepting the product.

## Automated acceptance scenarios

- UAT-01: cashier signs in using the browser and retains access after reload.
- UAT-02: cash cannot complete without confirmation; accepted receipt matches a stock decrement; reload does not post the sale twice.
- UAT-03: weighted sale at 1.2550 kg × PKR 1.00 records PKR 1.26.
- UAT-04: customer cannot open the staff terminal or read recent counter sales.
- UAT-05: item search, numeric cash entry, and confirmed draft cancellation work.
- UAT-06: desktop 1440px and mobile 390px layouts have no document-width overflow; screenshots retained.
- UAT-07: a registered customer's PKR 1,000 sale with PKR 600 collected posts PKR 400 to Udhaar and records the cash separately.
- UAT-08: a registered customer's PKR 1,000 sale with PKR 2,000 retained posts PKR 1,000 to stored customer funds with zero change.

## Operator walkthrough

Run the isolated browser suite for evidence; run `npm run test:manual` from the repository root for a five-minute disposable session on port 18766. The launcher manages PostgreSQL and both servers, seeds synthetic identities, and normally removes them on expiry. Follow the cleanup guidance in [the catalog](catalog.md) if the launcher is forcibly terminated. Never perform acceptance transactions against live data.

| Acceptance criterion | Expected result | Operator result |
|---|---|---|
| Reference appearance | Blue framed terminal, table-first entry, green totals, keypad and yellow payment key feel acceptable compared with `../design/ipos-web-pos.webp` | Pending |
| Counter speed | Operator scans, edits and clears lines without confusion | Pending |
| Cash and receipt | Tender/change match physical cash; print fits the intended receipt paper | Pending |
| Weighted goods | Intended kg scale is accurate and fractional quantity is readable | Pending |
| Offline recovery | Operator understands pending versus confirmed sales and can recover a rejected sale | Pending |
| Role boundaries | Cashier, inventory, procurement, accountant and owner can perform assigned duties | Pending |
| Inventory/procurement | Receive stock and correct a stale stock edit using synthetic fixtures | Pending |
| Accounts | Compare customer and supplier ledger totals against agreed worked examples | Pending |
| Mixed tender and stored funds | Confirm cash, Udhaar, stored funds, net balance, and receipt figures against UAT-07/08 with a cashier | Pending |
| Hardware | Confirm intended scanner, serial printer, scale, browser and workstation | Pending |

Record tester name, date, device/browser, scenario, observed result, defects, and explicit accept/reject decision. Required signer: business owner, with a cashier completing the counter walkthrough. No acceptance signature has been fabricated.
