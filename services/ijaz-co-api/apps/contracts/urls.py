from django.urls import path

from apps.contracts.views.authentication import (
    ContactUpdateView,
    ContactVerificationView,
    CsrfTokenView,
    CurrentUserView,
    LoginView,
    LogoutView,
    PasswordResetView,
    RegisterView,
)
from apps.contracts.views.catalog import GetProductView, ListProductsView, LookupProductByCodeView
from apps.contracts.views.credit import (
    CreditStatementView,
    ListCreditAccountsView,
    ListCreditPaymentsView,
    ListRecoveryExportsView,
    RecordCreditPaymentView,
    RequestCreditLimitView,
)
from apps.contracts.views.customers import (
    CreateCustomerView,
    SubmitWholesaleReviewView,
)
from apps.contracts.views.health import HealthView
from apps.contracts.views.inventory import AdjustInventoryView, ListInventoryView
from apps.contracts.views.numbering import ReserveNumberView
from apps.contracts.views.openapi import ApiDocsView, OpenApiView
from apps.contracts.views.orders import (
    CreateOrderView,
    CreatePosSaleView,
    GetOrderView,
    GetSyncChangesView,
    ListRecentSalesView,
    SubmitSyncOperationsView,
)
from apps.contracts.views.suppliers import (
    ListCreateSuppliersView,
    ReceiveSupplierPurchaseView,
    RecordSupplierPaymentView,
    SupplierLedgerView,
)
from apps.contracts.views.uploads import CreateUploadView
from apps.contracts.views.users import StaffUserDetailView, StaffUsersView

urlpatterns = [
    path("api/document-numbers", ReserveNumberView.as_view()),
    path("api/auth/csrf", CsrfTokenView.as_view(), name="csrfToken"),
    path("api/auth/logout", LogoutView.as_view(), name="logout"),
    path("api/health", HealthView.as_view(), name="getHealth"),
    path("api/products", ListProductsView.as_view(), name="listProducts"),
    path("api/products/lookup", LookupProductByCodeView.as_view(), name="lookupProductByCode"),
    path("api/products/<str:productId>", GetProductView.as_view(), name="getProduct"),
    path("api/inventory", ListInventoryView.as_view(), name="listInventory"),
    path("api/inventory/<str:productId>", AdjustInventoryView.as_view(), name="adjustInventory"),
    path("api/customers", CreateCustomerView.as_view(), name="customers"),
    path(
        "api/customers/<str:customerId>/wholesale-review",
        SubmitWholesaleReviewView.as_view(),
        name="submitWholesaleReview",
    ),
    path("api/uploads", CreateUploadView.as_view(), name="createUpload"),
    path("api/orders", CreateOrderView.as_view(), name="createOrder"),
    path("api/orders/<str:orderId>", GetOrderView.as_view(), name="getOrder"),
    path("api/pos/sales", CreatePosSaleView.as_view(), name="createPosSale"),
    path("api/pos/sales/recent", ListRecentSalesView.as_view(), name="listRecentSales"),
    path(
        "api/credit/accounts/<str:accountId>/statement",
        CreditStatementView.as_view(),
        name="creditStatement",
    ),
    path("api/credit/accounts", ListCreditAccountsView.as_view(), name="listCreditAccounts"),
    path("api/credit/payments", ListCreditPaymentsView.as_view(), name="listCreditPayments"),
    path(
        "api/credit/accounts/<str:accountId>/payments",
        RecordCreditPaymentView.as_view(),
        name="recordCreditPayment",
    ),
    path("api/credit/limit-requests", RequestCreditLimitView.as_view(), name="requestCreditLimit"),
    path(
        "api/credit/recovery-exports",
        ListRecoveryExportsView.as_view(),
        name="listRecoveryExports",
    ),
    path("api/suppliers", ListCreateSuppliersView.as_view(), name="suppliers"),
    path(
        "api/suppliers/<str:supplierId>/ledger",
        SupplierLedgerView.as_view(),
        name="supplierLedger",
    ),
    path(
        "api/suppliers/<str:supplierId>/purchases",
        ReceiveSupplierPurchaseView.as_view(),
        name="receiveSupplierPurchase",
    ),
    path(
        "api/suppliers/<str:supplierId>/payments",
        RecordSupplierPaymentView.as_view(),
        name="recordSupplierPayment",
    ),
    path("api/sync/operations", SubmitSyncOperationsView.as_view(), name="submitSyncOperations"),
    path("api/sync/changes", GetSyncChangesView.as_view(), name="getSyncChanges"),
    path("api/auth/register", RegisterView.as_view(), name="register"),
    path("api/auth/login", LoginView.as_view(), name="login"),
    path("api/auth/me", CurrentUserView.as_view(), name="getCurrentUser"),
    path("api/auth/contacts", ContactUpdateView.as_view(), name="updateContacts"),
    path(
        "api/auth/email-verification/request",
        ContactVerificationView.as_view(),
        {"purpose": "email", "action": "request"},
        name="requestEmailVerification",
    ),
    path(
        "api/auth/email-verification/confirm",
        ContactVerificationView.as_view(),
        {"purpose": "email", "action": "confirm"},
        name="confirmEmailVerification",
    ),
    path(
        "api/auth/phone-verification/request",
        ContactVerificationView.as_view(),
        {"purpose": "phone", "action": "request"},
        name="requestPhoneVerification",
    ),
    path(
        "api/auth/phone-verification/confirm",
        ContactVerificationView.as_view(),
        {"purpose": "phone", "action": "confirm"},
        name="confirmPhoneVerification",
    ),
    path(
        "api/auth/password-reset/request",
        PasswordResetView.as_view(),
        {"action": "request"},
        name="requestPasswordReset",
    ),
    path(
        "api/auth/password-reset/confirm",
        PasswordResetView.as_view(),
        {"action": "confirm"},
        name="confirmPasswordReset",
    ),
    path("api/admin/users", StaffUsersView.as_view(), name="staffUsers"),
    path("api/admin/users/<str:userId>", StaffUserDetailView.as_view(), name="staffUserDetail"),
    path("api/openapi.json", OpenApiView.as_view(), name="openapi"),
    path("api/docs", ApiDocsView.as_view(), name="docs"),
]
