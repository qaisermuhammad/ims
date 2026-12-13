# Credit sections and automatic identifiers

Reviewed Accounts, Payments, Account statement and Recovery exports, including a 390px mobile layout and dark theme.

- Cash collection and supplier cash-payment references are generated automatically and shown read-only. A failed request retains the current draft reference; successful submission generates the next one. Duplicate references remain rejected. API callers omitting a cash reference receive a server-generated reference.
- Existing sales invoices, POS receipts, supplier receipt IDs and user IDs were already automatically assigned. Existing internal UUIDs and historical document numbers are preserved. Displayed users now use role-based sequential codes such as CASHIER01; credit accounts use ACCOUNT01. New receipts, invoices and supplier payments use LABELYYYYMMDD-NNN, allocated under database locks. Draft reservations may leave gaps. DOCUMENT_NUMBER_TIME_ZONE controls the calendar day (default Asia/Shanghai to match the current system timezone); change to Asia/Karachi for Pakistan business dates. Changing a user role assigns a new display code while preserving the internal account identity. User IDs are visible to administrators in every role group and to each user in Account security.
- Supplier invoice numbers must match the external supplier document. Electronic payment references must come from verified providers; no electronic provider has been configured.
- Credit utilization bars reflect actual balances. Amounts are limited by the selected account balance; the server also enforces positive amounts, duplicate protection and reconciliation.
- Statements resolve readable sales invoice/POS receipt numbers and show an explicit empty state.
- Mobile credit tabs wrap into a two-column grid. Payment forms align at desktop and stack at mobile; tables scroll inside their containers.
- Payments and Recovery data load only when their sections are opened.

Validation: 126 backend tests, Ruff, frontend type checking and 22 frontend tests passed. Browser checks used existing accounts with zero balances; no actual payments were recorded. Populated ledger and partial-payment behavior were tested in isolated test databases. Recovery has no current exports; file downloads remain unavailable in this UI. This review does not claim that a recovery export was generated or downloaded.
