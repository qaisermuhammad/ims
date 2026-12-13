export interface Product {
  id: string;
  sku: string;
  barcode?: string | null;
  name: string;
  description: string;
  unit: string;
  retailPrice: number;
  wholesalePrice: number;
  quantity: number;
  stockStatus: 'In stock' | 'Reorder' | 'Out of stock';
  category: string;
  image: string;
}

export interface InventoryItem {
  image: string;
  description: string;
  productId: string;
  sku: string;
  name: string;
  onHand: number;
  unit: string;
  reorderPoint: number;
}

export interface Customer {
  id: string;
  name: string;
  phone: string;
  email?: string | null;
  credit?: { outstanding: number; limit: number; available: number; storedBalance: number; netBalance: number; status: string; dueDate: string | null } | null;
  type: 'Retail' | 'Verified wholesale';
}

export interface Supplier {
  id: string;
  name: string;
  phone: string;
  address: string;
  outstandingBalance: number;
  totalPurchased: number;
  totalPaid: number;
}

export interface SupplierLedgerEntry {
  id: string;
  type: 'purchase' | 'payment';
  reference: string;
  amount: number;
  method: 'cash' | 'bank' | 'jazzcash' | null;
  createdAt: string;
}

export interface ReceiveSupplierPurchaseRequest {
  invoiceReference: string;
  items: Array<{ productId: string; quantity: number; unitCost: number }>;
}

export interface SupplierPaymentRequest {
  amount: number;
  method: 'cash' | 'bank' | 'jazzcash';
  reference: string;
}

export interface CreditAccount {
  id: string;
  accountNumber?: string;
  account: string;
  outstanding: number;
  creditLimit: number;
  status: 'Current' | 'Overdue' | 'Due soon' | 'Credit blocked';
  dueDate: string;
}

export interface CreditPaymentRecord {
  recordedBy?: string | null;
  reference?: string;
  id: string;
  account: string;
  amount: number;
  method: 'Cash' | 'Bank transfer' | 'JazzCash';
  recordedAt: string;
}

export interface SaleRecord {
  receiptData?: PosReceipt | null;
  paymentMethod?: string;
  creditAvailableAfter?: number | null;
  cashierId?: string | null;
  cashierName?: string;
  receipt: string;
  customer: string;
  quantityItem: string;
  total: number;
  status: 'Paid' | 'Udhaar' | 'Pending' | 'Rejected';
}

export interface RecoveryExport {
  id: string;
  customer: string;
  period: string;
  status: 'Ready for review';
}

export interface User {
  id: string;
  userCode?: string;
  name: string;
  role: 'Owner' | 'Cashier' | 'Inventory' | 'Procurement' | 'Accountant' | 'Customer';
  phone: string;
  phoneCountry: string;
  phoneVerified: boolean;
  email: string;
  emailVerified: boolean;
}

export type StaffRole = 'cashier' | 'inventory' | 'procurement' | 'accountant';

export type AssignableRole = StaffRole | 'customer';
export type ManagedUserRole = AssignableRole | 'owner' | null;

export interface StaffUser {
  id: string;
  userCode?: string;
  name: string;
  phone: string;
  phoneCountry: string;
  phoneVerified: boolean;
  email: string;
  emailVerified: boolean;
  role: ManagedUserRole;
  isActive: boolean;
}

export interface HealthStatus {
  status: 'healthy' | 'degraded' | 'unhealthy';
  services: Record<string, 'healthy' | 'degraded' | 'unhealthy'>;
}

export interface CreateCustomerRequest {
  name: string;
  phone: string;
  type?: Customer['type'];
}

export interface InventoryAdjustmentRequest {
  quantity: number;
  unit: string;
  reason: string;
}

export interface ProductCreateRequest {
  description?: string;
  imageUrl?: string;
  name: string;
  sku: string;
  barcode?: string;
  unit: string;
  retailPrice: number;
  wholesalePrice: number;
  initialQuantity: number;
  reorderPoint: number;
}

export interface WholesaleReviewRequest {
  businessDetails: string;
  evidence: string[];
}

export interface UploadRequest {
  purpose: 'cnic' | 'payment' | 'wholesale';
  fileMetadata: { name: string; contentType: string; size: number };
}

export interface OrderRequest {
  customerId: string;
  items: Array<{ productId: string; quantity: number }>;
  paymentMethod: 'cash' | 'credit' | 'bank';
}

export interface PosSaleRequest {
  customerId: string;
  items: Array<{ productId: string; quantity: number }>;
  payment: 'cash' | 'credit' | 'bank' | 'card' | 'easypaisa' | 'jazzcash' | 'raast';
  idempotencyKey: string;
  expectedTotal?: string;
  cashReceived?: string;
  cashAmount?: string;
  storeExcess?: boolean;
  reference?: string;
}

export interface PosReceipt {
  receiptNumber: string;
  creditAvailableAfter?: string | null;
  paidAmount?: string;
  udhaarAdded?: string;
  storedCreditAdded?: string;
  storedCreditBalance?: string | null;
  cashierId?: string | null;
  cashierName?: string;
  issuedAt: string;
  customer: string;
  total: string;
  payment: string;
  paymentStatus: string;
  reference?: string | null;
  cashReceived?: string | null;
  change?: string | null;
  items: Array<{ productId: string; name: string; sku: string; unit: string; quantity: string; unitPrice: string; lineTotal: string }>;
}

