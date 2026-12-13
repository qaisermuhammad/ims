from __future__ import annotations

from typing import TypeAlias

from rest_framework.serializers import Serializer

from apps.authentication.admin_serializers import (
    CreateStaffUserSerializer,
    DeactivateUserSerializer,
    StaffUserQuerySerializer,
    UpdateStaffUserSerializer,
    UserIdPathSerializer,
)
from apps.authentication.serializers import (
    ContactUpdateSerializer,
    EmptyRequestSerializer,
    LoginRequestSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterRequestSerializer,
    VerificationCodeSerializer,
)
from apps.catalog.serializers import (
    CreateProductRequestSerializer,
    ProductListQuerySerializer,
    ProductLookupQuerySerializer,
    ProductPathParamsSerializer,
    UpdateProductRequestSerializer,
)
from apps.contracts.serializers import CursorPaginationQuerySerializer
from apps.credit.serializers import (
    AccountPathParamsSerializer,
    CreditAccountsQuerySerializer,
    CreditLimitRequestSerializer,
    CreditPaymentRequestSerializer,
    RecoveryExportsQuerySerializer,
)
from apps.customers.serializers import (
    CreateCustomerRequestSerializer,
    CustomerPathParamsSerializer,
    CustomersListQuerySerializer,
    WholesaleReviewRequestSerializer,
)
from apps.inventory.serializers import (
    InventoryListQuerySerializer,
    InventoryProductPathParamsSerializer,
    StockAdjustmentRequestSerializer,
)
from apps.orders.serializers import (
    CreateOrderRequestSerializer,
    CreatePosSaleRequestSerializer,
    OrderPathParamsSerializer,
    SyncChangesQuerySerializer,
    SyncOperationsRequestSerializer,
)
from apps.suppliers.serializers import (
    CreateSupplierRequestSerializer,
    ReceiveSupplierPurchaseRequestSerializer,
    SupplierLedgerQuerySerializer,
    SupplierListQuerySerializer,
    SupplierPathParamsSerializer,
    SupplierPaymentRequestSerializer,
)
from apps.uploads.serializers import CreateUploadRequestSerializer

ValidatorSet: TypeAlias = dict[str, type[Serializer]]

OPERATION_VALIDATORS: dict[str, ValidatorSet] = {
    "getHealth": {},
    "csrfToken": {},
    "logout": {},
    "listProducts": {"query": ProductListQuerySerializer},
    "lookupProductByCode": {"query": ProductLookupQuerySerializer},
    "createProduct": {"body": CreateProductRequestSerializer},
    "getProduct": {"path": ProductPathParamsSerializer},
    "updateProduct": {"path": ProductPathParamsSerializer, "body": UpdateProductRequestSerializer},
    "deleteProduct": {"path": ProductPathParamsSerializer},
    "listInventory": {"query": InventoryListQuerySerializer},
    "adjustInventory": {
        "path": InventoryProductPathParamsSerializer,
        "body": StockAdjustmentRequestSerializer,
    },
    "createCustomer": {"body": CreateCustomerRequestSerializer},
    "listCustomers": {"query": CustomersListQuerySerializer},
    "submitWholesaleReview": {
        "path": CustomerPathParamsSerializer,
        "body": WholesaleReviewRequestSerializer,
    },
    "createUpload": {"body": CreateUploadRequestSerializer},
    "createOrder": {"body": CreateOrderRequestSerializer},
    "getOrder": {"path": OrderPathParamsSerializer},
    "createPosSale": {"body": CreatePosSaleRequestSerializer},
    "listRecentSales": {"query": CursorPaginationQuerySerializer},
    "listCreditPayments": {"query": CursorPaginationQuerySerializer},
    "creditStatement": {"path": AccountPathParamsSerializer},
    "listCreditAccounts": {"query": CreditAccountsQuerySerializer},
    "recordCreditPayment": {
        "path": AccountPathParamsSerializer,
        "body": CreditPaymentRequestSerializer,
    },
    "requestCreditLimit": {"body": CreditLimitRequestSerializer},
    "listRecoveryExports": {"query": RecoveryExportsQuerySerializer},
    "listSuppliers": {"query": SupplierListQuerySerializer},
    "createSupplier": {"body": CreateSupplierRequestSerializer},
    "supplierLedger": {
        "path": SupplierPathParamsSerializer,
        "query": SupplierLedgerQuerySerializer,
    },
    "receiveSupplierPurchase": {
        "path": SupplierPathParamsSerializer,
        "body": ReceiveSupplierPurchaseRequestSerializer,
    },
    "recordSupplierPayment": {
        "path": SupplierPathParamsSerializer,
        "body": SupplierPaymentRequestSerializer,
    },
    "submitSyncOperations": {"body": SyncOperationsRequestSerializer},
    "getSyncChanges": {"query": SyncChangesQuerySerializer},
    "register": {"body": RegisterRequestSerializer},
    "login": {"body": LoginRequestSerializer},
    "getCurrentUser": {},
    "updateContacts": {"body": ContactUpdateSerializer},
    "requestEmailVerification": {"body": EmptyRequestSerializer},
    "confirmEmailVerification": {"body": VerificationCodeSerializer},
    "requestPhoneVerification": {"body": EmptyRequestSerializer},
    "confirmPhoneVerification": {"body": VerificationCodeSerializer},
    "requestPasswordReset": {"body": PasswordResetRequestSerializer},
    "confirmPasswordReset": {"body": PasswordResetConfirmSerializer},
    "listStaffUsers": {"query": StaffUserQuerySerializer},
    "createStaffUser": {"body": CreateStaffUserSerializer},
    "updateStaffUser": {"path": UserIdPathSerializer, "body": UpdateStaffUserSerializer},
    "deactivateStaffUser": {"path": UserIdPathSerializer, "body": DeactivateUserSerializer},
}
