"""Run independent quality gates, retain logs, and return nonzero on any failure."""
import json
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports" / "testing"
REPORT.mkdir(parents=True, exist_ok=True)
NPM = shutil.which("npm") or "npm"
steps = [
    ("dependency-audit", [sys.executable, "scripts/audit_dependencies.py"]),
    ("postgres", [sys.executable, "scripts/run_postgres_tests.py"]),
    ("api", [sys.executable, "-m", "pytest", "services/ijaz-co-api/tests", "-q", "--junitxml=reports/testing/api.xml"]),
    ("security-api", [sys.executable, "-m", "pytest", "services/ijaz-co-api/tests", "-q", "-m", "security", "--junitxml=reports/testing/security-api.xml"]),
    ("python-lint", [sys.executable, "-m", "ruff", "check", "services/ijaz-co-api", "scripts"]),
    ("storefront", [NPM, "--prefix", "services/ijaz-co-storefront", "test"]),
    ("worker", [NPM, "--prefix", "services/ijaz-co-credit-worker", "test"]),
    ("build", [NPM, "run", "build"]),
    ("system", [NPM, "run", "test:system"]),
]
results = []
for name, command in steps:
    print(f"Running {name}...", flush=True)
    started = time.monotonic()
    with (REPORT / f"{name}.log").open("w", encoding="utf-8") as log:
        try:
            result = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=600, check=False)
            code = result.returncode
        except (OSError, subprocess.TimeoutExpired) as exc:
            log.write(str(exc))
            code = 1
    results.append({"gate": name, "exit_code": code, "seconds": round(time.monotonic()-started, 2)})
    print(f"{name}: {'PASS' if code == 0 else 'FAIL'}", flush=True)
(REPORT / "summary.json").write_text(json.dumps({"timestamp_utc": datetime.now(UTC).isoformat(), "results": results}, indent=2), encoding="utf-8")
sys.exit(int(any(row["exit_code"] for row in results)))
