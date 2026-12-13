export interface WorkerConfig {
  environment: string;
  timerSchedule: '0 0 3 * * *';
  timerTimeZone: 'UTC';
  databaseUrl: string;
  reminderDaysPastDue: number;
  creditBlockDaysPastDue: number;
  recoverySummaryDaysPastDue: number;
  storageAccountUrl: string | undefined;
  azuriteConnectionString: string | undefined;
  redisUrl: string | undefined;
}

export function loadWorkerConfig(
  env: Record<string, string | undefined> = process.env,
): WorkerConfig {
  const environment = env.AZURE_FUNCTIONS_ENVIRONMENT ?? 'Production';
  const databaseUrl = env.DATABASE_URL;
  if (!databaseUrl) {
    throw new Error('DATABASE_URL is required for the credit workflow');
  }
  const storageAccountUrl = env.AZURE_STORAGE_ACCOUNT_URL;
  const azuriteConnectionString = env.AZURITE_CONNECTION_STRING;
  if (environment === 'Development' && !azuriteConnectionString) {
    throw new Error('AZURITE_CONNECTION_STRING is required in Development');
  }
  if (environment !== 'Development' && (!storageAccountUrl || !storageAccountUrl.startsWith('https://'))) {
    throw new Error('AZURE_STORAGE_ACCOUNT_URL must be configured with HTTPS outside Development');
  }
  return {
    environment,
    timerSchedule: '0 0 3 * * *',
    timerTimeZone: 'UTC',
    databaseUrl,
    reminderDaysPastDue: 1,
    creditBlockDaysPastDue: 7,
    recoverySummaryDaysPastDue: 30,
    storageAccountUrl,
    azuriteConnectionString,
    redisUrl: env.REDIS_URL,
  };
}
