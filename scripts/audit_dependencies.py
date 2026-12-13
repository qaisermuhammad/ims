"""Audit application dependencies, excluding unrelated machine-wide Python packages."""
import json
import shutil
import subprocess
import sys
from importlib import metadata
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports" / "security" / "current"
REPORT.mkdir(parents=True, exist_ok=True)
failed = False
for service in ["ijaz-co-storefront", "ijaz-co-credit-worker"]:
    with (REPORT / f"{service}.json").open("w", encoding="utf-8") as output:
        result = subprocess.run([shutil.which("npm") or "npm", "audit", "--audit-level=high", "--json"],
                                cwd=ROOT / "services" / service, stdout=output, check=False)
    failed |= result.returncode != 0
# Traverse installed runtime requirements with environment markers evaluated.
seen = set()
pending = list(metadata.requires("ijaz-co-api") or [])
while pending:
    requirement = Requirement(pending.pop())
    if requirement.marker and not requirement.marker.evaluate({"extra": ""}):
        continue
    name = canonicalize_name(requirement.name)
    if name in seen:
        continue
    seen.add(name)
    pending.extend(metadata.requires(name) or [])
requirements = REPORT / "runtime-requirements.txt"
requirements.write_text("\n".join(f"{name}=={metadata.version(name)}" for name in sorted(seen)) + "\n", encoding="utf-8")
result = subprocess.run([
    sys.executable, "-m", "pip_audit", "--no-deps", "--disable-pip", "-r", str(requirements),
    "--format=json", "--output", str(REPORT / "python-runtime.json"),
], cwd=ROOT, check=False)
failed |= result.returncode != 0
(REPORT / "summary.json").write_text(json.dumps({"failed":failed,"python_runtime_packages":len(seen)},indent=2),encoding="utf-8")
sys.exit(int(failed))
