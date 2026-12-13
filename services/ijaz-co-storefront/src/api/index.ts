import type {
  CreditStatement, ApiClient, ContactUpdateRequest, CreateAccountRequest, CreateCustomerRequest, CreditLimitRequest, CreditPaymentRequest,
  HealthStatus, InventoryAdjustmentRequest, LoginRequest, OrderRequest, PosSaleRequest,
  ProductCreateRequest, ReceiveSupplierPurchaseRequest, StaffRole, StaffUser, Supplier, SyncResult, PosReceipt,
  PasswordResetIdentity, PasswordResetRequest, SupplierLedgerEntry, SupplierPaymentRequest, SyncOperation, UploadRequest, User,
  WholesaleReviewRequest
} from './types';
import { mapRole } from './roles';

const API_BASE = (process.env.NEXT_PUBLIC_API_BASE_URL ?? '').replace(/\/+$/, '');
let accessToken: string | null = null;

export function clearSessionToken(): void {
  accessToken = null;
}

interface ApiErrorBody {
  error?: { message?: string; code?: string; details?: unknown };
}

export class ApiRequestError extends Error {
  constructor(message: string, readonly status: number, readonly details?: unknown) {
    super(message);
    this.name = 'ApiRequestError';
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  if (typeof document !== 'undefined') {
    headers.set('X-Session-Mode', 'cookie');
    if (!['GET', 'HEAD', 'OPTIONS'].includes((init.method ?? 'GET').toUpperCase())) {
      let csrf = document.cookie.split('; ').find((cookie) => cookie.startsWith('csrftoken='))?.split('=')[1];
      if (!csrf) {
        const bootstrap = await fetch(`${API_BASE}/api/auth/csrf`, { credentials: 'same-origin', cache: 'no-store', signal: AbortSignal.timeout(15000) });
        if (!bootstrap.ok) throw new ApiRequestError('Could not initialize a secure session. Reload and retry.', bootstrap.status);
        csrf = (await bootstrap.json()).csrfToken;
      }
      if (csrf) headers.set('X-CSRFToken', decodeURIComponent(csrf));
    }
  } else if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`);
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...init, credentials: 'same-origin', headers, cache: 'no-store', signal: init.signal ?? AbortSignal.timeout(15000) });
  } catch {
    throw new ApiRequestError('The service could not be reached. Check your connection and retry.', 0);
  }
  if (response.status === 401 && typeof window !== 'undefined') window.dispatchEvent(new Event('session-expired'));
  if (!response.ok) {
    let message = `The service returned HTTP ${response.status}.`;
    let details: unknown;
    try {
      const body = await response.json() as ApiErrorBody;
      if (body.error?.message) message = body.error.message;
      details = body.error?.details;
    } catch {
      // Keep the status-based message for non-JSON proxy failures.
    }
    throw new ApiRequestError(message, response.status, details);
  }
  return await response.json() as T;
}

function queryString(values: Record<string, string | undefined>): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) if (value) params.set(key, value);
  const encoded = params.toString();
  return encoded ? `?${encoded}` : '';
}

async function requestAll<T>(path: string, values: Record<string, string | undefined>): Promise<{ items: T[] }> {
  const items: T[] = [];
  let cursor: string | undefined;
  const seen = new Set<string>();
  do {
    const result = await request<{ items: T[]; nextCursor?: string | null }>(`${path}${queryString({ ...values, limit: '100', cursor })}`);
    items.push(...result.items);
    cursor = result.nextCursor || undefined;
    if (cursor && seen.has(cursor)) throw new Error('The service returned a repeated page cursor. Please retry.');
    if (cursor) seen.add(cursor);
  } while (cursor);
  return { items };
}

function mapUser(raw: {
  userId: string; userCode?: string; name: string; phone: string; roles: string[];
  phoneCountry?: string; phoneVerified?: boolean; email?: string; emailVerified?: boolean;
}): User {
  const role = mapRole(raw.roles);
  return {
    id: raw.userId, userCode: raw.userCode, name: raw.name, phone: raw.phone, role,
    phoneCountry: raw.phoneCountry ?? 'PK',
    phoneVerified: raw.phoneVerified ?? false,
    email: raw.email ?? '',
    emailVerified: raw.emailVerified ?? false
  };
}

function mapStaffUser(row: {
  userId: string; userCode?: string; name: string; phone: string; phoneCountry?: string; phoneVerified?: boolean;
  email?: string; emailVerified?: boolean; role: StaffUser['role']; isActive: boolean;
}): StaffUser {
  return {
    id: row.userId, userCode: row.userCode, name: row.name, phone: row.phone, role: row.role, isActive: row.isActive,
    phoneCountry: row.phoneCountry ?? 'PK', phoneVerified: row.phoneVerified ?? false,
    email: row.email ?? '', emailVerified: row.emailVerified ?? false
  };
}

function defaultProductImage(name: string): string {
  const category = /rice/i.test(name) ? 'rice' : /ghee/i.test(name) ? 'ghee' : /oil/i.test(name) ? 'oil' : 'product';
  return `/product-images/${category}.svg`;
}

const liveClient: ApiClient = {
  reserveDocumentNumber: async (kind) => {
    const result = await request<{number: string}>('/api/document-numbers', {method: 'POST', body: JSON.stringify({kind})});
    return result.number;
  },
  health: () => request<HealthStatus>('/api/health'),
  listProducts: async (query = '') => {
    const result = await requestAll<{
      productId: string; description?: string; imageUrl?: string; quantity?: string; sku: string; name: string; unit: string;
      barcode?: string | null;
      prices: { retail: string; wholesale: string };
      stockStatus: string;
    }>('/api/products', { q: query });
    return result.items.map((row) => ({
      id: row.productId,
      sku: row.sku,
      barcode: row.barcode,
      name: row.name,
      description: row.description ?? `Sold by ${row.unit}`,
      unit: row.unit,
      retailPrice: Number(row.prices.retail),
      wholesalePrice: Number(row.prices.wholesale),
      quantity: Number(row.quantity ?? 0),
      stockStatus: row.stockStatus === 'out_of_stock'
        ? 'Out of stock' as const
        : row.stockStatus === 'reorder' ? 'Reorder' as const : 'In stock' as const,
      category: 'Essentials',
      image: row.imageUrl || defaultProductImage(row.name)
    }));
  },
  lookupProductByCode: async (code) => {
    const result = await request<{ product: {
      productId: string; description?: string; imageUrl?: string; quantity?: string; sku: string; barcode: string | null; name: string; unit: string;
      prices: { retail: string; wholesale: string }; stockStatus: string;
    } }>(`/api/products/lookup${queryString({ code })}`);
    const row = result.product;
    return {
      id: row.productId,
      sku: row.sku,
      barcode: row.barcode,
      name: row.name,
      description: row.description ?? `Sold by ${row.unit}`,
      unit: row.unit,
      retailPrice: Number(row.prices.retail),
      wholesalePrice: Number(row.prices.wholesale),
      quantity: Number(row.quantity ?? 0),
      stockStatus: row.stockStatus === 'out_of_stock'
        ? 'Out of stock' as const
        : row.stockStatus === 'reorder' ? 'Reorder' as const : 'In stock' as const,
      category: 'Essentials',
      image: row.imageUrl || defaultProductImage(row.name)
    };
  },
  getProduct: async (productId) => {
    const result = await request<{ product: {
      productId: string; description?: string; imageUrl?: string; quantity?: string; sku: string; barcode: string | null; name: string; unit: string;
      prices: { retail: string; wholesale: string };
      stockStatus: string;
    } }>(`/api/products/${encodeURIComponent(productId)}`);
    const row = result.product;
    return {
      id: row.productId, sku: row.sku, barcode: row.barcode, name: row.name, description: row.description ?? `Sold by ${row.unit}`,
      unit: row.unit, retailPrice: Number(row.prices.retail), wholesalePrice: Number(row.prices.wholesale),
      quantity: Number(row.quantity ?? 0),
      stockStatus: row.stockStatus === 'out_of_stock'
        ? 'Out of stock' as const
        : row.stockStatus === 'reorder' ? 'Reorder' as const : 'In stock' as const,
      category: 'Essentials', image: row.imageUrl || defaultProductImage(row.name)
    };
  },
  createProduct: async (input: ProductCreateRequest) => {
    const result = await request<{ product: {
      productId: string; description?: string; imageUrl?: string; quantity?: string; sku: string; barcode: string | null; name: string; unit: string;
      prices: { retail: string; wholesale: string }; stockStatus: string;
    } }>('/api/products', { method: 'POST', body: JSON.stringify(input) });
    const row = result.product;
    return {
      id: row.productId, sku: row.sku, barcode: row.barcode, name: row.name, description: row.description ?? `Sold by ${row.unit}`,
      unit: row.unit, retailPrice: Number(row.prices.retail), wholesalePrice: Number(row.prices.wholesale),
      quantity: Number(row.quantity ?? 0),
      stockStatus: row.stockStatus === 'out_of_stock'
        ? 'Out of stock' as const
        : row.stockStatus === 'reorder' ? 'Reorder' as const : 'In stock' as const,
      category: 'Essentials', image: row.imageUrl || defaultProductImage(row.name)
    };
  },
  updateProduct: async (productId, input) => {
    await request(`/api/products/${encodeURIComponent(productId)}`, { method: 'PATCH', body: JSON.stringify(input) });
    return liveClient.getProduct(productId);
  },
  deleteProduct: async (productId) => {
    await request(`/api/products/${encodeURIComponent(productId)}`, { method: 'DELETE' });
  },
  listInventory: async (query = '') => {
    const result = await request<{ items: Array<{
      productId: string; description?: string; imageUrl?: string; sku: string; name: string; quantity: string; unit: string; reorderPoint: string;
    }> }>(`/api/inventory${queryString({ q: query })}`);
    return result.items.map((item) => ({
      image: item.imageUrl || defaultProductImage(item.name), description: item.description || "",
      productId: item.productId, sku: item.sku, name: item.name, onHand: Number(item.quantity),
      unit: item.unit, reorderPoint: Number(item.reorderPoint)
    }));
  },
  adjustInventory: async (productId: string, input: InventoryAdjustmentRequest) => {
    const result = await request<{ item: {
      productId: string; description?: string; imageUrl?: string; sku: string; name: string; quantity: string; unit: string; reorderPoint: string;
    } }>(`/api/inventory/${encodeURIComponent(productId)}`, {
      method: 'PATCH', body: JSON.stringify(input)
    });
    const item = result.item;
    return {
      image: item.imageUrl || defaultProductImage(item.name), description: item.description || "",
      productId: item.productId, sku: item.sku, name: item.name, onHand: Number(item.quantity),
      unit: item.unit, reorderPoint: Number(item.reorderPoint)
    };
  },
  createCustomer: async (input: CreateCustomerRequest) => {
    const result = await request<{ customer: { customerId: string; name: string; phone: string; accountType: string } }>(
      '/api/customers', { method: 'POST', body: JSON.stringify(input) }
    );
    return {
      id: result.customer.customerId, name: result.customer.name, phone: result.customer.phone,
      type: result.customer.accountType === 'wholesale_verified' ? 'Verified wholesale' : 'Retail'
    };
  },
  listCustomers: async () => {
    const result = await requestAll<{
      customerId: string; name: string; phone: string; email: string | null; accountType: string;
      credit: { outstanding: string; limit: string; available: string; storedBalance: string; netBalance: string; status: string; dueDate: string | null } | null;
    }>('/api/customers', {});
    return result.items.map((item) => ({
      id: item.customerId, name: item.name, phone: item.phone, email: item.email,
      credit: item.credit && { outstanding: Number(item.credit.outstanding), limit: Number(item.credit.limit), available: Number(item.credit.available), storedBalance: Number(item.credit.storedBalance), netBalance: Number(item.credit.netBalance), status: item.credit.status, dueDate: item.credit.dueDate },
      type: item.accountType === 'wholesale_verified' ? 'Verified wholesale' as const : 'Retail' as const
    }));
  },
  listSuppliers: async (query = '') => {
    const result = await requestAll<{
      supplierId: string; name: string; phone: string; address: string; outstandingBalance: string; totalPurchased: string; totalPaid: string;
    }>('/api/suppliers', { q: query });
    return result.items.map((row) => ({
      id: row.supplierId,
      name: row.name,
      phone: row.phone,
      address: row.address,
      totalPurchased: Number(row.totalPurchased), totalPaid: Number(row.totalPaid), outstandingBalance: Number(row.outstandingBalance)
    }));
  },
  createSupplier: async (input) => {
    const result = await request<{ supplier: {
      supplierId: string; name: string; phone: string; address: string; outstandingBalance: string; totalPurchased: string; totalPaid: string;
    } }>('/api/suppliers', { method: 'POST', body: JSON.stringify(input) });
    return {
      id: result.supplier.supplierId,
      name: result.supplier.name,
      phone: result.supplier.phone,
      address: result.supplier.address,
      totalPurchased: Number(result.supplier.totalPurchased), totalPaid: Number(result.supplier.totalPaid), outstandingBalance: Number(result.supplier.outstandingBalance)
    };
  },
  getSupplierLedger: async (supplierId) => {
    const result = await request<{ supplier: {
      supplierId: string; name: string; phone: string; address: string; outstandingBalance: string; totalPurchased: string; totalPaid: string;
    }; entries: Array<{
      entryId: string; type: 'purchase' | 'payment'; reference: string; amount: string;
      method: 'cash' | 'bank' | 'jazzcash' | null; createdAt: string;
    }> }>(`/api/suppliers/${encodeURIComponent(supplierId)}/ledger`);
    const supplier = result.supplier;
    return {
      supplier: {
        id: supplier.supplierId, name: supplier.name, phone: supplier.phone, address: supplier.address,
        totalPurchased: Number(supplier.totalPurchased), totalPaid: Number(supplier.totalPaid), outstandingBalance: Number(supplier.outstandingBalance)
      },
      entries: result.entries.map((entry): SupplierLedgerEntry => ({
        id: entry.entryId, type: entry.type, reference: entry.reference,
        amount: Number(entry.amount), method: entry.method, createdAt: entry.createdAt
      }))
    };
  },
  receiveSupplierPurchase: async (supplierId, input: ReceiveSupplierPurchaseRequest) => {
    const result = await request<{ supplier: {
      supplierId: string; name: string; phone: string; address: string; outstandingBalance: string; totalPurchased: string; totalPaid: string;
    } }>(`/api/suppliers/${encodeURIComponent(supplierId)}/purchases`, {
      method: 'POST', body: JSON.stringify(input)
    });
    return { supplier: {
      id: result.supplier.supplierId, name: result.supplier.name, phone: result.supplier.phone,
      address: result.supplier.address, totalPurchased: Number(result.supplier.totalPurchased), totalPaid: Number(result.supplier.totalPaid), outstandingBalance: Number(result.supplier.outstandingBalance)
    } };
  },
  recordSupplierPayment: async (supplierId, input: SupplierPaymentRequest) => {
    const result = await request<{ supplier: {
      supplierId: string; name: string; phone: string; address: string; outstandingBalance: string; totalPurchased: string; totalPaid: string;
    } }>(`/api/suppliers/${encodeURIComponent(supplierId)}/payments`, {
      method: 'POST', body: JSON.stringify(input)
    });
    return { supplier: {
      id: result.supplier.supplierId, name: result.supplier.name, phone: result.supplier.phone,
      address: result.supplier.address, totalPurchased: Number(result.supplier.totalPurchased), totalPaid: Number(result.supplier.totalPaid), outstandingBalance: Number(result.supplier.outstandingBalance)
    } };
  },
  submitWholesaleReview: async (customerId: string, input: WholesaleReviewRequest) => {
    const result = await request<{ review: { reviewId: string; status: string } }>(
      `/api/customers/${encodeURIComponent(customerId)}/wholesale-review`,
      { method: 'POST', body: JSON.stringify(input) }
    );
    return { id: result.review.reviewId, status: result.review.status };
  },
  uploadEvidence: (input: UploadRequest) => request<{ fileId: string; status: string }>('/api/uploads', {
    method: 'POST',
    body: JSON.stringify({
      purpose: input.purpose === 'payment' ? 'payment_evidence' : 'cnic_evidence',
      fileMetadata: {
        fileName: input.fileMetadata.name,
        contentType: input.fileMetadata.contentType,
        sizeBytes: input.fileMetadata.size
      }
    })
  }),
  createOrder: async (input: OrderRequest) => {
    const result = await request<{ order: { orderId: string; status: string } }>(
      '/api/orders', { method: 'POST', body: JSON.stringify(input) }
    );
    return { id: result.order.orderId, status: result.order.status };
  },
  getOrder: async (orderId: string) => {
    const result = await request<{ order: { orderId: string; status: string } }>(
      `/api/orders/${encodeURIComponent(orderId)}`
    );
    return { id: result.order.orderId, status: result.order.status };
  },
  recordPosSale: async (input: PosSaleRequest) => {
    const { idempotencyKey: _idempotencyKey, ...saleInput } = input;
    const paymentMethod = saleInput.payment === 'bank' ? 'bank_transfer' : saleInput.payment;
    const result = await request<{ sale: {
      saleId: string; status: string; total: string;
    }; receipt: { receiptNumber: string } }>('/api/pos/sales', {
      method: 'POST',
      body: JSON.stringify({
        customerId: saleInput.customerId === 'walk-in' ? null : saleInput.customerId,
        items: saleInput.items,
        expectedTotal: saleInput.expectedTotal,
        payment: { method: paymentMethod, cashReceived: saleInput.cashReceived, amount: saleInput.cashAmount, storeExcess: saleInput.storeExcess, reference: saleInput.reference }
      })
    });
    return {
      sale: {
        receipt: result.receipt.receiptNumber, customer: '',
        quantityItem: `${saleInput.items[0]?.quantity ?? 0}`, total: Number(result.sale.total),
        status: saleInput.payment === 'credit' ? 'Udhaar' : 'Paid'
      },
      receipt: result.receipt.receiptNumber
    };
  },
  listRecentSales: async (date?: string) => {
    const result = await request<{ items: Array<{
      receiptNumber: string; customerName: string; cashierId: string | null; cashierName: string; total: string; paymentMethod: string; paymentStatus: string; creditAvailableAfter: string | null; receipt?: PosReceipt | null;
    }> }>(`/api/pos/sales/recent${date ? `?date=${encodeURIComponent(date)}` : ''}`);
    return result.items.map((row) => ({
      receipt: row.receiptNumber,
      receiptData: row.receipt,
      cashierId: row.cashierId,
      cashierName: row.cashierName,
      paymentMethod: row.paymentMethod,
      creditAvailableAfter: row.creditAvailableAfter == null ? null : Number(row.creditAvailableAfter),
      customer: row.customerName,
      quantityItem: 'Sale',
      total: Number(row.total),
      status: row.paymentStatus === 'due'
        ? 'Udhaar' as const
        : row.paymentStatus === 'pending' ? 'Pending' as const : 'Paid' as const
    }));
  },
  getCreditStatement: (accountId: string) => request<CreditStatement>(`/api/credit/accounts/${encodeURIComponent(accountId)}/statement`),
  listCreditAccounts: async (query = '') => {
    const result = await request<{ items: Array<{
      accountId: string; accountNumber?: string; customerName?: string; balance: string; creditLimit: string; dueDate: string | null; status: string;
    }> }>(`/api/credit/accounts${queryString({ q: query })}`);
    return result.items.map((row) => ({
      id: row.accountId, accountNumber: row.accountNumber, account: row.customerName ?? 'Customer account',
      outstanding: Number(row.balance), creditLimit: Number(row.creditLimit),
      status: row.status === 'blocked'
        ? 'Credit blocked' as const
        : row.status === 'overdue'
          ? 'Overdue' as const
          : Number(row.balance) > 0 && row.dueDate && new Date(row.dueDate).getTime() - Date.now() <= 7 * 86_400_000
            ? 'Due soon' as const
            : 'Current' as const,
      dueDate: row.dueDate ?? 'Not due'
    }));
  },
  listCreditPayments: async () => {
    const result = await requestAll<{
      paymentId: string; reference?: string; account: string; amount: string; method: string; createdAt: string; recordedBy?: string | null;
    }>('/api/credit/payments', {});
    return result.items.map((row) => ({
      id: row.paymentId, recordedBy: row.recordedBy, reference: row.reference, account: row.account, amount: Number(row.amount),
      method: row.method === 'cash' ? 'Cash' as const : row.method === 'jazzcash' ? 'JazzCash' as const : 'Bank transfer' as const,
      recordedAt: new Intl.DateTimeFormat('en-PK', { dateStyle: 'medium' }).format(new Date(row.createdAt))
    }));
  },
  recordCreditPayment: async (accountId: string, input: CreditPaymentRequest) => {
    const result = await request<{ payment: { paymentId: string }; balance: string }>(
      `/api/credit/accounts/${encodeURIComponent(accountId)}/payments`,
      { method: 'POST', body: JSON.stringify({
        ...input,
        method: input.method === 'bank' ? 'bank_transfer' : input.method
      }) }
    );
    return { paymentId: result.payment.paymentId, balance: Number(result.balance) };
  },
  requestCreditLimit: async (input: CreditLimitRequest) => {
    const result = await request<{ request: { requestId: string; status: string } }>(
      '/api/credit/limit-requests', { method: 'POST', body: JSON.stringify(input) }
    );
    return { id: result.request.requestId, status: result.request.status };
  },
  listRecoveryExports: async () => {
    const result = await request<{ items: Array<{
      exportId: string; customerId: string; daysPastDue: number; status: string;
    }> }>('/api/credit/recovery-exports');
    return result.items.map((row) => ({
      id: row.exportId, customer: row.customerId, period: `${row.daysPastDue} days overdue`,
      status: 'Ready for review' as const
    }));
  },
  syncOperations: async (clientId: string, operations: SyncOperation[]) => {
    const result = await request<{ results: SyncResult[] }>('/api/sync/operations', {
      method: 'POST',
      body: JSON.stringify({
        clientId,
        operations: operations.map((operation) => {
          return {
            ...operation,
            type: 'pos-sale',
            payload: {
              customerId: operation.payload.customerId === 'walk-in' ? null : operation.payload.customerId,
              items: operation.payload.items,
              expectedTotal: operation.payload.expectedTotal,
              payment: {
                cashReceived: operation.payload.cashReceived,
                amount: operation.payload.cashAmount,
                storeExcess: operation.payload.storeExcess,
                reference: operation.payload.reference,
                method: operation.payload.payment === 'bank'
                  ? 'bank_transfer'
                  : operation.payload.payment
              }
            }
          };
        })
      })
    });
    return result.results;
  },
  syncChanges: (cursor = '0') => request<{ changes: Array<Record<string, unknown>>; nextCursor: string }>(
    `/api/sync/changes${queryString({ cursor })}`
  ),
  getCurrentUser: async () => {
    const result = await request<{ user: {
      userId: string; userCode?: string; name: string; phone: string; roles: string[]; phoneCountry: string;
      phoneVerified: boolean; email: string; emailVerified: boolean;
    } }>('/api/auth/me');
    return mapUser(result.user);
  },
  updateContacts: async (input: ContactUpdateRequest) => {
    const result = await request<{ user: {
      userId: string; userCode?: string; name: string; phone: string; roles: string[]; phoneCountry: string;
      phoneVerified: boolean; email: string; emailVerified: boolean;
    } }>('/api/auth/contacts', { method: 'POST', body: JSON.stringify(input) });
    return mapUser(result.user);
  },
  requestContactVerification: async (channel) => {
    await request<{ message: string }>(`/api/auth/${channel}-verification/request`, {
      method: 'POST', body: JSON.stringify({})
    });
  },
  confirmContactVerification: async (channel, code) => {
    const result = await request<{ user: {
      userId: string; userCode?: string; name: string; phone: string; roles: string[]; phoneCountry: string;
      phoneVerified: boolean; email: string; emailVerified: boolean;
    } }>(`/api/auth/${channel}-verification/confirm`, {
      method: 'POST', body: JSON.stringify({ code })
    });
    return mapUser(result.user);
  },
  requestPasswordReset: async (identity: PasswordResetIdentity) => {
    await request<{ message: string }>('/api/auth/password-reset/request', {
      method: 'POST', body: JSON.stringify(identity)
    });
  },
  confirmPasswordReset: async (input: PasswordResetRequest) => {
    await request<{ message: string }>('/api/auth/password-reset/confirm', {
      method: 'POST', body: JSON.stringify(input)
    });
  },
  listStaffUsers: async (query = '') => {
    const result = await requestAll<{
      userId: string; userCode?: string; name: string; phone: string; phoneCountry?: string; phoneVerified?: boolean;
      email?: string; emailVerified?: boolean; role: StaffUser['role']; isActive: boolean;
    }>('/api/admin/users', { q: query });
    return result.items.map(mapStaffUser);
  },
  createStaffUser: async (input) => {
    const result = await request<{ user: {
      userId: string; userCode?: string; name: string; phone: string; phoneCountry?: string; phoneVerified?: boolean;
      email?: string; emailVerified?: boolean; role: StaffUser['role']; isActive: boolean;
    } }>('/api/admin/users', { method: 'POST', body: JSON.stringify(input) });
    return mapStaffUser(result.user);
  },
  updateStaffUser: async (userId, input) => {
    const result = await request<{ user: {
      userId: string; userCode?: string; name: string; phone: string; phoneCountry?: string; phoneVerified?: boolean;
      email?: string; emailVerified?: boolean; role: StaffUser['role']; isActive: boolean;
    } }>(`/api/admin/users/${encodeURIComponent(userId)}`, {
      method: 'PATCH', body: JSON.stringify(input)
    });
    return mapStaffUser(result.user);
  },
  deactivateStaffUser: async (userId, input) => {
    const result = await request<{ user: {
      userId: string; userCode?: string; name: string; phone: string; phoneCountry?: string; phoneVerified?: boolean;
      email?: string; emailVerified?: boolean; role: StaffUser['role']; isActive: boolean;
    } }>(`/api/admin/users/${encodeURIComponent(userId)}`, { method: 'DELETE', body: JSON.stringify(input) });
    return mapStaffUser(result.user);
  },
  login: async (input: LoginRequest) => {
    const result = await request<{
      accessToken?: string; user: {
        userId: string; userCode?: string; name: string; phone: string; roles: string[];
        phoneCountry?: string; phoneVerified?: boolean; email?: string; emailVerified?: boolean;
      };
    }>('/api/auth/login', { method: 'POST', body: JSON.stringify(input) });
    if (typeof document === 'undefined') accessToken = result.accessToken ?? null;
    return mapUser(result.user);
  },
  createAccount: async (input: CreateAccountRequest) => {
    const result = await request<{
      accessToken?: string; user: {
        userId: string; userCode?: string; name: string; phone: string; roles: string[];
        phoneCountry?: string; phoneVerified?: boolean; email?: string; emailVerified?: boolean;
      };
    }>('/api/auth/register', { method: 'POST', body: JSON.stringify(input) });
    if (typeof document === 'undefined') accessToken = result.accessToken ?? null;
    return mapUser(result.user);
  }
};

export const api: ApiClient = liveClient;
export type { ApiClient } from './types';

export async function endBrowserSession(): Promise<void> {
  await request('/api/auth/logout', { method: 'POST', body: '{}' });
  clearSessionToken();
}
