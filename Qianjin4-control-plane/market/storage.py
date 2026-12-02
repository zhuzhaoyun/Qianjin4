# SPDX-License-Identifier: Apache-2.0
"""Thread-safe persistent storage for private packages, tarballs, extracted detail assets, and public catalog cache."""

from __future__ import annotations

import json
import os
import posixpath
import shutil
import threading
import time
from contextlib import ExitStack
from pathlib import Path
from typing import Any
from uuid import uuid4

from .models import (
    DeclarativeKind,
    PackageListing,
    PackageStatus,
    PackageUpdateRequest,
    StoredPackageRecord,
    StoredVersionRecord,
    normalize_localized_text,
    validate_package_name,
)
from .scanner import InspectedTarball, PackageValidationError, inspect_bundle_tarball

SAFE_DETAIL_EXTENSIONS = {
    ".md",
    ".markdown",
    ".json",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".avif",
    ".svg",
}


def package_storage_key(name: str) -> str:
    """Filesystem-safe, reversible directory key for an npm package name."""
    if name.startswith("@") and "/" in name:
        scope, pkg = name[1:].split("/", 1)
        return f"scoped__{scope}__{pkg}"
    return f"plain__{name}"


def package_to_project_path(name: str) -> str:
    """Two-or-more-segment URL path used in `repository.url` for DSH HTTP detail lookups."""
    if name.startswith("@") and "/" in name:
        scope, pkg = name[1:].split("/", 1)
        return f"packages/{scope}/{pkg}"
    return f"packages/unscoped/{name}"


def project_path_to_package_name(project_path: str) -> str | None:
    """Reverse `package_to_project_path` back to the canonical npm package name."""
    cleaned = project_path.strip("/")
    parts = cleaned.split("/")
    if len(parts) == 3 and parts[0] == "packages":
        if parts[1] == "unscoped":
            return parts[2]
        return f"@{parts[1]}/{parts[2]}"
    return None


def tarball_filename_for(name: str, version: str) -> str:
    bare = name.split("/", 1)[1] if name.startswith("@") and "/" in name else name
    return f"{bare}-{version}.tgz"


