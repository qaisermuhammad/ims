import { afterEach, describe, expect, it, vi } from 'vitest';
import { api, clearSessionToken } from '../../src/api';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' }
  });
}

describe('live API client', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    clearSessionToken();
  });

  it('sends checkout totals and cash tender with a stable sync identity and preserves the server receipt', async () => {
    const receipt = { receiptNumber: 'POS-ABC', total: '487.50', items: [{ name: 'Rice', lineTotal: '487.50' }] };
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ results: [{
      idempotencyKey: 'sale-1', status: 'accepted', serverRecordId: 'server-1', conflictCode: null, receipt
    }] }));
    vi.stubGlobal('fetch', fetchMock);
    const results = await api.syncOperations('counter-1', [{
      idempotencyKey: 'sale-1', type: 'pos-sale', occurredAt: '2026-11-09T00:00:00Z',
      payload: { idempotencyKey: 'sale-1', customerId: 'walk-in', payment: 'cash', cashReceived: '500.00', expectedTotal: '487.50', items: [{ productId: 'rice', quantity: 1.25 }] }
    }]);
    const sent = JSON.parse(String(fetchMock.mock.calls[0][1]?.body));
    expect(sent.operations[0]).toMatchObject({ idempotencyKey: 'sale-1', payload: { customerId: null, expectedTotal: '487.50', payment: { method: 'cash', cashReceived: '500.00' } } });
    expect(results[0].receipt).toEqual(receipt);
  });

  it('maps live product and inventory wire values for the storefront', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse({ items: [{
        productId: '4a846688-63a1-4f4a-9df9-194db03e8f20',
        sku: 'RICE-001', barcode: '8901234567890', name: 'Sona Masoori Rice', unit: 'kg',
        prices: { retail: '1650.00', wholesale: '1580.00' }
      }] }))
      .mockResolvedValueOnce(jsonResponse({ items: [{
        productId: '4a846688-63a1-4f4a-9df9-194db03e8f20',
        sku: 'RICE-001', name: 'Sona Masoori Rice', quantity: '184.3750',
        unit: 'kg', reorderPoint: '30.0000'
      }] }));
    vi.stubGlobal('fetch', fetchMock);

    const products = await api.listProducts();
    const inventory = await api.listInventory();

    expect(products[0]).toMatchObject({
      name: 'Sona Masoori Rice', retailPrice: 1650, wholesalePrice: 1580,
      barcode: '8901234567890',
      image: '/product-images/rice.svg'
    });

    expect(inventory[0]).toMatchObject({ onHand: 184.375, reorderPoint: 30 });
    expect(fetchMock.mock.calls[0][0]).toBe('/api/products?limit=100');
    expect(fetchMock.mock.calls[1][0]).toBe('/api/inventory');
  });

  it('resolves scanned product codes through the exact staff lookup endpoint', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ product: {
      productId: '4a846688-63a1-4f4a-9df9-194db03e8f20',
      sku: 'RICE-001', barcode: '8901234567890', name: 'Sona Masoori Rice', unit: 'kg',
      prices: { retail: '1650.00', wholesale: '1580.00' }, stockStatus: 'in_stock'
    } }));
    vi.stubGlobal('fetch', fetchMock);

    const product = await api.lookupProductByCode('8901234567890');

    expect(product).toMatchObject({
      sku: 'RICE-001', barcode: '8901234567890', retailPrice: 1650, stockStatus: 'In stock'
    });
    expect(fetchMock.mock.calls[0][0]).toBe('/api/products/lookup?code=8901234567890');
  });

  it('maps supplier balances and purchase/payment ledger entries', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse({ items: [{
        supplierId: 'supplier-1', name: 'Lahore Grain Traders', phone: '+923001234567',
        address: 'Lahore', outstandingBalance: '10.00'
      }] }))
      .mockResolvedValueOnce(jsonResponse({
        supplier: {
          supplierId: 'supplier-1', name: 'Lahore Grain Traders', phone: '+923001234567',
          address: 'Lahore', outstandingBalance: '10.00'
        },
        entries: [{
          entryId: 'payment-1', type: 'payment', reference: 'BANK-REF-01',
          amount: '-6.00', method: 'bank', createdAt: '2026-11-08T12:00:00+00:00'
        }]
      }));
    vi.stubGlobal('fetch', fetchMock);

    const suppliers = await api.listSuppliers('Grain');
    const ledger = await api.getSupplierLedger('supplier-1');

    expect(suppliers[0]).toMatchObject({ name: 'Lahore Grain Traders', outstandingBalance: 10 });
    expect(ledger.entries[0]).toMatchObject({ type: 'payment', amount: -6, method: 'bank' });
    expect(fetchMock.mock.calls[0][0]).toBe('/api/suppliers?q=Grain&limit=100');
    expect(fetchMock.mock.calls[1][0]).toBe('/api/suppliers/supplier-1/ledger');
  });

  it('loads suppliers beyond the first page and preserves the search', async () => {
    const row = { supplierId: 'first', name: 'Supplier', phone: '', address: '', outstandingBalance: '0.00' };
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse({ items: [row], nextCursor: 'next page' }))
      .mockResolvedValueOnce(jsonResponse({ items: [{ ...row, supplierId: 'last' }], nextCursor: null }));
    vi.stubGlobal('fetch', fetchMock);
    expect((await api.listSuppliers('Supplier')).map((supplier) => supplier.id)).toEqual(['first', 'last']);
    expect(fetchMock.mock.calls[1][0]).toBe('/api/suppliers?q=Supplier&limit=100&cursor=next+page');
  });

  it('stops fetching when the server repeats a supplier cursor', async () => {
    vi.stubGlobal('fetch', vi.fn().mockImplementation(async () => jsonResponse({ items: [], nextCursor: 'same' })));
    await expect(api.listSuppliers()).rejects.toThrow('repeated page cursor');
  });

  it('lists super-admin and customer accounts across pages without changing their groups', async () => {
    const row = { userId: 'owner', name: 'Owner', email: 'owner@example.test', phone: '+923001234567', role: 'owner', isActive: true };
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse({ items: [row], nextCursor: 'page2' }))
      .mockResolvedValueOnce(jsonResponse({ items: [{ ...row, userId: 'customer', role: 'customer', isActive: false }], nextCursor: null }));
    vi.stubGlobal('fetch', fetchMock);
    const users = await api.listStaffUsers();
    expect(users.map((user) => [user.role, user.isActive])).toEqual([['owner', true], ['customer', false]]);
    expect(fetchMock.mock.calls[1][0]).toBe('/api/admin/users?limit=100&cursor=page2');
  });

  it('provisions an employee with a canonical restricted role value', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ user: {
      userId: 'user-1', name: 'Counter Operator', phone: '+923001234567',
      role: 'cashier', isActive: true
    } }, 201));
    vi.stubGlobal('fetch', fetchMock);

    const user = await api.createStaffUser({
      name: 'Counter Operator',
      phone: '+923001234567',
      phoneCountry: 'PK',
      email: 'counter@example.test',
      password: 'Strong-Staff-Password-2026!',
      role: 'cashier'
    });

    expect(user).toMatchObject({ name: 'Counter Operator', role: 'cashier', isActive: true });
    expect(JSON.parse(String(fetchMock.mock.calls[0][1]?.body)).role).toBe('cashier');
  });

  it('keeps bearer credentials in memory and sends them only in the authorization header', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse({
        accessToken: 'test-access-token',
        user: { userId: 'user-id', name: 'Staff User', phone: '+923001234567', roles: ['staff'] }
      }))
      .mockResolvedValueOnce(jsonResponse({
        user: { userId: 'user-id', name: 'Staff User', phone: '+923001234567', roles: ['staff'] }
      }));
    vi.stubGlobal('fetch', fetchMock);

    await api.login({ email: 'staff@example.test', password: 'valid-test-password' });
    const user = await api.getCurrentUser();

    expect(user.role).toBe('Cashier');
    expect(new Headers(fetchMock.mock.calls[1][1]?.headers).get('Authorization')).toBe('Bearer test-access-token');
  });

  it('surfaces structured API failures instead of substituting local content', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(
      jsonResponse({ error: { code: 'FORBIDDEN', message: 'Permission denied', details: null } }, 403)
    ));

    await expect(api.listCustomers()).rejects.toThrow('Permission denied');
  });
  it('preserves field validation details for staff creation errors', async () => {
    const details = { email: ['This email address is already registered.'] };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ error: {
      code: 'CONFLICT', message: 'Contact details already registered.', details
    } }, 409)));
    await expect(api.createStaffUser({ name: 'Employee', email: 'used@example.com', phone: '+923001234567', phoneCountry: 'PK', password: 'initial-password', role: 'cashier' })).rejects.toMatchObject({ status: 409, details });
  });

});
