# SPDX-License-Identifier: Apache-2.0
"""Configuration for the Qianjin4 Enterprise Capability Market."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off"}


def _env_list(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return list(default)
    items = [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]
    return items or list(default)


@dataclass(slots=True)
class MarketSettings:
    """Runtime settings read from environment variables or injected in tests."""

    data_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv(
                "QIANJIN4_MARKET_DATA_DIR",
                str(Path(__file__).resolve().parent.parent / "data" / "market"),
            )
        )
    )
    admin_token: str | None = field(
        default_factory=lambda: os.getenv("QIANJIN4_MARKET_ADMIN_TOKEN", "").strip() or None
    )
    public_base_url: str | None = field(
        default_factory=lambda: os.getenv("QIANJIN4_PUBLIC_BASE_URL", "").strip().rstrip("/") or None
    )
    public_catalog_enabled: bool = field(
        default_factory=lambda: _env_bool("QIANJIN4_PUBLIC_CATALOG_ENABLED", True)
    )
    merged_index_include_public: bool = field(
        default_factory=lambda: _env_bool("QIANJIN4_MERGED_INDEX_INCLUDE_PUBLIC", True)
    )
    public_catalog_ttl_seconds: int = field(
        default_factory=lambda: max(60, int(os.getenv("QIANJIN4_PUBLIC_CATALOG_TTL", "3600")))
    )
    public_catalog_package: str = field(
        default_factory=lambda: os.getenv("QIANJIN4_PUBLIC_CATALOG_PACKAGE", "dsh-plugin-catalog").strip()
    )
    public_npm_registries: list[str] = field(
        default_factory=lambda: _env_list(
            "QIANJIN4_PUBLIC_NPM_REGISTRIES",
            [
                "https://registry.npmmirror.com",
                "https://registry.npmjs.org",
            ],
        )
    )
    public_catalog_cdn_urls: list[str] = field(
        default_factory=lambda: _env_list(
            "QIANJIN4_PUBLIC_CATALOG_CDN_URLS",
            [
                "https://cdn.jsdelivr.net/npm/dsh-plugin-catalog/index.json",
            ],
        )
    )
    http_timeout_seconds: float = field(
        default_factory=lambda: float(os.getenv("QIANJIN4_MARKET_HTTP_TIMEOUT", "15.0"))
    )
    max_tarball_bytes: int = field(
        default_factory=lambda: int(os.getenv("QIANJIN4_MARKET_MAX_TARBALL_BYTES", str(64 * 1024 * 1024)))
    )
    seed_builtin_packages: bool = field(
        default_factory=lambda: _env_bool("QIANJIN4_SEED_BUILTIN_PACKAGES", True)
    )
    submit_token: str | None = field(
        default_factory=lambda: os.getenv("QIANJIN4_MARKET_SUBMIT_TOKEN", "").strip() or None
    )

    def __post_init__(self) -> None:
        if self.submit_token and self.submit_token == self.admin_token:
            raise ValueError("Market submission and admin tokens must be distinct")