def _atomic_write_bytes(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{target.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, target)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _atomic_write_json(target: Path, obj: Any) -> None:
    payload = (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    _atomic_write_bytes(target, payload)


class MarketStore:
    """Manages persistent private package records, tarballs, detail files, and public catalog cache."""

    def __init__(self, root_dir: Path, max_tarball_bytes: int = 64 * 1024 * 1024) -> None:
        self.root_dir = root_dir
        self.packages_dir = root_dir / "packages"
        self.public_cache_dir = root_dir / "public_cache"
        self.max_tarball_bytes = max_tarball_bytes
        self._lock = threading.RLock()
        self._records: dict[str, StoredPackageRecord] = {}
        self.packages_dir.mkdir(parents=True, exist_ok=True)
        self.public_cache_dir.mkdir(parents=True, exist_ok=True)
        self._load_all()

    def _load_all(self) -> None:
        with self._lock:
            self._records.clear()
            if not self.packages_dir.exists():
                return
            for child in sorted(self.packages_dir.iterdir()):
                rec_file = child / "record.json"
                if child.is_dir() and rec_file.is_file():
                    try:
                        raw = json.loads(rec_file.read_text(encoding="utf-8"))
                        record = StoredPackageRecord.model_validate(raw)
                        if record.versions:
                            self._records[record.name] = record.with_versions(record.versions)
                    except Exception:
                        continue

    def _pkg_dir(self, name: str) -> Path:
        return self.packages_dir / package_storage_key(name)

    def _asset_root(self, name: str, revision: str | None) -> Path:
        directory = self._pkg_dir(name)
        return directory / "revisions" / revision if revision else directory

    def _remove_version_files(self, name: str, version: StoredVersionRecord) -> None:
        root = self._asset_root(name, version.asset_revision)
        if version.asset_revision:
            shutil.rmtree(root, ignore_errors=True)
            return
        (root / "tarballs" / version.tarball_filename).unlink(missing_ok=True)
        if version.icon_filename:
            (root / "icons" / version.icon_filename).unlink(missing_ok=True)
        shutil.rmtree(root / "files" / version.version, ignore_errors=True)

    def _save_record(self, record: StoredPackageRecord) -> None:
        rec_file = self._pkg_dir(record.name) / "record.json"
        _atomic_write_json(rec_file, record.model_dump(mode="json"))
        self._records[record.name] = record

    def list_packages(
        self,
        *,
        status: PackageStatus | None = None,
        category: str | None = None,
        published_only: bool = False,
    ) -> list[StoredPackageRecord]:
        with self._lock:
            items = list(self._records.values())
            if published_only:
                items = [visible for item in items if (visible := item.published_view()) is not None]
            if status or category:
                items = [
                    item for item in items
                    if any(item.matching_listings(status, category, include_versions=not published_only))
                ]
            items.sort(key=lambda r: (-r.updated_at, r.name))
            return [item.model_copy(deep=True) for item in items]

    def get_package(self, name: str, *, published_only: bool = False) -> StoredPackageRecord | None:
        with self._lock:
            rec = self._records.get(name)
            if rec is not None and published_only:
                rec = rec.published_view()
            return rec.model_copy(deep=True) if rec is not None else None

    def publish_tarball(
        self,
        tarball_bytes: bytes,
        *,
        category: str | None = None,
        labels: list[str] | None = None,
        status: PackageStatus = "pending",
        origin: str = "private",
        declarative_kind: DeclarativeKind | None = None,
        mirrored_from: str | None = None,
        allow_overwrite: bool = False,
        expected_name: str | None = None,
    ) -> tuple[StoredPackageRecord, StoredVersionRecord]:
        inspected: InspectedTarball = inspect_bundle_tarball(
            tarball_bytes,
            require_bundle=True,
            max_bytes=self.max_tarball_bytes,
        )
        if expected_name is not None and inspected.name != expected_name:
            raise PackageValidationError(f"Expected package {expected_name!r}, got {inspected.name!r}")
        now = int(time.time())
        with self._lock, ExitStack() as staging:
            existing = self._records.get(inspected.name)
            previous = existing.versions.get(inspected.version) if existing else None
            if previous is not None:
                if not allow_overwrite:
                    raise PackageValidationError(f"Version {inspected.name}@{inspected.version} already exists")
                if previous.status != "pending" or previous.previously_published:
                    if previous.integrity == inspected.integrity:
                        return existing.model_copy(deep=True), previous.model_copy(deep=True)
                    raise PackageValidationError("Only unpublished drafts may be replaced. Submit a new version.")

            revision = uuid4().hex if previous else None
            assets = self._asset_root(inspected.name, revision)
            if revision:
                staging.callback(shutil.rmtree, assets, ignore_errors=True)
            tb_filename = tarball_filename_for(inspected.name, inspected.version)
            tb_path = assets / "tarballs" / tb_filename
            _atomic_write_bytes(tb_path, tarball_bytes)

            # Persist icon if present and non-inlined (or always for direct URL access).
            saved_icon_filename: str | None = None
            if inspected.icon_bytes and inspected.icon_filename:
                saved_icon_filename = f"{inspected.version}_{inspected.icon_filename}"
                _atomic_write_bytes(assets / "icons" / saved_icon_filename, inspected.icon_bytes)

            # Persist safe detail assets (`README.md`, `locale/*`, images) for instant HTTP serving.
            files_root = assets / "files" / inspected.version
            if files_root.exists():
                shutil.rmtree(files_root)
            files_root.mkdir(parents=True, exist_ok=True)
            for rel_path, content in inspected.files.items():
                ext = posixpath.splitext(rel_path)[1].lower()
                if ext in SAFE_DETAIL_EXTENSIONS or posixpath.basename(rel_path).upper().startswith("README"):
                    dest = files_root / Path(*rel_path.split("/"))
                    _atomic_write_bytes(dest, content)

            # Ensure a canonical `README.md` always exists in `files/<version>/README.md` so DSH's
            # first HTTP detail lookup (`README.md`) succeeds with 200 and never falls back to git.
            canonical_readme = files_root / "README.md"
            if not canonical_readme.exists():
                synthesized = inspected.readme_markdown.strip() or (
                    f"# {inspected.title['zh']}\n\n{inspected.description['zh']}\n"
                )
                _atomic_write_bytes(canonical_readme, (synthesized + "\n").encode("utf-8"))

            inferred_category = category
            if not inferred_category:
                if declarative_kind in {"assistant", "skill", "connector"}:
                    inferred_category = declarative_kind
                elif existing is not None:
                    inferred_category = existing.category
                elif "preset" in inspected.scan.capabilities:
                    inferred_category = "assistant"
                elif "skill" in inspected.scan.capabilities:
                    inferred_category = "skill"
                elif "mcp" in inspected.scan.capabilities:
                    inferred_category = "connector"
                else:
                    inferred_category = "tools"

            merged_labels = list(
                dict.fromkeys(
                    labels
                    if labels is not None
                    else (existing.labels if existing is not None else [])
                )
            )

            listing = PackageListing(
                title=inspected.title, description=inspected.description,
                author=inspected.author, license=inspected.license,
                homepage=inspected.homepage, repository_url=inspected.repository_url,
                keywords=inspected.keywords, labels=merged_labels, category=inferred_category,
                origin=origin, declarative_kind=declarative_kind,
            )
            ver_record = StoredVersionRecord(
                version=inspected.version, status=status, listing=listing, previously_published=status == "published",
                asset_revision=revision,
                publish_timestamp=now, tarball_filename=tb_filename, tarball_bytes=inspected.tarball_bytes,
                shasum=inspected.shasum, integrity=inspected.integrity, engines_dsh=inspected.scan.engines_dsh,
                license=inspected.license, manifest=inspected.manifest, readme_markdown=inspected.readme_markdown,
                locale_details=inspected.locale_details, icon_filename=saved_icon_filename,
                icon_data_url=inspected.icon_data_url, scan=inspected.scan, mirrored_from=mirrored_from,
            )
            record = existing or StoredPackageRecord(
                **listing.model_dump(), name=inspected.name, created_at=now, updated_at=now,
            )
            record = record.with_versions({**record.versions, inspected.version: ver_record})
            record.updated_at = now
            self._save_record(record)
            staging.pop_all()
            if previous is not None:
                self._remove_version_files(inspected.name, previous)
            return record.model_copy(deep=True), ver_record.model_copy(deep=True)

    def update_package(
        self, name: str, patch: PackageUpdateRequest, *, version: str | None = None
    ) -> StoredPackageRecord | None:
        validate_package_name(name)
        with self._lock:
            existing = self._records.get(name)
            if existing is None or (version is not None and version not in existing.versions):
                return None
            updates: dict[str, Any] = {"updated_at": int(time.time())}
            versions = dict(existing.versions)
            if patch.status is not None:
                if version is None and len(versions) != 1:
                    raise PackageValidationError("Specify the version to review when a package has multiple versions")
                target = version or next(iter(versions))
                old = versions[target]
                versions[target] = old.model_copy(update={
                    "status": patch.status,
                    "previously_published": old.previously_published or old.status == "published" or patch.status == "published",
                })
                if existing.pinned_version == target and patch.status != "published":
                    updates["pinned_version"] = None
            if patch.category is not None and patch.category.strip():
                updates["category"] = patch.category.strip()
            if patch.labels is not None:
                updates["labels"] = list(dict.fromkeys(lbl.strip() for lbl in patch.labels if lbl.strip()))
            if patch.keywords is not None:
                updates["keywords"] = list(dict.fromkeys(kw.strip() for kw in patch.keywords if kw.strip()))
            if "pinned_version" in patch.model_fields_set:
                if patch.pinned_version is None or patch.pinned_version == "":
                    updates["pinned_version"] = None
                else:
                    pinned = versions.get(patch.pinned_version)
                    if pinned is None or pinned.status != "published":
                        raise PackageValidationError(
                            f"Pinned version {patch.pinned_version!r} must be published on {name}"
                        )
                    updates["pinned_version"] = patch.pinned_version
            if patch.title is not None:
                updates["title"] = normalize_localized_text(patch.title, existing.name)
            if patch.description is not None:
                updates["description"] = normalize_localized_text(patch.description, existing.name)

            listing_edits = {k: v for k, v in updates.items() if k in PackageListing.model_fields}
            updates["listing_overrides"] = {**existing.listing_overrides, **listing_edits}
            updated = existing.model_copy(update=updates).with_versions(versions)
            self._save_record(updated)
            return updated.model_copy(deep=True)

    def delete_package(self, name: str, version: str | None = None) -> bool:
        with self._lock:
            existing = self._records.get(name)
            if existing is None:
                return False
            pkg_dir = self._pkg_dir(name)
            if version is None or (version in existing.versions and len(existing.versions) == 1):
                (pkg_dir / "record.json").unlink(missing_ok=True)
                self._records.pop(name, None)
                if pkg_dir.exists():
                    shutil.rmtree(pkg_dir, ignore_errors=True)
                return True

            if version not in existing.versions:
                return False
            versions_map = dict(existing.versions)
            removed = versions_map.pop(version)
            pinned = None if existing.pinned_version == version else existing.pinned_version
            updated = existing.model_copy(
                update={
                    "versions": versions_map,
                    "pinned_version": pinned,
                    "updated_at": int(time.time()),
                }
            )
            self._save_record(updated.with_versions(versions_map))
            self._remove_version_files(name, removed)
            return True

    def read_tarball(self, name: str, tarball_filename: str, record_download: bool = True) -> bytes | None:
        with self._lock:
            existing = self._records.get(name)
            if existing is None:
                return None
            matched = next((v for v in existing.versions.values() if v.tarball_filename == tarball_filename), None)
            if matched is None or matched.status != "published":
                return None
            tb_path = self._asset_root(name, matched.asset_revision) / "tarballs" / matched.tarball_filename
            if not tb_path.is_file():
                return None
            data = tb_path.read_bytes()
            if record_download:
                updated = existing.model_copy(update={"downloads": existing.downloads + 1})
                self._save_record(updated)
            return data

    def read_icon(self, pkg_key: str, icon_filename: str) -> bytes | None:
        with self._lock:
            for name, rec in self._records.items():
                if package_storage_key(name) == pkg_key:
                    for v in rec.versions.values():
                        if v.status == "published" and v.icon_filename == icon_filename:
                            path = self._asset_root(name, v.asset_revision) / "icons" / icon_filename
                            return path.read_bytes() if path.is_file() else None
            return None

    def read_detail_file(self, name: str, rel_path: str, version: str | None = None) -> bytes | None:
        cleaned = posixpath.normpath(rel_path.lstrip("/"))
        if cleaned.startswith("..") or "/.." in cleaned or cleaned == ".":
            return None
        with self._lock:
            existing = self._records.get(name)
            if existing is None or existing.status != "published":
                return None
            release = existing.versions.get(version) if version is not None else existing.display_version
            if release is None or release.status != "published":
                return None

            files_root = (self._asset_root(name, release.asset_revision) / "files" / release.version).resolve()
            candidate = (files_root / Path(*cleaned.split("/"))).resolve()
            try:
                candidate.relative_to(files_root)
            except ValueError:
                return None
            if candidate.is_file():
                return candidate.read_bytes()
            return None

    # ── Public Catalog Snapshot Cache ───────────────────────────────────────

    def load_cached_public_catalog(self) -> tuple[dict[str, Any] | None, dict[str, Any]]:
        catalog_file = self.public_cache_dir / "index.json"
        meta_file = self.public_cache_dir / "meta.json"
        with self._lock:
            meta: dict[str, Any] = {}
            if meta_file.is_file():
                try:
                    meta = json.loads(meta_file.read_text(encoding="utf-8"))
                except Exception:
                    meta = {}
            if not catalog_file.is_file():
                return None, meta
            try:
                catalog = json.loads(catalog_file.read_text(encoding="utf-8"))
                return catalog, meta
            except Exception:
                return None, meta

    def save_cached_public_catalog(self, catalog: dict[str, Any], meta: dict[str, Any]) -> None:
        with self._lock:
            _atomic_write_json(self.public_cache_dir / "index.json", catalog)
            _atomic_write_json(self.public_cache_dir / "meta.json", meta)
