"""Own the database outside the server process so browser teardown always removes it."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

from testing.postgres import disposable_postgres

ROOT = Path(__file__).resolve().parents[1]
with disposable_postgres() as port:
    result = subprocess.run([
        shutil.which("npx") or "npx", "playwright", "test", *sys.argv[1:],
    ], cwd=ROOT / "services" / "ijaz-co-storefront",
       env=dict(os.environ, TEST_POSTGRES_PORT=str(port)), check=False)
sys.exit(result.returncode)
