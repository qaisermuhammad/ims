"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.BlobRecoveryExportStorage = exports.ManagedIdentityBlobClientProvider = exports.AzuriteBlobClientProvider = void 0;
exports.createBlobClientProvider = createBlobClientProvider;
const identity_1 = require("@azure/identity");
const storage_blob_1 = require("@azure/storage-blob");
class AzuriteBlobClientProvider {
    connectionString;
    client;
    constructor(connectionString) {
        this.connectionString = connectionString;
        if (!connectionString) {
            throw new Error('AZURITE_CONNECTION_STRING is required in Development');
        }
    }
    getClient() {
        this.client ??= storage_blob_1.BlobServiceClient.fromConnectionString(this.connectionString);
        return this.client;
    }
}
exports.AzuriteBlobClientProvider = AzuriteBlobClientProvider;
class ManagedIdentityBlobClientProvider {
    accountUrl;
    client;
    constructor(accountUrl) {
        this.accountUrl = accountUrl;
        const endpoint = new URL(accountUrl);
        if (endpoint.protocol !== 'https:' || !endpoint.hostname) {
            throw new Error('AZURE_STORAGE_ACCOUNT_URL must be a valid HTTPS endpoint');
        }
    }
    getClient() {
        this.client ??= new storage_blob_1.BlobServiceClient(this.accountUrl, new identity_1.DefaultAzureCredential());
        return this.client;
    }
}
exports.ManagedIdentityBlobClientProvider = ManagedIdentityBlobClientProvider;
function createBlobClientProvider(environment, azuriteConnectionString, accountUrl) {
    if (environment === 'Development') {
        return new AzuriteBlobClientProvider(azuriteConnectionString ?? '');
    }
    if (!accountUrl) {
        throw new Error('AZURE_STORAGE_ACCOUNT_URL is required outside Development');
    }
    return new ManagedIdentityBlobClientProvider(accountUrl);
}
class BlobRecoveryExportStorage {
    provider;
    constructor(provider) {
        this.provider = provider;
    }
    async storePreparedSummary(summaryId, summary) {
        const container = this.provider.getClient().getContainerClient('recovery-exports');
        try {
            await container.createIfNotExists();
        }
        catch (error) {
            throw new Error('Recovery export storage is unavailable', { cause: error });
        }
        const blob = container.getBlockBlobClient(`${summaryId}.json`);
        await blob.uploadData(Buffer.from(JSON.stringify(summary)), {
            blobHTTPHeaders: { blobContentType: 'application/json' },
        });
        return blob.url;
    }
}
exports.BlobRecoveryExportStorage = BlobRecoveryExportStorage;
//# sourceMappingURL=storage.js.map