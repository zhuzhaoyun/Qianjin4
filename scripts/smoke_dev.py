# SPDX-License-Identifier: Apache-2.0
"""CI smoke test of the documented developer command in an extracted source ZIP."""

from http.cookiejar import CookieJar
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile
import time
from urllib.error import URLError
from urllib.request import build_opener, HTTPCookieProcessor, ProxyHandler
import zipfile


ROOT = Path(__file__).resolve().parents[1]
HTTP = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))


def wait_for(process, probe, label, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"npm run dev exited with {process.returncode} while waiting for {label}")
        try:
            result = probe()
            if result:
                return result
        except (OSError, URLError, ValueError):
            pass
        time.sleep(1)
    raise TimeoutError(f"Timed out waiting for {label}")


def exercise(process, source, log):
    def workbench_ready():
        output = log.read_text(encoding="utf-8", errors="replace")
        match = re.search(r"http://127\.0\.0\.1:3080/\?token=[\w.~-]+", output)
        if not match:
            return False
        with HTTP.open(match.group(), timeout=10) as response:
            return response.status == 200 and b"<html" in response.read().lower()

    wait_for(process, workbench_ready, "the authenticated workbench", 1200)
    print("Signed in to the workbench from the extracted source ZIP.", flush=True)

    plugin = source / "Qianjin4-desktop/corp-packages/market-client"
    client = plugin / "src/client/index.tsx"
    marker = "quickstart-watch-check"
    client.write_text(client.read_text(encoding="utf-8").replace("subPublish: '提交能力'", f"subPublish: '{marker}'", 1),
                      encoding="utf-8")
    wait_for(process, lambda: marker in (plugin / "client/client.js").read_text(encoding="utf-8"),
             "a rebuilt enterprise plugin", 90)
    print("The enterprise plugin rebuilt after editing its source.", flush=True)

    def health():
        with HTTP.open("http://127.0.0.1:4310/healthz", timeout=3) as response:
            return json.load(response)

    api = source / "Qianjin4-control-plane/server.py"
    api.write_text(api.read_text(encoding="utf-8").replace('{"status": "ok"}', '{"status": "reloaded"}', 1),
                   encoding="utf-8")
    wait_for(process, lambda: health().get("status") == "reloaded", "the reloaded control plane", 90)
    wait_for(process, workbench_ready, "the workbench after a backend reload", 30)
    print("Source ZIP, authenticated workbench, plugin rebuild and FastAPI reload passed.", flush=True)


def main():
    with tempfile.TemporaryDirectory(prefix="q4-dev-") as temp:
        folder = Path(temp)
        archive = folder / "download.zip"
        subprocess.run(["git", "archive", "--format=zip", "-o", str(archive), "HEAD"], cwd=ROOT, check=True)
        source = folder / "source checkout"
        with zipfile.ZipFile(archive) as package:
            package.extractall(source)
        log = folder / "startup.log"
        npm = shutil.which("npm")
        if not npm:
            raise RuntimeError("npm is required")
        options = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
                   else {"start_new_session": True})
        with log.open("wb") as output:
            process = subprocess.Popen([npm, "run", "dev", "--", "--no-open"], cwd=source,
                                       stdout=output, stderr=subprocess.STDOUT, **options)
        try:
            exercise(process, source, log)
        except (Exception, KeyboardInterrupt):
            tail = "\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-55:])
            tail = re.sub(r"(\?token=|Local review token \(this run\): )\S+", r"\1[redacted]", tail)
            print(tail, flush=True)
            raise
        finally:
            if process.poll() is None:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=False,
                                   stdout=subprocess.DEVNULL)
                else:
                    os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=30)


if __name__ == "__main__":
    main()
