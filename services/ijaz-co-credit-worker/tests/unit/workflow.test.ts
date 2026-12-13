import { describe, expect, it, vi } from 'vitest';
import type {
  CreditWorkflowDataPort,
  OverdueLedgerEntry,
  RecoveryExportStoragePort,
  ReminderDeliveryPort,
} from '../../src/services/interfaces.js';
import { DailyCreditWorkflow } from '../../src/services/workflow.js';

const overdue: OverdueLedgerEntry[] = [
  {
    accountId: '00000000-0000-4000-8000-000000000001',
    customerId: '00000000-0000-4000-8000-000000000002',
    invoiceId: '00000000-0000-4000-8000-000000000003',
    ledgerEntryId: '00000000-0000-4000-8000-000000000004',
    dueDate: '2026-10-01',
    daysPastDue: 35,
    outstandingAmount: '125.50',
  },
];

describe('daily credit workflow', () => {
  it('queues reminders, blocks at day seven, and prepares review exports at day thirty', async () => {
    const data: CreditWorkflowDataPort = {
      listOverdueLedgerEntries: vi.fn().mockResolvedValue(overdue),
      listVerificationEvidence: vi.fn().mockResolvedValue(['evidence-reference']),
      blockFurtherCredit: vi.fn().mockResolvedValue(undefined),
      createRecoverySummary: vi.fn().mockResolvedValue('export-reference'),
      attachRecoverySummaryBlob: vi.fn().mockResolvedValue(undefined),
    };
    const reminders: ReminderDeliveryPort = {
      queueReminder: vi.fn().mockResolvedValue(undefined),
    };
    const storage: RecoveryExportStoragePort = {
      storePreparedSummary: vi.fn().mockResolvedValue('https://storage.example/export.json'),
    };
    const logger = { info: vi.fn(), warn: vi.fn() };
    const workflow = new DailyCreditWorkflow(
      data,
      reminders,
      storage,
      { reminderDaysPastDue: 1, creditBlockDaysPastDue: 7, recoverySummaryDaysPastDue: 30 },
      logger,
    );

    const result = await workflow.run('2026-11-05');

    expect(result).toEqual({
      remindersQueued: 1,
      accountsBlocked: 1,
      recoverySummariesPrepared: 1,
    });
    expect(data.blockFurtherCredit).toHaveBeenCalledWith(
      overdue[0].accountId,
      'Overdue balance reached the 7-day threshold',
      '2026-11-05',
    );
    expect(data.createRecoverySummary).toHaveBeenCalledWith(
      expect.objectContaining({
        outstandingAmount: '125.50',
        references: expect.arrayContaining([
          { kind: 'ledger_entry', referenceId: overdue[0].ledgerEntryId },
          { kind: 'invoice', referenceId: overdue[0].invoiceId },
          { kind: 'verification_evidence', referenceId: 'evidence-reference' },
        ]),
      }),
    );
    expect(storage.storePreparedSummary).toHaveBeenCalledTimes(1);
  });
});


describe('overdue boundary rules', () => {
  it.each([
    [0, 0, 0, 0], [1, 1, 0, 0], [6, 1, 0, 0],
    [7, 1, 1, 0], [29, 1, 1, 0], [30, 1, 1, 1],
  ])('applies the correct actions at day %i', async (days, reminders, blocks, summaries) => {
    const data: CreditWorkflowDataPort = {
      listOverdueLedgerEntries: vi.fn().mockResolvedValue([{...overdue[0], daysPastDue:days}]),
      listVerificationEvidence: vi.fn().mockResolvedValue([]),
      blockFurtherCredit: vi.fn().mockResolvedValue(undefined),
      createRecoverySummary: vi.fn().mockResolvedValue('summary'),
      attachRecoverySummaryBlob: vi.fn().mockResolvedValue(undefined),
    };
    const workflow = new DailyCreditWorkflow(data, {queueReminder:vi.fn()},
      {storePreparedSummary:vi.fn().mockResolvedValue('https://example.test/summary')},
      {reminderDaysPastDue:1,creditBlockDaysPastDue:7,recoverySummaryDaysPastDue:30},
      {info:vi.fn(),warn:vi.fn()});
    expect(await workflow.run('2026-11-15')).toEqual({
      remindersQueued:reminders,accountsBlocked:blocks,recoverySummariesPrepared:summaries,
    });
  });
});
