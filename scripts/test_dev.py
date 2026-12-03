# SPDX-License-Identifier: Apache-2.0
import importlib.util
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import zipfile


ROOT = Path(__file__).resolve().parents[1]


class DeveloperStartupTests(unittest.TestCase):
    def setUp(self):
        path = ROOT / "scripts/dev.py"
        self.assertTrue(path.is_file(), "The source checkout needs a developer launcher")
        spec = importlib.util.spec_from_file_location("qianjin4_dev", path)
        self.dev = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.dev)

    def test_root_npm_command_uses_the_pinned_workspace_tools(self):
        manifest = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
        command = manifest["scripts"]["dev"]
        self.assertIn("uv run --project Qianjin4-control-plane --locked", command)
        self.assertIn("scripts/dev.py", command)
        desktop = json.loads((ROOT / "Qianjin4-desktop/package.json").read_text(encoding="utf-8"))
        self.assertIn(desktop["packageManager"], command)
        employee_command = manifest["scripts"]["dev:desktop"]
        self.assertIn(desktop["packageManager"], employee_command)
        self.assertIn("--no-project", employee_command)
        self.assertNotIn("Qianjin4-control-plane", employee_command)
        self.assertIn("--only desktop", employee_command)
        self.assertIn("--only server", manifest["scripts"]["dev:server"])

    def test_desktop_launches_electron_and_only_builds_renderer_assets(self):
        control = self.dev.control_command()
        market, renderer, desktop = self.dev.desktop_commands("node")
        self.assertIn("watchfiles", control)
        self.assertIn("server.serve", control)
        self.assertIn("--watch", market)
        self.assertIn("--no-serve", renderer)
        self.assertIn("apps/desktop/scripts/dev.ts", desktop)
        self.assertIn("--skip-build", desktop)

    def test_electron_prefers_domestic_mirror_then_retries_official_layout(self):
        network_error = subprocess.CalledProcessError(1, ["pnpm", "exec", "install-electron"])
        with patch.object(self.dev, "getproxies", return_value={"https": "http://proxy.test:8080"}), \
             patch.object(self.dev, "proxy_bypass", return_value=False), patch("builtins.print"), \
             patch.object(subprocess, "run", side_effect=[network_error, None]) as install:
            self.dev.install_electron("pnpm", {})
        first, retry = [call.kwargs["env"] for call in install.call_args_list]
        self.assertEqual(first["ELECTRON_MIRROR"], "https://cdn.npmmirror.com/binaries/electron/")
        self.assertEqual(first["ELECTRON_CUSTOM_DIR"], "{{ version }}")
        self.assertEqual(first["HTTPS_PROXY"], "http://proxy.test:8080")
        self.assertEqual(first["NODE_USE_ENV_PROXY"], "1")
        self.assertNotIn("ELECTRON_MIRROR", retry)
        self.assertNotIn("ELECTRON_CUSTOM_DIR", retry)

    def test_reachable_domestic_mirror_needs_only_one_download_attempt(self):
        with patch.object(self.dev, "proxy_bypass", return_value=True), patch.object(subprocess, "run") as install:
            self.dev.install_electron("pnpm", {})
        install.assert_called_once()
        env = install.call_args.kwargs["env"]
        self.assertIn("ELECTRON_MIRROR", env)
        self.assertNotIn("HTTPS_PROXY", env)
        self.assertNotIn("electron_use_remote_checksums", env)

    def test_explicit_electron_mirror_is_used_without_public_fallback(self):
        env = {"ELECTRON_MIRROR": "https://private.test/electron/"}
        with patch.object(subprocess, "run", side_effect=subprocess.CalledProcessError(1, "pnpm")) as install:
            with self.assertRaises(subprocess.CalledProcessError):
                self.dev.install_electron("pnpm", env)
        install.assert_called_once()
        self.assertEqual(install.call_args.kwargs["env"], env)

    def test_default_run_needs_no_preexisting_configuration_or_token_file(self):
        with patch.dict(os.environ, {}, clear=True):
            control, desktop, token = self.dev.environments()
            _, _, next_token = self.dev.environments()
        self.assertTrue(token)
        self.assertNotEqual(token, next_token)
        self.assertEqual(control["QIANJIN4_MARKET_ADMIN_TOKEN"], token)
        self.assertNotIn("QIANJIN4_MARKET_ADMIN_TOKEN", desktop)
        self.assertNotIn("QIANJIN4_MARKET_DATA_DIR", control)
        self.assertTrue(Path(desktop["DSH_HOME"]).is_relative_to(ROOT))
        self.assertTrue(Path(desktop["DSH_DESKTOP_USER_DATA_DIR"]).is_relative_to(ROOT))
        self.assertEqual(desktop["QIANJIN4_CONTROL_PLANE_URL"], self.dev.CONTROL_URL)

    def test_configured_server_credential_is_neither_printed_nor_given_to_employees(self):
        with patch.dict(os.environ, {"QIANJIN4_MARKET_ADMIN_TOKEN": "custom-review"}, clear=True):
            control, desktop, generated = self.dev.environments()
        self.assertIsNone(generated)
        self.assertEqual(control["QIANJIN4_MARKET_ADMIN_TOKEN"], "custom-review")
        self.assertNotIn("QIANJIN4_MARKET_ADMIN_TOKEN", desktop)

    def test_git_archive_supplies_the_real_commit_for_a_build_without_dot_git(self):
        with tempfile.TemporaryDirectory(prefix="q4 source ") as folder:
            source = Path(folder)
            (source / "scripts").mkdir()
            for name in [".gitattributes", "scripts/dev.py"]:
                (source / name).write_bytes((ROOT / name).read_bytes())
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=source)
            git("init", "-q")
            git("add", ".")
            git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                "-c", "commit.gpgsign=false", "commit", "-qm", "Fixture")
            revision = git("rev-parse", "HEAD").decode().strip()
            with zipfile.ZipFile(io.BytesIO(git("archive", "--format=zip", "HEAD"))) as archive:
                exported = archive.read("scripts/dev.py")
            module = {"__file__": str(source / "export/scripts/dev.py"), "__name__": "fixture"}
            with patch.dict(os.environ, {}, clear=True):
                exec(compile(exported, "dev.py", "exec"), module)
                _, desktop, _ = module["environments"]()
            self.assertEqual(desktop["DSH_CLIENT_COMMIT_HASH"], revision)

    def test_desktop_only_uses_the_enterprise_service_without_starting_a_local_one(self):
        remote = "https://enterprise.example.test"
        with patch.dict(os.environ, {"QIANJIN4_CONTROL_PLANE_URL": remote}), \
             patch.object(sys, "argv", ["dev.py", "--only", "desktop"]), \
             patch.object(sys, "platform", "win32"), \
             patch.object(self.dev, "prepare", return_value="node"), \
             patch.object(self.dev, "run_desktop", return_value=0) as desktop, \
             patch.object(self.dev, "check_port") as check:
            self.assertEqual(self.dev.main(), 0)
        check.assert_not_called()
        self.assertEqual(desktop.call_args.args[1]["QIANJIN4_CONTROL_PLANE_URL"], remote)
        self.assertIsNone(desktop.call_args.args[2])

    def test_server_only_does_not_prepare_or_launch_a_desktop(self):
        with patch.object(sys, "argv", ["dev.py", "--only", "server"]), \
             patch.object(self.dev, "prepare") as prepare, patch.object(self.dev, "check_port"), \
             patch.object(self.dev, "wait_for_control"), patch("builtins.print"), patch.object(self.dev, "child") as child:
            child.return_value.__enter__.return_value.wait.return_value = 0
            self.assertEqual(self.dev.main(), 0)
        prepare.assert_not_called()

    def test_busy_port_is_reported_without_taking_over_the_listener(self):
        with socket.socket() as occupied:
            occupied.bind(("127.0.0.1", 0))
            occupied.listen()
            port = occupied.getsockname()[1]
            with self.assertRaisesRegex(RuntimeError, str(port)):
                self.dev.check_port(port)
            self.assertEqual(occupied.getsockname()[1], port)

    def test_failure_during_startup_reaps_an_owned_child(self):
        with self.assertRaisesRegex(RuntimeError, "startup failed"):
            with self.dev.child([sys.executable, "-c", "from time import sleep; sleep(60)"],
                                cwd=ROOT, env=os.environ.copy()) as process:
                raise RuntimeError("startup failed")
        self.assertIsNotNone(process.poll())

    @unittest.skipUnless(os.name == "nt", "Windows file sharing")
    def test_source_zip_smoke_waits_for_desktop_cache_to_close(self):
        from smoke_dev import temporary_source

        with temporary_source() as source:
            # Chromium can keep a cache journal open briefly after the launcher exits.
            journal = (source / "journal.baj").open("wb")
            release = threading.Timer(0.5, journal.close)
            release.start()
        release.join()
        self.assertFalse(source.exists())


if __name__ == "__main__":
    unittest.main()
