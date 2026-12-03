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

    def test_development_commands_watch_both_apps_and_the_linked_market_plugin(self):
        control, market, web = self.dev.development_commands("node", no_open=False)
        self.assertIn("watchfiles", control)
        self.assertIn("server.serve", control)
        self.assertEqual(control[control.index("--filter") + 1], "python")
        self.assertIn("--watch", market)
        self.assertIn("scripts/dev-web.ts", web)
        self.assertIn("--skip-build", web)
        self.assertIn("./bundles/corp-app/cordis.patch.yml", web)
        self.assertNotIn("--no-open", web)
        self.assertIn("--no-open", self.dev.development_commands("node", no_open=True)[2])

    def test_default_run_needs_no_preexisting_configuration_or_token_file(self):
        with patch.dict(os.environ, {}, clear=True):
            control, web, token = self.dev.environments()
            _, _, next_token = self.dev.environments()
        self.assertTrue(token)
        self.assertNotEqual(token, next_token)
        self.assertEqual(control["QIANJIN4_MARKET_ADMIN_TOKEN"], token)
        self.assertNotIn("QIANJIN4_MARKET_ADMIN_TOKEN", web)
        self.assertNotIn("QIANJIN4_MARKET_DATA_DIR", control)
        self.assertTrue(Path(web["DSH_HOME"]).is_relative_to(ROOT))

    def test_configured_server_credential_is_neither_printed_nor_given_to_web(self):
        with patch.dict(os.environ, {"QIANJIN4_MARKET_ADMIN_TOKEN": "custom-review"}, clear=True):
            control, web, generated = self.dev.environments()
        self.assertIsNone(generated)
        self.assertEqual(control["QIANJIN4_MARKET_ADMIN_TOKEN"], "custom-review")
        self.assertNotIn("QIANJIN4_MARKET_ADMIN_TOKEN", web)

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
                _, web, _ = module["environments"]()
            self.assertEqual(web["DSH_CLIENT_COMMIT_HASH"], revision)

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


if __name__ == "__main__":
    unittest.main()
