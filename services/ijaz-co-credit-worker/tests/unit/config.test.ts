import { describe, expect, it } from 'vitest';
import { loadWorkerConfig } from '../../src/config.js';

const developmentEnvironment = {
  AZURE_FUNCTIONS_ENVIRONMENT: 'Development',
  AZURITE_CONNECTION_STRING: 'UseDevelopmentStorage=true',
  DATABASE_URL: 'postgresql://localhost/ijaz_co',
};

describe('worker configuration', () => {
  it('uses the fixed 03:00 UTC timer and 1/7/30 day policy', () => {
    const config = loadWorkerConfig(developmentEnvironment);
    expect(config.timerSchedule).toBe('0 0 3 * * *');
    expect(config.timerTimeZone).toBe('UTC');
    expect(config.reminderDaysPastDue).toBe(1);
    expect(config.creditBlockDaysPastDue).toBe(7);
    expect(config.recoverySummaryDaysPastDue).toBe(30);
  });

  it('requires a database and the selected storage provider configuration', () => {
    expect(() => loadWorkerConfig({})).toThrow('DATABASE_URL is required');
    expect(() =>
      loadWorkerConfig({
        DATABASE_URL: 'postgresql://localhost/ijaz_co',
        AZURE_STORAGE_ACCOUNT_URL: 'http://storage.example',
      }),
    ).toThrow('HTTPS');
  });
});
