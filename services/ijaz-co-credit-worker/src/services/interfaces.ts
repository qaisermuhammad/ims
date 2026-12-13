import type { operations } from '../contracts/openapi';

export type CreditAccountQuery =
  operations['listCreditAccounts']['parameters']['query'];
export type CreditAccountsPage =
  operations['listCreditAccounts']['responses']['200']['content']['application/json'];

export interface BusinessApiPort {
  listCreditAccounts(query: CreditAccountQuery): Promise<CreditAccountsPage>;
}

export interface OverdueLedgerEntry {
  accountId: string;
  customerId: string;
  invoiceId: string;
  ledgerEntryId: string;
  dueDate: string;
  daysPastDue: number;
  outstandingAmount: string;
}

export interface RecoverySummaryReference {
  kind: 'ledger_entry' | 'invoice' | 'verification_evidence';
  referenceId: string;
}

export interface RecoverySummary {
  exportId?: string;
  customerId: string;
  accountId: string;
  daysPastDue: number;
  outstandingAmount: string;
  references: RecoverySummaryReference[];
  generatedFor?: string;
}

export interface CreditWorkflowDataPort {
  listOverdueLedgerEntries(asOf: string): Promise<OverdueLedgerEntry[]>;
  listVerificationEvidence(customerId: string): Promise<string[]>;
  blockFurtherCredit(accountId: string, reason: string, asOf: string): Promise<void>;
  createRecoverySummary(summary: RecoverySummary): Promise<string>;
  attachRecoverySummaryBlob(summaryId: string, blobUrl: string): Promise<void>;
}

export interface ReminderDeliveryPort {
  queueReminder(input: {
    customerId: string;
    accountId: string;
    invoiceId: string;
    outstandingAmount: string;
    dueDate: string;
    reminderOn: string;
  }): Promise<void>;
}

export interface RecoveryExportStoragePort {
  storePreparedSummary(summaryId: string, summary: RecoverySummary): Promise<string>;
}

export interface DailyCreditWorkflowPort {
  run(asOf: string): Promise<{
    remindersQueued: number;
    accountsBlocked: number;
    recoverySummariesPrepared: number;
  }>;
}
