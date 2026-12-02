# SPDX-License-Identifier: Apache-2.0
"""Isolate the default ASGI app constructed during test collection from the local market."""

from contextlib import ExitStack
from tempfile import TemporaryDirectory

import pytest


def pytest_configure(config: pytest.Config) -> None:
    resources = ExitStack()
    config.add_cleanup(resources.close)
    data_dir = resources.enter_context(TemporaryDirectory(prefix="qianjin4-market-tests-"))
    env = resources.enter_context(pytest.MonkeyPatch.context())
    env.setenv("QIANJIN4_MARKET_DATA_DIR", data_dir)
    env.setenv("QIANJIN4_SEED_BUILTIN_PACKAGES", "false")
    for name in ("QIANJIN4_MARKET_ADMIN_TOKEN", "QIANJIN4_MARKET_SUBMIT_TOKEN", "QIANJIN4_PUBLIC_BASE_URL",
                 "QIANJIN4_PUBLIC_CATALOG_ENABLED", "QIANJIN4_MERGED_INDEX_INCLUDE_PUBLIC"):
        env.delenv(name, raising=False)
