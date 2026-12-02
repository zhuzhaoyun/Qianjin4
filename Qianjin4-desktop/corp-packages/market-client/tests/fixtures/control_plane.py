# SPDX-License-Identifier: Apache-2.0
"""Serve the real application until the Vitest worker closes its stdin."""

import socket
import sys
from pathlib import Path
from threading import Thread

import uvicorn

sys.path.insert(0, str(Path.cwd()))
from server import app

server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))


def stop_on_parent_exit():
    sys.stdin.buffer.read(1)
    server.should_exit = True


with socket.create_server(("127.0.0.1", 0)) as listener:
    print(listener.getsockname()[1], flush=True)
    Thread(target=stop_on_parent_exit, daemon=True).start()
    server.run(sockets=[listener])
