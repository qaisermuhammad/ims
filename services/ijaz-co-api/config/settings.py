from __future__ import annotations

import os
import secrets
from pathlib import Path

import dj_database_url
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from config.app_config import load_config

CONFIG = load_config()
BASE_DIR = Path(__file__).resolve().parents[1]
APP_ENV = CONFIG.environment
TESTING = APP_ENV == "Testing"
RECEIPT_ARCHIVE_ROOT = Path(
    os.environ.get(
        "RECEIPT_ARCHIVE_ROOT",
        BASE_DIR.parents[1] / "reports" / ("testing/receipts" if TESTING else "receipts"),
    )
)

if TESTING and (not CONFIG.auth_private_key or not CONFIG.auth_public_key):
    test_private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    AUTH_PRIVATE_KEY = test_private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    AUTH_PUBLIC_KEY = (
        test_private_key.public_key()
        .public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode()
    )
else:
    AUTH_PRIVATE_KEY = (CONFIG.auth_private_key or "").replace("\\n", "\n")
    AUTH_PUBLIC_KEY = (CONFIG.auth_public_key or "").replace("\\n", "\n")

if not TESTING and not CONFIG.database_url:
    raise RuntimeError("DATABASE_URL is required")
if not TESTING and not CONFIG.database_url.startswith(("postgres://", "postgresql://")):
    raise RuntimeError("DATABASE_URL must use PostgreSQL")
if not TESTING and not CONFIG.django_secret_key:
    raise RuntimeError("DJANGO_SECRET_KEY is required")
if not TESTING and not CONFIG.auth_private_key:
    raise RuntimeError("AUTH_PRIVATE_KEY is required")
if not TESTING and not CONFIG.auth_public_key:
    raise RuntimeError("AUTH_PUBLIC_KEY is required")
if not TESTING and (
    len(CONFIG.auth_private_key or "") < 32
    or len(CONFIG.auth_public_key or "") < 32
    or not CONFIG.auth_issuer
    or not CONFIG.auth_audience
):
    raise RuntimeError("RSA JWT key pair, issuer, and audience are required")
if not TESTING:
    try:
        private_key = serialization.load_pem_private_key(
            (CONFIG.auth_private_key or "").replace("\\n", "\n").encode(),
            password=None,
        )
        public_key = serialization.load_pem_public_key(
            (CONFIG.auth_public_key or "").replace("\\n", "\n").encode()
        )
        if not isinstance(private_key, rsa.RSAPrivateKey) or not isinstance(
            public_key, rsa.RSAPublicKey
        ):
            raise ValueError("RS256 requires an RSA key pair")
        if private_key.public_key().public_numbers() != public_key.public_numbers():
            raise ValueError("The JWT public key does not match the private key")
    except (TypeError, ValueError) as exc:
        raise RuntimeError(
            "AUTH_PRIVATE_KEY and AUTH_PUBLIC_KEY must be a matching PEM RSA pair"
        ) from exc

SECRET_KEY = CONFIG.django_secret_key or (secrets.token_urlsafe(48) if TESTING else "")
DEBUG = APP_ENV == "Development"
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get(
        "ALLOWED_HOSTS",
        "testserver,localhost,127.0.0.1" if TESTING else "localhost,127.0.0.1",
    ).split(",")
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "rest_framework",
    "apps.authentication.apps.AuthenticationConfig",
    "apps.catalog.apps.CatalogConfig",
    "apps.inventory.apps.InventoryConfig",
    "apps.customers.apps.CustomersConfig",
    "apps.orders.apps.OrdersConfig",
    "apps.payments.apps.PaymentsConfig",
    "apps.credit.apps.CreditConfig",
    "apps.suppliers.apps.SuppliersConfig",
    "apps.uploads.apps.UploadsConfig",
    "apps.contracts.apps.ContractsConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.contracts.middleware.RequestGuardMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.contracts.middleware.RequestLoggingMiddleware",
]

if TESTING:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
else:
    DATABASES = {
        "default": dj_database_url.parse(
            CONFIG.database_url or "",
            conn_max_age=60,
            conn_health_checks=True,
        )
    }

if not TESTING and APP_ENV == "Development" and DATABASES["default"].get("HOST") == "localhost":
    DATABASES["default"]["HOST"] = "127.0.0.1"
