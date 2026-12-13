import { DefaultAzureCredential } from '@azure/identity';
import { BlobServiceClient } from '@azure/storage-blob';
import type { RecoveryExportStoragePort, RecoverySummary } from './interfaces.js';

export interface BlobClientProvider {
  getClient(): BlobServiceClient;
}

export class AzuriteBlobClientProvider implements BlobClientProvider {
  private client: BlobServiceClient | undefined;

  constructor(private readonly connectionString: string) {
    if (!connectionString) {
      throw new Error('AZURITE_CONNECTION_STRING is required in Development');
    }
  }

  getClient(): BlobServiceClient {
    this.client ??= BlobServiceClient.fromConnectionString(this.connectionString);
    return this.client;
  }
}

export class ManagedIdentityBlobClientProvider implements BlobClientProvider {
  private client: BlobServiceClient | undefined;

  constructor(private readonly accountUrl: string) {
    const endpoint = new URL(accountUrl);
    if (endpoint.protocol !== 'https:' || !endpoint.hostname) {
      throw new Error('AZURE_STORAGE_ACCOUNT_URL must be a valid HTTPS endpoint');
    }
  }

  getClient(): BlobServiceClient {
    this.client ??= new BlobServiceClient(this.accountUrl, new DefaultAzureCredential());
    return this.client;
  }
}

export function createBlobClientProvider(
  environment: string,
  azuriteConnectionString: string | undefined,
  accountUrl: string | undefined,
): BlobClientProvider {
  if (environment === 'Development') {
    return new AzuriteBlobClientProvider(azuriteConnectionString ?? '');
  }
  if (!accountUrl) {
    throw new Error('AZURE_STORAGE_ACCOUNT_URL is required outside Development');
  }
  return new ManagedIdentityBlobClientProvider(accountUrl);
}

export class BlobRecoveryExportStorage implements RecoveryExportStoragePort {
  constructor(private readonly provider: BlobClientProvider) {}

  async storePreparedSummary(summaryId: string, summary: RecoverySummary): Promise<string> {
    const container = this.provider.getClient().getContainerClient('recovery-exports');
    try {
      await container.createIfNotExists();
    } catch (error) {
      throw new Error('Recovery export storage is unavailable', { cause: error });
    }
    const blob = container.getBlockBlobClient(`${summaryId}.json`);
    await blob.uploadData(Buffer.from(JSON.stringify(summary)), {
      blobHTTPHeaders: { blobContentType: 'application/json' },
    });
    return blob.url;
  }
}
