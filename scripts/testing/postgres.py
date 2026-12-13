"""Disposable PostgreSQL lifecycle shared by API and browser runners."""
import subprocess
import time
from contextlib import contextmanager
from uuid import uuid4

import psycopg


@contextmanager
def disposable_postgres():
    name = "ijaz-test-" + uuid4().hex[:10]
    started = subprocess.run([
        "docker", "run", "--rm", "-d", "--name", name,
        "-e", "POSTGRES_PASSWORD=disposable-test-only", "-e", "POSTGRES_DB=ijaz_test",
        "-p", "127.0.0.1::5432", "postgres:17-alpine",
    ], capture_output=True, text=True, check=False)
    if started.returncode:
        raise RuntimeError(f"Disposable PostgreSQL could not start: {started.stderr.strip()}")
    try:
        address = subprocess.check_output(["docker", "port", name, "5432/tcp"], text=True).strip()
        port = int(address.rsplit(":", 1)[1])
        for attempt in range(100):
            try:
                with psycopg.connect(host="127.0.0.1", port=port, user="postgres",
                                     password="disposable-test-only", dbname="ijaz_test", connect_timeout=2):
                    break
            except psycopg.OperationalError:
                if attempt == 99:
                    raise
                time.sleep(.2)
        yield port
    finally:
        subprocess.run(["docker", "stop", name], check=True, capture_output=True)
