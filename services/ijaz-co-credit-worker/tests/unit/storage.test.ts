import { describe, expect, it } from 'vitest';
import {
  AzuriteBlobClientProvider,
  createBlobClientProvider,
  ManagedIdentityBlobClientProvider,
} from '../../src/services/storage.js';

describe('Blob provider selection', () => {
  it('uses Azurite only for the exact Development environment', () => {
    expect(
      createBlobClientProvider('Development', 'UseDevelopmentStorage=true', undefined),
    ).toBeInstanceOf(AzuriteBlobClientProvider);
  });

  it('selects managed identity for production, unknown, and missing environments', () => {
    expect(
      createBlobClientProvider('Production', undefined, 'https://account.blob.core.windows.net'),
    ).toBeInstanceOf(ManagedIdentityBlobClientProvider);
    expect(
      createBlobClientProvider('development', undefined, 'https://account.blob.core.windows.net'),
    ).toBeInstanceOf(ManagedIdentityBlobClientProvider);
    expect(
      createBlobClientProvider('', undefined, 'https://account.blob.core.windows.net'),
    ).toBeInstanceOf(ManagedIdentityBlobClientProvider);
  });

  it('fails fast instead of substituting an emulator for invalid production configuration', () => {
    expect(() => createBlobClientProvider('Production', 'UseDevelopmentStorage=true', undefined)).toThrow(
      'AZURE_STORAGE_ACCOUNT_URL',
    );
    expect(() => createBlobClientProvider('Production', undefined, 'http://storage.example')).toThrow(
      'HTTPS',
    );
  });
});
