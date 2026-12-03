# SPDX-License-Identifier: Apache-2.0
"""CI smoke test of the documented developer command in an extracted source ZIP."""

from contextlib import contextmanager, ExitStack
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import tempfile
import time
from urllib.error import URLError
from urllib.request import build_opener, ProxyHandler
import zipfile


ROOT = Path(__file__).resolve().parents[1]
HTTP = build_opener(ProxyHandler({}))


@contextmanager
def temporary_source():
    directory = tempfile.TemporaryDirectory(prefix="q4-dev-")
    try:
        yield Path(directory.name)
    finally:
        deadline = time.monotonic() + 15
        while True:
            try:
                directory.cleanup()
                break
            except PermissionError as error:
                # Windows may still be releasing Chromium cache files during shutdown.
                if getattr(error, "winerror", None) not in (5, 32, 33) or time.monotonic() >= deadline:
                    raise
                time.sleep(0.25)


def stop_development(process):
    if process.poll() is not None:
        return
    if os.name != "nt":
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=30)
        return

    import psutil  # CI-only dependency for tracking native Windows process handles.

    # Remember the workers before npm exits and Windows loses the parent-child links.
    try:
        workers = psutil.Process(process.pid).children(recursive=True)
    except psutil.NoSuchProcess:
        return
    try:
        process.send_signal(signal.CTRL_BREAK_EVENT)
    except OSError:
        pass  # A headless runner may have no console to signal.
    _, alive = psutil.wait_procs(workers, timeout=15)
    for worker in alive:
        try:
            worker.kill()
        except psutil.NoSuchProcess:
            pass
    if process.poll() is None:
        process.kill()
    process.wait(timeout=10)
    _, alive = psutil.wait_procs(alive, timeout=10)
    if alive:
        raise RuntimeError(f"Development processes still running: {[worker.pid for worker in alive]}")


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


def exercise(process, source, inspector):
    def desktop_ready():
        with HTTP.open(f"{inspector}/json/list", timeout=3) as response:
            return any(target.get("type") == "page" and target.get("url", "").endswith("/renderer/welcome.html")
                       for target in json.load(response))

    wait_for(process, desktop_ready, "the native Electron welcome window", 1800)
    print("Opened the employee desktop from the extracted source ZIP.", flush=True)
    with HTTP.open("http://127.0.0.1:4310/market/console", timeout=5) as response:
        if response.status != 200 or b"<html" not in response.read().lower():
            raise RuntimeError("The enterprise management console did not return its page")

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
    subprocess.run(["node", "scripts/smoke-desktop.mjs", inspector], cwd=source, check=True, timeout=180)


def main():
    with temporary_source() as folder:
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
        env = {**os.environ, "DSH_DESKTOP_OPEN_DEVTOOLS": "0"}
        # Each inspector needs a distinct loopback port on this runner.
        with ExitStack() as ports:
            for name in ("MAIN_INSPECT", "RENDERER_DEBUG", "HOST_INSPECT"):
                sock = ports.enter_context(socket.socket())
                sock.bind(("127.0.0.1", 0))
                env[f"DSH_DESKTOP_{name}_PORT"] = str(sock.getsockname()[1])
        inspector = "http://127.0.0.1:" + env["DSH_DESKTOP_RENDERER_DEBUG_PORT"]
        with log.open("wb") as output:
            process = subprocess.Popen([npm, "run", "dev"], cwd=source, env=env,
                                       stdout=output, stderr=subprocess.STDOUT, **options)
        try:
            exercise(process, source, inspector)
        except (Exception, KeyboardInterrupt):
            tail = "\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-100:])
            tail = re.sub(r"(\?token=|Local review token \(this run\): )\S+", r"\1[redacted]", tail)
            print(tail, flush=True)
            raise
        finally:
            stop_development(process)
        for port in (4310, int(env["DSH_DESKTOP_RENDERER_DEBUG_PORT"])):
            with socket.socket() as probe:
                if probe.connect_ex(("127.0.0.1", port)) == 0:
                    raise RuntimeError(f"Development port {port} is still open after shutdown")
    print("Source ZIP, native desktop, employee permissions, plugin rebuild, FastAPI reload and shutdown passed.", flush=True)


if __name__ == "__main__":
    main()
