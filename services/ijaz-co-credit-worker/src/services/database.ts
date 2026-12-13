import { randomUUID } from 'node:crypto';
import { Pool } from 'pg';
import type {
  CreditWorkflowDataPort,
  OverdueLedgerEntry,
  RecoverySummary,
  ReminderDeliveryPort,
} from './interfaces.js';

export class PostgresCreditWorkflowData implements CreditWorkflowDataPort, ReminderDeliveryPort {
  private readonly pool: Pool;

  constructor(databaseUrl: string) {
    this.pool = new Pool({ connectionString: databaseUrl, max: 5, connectionTimeoutMillis: 5000 });
  }

  async healthCheck(): Promise<boolean> {
    try {
      await this.pool.query('SELECT 1');
      return true;
    } catch {
      return false;
    }
  }

  async listOverdueLedgerEntries(asOf: string): Promise<OverdueLedgerEntry[]> {
    const result = await this.pool.query<{
      account_id: string;
      customer_id: string;
      invoice_id: string;
      ledger_entry_id: string;
      due_date: string;
      days_past_due: number;
      outstanding_amount: string;
    }>(
      `SELECT ca.account_id::text AS account_id,
              ca.customer_id::text AS customer_id,
              le.invoice_id::text AS invoice_id,
              MIN(le.ledger_entry_id)::text AS ledger_entry_id,
              le.due_date::text AS due_date,
              ($1::date - le.due_date)::int AS days_past_due,
              SUM(CASE WHEN le.direction = 'debit' THEN le.amount ELSE -le.amount END)::text AS outstanding_amount
         FROM credit_ledger_entries le
         JOIN credit_accounts ca ON ca.account_id = le.account_id
        WHERE le.invoice_id IS NOT NULL
          AND le.due_date < $1::date
        GROUP BY ca.account_id, ca.customer_id, le.invoice_id, le.due_date
       HAVING SUM(CASE WHEN le.direction = 'debit' THEN le.amount ELSE -le.amount END) > 0
        ORDER BY le.due_date, ca.account_id, le.invoice_id`,
      [asOf],
    );
    return result.rows.map((row) => ({
      accountId: row.account_id,
      customerId: row.customer_id,
      invoiceId: row.invoice_id,
      ledgerEntryId: row.ledger_entry_id,
      dueDate: row.due_date,
      daysPastDue: row.days_past_due,
      outstandingAmount: row.outstanding_amount,
    }));
  }

  async listVerificationEvidence(customerId: string): Promise<string[]> {
    const result = await this.pool.query<{ evidence_ids: string[] | null }>(
      `SELECT wr.evidence_ids
         FROM wholesale_reviews wr
        WHERE wr.customer_id = $1::uuid
        ORDER BY wr.submitted_at DESC`,
      [customerId],
    );
    return result.rows.flatMap((row) => row.evidence_ids ?? []);
  }

  async blockFurtherCredit(accountId: string, reason: string, asOf: string): Promise<void> {
    const client = await this.pool.connect();
    try {
      await client.query('BEGIN');
      const { rows } = await client.query<{ status: string }>(
        'SELECT status FROM credit_accounts WHERE account_id = $1::uuid FOR UPDATE',
        [accountId],
      );
      if (rows.length === 0) {
        await client.query('ROLLBACK');
        return;
      }
      const overdue = await client.query(
        `SELECT 1
           FROM credit_ledger_entries le
          WHERE le.account_id = $1::uuid
            AND le.invoice_id IS NOT NULL
            AND le.due_date <= $2::date - 7
          GROUP BY le.invoice_id, le.due_date
         HAVING SUM(CASE WHEN le.direction = 'debit' THEN le.amount ELSE -le.amount END) > 0
          LIMIT 1`,
        [accountId, asOf],
      );
      if (overdue.rowCount && rows[0].status !== 'blocked') {
        await client.query(
          `UPDATE credit_accounts
              SET status = 'blocked', block_reason = $2, updated_at = NOW()
            WHERE account_id = $1::uuid`,
          [accountId, reason.slice(0, 256)],
        );
        await client.query(
          `INSERT INTO sync_change_records(entity_type, entity_id, change_type, data, changed_at)
           VALUES ('credit_account', $1::uuid, 'updated', jsonb_build_object('status', 'blocked'), NOW())`,
          [accountId],
        );
      }
      await client.query('COMMIT');
    } catch (error) {
      await client.query('ROLLBACK');
      throw error;
    } finally {
      client.release();
    }
  }

  async createRecoverySummary(summary: RecoverySummary): Promise<string> {
    const exportId = summary.exportId ?? randomUUID();
    const client = await this.pool.connect();
    try {
      await client.query('BEGIN');
      const result = await client.query<{ export_id: string }>(
        `INSERT INTO credit_recovery_exports
          (export_id, customer_id, account_id, days_past_due, status, "references", generated_for, created_at)
         VALUES ($1::uuid, $2::uuid, $3::uuid, $4, 'pending_review', $5::jsonb, $6::date, NOW())
         ON CONFLICT (account_id, generated_for)
         DO UPDATE SET days_past_due = GREATEST(credit_recovery_exports.days_past_due, EXCLUDED.days_past_due),
                       "references" = EXCLUDED."references"
         RETURNING export_id::text`,
        [
          exportId,
          summary.customerId,
          summary.accountId,
          summary.daysPastDue,
          JSON.stringify(summary.references.map((reference) => `${reference.kind}:${reference.referenceId}`)),
          summary.generatedFor,
        ],
      );
      await client.query('COMMIT');
      return result.rows[0].export_id;
    } catch (error) {
      await client.query('ROLLBACK');
      throw error;
    } finally {
      client.release();
    }
  }

  async attachRecoverySummaryBlob(summaryId: string, blobUrl: string): Promise<void> {
    await this.pool.query(
      'UPDATE credit_recovery_exports SET blob_url = $2 WHERE export_id = $1::uuid',
      [summaryId, blobUrl],
    );
  }

  async queueReminder(input: {
    customerId: string;
    accountId: string;
    invoiceId: string;
    outstandingAmount: string;
    dueDate: string;
    reminderOn: string;
  }): Promise<void> {
    await this.pool.query(
      `INSERT INTO credit_reminder_outbox(account_id, invoice_id, reminder_on, status, created_at)
       VALUES ($1::uuid, $2::uuid, $3::date, 'queued', NOW())
       ON CONFLICT (account_id, invoice_id, reminder_on) DO NOTHING`,
      [input.accountId, input.invoiceId, input.reminderOn],
    );
  }

  async close(): Promise<void> {
    await this.pool.end();
  }
}
