"""Disposable loopback PostgreSQL settings; only the dedicated runner sets the port."""
import os

from config.test_settings import *  # noqa: F403

DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql", "NAME": "ijaz_test",
    "USER": "postgres", "PASSWORD": "disposable-test-only",
    "HOST": "127.0.0.1", "PORT": int(os.environ["TEST_POSTGRES_PORT"]),
    "OPTIONS": {"connect_timeout": 5},
}}
