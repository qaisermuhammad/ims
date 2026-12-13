"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.DailyCreditWorkflow = void 0;
class DailyCreditWorkflow {
    data;
    reminders;
    storage;
    thresholds;
    logger;
    constructor(data, reminders, storage, thresholds, logger) {
        this.data = data;
        this.reminders = reminders;
        this.storage = storage;
        this.thresholds = thresholds;
        this.logger = logger;
    }
    async run(asOf) {
        const entries = await this.data.listOverdueLedgerEntries(asOf);
        let remindersQueued = 0;
        let accountsBlocked = 0;
        let recoverySummariesPrepared = 0;
        const blockedAccounts = new Set();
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
                }
                catch (error) {
                    this.logger.warn({ error, accountId: entry.accountId, invoiceId: entry.invoiceId }, 'Reminder could not be queued; continuing the daily review');
                }
            }
            if (entry.daysPastDue >= this.thresholds.creditBlockDaysPastDue &&
                !blockedAccounts.has(entry.accountId)) {
                await this.data.blockFurtherCredit(entry.accountId, 'Overdue balance reached the 7-day threshold', asOf);
                blockedAccounts.add(entry.accountId);
                accountsBlocked += 1;
            }
        }
        const summaryGroups = groupRecoveryEntries(entries.filter((entry) => entry.daysPastDue >= this.thresholds.recoverySummaryDaysPastDue));
        for (const group of summaryGroups) {
            const evidenceIds = await this.data.listVerificationEvidence(group.customerId);
            const references = [
                ...group.entries.flatMap((entry) => [
                    { kind: 'ledger_entry', referenceId: entry.ledgerEntryId },
                    { kind: 'invoice', referenceId: entry.invoiceId },
                ]),
                ...evidenceIds.map((referenceId) => ({
                    kind: 'verification_evidence',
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
exports.DailyCreditWorkflow = DailyCreditWorkflow;
function groupRecoveryEntries(entries) {
    const groups = new Map();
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
function sumMoney(entries) {
    const cents = entries.reduce((sum, entry) => {
        const [whole, fraction = ''] = entry.outstandingAmount.split('.');
        return sum + BigInt(whole) * 100n + BigInt(fraction.padEnd(2, '0').slice(0, 2));
    }, 0n);
    return `${cents / 100n}.${String(cents % 100n).padStart(2, '0')}`;
}
//# sourceMappingURL=workflow.js.map