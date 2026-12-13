"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
const functions_1 = require("@azure/functions");
const registry_js_1 = require("../services/registry.js");
functions_1.app.timer('dailyCreditWorkflow', {
    schedule: '0 0 3 * * *',
    runOnStartup: false,
    useMonitor: true,
    handler: async (_timer, context) => {
        const asOf = new Date().toISOString().slice(0, 10);
        try {
            const result = await (0, registry_js_1.getDailyCreditWorkflow)().run(asOf);
            context.log('credit_workflow_completed', { asOf, ...result });
        }
        catch (error) {
            context.error('credit_workflow_failed', {
                asOf,
                error: error instanceof Error ? error.message : 'Unexpected workflow error',
            });
            throw error;
        }
    },
});
//# sourceMappingURL=creditWorkflow.js.map