# Interactive exploratory session — 15 November 2026

Method: agent-operated browser interaction, separate from the scripted Playwright run. This is not a human participant usability study or owner UAT approval.

Environment: fresh disposable PostgreSQL, real Next.js/Django, synthetic owner account, in-app browser in a narrow viewport. No sale was submitted. Scope: 10-minute maximum charter; completed before the five-minute session expiry.

| Probe | Observed result | Decision |
|---|---|---|
| Sign in and open counter | Owner reached catalog, then POS | Pass |
| Scan UNKNOWN-CHARTER | Visible “No active product matches that code”; draft remained empty | Pass |
| Replace invalid code with TEST-PACK | One packaged line added, barcode field reset/focused | Pass |
| Enter 1.5 packs, exact tender and cash confirmation | Visible whole-number error; Complete Sale stayed disabled | Pass |
| Correct quantity to 2 and reconfirm tender | PKR 20 total/tender; Complete Sale enabled | Pass |
| Cancel bill, then Keep items | Confirmation appeared; dismissing it preserved the 2-pack draft | Pass |
| Narrow-view review | Controls remained readable; keypad and payment panel visible in stacked terminal layout | Observed; subjective human approval pending |

Exploration confirmed the exact unknown-code message and a lookup completion boundary. Updated the automated edge-case regression to wait for the actual visible error before scanning the next item. This corrected an invalid test assumption, not a production exception.

Remaining manual charters: scanner timing under rapid scans, real printer/scale, keyboard-only assistive technology use, full shift workflow and end-user usability. Record operator, hardware/browser versions, start/end time, observations, reproducible steps, severity, evidence and accept/reject decision. A screenshot was inspected in the interactive tool; automated desktop/mobile screenshots are retained separately in browser artifacts.
