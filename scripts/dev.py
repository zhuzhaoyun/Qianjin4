# SPDX-License-Identifier: Apache-2.0
"""Build and run the Qianjin4 developer workbench and its local control plane."""

import argparse
from contextlib import closing, contextmanager
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "Qianjin4-desktop"
CONTROL = ROOT / "Qianjin4-control-plane"
HOST = "127.0.0.1"
CONTROL_PORT = 4310
WEB_PORT = 3080
CONTROL_URL = f"http://{HOST}:{CONTROL_PORT}"
CLI = "apps/cli/lib/bin.js"
# git archive (including GitHub's source ZIP) expands this via .gitattributes.
ARCHIVE_REVISION = "$Format:%H$"


def environments() -> tuple[dict[str, str], dict[str, str], str | None]:
    control = os.environ.copy()
    control["PORT"] = str(CONTROL_PORT)
    generated = None
    if not control.get("QIANJIN4_MARKET_ADMIN_TOKEN", "").strip():
        generated = secrets.token_urlsafe(24)
        control["QIANJIN4_MARKET_ADMIN_TOKEN"] = generated

    web = os.environ.copy()
    web.pop("QIANJIN4_MARKET_ADMIN_TOKEN", None)
    web["QIANJIN4_CONTROL_PLANE_URL"] = CONTROL_URL
    web.setdefault("DSH_HOME", str(ROOT / ".qianjin4-dev" / "dsh"))
    web.setdefault("DSH_AGENTS_HOME", str(ROOT / ".qianjin4-dev" / "agents"))
    if re.fullmatch(r"[0-9a-f]{40}", ARCHIVE_REVISION):
        web.setdefault("DSH_CLIENT_COMMIT_HASH", ARCHIVE_REVISION)
    return control, web, generated


def check_port(port: int) -> None:
    with socket.socket() as probe:
        try:
            probe.bind((HOST, port))
        except OSError as error:
            raise RuntimeError(f"Port {port} is unavailable. Free it and run npm run dev again.") from error


def prepare(web: dict[str, str]) -> str:
    pnpm = shutil.which("pnpm")
    node = shutil.which("node")
    if not pnpm or not node:
        raise RuntimeError("Run npm run dev from the repository root to load Node.js and pnpm.")
    # npm exec may put a .cmd shim on PATH. Supervise the native node process.
    node = subprocess.check_output([node, "-p", "process.execPath"], text=True, env=web).strip()
    for args in (["install", "--frozen-lockfile"], ["run", "build:artifacts"], ["run", "build:market-client"]):
        subprocess.run([pnpm, *args], cwd=DESKTOP, env=web, check=True)
    subprocess.run([node, CLI, "plugin", "--profile", "web", "add", "link:./corp-packages/market-client"],
                   cwd=DESKTOP, env=web, check=True)
    return node


@contextmanager
def child(command, *, cwd, env):
    options = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
               else {"start_new_session": True})
    process = subprocess.Popen(command, cwd=cwd, env=env, **options)
    try:
        yield process
    finally:
        if process.poll() is None:
            try:
                if os.name == "nt":
                    process.send_signal(signal.CTRL_BREAK_EVENT)
                else:
                    os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=12)
            except (OSError, subprocess.TimeoutExpired):
                if process.poll() is None:
                    if os.name == "nt":
                        stopped = subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                                                 stdout=subprocess.DEVNULL, check=False)
                        if stopped.returncode and process.poll() is None:
                            process.kill()
                    else:
                        try:
                            os.killpg(process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                    process.wait(timeout=5)


def wait_for_control(process: subprocess.Popen) -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Control plane exited during startup (code {process.returncode}).")
        try:
            with closing(HTTPConnection(HOST, CONTROL_PORT, timeout=1)) as connection:
                connection.request("GET", "/healthz")
                response = connection.getresponse()
                if response.status == 200 and json.loads(response.read()) == {"status": "ok"}:
                    return
        except (OSError, HTTPException, ValueError):
            pass
        time.sleep(0.15)
    raise RuntimeError(f"Control plane did not become ready at {CONTROL_URL}/healthz.")


def development_commands(node: str, *, no_open: bool) -> tuple[list[str], list[str], list[str]]:
    # Restart only the API worker. Uvicorn's native Windows reloader signals its console.
    control = [sys.executable, "-m", "watchfiles", "--filter", "python", "--ignore-paths", "data", "server.serve"]
    market = [node, "corp-packages/market-client/build.mjs", "--watch"]
    web = [node, "--import", "tsx/esm", "scripts/dev-web.ts", "--skip-build",
           "--patch", "./bundles/corp-app/cordis.patch.yml", "--host", HOST, "--port", str(WEB_PORT)]
    if no_open:
        web.append("--no-open")
    return control, market, web


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-open", action="store_true", help="print the workbench URL without opening a browser")
    args = parser.parse_args()
    for port in (CONTROL_PORT, WEB_PORT):
        check_port(port)
    control, web, token = environments()
    node = prepare(web)
    backend_cmd, market_cmd, web_cmd = development_commands(node, no_open=args.no_open)
    with child(backend_cmd, cwd=CONTROL, env=control) as backend:
        wait_for_control(backend)
        print(f"Market console: {CONTROL_URL}/market/console", flush=True)
        if token:
            print(f"Local review token (this run): {token}", flush=True)
        print("Starting the workbench. Press Ctrl+C to stop both services.", flush=True)
        with (child(market_cmd, cwd=DESKTOP, env=web) as market,
              child(web_cmd, cwd=DESKTOP, env=web) as workbench):
            while backend.poll() is None and market.poll() is None:
                try:
                    return workbench.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    continue
            if backend.returncode is not None:
                raise RuntimeError(f"Control plane stopped (code {backend.returncode}).")
            raise RuntimeError(f"Market plugin watcher stopped (code {market.returncode}).")


if __name__ == "__main__":
    def interrupt(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupt)
    if os.name == "nt":
        signal.signal(signal.SIGBREAK, interrupt)
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
    except (RuntimeError, OSError) as error:
        sys.exit(str(error))