if not TESTING:
    DATABASES["default"].setdefault("OPTIONS", {}).setdefault("connect_timeout", 5)

AUTH_USER_MODEL = "authentication.ApplicationUser"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Strict"
CSRF_COOKIE_SAMESITE = "Strict"
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
DOCUMENT_NUMBER_TIME_ZONE = os.getenv("DOCUMENT_NUMBER_TIME_ZONE", "Asia/Shanghai")
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
MAX_UPLOAD_BYTES = CONFIG.max_upload_bytes
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_BYTES
FILE_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_BYTES
CREDIT_RETAIL_LIMIT = CONFIG.retail_credit_limit
CREDIT_WHOLESALE_LIMIT = CONFIG.wholesale_credit_limit
AZURE_STORAGE_ACCOUNT_URL = CONFIG.storage_account_url
AZURITE_CONNECTION_STRING = CONFIG.azurite_connection_string
REDIS_URL = CONFIG.redis_url
if APP_ENV == "Development" and REDIS_URL:
    REDIS_URL = REDIS_URL.replace("://localhost:", "://127.0.0.1:", 1)
AUTH_ISSUER = CONFIG.auth_issuer or "ijaz-co-api"
AUTH_AUDIENCE = CONFIG.auth_audience or "ijaz-co"
JWT_ACCESS_TOKEN_SECONDS = CONFIG.jwt_access_token_seconds
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "true").lower() == "true"
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "Ijaz & Co <no-reply@localhost>")
if TESTING:
    EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
elif APP_ENV == "Development" and not EMAIL_HOST:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
else:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
SMS_TWILIO_ACCOUNT_SID = os.environ.get("SMS_TWILIO_ACCOUNT_SID", "")
SMS_TWILIO_AUTH_TOKEN = os.environ.get("SMS_TWILIO_AUTH_TOKEN", "")
SMS_TWILIO_FROM_NUMBER = os.environ.get("SMS_TWILIO_FROM_NUMBER", "")

if not TESTING and APP_ENV == "Development":
    if not AZURITE_CONNECTION_STRING:
        raise RuntimeError("AZURITE_CONNECTION_STRING is required in Development")
elif not TESTING:
    if not AZURE_STORAGE_ACCOUNT_URL:
        raise RuntimeError("AZURE_STORAGE_ACCOUNT_URL is required outside Development")
    if not AZURE_STORAGE_ACCOUNT_URL.startswith("https://"):
        raise RuntimeError("AZURE_STORAGE_ACCOUNT_URL must use HTTPS")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.authentication.jwt_auth.JWTAuthentication",
        "apps.authentication.jwt_auth.CookieSessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "EXCEPTION_HANDLER": "apps.contracts.exception_handler.api_exception_handler",
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
        "rest_framework.parsers.FormParser",
    ],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "100/minute",
        "user": "100/minute",
        "auth": "5/15minutes",
        "auth_login": "5/15minutes",
        "auth_register": "5/15minutes",
        "contact_verification": "5/15minutes",
        "password_reset": "5/15minutes",
        "reports": "2/minute",
        "admin_changes": "5/minute",
    },
}

if not TESTING and APP_ENV != "Development":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 31_536_000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "()": "pythonjsonlogger.json.JsonFormatter",
            "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
        }
    },
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "json"}},
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
}

# Browser sessions live in the database, with idle expiry and a separate absolute cap.
SESSION_COOKIE_SECURE = APP_ENV not in {"Development", "Testing"}
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
SESSION_COOKIE_AGE = 30 * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
BROWSER_SESSION_MAX_SECONDS = 8 * 60 * 60
CSRF_TRUSTED_ORIGINS = [
    v.strip()
    for v in os.environ.get(
        "CSRF_TRUSTED_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000" if APP_ENV == "Development" else "",
    ).split(",")
    if v.strip()
]
DATA_UPLOAD_MAX_NUMBER_FIELDS = 200

CACHES = (
    {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    if TESTING
    else {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
            "KEY_PREFIX": "ijaz-security",
            "OPTIONS": {"socket_connect_timeout": 2, "socket_timeout": 2},
        }
    }
)
REQUEST_GUARD_ENABLED = not TESTING
REQUESTS_PER_IP_MINUTE = 120
MAX_JSON_REQUEST_BYTES = 1024 * 1024
REST_FRAMEWORK["NUM_PROXIES"] = 0