export interface CreditPaymentRequest {
  amount: number;
  method: 'cash' | 'bank' | 'jazzcash';
  reference: string;
}

export interface CreditLimitRequest {
  customerId: string;
  requestedLimit: number;
  evidenceIds: string[];
}

export interface SyncOperation {
  idempotencyKey: string;
  type: 'pos-sale';
  payload: PosSaleRequest;
  occurredAt: string;
}

export interface SyncResult {
  idempotencyKey: string;
  status: 'accepted' | 'rejected';
  serverRecordId: string | null;
  conflictCode: string | null;
  message?: string;
  receipt?: PosReceipt;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface CreateAccountRequest {
  name: string;
  phone: string;
  phoneCountry: string;
  email: string;
  password: string;
}

export interface ContactUpdateRequest {
  currentPassword?: string;
  name: string;
  phone: string;
  phoneCountry: string;
  email: string;
}

export type PasswordResetIdentity =
  | { email: string }
  | { phone: string; phoneCountry: string };

export type PasswordResetRequest = PasswordResetIdentity & {
  code: string;
  newPassword: string;
};

export interface ApiClient {
  reserveDocumentNumber(kind: 'RECEIPT' | 'PAYMENT'): Promise<string>;
  health(): Promise<HealthStatus>;
  listProducts(query?: string): Promise<Product[]>;
  lookupProductByCode(code: string): Promise<Product>;
  getProduct(productId: string): Promise<Product>;
  createProduct(input: ProductCreateRequest): Promise<Product>;
  updateProduct(productId: string, input: Partial<ProductCreateRequest> & { quantity?: number; expectedQuantity?: number; reason?: string }): Promise<Product>;
  deleteProduct(productId: string): Promise<void>;
  listInventory(query?: string): Promise<InventoryItem[]>;
  adjustInventory(productId: string, input: InventoryAdjustmentRequest): Promise<InventoryItem>;
  createCustomer(input: CreateCustomerRequest): Promise<Customer>;
  listCustomers(): Promise<Customer[]>;
  listSuppliers(query?: string): Promise<Supplier[]>;
  createSupplier(input: Omit<Supplier, 'id' | 'outstandingBalance' | 'totalPurchased' | 'totalPaid'>): Promise<Supplier>;
  getSupplierLedger(supplierId: string): Promise<{ supplier: Supplier; entries: SupplierLedgerEntry[] }>;
  receiveSupplierPurchase(supplierId: string, input: ReceiveSupplierPurchaseRequest): Promise<{ supplier: Supplier }>;
  recordSupplierPayment(supplierId: string, input: SupplierPaymentRequest): Promise<{ supplier: Supplier }>;
  submitWholesaleReview(customerId: string, input: WholesaleReviewRequest): Promise<{ id: string; status: string }>;
  uploadEvidence(input: UploadRequest): Promise<{ fileId: string; status: string }>;
  createOrder(input: OrderRequest): Promise<{ id: string; status: string }>;
  getOrder(orderId: string): Promise<{ id: string; status: string }>;
  recordPosSale(input: PosSaleRequest): Promise<{ sale: SaleRecord; receipt: string }>;
  listRecentSales(date?: string): Promise<SaleRecord[]>;
  getCreditStatement(accountId: string): Promise<CreditStatement>;
  listCreditAccounts(query?: string): Promise<CreditAccount[]>;
  listCreditPayments(): Promise<CreditPaymentRecord[]>;
  recordCreditPayment(accountId: string, input: CreditPaymentRequest): Promise<{ paymentId: string; balance: number }>;
  requestCreditLimit(input: CreditLimitRequest): Promise<{ id: string; status: string }>;
  listRecoveryExports(): Promise<RecoveryExport[]>;
  syncOperations(clientId: string, operations: SyncOperation[]): Promise<SyncResult[]>;
  syncChanges(cursor?: string): Promise<{ changes: Array<Record<string, unknown>>; nextCursor: string }>;
  getCurrentUser(): Promise<User>;
  updateContacts(input: ContactUpdateRequest): Promise<User>;
  requestContactVerification(channel: 'email' | 'phone'): Promise<void>;
  confirmContactVerification(channel: 'email' | 'phone', code: string): Promise<User>;
  requestPasswordReset(identity: PasswordResetIdentity): Promise<void>;
  confirmPasswordReset(input: PasswordResetRequest): Promise<void>;
  listStaffUsers(query?: string): Promise<StaffUser[]>;
  createStaffUser(input: {
    name: string; phone: string; phoneCountry: string; email: string; password: string; role: StaffRole;
  }): Promise<StaffUser>;
  updateStaffUser(userId: string, input: { name?: string; email?: string; phone?: string; phoneCountry?: string; role?: AssignableRole; isActive?: boolean; adminPassword?: string; reason?: string }): Promise<StaffUser>;
  deactivateStaffUser(userId: string, input: { adminPassword: string; reason?: string }): Promise<StaffUser>;
  login(input: LoginRequest): Promise<User>;
  createAccount(input: CreateAccountRequest): Promise<User>;
}

export interface CreditStatement {
  totalDebits: string; totalCredits: string; ledgerBalance: string; reconciled: boolean; hasMore: boolean;
  entries: Array<{ entryId: string; source: string; reference: string; debit: string; credit: string; balance: string; createdAt: string }>;
}
