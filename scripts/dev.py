# SPDX-License-Identifier: Apache-2.0
"""Run the Qianjin4 employee desktop and enterprise server in development mode."""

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
from urllib.request import getproxies, proxy_bypass


ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "Qianjin4-desktop"
CONTROL = ROOT / "Qianjin4-control-plane"
HOST = "127.0.0.1"
CONTROL_PORT = 4310
CONTROL_URL = f"http://{HOST}:{CONTROL_PORT}"
# git archive (including GitHub's source ZIP) expands this via .gitattributes.
ARCHIVE_REVISION = "$Format:%H$"


def environments(*, local_server: bool = True) -> tuple[dict[str, str], dict[str, str], str | None]:
    control = os.environ.copy()
    control["PORT"] = str(CONTROL_PORT)
    generated = None
    if local_server and not control.get("QIANJIN4_MARKET_ADMIN_TOKEN", "").strip():
        generated = secrets.token_urlsafe(24)
        control["QIANJIN4_MARKET_ADMIN_TOKEN"] = generated

    desktop = os.environ.copy()
    desktop.pop("QIANJIN4_MARKET_ADMIN_TOKEN", None)
    desktop.pop("ELECTRON_RUN_AS_NODE", None)
    desktop["QIANJIN4_CONTROL_PLANE_URL"] = CONTROL_URL if local_server else (
        desktop.get("QIANJIN4_CONTROL_PLANE_URL") or CONTROL_URL)
    state = ROOT / ".qianjin4-dev"
    desktop["DSH_HOME"] = str(state / "dsh")
    desktop["DSH_AGENTS_HOME"] = str(state / "agents")
    desktop["DSH_DESKTOP_USER_DATA_DIR"] = str(state / "electron")
    if re.fullmatch(r"[0-9a-f]{40}", ARCHIVE_REVISION):
        desktop.setdefault("DSH_CLIENT_COMMIT_HASH", ARCHIVE_REVISION)
    return control, desktop, generated


def check_port(port: int) -> None:
    with socket.socket() as probe:
        try:
            probe.bind((HOST, port))
        except OSError as error:
            raise RuntimeError(f"Port {port} is unavailable. Free it and run npm run dev again.") from error


def install_electron(pnpm: str, desktop: dict[str, str]) -> None:
    command = [pnpm, "--filter", "@deepseek-ai/dsh-desktop", "exec", "install-electron"]
    configured = {key.lower() for key, value in desktop.items() if value}
    custom = any(prefix + setting in configured
                 for prefix in ("electron_", "npm_config_electron_", "npm_package_config_electron_")
                 for setting in ("mirror", "custom_dir", "customdir"))
    # Explicit mirror settings control the entire download, including the directory layout.
    sources = [(None, {})] if custom else [
        ("cdn.npmmirror.com", {"ELECTRON_MIRROR": "https://cdn.npmmirror.com/binaries/electron/",
                              "ELECTRON_CUSTOM_DIR": "{{ version }}"}),
        ("github.com", {}),
    ]
    for host, overrides in sources:
        env = {**desktop, **overrides}
        if configured.intersection({"http_proxy", "https_proxy"}):
            env.setdefault("NODE_USE_ENV_PROXY", "1")
        elif host and not proxy_bypass(host):
            for scheme, proxy in getproxies().items():
                if scheme in ("http", "https") and proxy.startswith(("http://", "https://")):
                    env[scheme.upper() + "_PROXY"] = proxy
                    env.setdefault("NODE_USE_ENV_PROXY", "1")
        try:
            subprocess.run(command, cwd=DESKTOP, env=env, check=True)
            return
        except subprocess.CalledProcessError:
            if not overrides:
                raise
            print("Electron installation from npmmirror failed. Retrying the official release.", flush=True)


def prepare(desktop: dict[str, str]) -> str:
    pnpm = shutil.which("pnpm")
    node = shutil.which("node")
    if not pnpm or not node:
        raise RuntimeError("Run npm run dev from the repository root to load Node.js and pnpm.")
    # npm exec may put a .cmd shim on PATH. Supervise the native node process.
    node = subprocess.check_output([node, "-p", "process.execPath"], text=True, env=desktop).strip()
    subprocess.run([pnpm, "install", "--frozen-lockfile"], cwd=DESKTOP, env=desktop, check=True)
    install_electron(pnpm, desktop)
    for args in (["run", "build:artifacts"], ["run", "build:market-client"]):
        subprocess.run([pnpm, *args], cwd=DESKTOP, env=desktop, check=True)
    subprocess.run([node, "--import", "tsx/esm", "bundles/corp-app/prepare-desktop.ts"],
                   cwd=DESKTOP, env=desktop, check=True)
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


def control_command() -> list[str]:
    # Restart only the API worker. Uvicorn's native Windows reloader signals its console.
    return [sys.executable, "-m", "watchfiles", "--filter", "python", "--ignore-paths", "data", "server.serve"]


def desktop_commands(node: str) -> tuple[list[str], list[str], list[str]]:
    market = [node, "corp-packages/market-client/build.mjs", "--watch"]
    renderer = [node, "--import", "tsx/esm", "scripts/dev-web.ts", "--skip-build", "--no-serve"]
    desktop = [node, "--import", "tsx/esm", "apps/desktop/scripts/dev.ts", "--skip-build"]
    return market, renderer, desktop


def run_desktop(node: str, env: dict[str, str], backend: subprocess.Popen | None) -> int:
    market_cmd, renderer_cmd, desktop_cmd = desktop_commands(node)
    print("Opening the employee desktop. Press Ctrl+C to end this development session.", flush=True)
    with (child(market_cmd, cwd=DESKTOP, env=env) as market,
          child(renderer_cmd, cwd=DESKTOP, env=env) as renderer,
          child(desktop_cmd, cwd=DESKTOP, env=env) as desktop):
        while True:
            for name, process in (("Enterprise server", backend), ("Market plugin watcher", market),
                                  ("Renderer watcher", renderer)):
                if process is not None and process.poll() is not None:
                    raise RuntimeError(f"{name} stopped (code {process.returncode}).")
            try:
                return desktop.wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                continue


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=["server", "desktop"], help="start one component independently")
    args = parser.parse_args()
    if args.only != "server" and sys.platform not in {"darwin", "win32"}:
        raise RuntimeError("The employee desktop supports Windows and macOS. Use npm run dev:server for the server.")
    control, desktop, token = environments(local_server=args.only != "desktop")
    if args.only == "desktop":
        return run_desktop(prepare(desktop), desktop, None)
    check_port(CONTROL_PORT)
    node = None if args.only == "server" else prepare(desktop)
    with child(control_command(), cwd=CONTROL, env=control) as backend:
        wait_for_control(backend)
        print(f"Administrator console: {CONTROL_URL}/market/console", flush=True)
        if token:
            print(f"Local review token (this run): {token}", flush=True)
        if node is None:
            return backend.wait()
        return run_desktop(node, desktop, backend)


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
