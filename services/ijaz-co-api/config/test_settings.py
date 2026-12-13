"""Isolated test settings, loaded before pytest-django initializes Django."""
import os

os.environ["APP_ENV"] = "Testing"

from config.settings import *  # noqa: E402,F403
