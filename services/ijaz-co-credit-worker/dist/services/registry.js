"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.getDailyCreditWorkflow = getDailyCreditWorkflow;
exports.closeServices = closeServices;
const pino_1 = __importDefault(require("pino"));
const config_js_1 = require("../config.js");
const database_js_1 = require("./database.js");
const storage_js_1 = require("./storage.js");
const workflow_js_1 = require("./workflow.js");
let workflow;
let data;
function getDailyCreditWorkflow() {
    if (workflow) {
        return workflow;
    }
    const config = (0, config_js_1.loadWorkerConfig)();
    data = new database_js_1.PostgresCreditWorkflowData(config.databaseUrl);
    const blobProvider = (0, storage_js_1.createBlobClientProvider)(config.environment, config.azuriteConnectionString, config.storageAccountUrl);
    workflow = new workflow_js_1.DailyCreditWorkflow(data, data, new storage_js_1.BlobRecoveryExportStorage(blobProvider), {
        reminderDaysPastDue: config.reminderDaysPastDue,
        creditBlockDaysPastDue: config.creditBlockDaysPastDue,
        recoverySummaryDaysPastDue: config.recoverySummaryDaysPastDue,
    }, (0, pino_1.default)({ level: process.env.LOG_LEVEL ?? 'info' }));
    return workflow;
}
async function closeServices() {
    await data?.close();
    data = undefined;
    workflow = undefined;
}
//# sourceMappingURL=registry.js.map