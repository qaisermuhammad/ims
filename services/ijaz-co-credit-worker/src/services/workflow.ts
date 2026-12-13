import type {
  CreditWorkflowDataPort,
  DailyCreditWorkflowPort,
  OverdueLedgerEntry,
  RecoveryExportStoragePort,
  RecoverySummaryReference,
  ReminderDeliveryPort,
} from './interfaces.js';

export interface WorkflowLogger {
  info(fields: Record<string, unknown>, message: string): void;
  warn(fields: Record<string, unknown>, message: string): void;
}

export class DailyCreditWorkflow implements DailyCreditWorkflowPort {
  constructor(
    private readonly data: CreditWorkflowDataPort,
    private readonly reminders: ReminderDeliveryPort,
    private readonly storage: RecoveryExportStoragePort,
    private readonly thresholds: {
      reminderDaysPastDue: number;
      creditBlockDaysPastDue: number;
      recoverySummaryDaysPastDue: number;
    },
    private readonly logger: WorkflowLogger,
  ) {}

  async run(asOf: string): Promise<{
    remindersQueued: number;
    accountsBlocked: number;
    recoverySummariesPrepared: number;
  }> {
    const entries = await this.data.listOverdueLedgerEntries(asOf);
    let remindersQueued = 0;
    let accountsBlocked = 0;
    let recoverySummariesPrepared = 0;
    const blockedAccounts = new Set<string>();

    for (const entry of entries) {
      if (entry.daysPastDue >= this.thresholds.reminderDaysPastDue) {
        try {
          await this.reminders.queueReminder({
            customerId: entry.customerId,
            accountId: entry.accountId,
            invoiceId: entry.invoiceId,
            outstandingAmount: entry.outstandingAmount,
            dueDate: entry.dueDate,
            reminderOn: asOf,
          });
          remindersQueued += 1;
        } catch (error) {
          this.logger.warn(
            { error, accountId: entry.accountId, invoiceId: entry.invoiceId },
            'Reminder could not be queued; continuing the daily review',
          );
        }
      }
      if (
        entry.daysPastDue >= this.thresholds.creditBlockDaysPastDue &&
        !blockedAccounts.has(entry.accountId)
      ) {
        await this.data.blockFurtherCredit(
          entry.accountId,
          'Overdue balance reached the 7-day threshold',
          asOf,
        );
        blockedAccounts.add(entry.accountId);
        accountsBlocked += 1;
      }
    }

    const summaryGroups = groupRecoveryEntries(
      entries.filter((entry) => entry.daysPastDue >= this.thresholds.recoverySummaryDaysPastDue),
    );
    for (const group of summaryGroups) {
      const evidenceIds = await this.data.listVerificationEvidence(group.customerId);
      const references: RecoverySummaryReference[] = [
        ...group.entries.flatMap((entry) => [
          { kind: 'ledger_entry' as const, referenceId: entry.ledgerEntryId },
          { kind: 'invoice' as const, referenceId: entry.invoiceId },
        ]),
        ...evidenceIds.map((referenceId) => ({
          kind: 'verification_evidence' as const,
          referenceId,
        })),
      ];
      const summary = {
        accountId: group.accountId,
        customerId: group.customerId,
        daysPastDue: Math.max(...group.entries.map((entry) => entry.daysPastDue)),
        outstandingAmount: sumMoney(group.entries),
        references,
        generatedFor: asOf,
      };
      const summaryId = await this.data.createRecoverySummary(summary);
      const blobUrl = await this.storage.storePreparedSummary(summaryId, {
        ...summary,
        exportId: summaryId,
      });
      await this.data.attachRecoverySummaryBlob(summaryId, blobUrl);
      recoverySummariesPrepared += 1;
    }

    return { remindersQueued, accountsBlocked, recoverySummariesPrepared };
  }
}

function groupRecoveryEntries(entries: OverdueLedgerEntry[]): Array<{
  accountId: string;
  customerId: string;
  entries: OverdueLedgerEntry[];
}> {
  const groups = new Map<string, { accountId: string; customerId: string; entries: OverdueLedgerEntry[] }>();
  for (const entry of entries) {
    const group = groups.get(entry.accountId) ?? {
      accountId: entry.accountId,
      customerId: entry.customerId,
      entries: [],
    };
    group.entries.push(entry);
    groups.set(entry.accountId, group);
  }
  return [...groups.values()];
}

function sumMoney(entries: OverdueLedgerEntry[]): string {
  const cents = entries.reduce((sum, entry) => {
    const [whole, fraction = ''] = entry.outstandingAmount.split('.');
    return sum + BigInt(whole) * 100n + BigInt(fraction.padEnd(2, '0').slice(0, 2));
  }, 0n);
  return `${cents / 100n}.${String(cents % 100n).padStart(2, '0')}`;
}
