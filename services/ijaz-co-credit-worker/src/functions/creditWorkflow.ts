import { app, type InvocationContext, type Timer } from '@azure/functions';
import { getDailyCreditWorkflow } from '../services/registry.js';

app.timer('dailyCreditWorkflow', {
  schedule: '0 0 3 * * *',
  runOnStartup: false,
  useMonitor: true,
  handler: async (_timer: Timer, context: InvocationContext): Promise<void> => {
    const asOf = new Date().toISOString().slice(0, 10);
    try {
      const result = await getDailyCreditWorkflow().run(asOf);
      context.log('credit_workflow_completed', { asOf, ...result });
    } catch (error) {
      context.error('credit_workflow_failed', {
        asOf,
        error: error instanceof Error ? error.message : 'Unexpected workflow error',
      });
      throw error;
    }
  },
});
