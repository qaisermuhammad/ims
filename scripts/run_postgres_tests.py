"""Run integration/concurrency tests in ephemeral PostgreSQL."""
import os
import subprocess
import sys
from pathlib import Path

from testing.postgres import disposable_postgres

ROOT = Path(__file__).resolve().parents[1]
report = ROOT / "reports" / "testing"
report.mkdir(parents=True, exist_ok=True)
with disposable_postgres() as port:
    env = dict(os.environ, TEST_POSTGRES_PORT=str(port))
    with (report / "postgres-tests.log").open("w", encoding="utf-8") as log:
        result = subprocess.run([
            sys.executable, "-m", "pytest", "services/ijaz-co-api/tests", "-q",
            "--ds=config.postgres_test_settings", "--junitxml=reports/testing/postgres.xml",
        ], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=300, check=False)
    print((report / "postgres-tests.log").read_text(encoding="utf-8"))
sys.exit(result.returncode)
