# SPDX-License-Identifier: Apache-2.0
"""Seed built-in enterprise bundles from the sibling Qianjin4-desktop project."""

from __future__ import annotations

import gzip
import io
import json
import tarfile
from pathlib import Path
from typing import Any

from .storage import MarketStore

_DEPENDENCY_SECTIONS = ("dependencies", "peerDependencies", "optionalDependencies", "devDependencies")


def _sanitize_published_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    """Rewrite pnpm `workspace:` protocol specifiers so packed `.tgz` manifests install outside the monorepo."""
    cleaned = dict(manifest)
    for section in _DEPENDENCY_SECTIONS:
        raw_deps = cleaned.get(section)
        if not isinstance(raw_deps, dict):
            continue
        rewritten: dict[str, Any] = {}
        for dep_name, spec in raw_deps.items():
            if isinstance(spec, str) and spec.strip().startswith("workspace:"):
                rest = spec.strip()[len("workspace:") :].strip()
                rewritten[dep_name] = "*" if rest in {"", "*", "~", "^"} else rest
            else:
                rewritten[dep_name] = spec
        cleaned[section] = rewritten
    return cleaned


def pack_directory_to_tgz(pkg_dir: Path) -> bytes | None:
    """Pack a built DSH bundle directory into a deterministic npm `.tgz` archive according to its `files` manifest."""
    manifest_file = pkg_dir / "package.json"
    if not manifest_file.is_file():
        return None
    try:
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(manifest, dict):
        return None

    packed_manifest_bytes = (
        json.dumps(_sanitize_published_manifest(manifest), ensure_ascii=False, indent=2) + "\n"
    ).encode("utf-8")

    declared_files = manifest.get("files")
    candidates: set[Path] = {manifest_file}
    for extra_root in ("LICENSE", "README.md", "README.zh.md"):
        p = pkg_dir / extra_root
        if p.is_file():
            candidates.add(p)

    if isinstance(declared_files, list):
        for entry in declared_files:
            if not isinstance(entry, str) or not entry.strip():
                continue
            target = pkg_dir / entry.strip().lstrip("./")
            if target.is_file():
                candidates.add(target)
            elif target.is_dir():
                for sub in sorted(target.rglob("*")):
                    if sub.is_file():
                        candidates.add(sub)
    else:
        for sub in sorted(pkg_dir.rglob("*")):
            if sub.is_file() and "node_modules" not in sub.parts:
                candidates.add(sub)

    tar_buf = io.BytesIO()
    with tarfile.open(fileobj=tar_buf, mode="w") as tf:
        for file_path in sorted(candidates, key=lambda p: p.relative_to(pkg_dir).as_posix()):
            rel_posix = file_path.relative_to(pkg_dir).as_posix()
            payload = packed_manifest_bytes if rel_posix == "package.json" else file_path.read_bytes()
            info = tarfile.TarInfo(name=f"package/{rel_posix}")
            info.size = len(payload)
            info.mtime = 1767225600
            info.mode = 0o644
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            tf.addfile(info, io.BytesIO(payload))

    gz_buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=gz_buf, mtime=1767225600) as gz:
        gz.write(tar_buf.getvalue())
    return gz_buf.getvalue()


def seed_builtin_enterprise_packages(store: MarketStore, desktop_repo_dir: Path | None = None) -> list[str]:
    """Seed `@qianjin4/market-client` from `../Qianjin4-desktop/corp-packages/market-client` when available."""
    if desktop_repo_dir is None:
        desktop_repo_dir = Path(__file__).resolve().parent.parent.parent / "Qianjin4-desktop"
    market_client_dir = desktop_repo_dir / "corp-packages" / "market-client"
    if not (market_client_dir / "package.json").is_file() or not (market_client_dir / "client" / "client.js").is_file():
        return []

    manifest = json.loads((market_client_dir / "package.json").read_text(encoding="utf-8"))
    name = manifest.get("name")
    version = manifest.get("version")
    if not isinstance(name, str) or not isinstance(version, str):
        return []

    existing = store.get_package(name)
    if existing is not None and version in existing.versions:
        return []

    tgz = pack_directory_to_tgz(market_client_dir)
    if tgz is None:
        return []
    store.publish_tarball(
        tgz,
        category="market",
        labels=["official"],
        status="published",
        origin="private",
        allow_overwrite=False,
    )
    return [f"{name}@{version}"]
