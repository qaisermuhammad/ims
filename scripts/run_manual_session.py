"""Offer an isolated interactive session for a bounded exploratory charter."""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from testing.postgres import disposable_postgres

ROOT = Path(__file__).resolve().parents[1]
report = ROOT / "reports" / "testing" / "manual"
report.mkdir(parents=True, exist_ok=True)
processes = []
try:
    with disposable_postgres() as port:
        env = dict(os.environ, TEST_POSTGRES_PORT=str(port), API_PROXY_TARGET="http://127.0.0.1:18765", NEXT_PUBLIC_API_BASE_URL="")
        with (report / "api.log").open("w",encoding="utf-8") as api_log, (report / "frontend.log").open("w",encoding="utf-8") as ui_log:
            try:
                processes.append(subprocess.Popen([sys.executable,"scripts/start_system_api.py"],cwd=ROOT,env=env,stdout=api_log,stderr=subprocess.STDOUT))
                processes.append(subprocess.Popen([shutil.which("npm") or "npm","run","dev","--","--hostname","127.0.0.1","--port","18766"],cwd=ROOT / "services/ijaz-co-storefront",env=env,stdout=ui_log,stderr=subprocess.STDOUT))
                deadline = time.monotonic()+90
                while True:
                    if any(p.poll() is not None for p in processes):
                        raise RuntimeError("A manual test server stopped; inspect logs")
                    try:
                        with urlopen("http://127.0.0.1:18766/login",timeout=2):
                            break
                    except (URLError,TimeoutError):
                        if time.monotonic()>deadline:
                            raise RuntimeError("Manual server startup timed out") from None
                        time.sleep(.2)
                print("Manual test session ready: http://127.0.0.1:18766/login (expires in 5 minutes)",flush=True)
                time.sleep(300)
            finally:
                for process in reversed(processes):
                    if os.name == "nt":
                        subprocess.run(["taskkill","/PID",str(process.pid),"/T","/F"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
                    else:
                        process.terminate()
                for process in processes:
                    process.wait(timeout=15)
except KeyboardInterrupt:
    pass
