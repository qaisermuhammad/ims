# POS receipt archive

Accepted sale receipts remain authoritative in the `pos_sales.receipt_snapshot` database field. After a sale commits, the API writes a JSON copy under `reports/receipts/<year>/<month>/YYYY-MM-DD_<receipt-number>.json`. A year is initialized with all twelve English month folders. Dates use the configured `DOCUMENT_NUMBER_TIME_ZONE` (default `Asia/Shanghai`). The archive root can be changed with `RECEIPT_ARCHIVE_ROOT`; mount it on persistent storage in a container deployment.

The archive is ignored by Git because receipts contain customer and payment details. Include both the database and archive root in backups with appropriate access controls. An archive I/O failure is logged without undoing an accepted sale. Repair missing copies from the database with:

```powershell
python services/ijaz-co-api/manage.py archive_receipts
```

The POS Recent sales list loads every sale for the selected business date, newest first. The date selector can open an earlier day. The receipt panel stays hidden during checkout; a cashier can still select a sale and print when explicitly requested. Reports for older sales with no stored receipt snapshot cannot be reconstructed by the backfill command.
