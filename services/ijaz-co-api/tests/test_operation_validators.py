from apps.contracts.operation_validators import OPERATION_VALIDATORS


def test_validator_registry_covers_all_business_and_auth_operations() -> None:
    expected_operations = {
        "updateProduct",
        "deleteProduct",
        "getHealth",
        "csrfToken",
        "logout",
        "listProducts",
        "lookupProductByCode",
        "createProduct",
        "getProduct",
        "listInventory",
        "adjustInventory",
        "createCustomer",
        "listCustomers",
        "submitWholesaleReview",
        "createUpload",
        "createOrder",
        "getOrder",
        "createPosSale",
        "listRecentSales",
        "listCreditPayments",
        "listCreditAccounts",
        "creditStatement",
        "recordCreditPayment",
        "requestCreditLimit",
        "listRecoveryExports",
        "listSuppliers",
        "createSupplier",
        "supplierLedger",
        "receiveSupplierPurchase",
        "recordSupplierPayment",
        "submitSyncOperations",
        "getSyncChanges",
        "register",
        "login",
        "getCurrentUser",
        "updateContacts",
        "requestEmailVerification",
        "confirmEmailVerification",
        "requestPhoneVerification",
        "confirmPhoneVerification",
        "requestPasswordReset",
        "confirmPasswordReset",
        "listStaffUsers",
        "createStaffUser",
        "updateStaffUser",
        "deactivateStaffUser",
    }

    assert set(OPERATION_VALIDATORS) == expected_operations
    assert len(OPERATION_VALIDATORS) == 46


def test_every_input_operation_has_a_body_query_or_path_validator() -> None:
    for operation_id, validators in OPERATION_VALIDATORS.items():
        if operation_id not in {"getHealth", "getCurrentUser", "csrfToken", "logout"}:
            assert validators, f"{operation_id} has no request validation schema"
        assert set(validators) <= {"body", "query", "path"}
