import pino from 'pino';
import { loadWorkerConfig } from '../config.js';
import { PostgresCreditWorkflowData } from './database.js';
import { createBlobClientProvider, BlobRecoveryExportStorage } from './storage.js';
import { DailyCreditWorkflow } from './workflow.js';

let workflow: DailyCreditWorkflow | undefined;
let data: PostgresCreditWorkflowData | undefined;

export function getDailyCreditWorkflow(): DailyCreditWorkflow {
  if (workflow) {
    return workflow;
  }
  const config = loadWorkerConfig();
  data = new PostgresCreditWorkflowData(config.databaseUrl);
  const blobProvider = createBlobClientProvider(
    config.environment,
    config.azuriteConnectionString,
    config.storageAccountUrl,
  );
  workflow = new DailyCreditWorkflow(
    data,
    data,
    new BlobRecoveryExportStorage(blobProvider),
    {
      reminderDaysPastDue: config.reminderDaysPastDue,
      creditBlockDaysPastDue: config.creditBlockDaysPastDue,
      recoverySummaryDaysPastDue: config.recoverySummaryDaysPastDue,
    },
    pino({ level: process.env.LOG_LEVEL ?? 'info' }),
  );
  return workflow;
}

export async function closeServices(): Promise<void> {
  await data?.close();
  data = undefined;
  workflow = undefined;
}
