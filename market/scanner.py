# SPDX-License-Identifier: Apache-2.0
"""Safe in-memory npm tarball extraction, manifest validation, and static capability scanning."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import posixpath
import re
import tarfile
from dataclasses import dataclass, field
from typing import Any

import yaml

from .models import (
    ScanReport,
    normalize_localized_text,
    validate_package_name,
    validate_semver,
)

MAX_TARBALL_FILES = 2000
MAX_SINGLE_FILE_BYTES = 64 * 1024 * 1024
MAX_INLINE_ICON_BYTES = 16 * 1024
MAX_ICON_BYTES = 256 * 1024

ICON_MEDIA_TYPES: dict[str, str] = {
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}

LIFECYCLE_SCRIPT_KEYS = ("preinstall", "install", "postinstall", "prepare")

_CAPABILITY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("fs", re.compile(r"(?:node:fs|['\"]fs(?:/promises)?['\"]|dsh-fs|skill-filesystem|tool-fs)")),
    ("shell", re.compile(r"(?:node:child_process|['\"]child_process['\"]|dsh-subprocess|tool-bash|tool-pwsh|node-pty)")),
    ("network", re.compile(r"(?:\bfetch\s*\(|node:https?|['\"]https?['\"]|undici|axios|WebSocket|['\"]ws['\"])")),
    ("mcp", re.compile(r"(?:mcpManager|dsh-mcp|@modelcontextprotocol)")),
    ("skill", re.compile(r"(?:ctx\.skills|dsh-skill|SKILL\.md)")),
    ("preset", re.compile(r"(?:dsh-agent-preset|dsh-persona|agentPresets)")),
)


class PackageValidationError(ValueError):
    """Raised when a tarball or package manifest violates safety or DSH bundle rules."""


@dataclass(slots=True)
class InspectedTarball:
    name: str
    version: str
    title: dict[str, str]
    description: dict[str, str]
    author: str
    license: str
    homepage: str | None
    repository_url: str | None
    keywords: list[str]
    manifest: dict[str, Any]
    shasum: str
    integrity: str
    tarball_bytes: int
    readme_markdown: str
    locale_details: dict[str, str] = field(default_factory=dict)
    icon_data_url: str | None = None
    icon_filename: str | None = None
    icon_bytes: bytes | None = None
    files: dict[str, bytes] = field(default_factory=dict)
    scan: ScanReport = field(default_factory=ScanReport)


def _clean_tar_member_path(raw_name: str) -> str:
    if "\x00" in raw_name or "\\" in raw_name:
        raise PackageValidationError(f"Unsafe archive entry path: {raw_name!r}")
    if raw_name.startswith("/"):
        raise PackageValidationError(f"Absolute archive entry path: {raw_name!r}")
    trimmed = raw_name
    while trimmed.startswith("./"):
        trimmed = trimmed[2:]
    if not trimmed:
        raise PackageValidationError(f"Empty archive entry path: {raw_name!r}")
    parts = trimmed.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise PackageValidationError(f"Path traversal in archive entry: {raw_name!r}")
    return "/".join(parts)


def extract_tarball_files(tarball_bytes: bytes, max_bytes: int = 64 * 1024 * 1024) -> dict[str, bytes]:
    """Safely unpack a `.tgz` npm archive in memory and strip its single root folder (`package/`)."""
    if not tarball_bytes:
        raise PackageValidationError("Empty tarball payload")
    if len(tarball_bytes) > max_bytes:
        raise PackageValidationError(f"Tarball exceeds maximum size of {max_bytes} bytes")

    raw_entries: dict[str, bytes] = {}
    total_unpacked = 0
    try:
        with tarfile.open(fileobj=io.BytesIO(tarball_bytes), mode="r:gz") as tf:
            members = tf.getmembers()
            if len(members) > MAX_TARBALL_FILES:
                raise PackageValidationError(f"Tarball exceeds {MAX_TARBALL_FILES} entries")
            for member in members:
                if member.isdir():
                    _clean_tar_member_path(member.name.rstrip("/"))
                    continue
                if member.issym() or member.islnk() or member.ischr() or member.isblk() or member.isfifo():
                    raise PackageValidationError(f"Unsupported non-regular tar entry: {member.name!r}")
                if not member.isfile():
                    # Ignore PAX extended headers ('x', 'g').
                    continue
                norm = _clean_tar_member_path(member.name)
                if member.size < 0 or member.size > MAX_SINGLE_FILE_BYTES:
                    raise PackageValidationError(f"File {norm!r} exceeds single-file limit")
                total_unpacked += member.size
                if total_unpacked > max_bytes * 4:
                    raise PackageValidationError("Unpacked archive size exceeds safety limit")
                extracted = tf.extractfile(member)
                if extracted is None:
                    continue
                data = extracted.read(MAX_SINGLE_FILE_BYTES + 1)
                if len(data) > MAX_SINGLE_FILE_BYTES:
                    raise PackageValidationError(f"File {norm!r} exceeds single-file limit")
                if "/node_modules/" in f"/{norm}":
                    continue
                raw_entries[norm] = data
    except PackageValidationError:
        raise
    except (tarfile.TarError, OSError, EOFError) as exc:
        raise PackageValidationError(f"Invalid gzipped tar archive: {exc}") from exc

    if not raw_entries:
        raise PackageValidationError("Archive contains no regular files")

    # Strip common single-segment prefix (standard npm tarballs wrap everything in `package/`).
    roots = {path.split("/", 1)[0] for path in raw_entries if "/" in path}
    if len(roots) == 1 and all("/" in path for path in raw_entries):
        prefix = f"{next(iter(roots))}/"
        return {path[len(prefix) :]: content for path, content in raw_entries.items()}
    return raw_entries


def _derive_engines_dsh(manifest: dict[str, Any]) -> str | None:
    engines = manifest.get("engines")
    if isinstance(engines, dict):
        dsh_range = engines.get("dsh")
        if isinstance(dsh_range, str) and dsh_range.strip() and not dsh_range.strip().startswith("workspace:"):
            return dsh_range.strip()

    peers = manifest.get("peerDependencies")
    if isinstance(peers, dict):
        ranges: list[str] = []
        for dep, spec in peers.items():
            if (dep == "@deepseek-ai/dsh" or dep.startswith("@deepseek-ai/dsh-")) and isinstance(spec, str):
                cleaned = spec.strip()
                if cleaned and cleaned != "*" and not cleaned.startswith("workspace:"):
                    if cleaned not in ranges:
                        ranges.append(cleaned)
        if ranges:
            return " ".join(ranges)
    return None


def _extract_author(raw_author: Any) -> str:
    if isinstance(raw_author, str) and raw_author.strip():
        # Strip `<email>` and `(url)` parts like DSH's generator.
        cleaned = re.sub(r"\s*<[^>]*>", "", raw_author)
        cleaned = re.sub(r"\s*\([^)]*\)", "", cleaned).strip()
        return cleaned or raw_author.strip()
    if isinstance(raw_author, dict):
        name = raw_author.get("name")
        if isinstance(name, str) and name.strip():
            return name.strip()
    return "Unknown"


def _extract_repository_url(raw_repo: Any) -> str | None:
    url: str | None = None
    if isinstance(raw_repo, str):
        url = raw_repo.strip()
    elif isinstance(raw_repo, dict) and isinstance(raw_repo.get("url"), str):
        url = raw_repo["url"].strip()
    if not url:
        return None
    if url.startswith("github:"):
        slug = url[len("github:") :].split("#", 1)[0].strip("/")
        if slug.count("/") == 1:
            return f"https://github.com/{slug}"
    url = re.sub(r"^git\+", "", url)
    url = url.split("#", 1)[0].split("?", 1)[0]
    url = re.sub(r"\.git$", "", url)
    if url.startswith(("https://", "http://")):
        return url
    return None


def _strip_frontmatter(markdown: str) -> str:
    if markdown.startswith("---\n") or markdown.startswith("---\r\n"):
        end = re.search(r"\r?\n---\r?\n", markdown[3:])
        if end:
            return markdown[3 + end.end() :].lstrip("\r\n")
    return markdown


def inspect_bundle_tarball(
    tarball_bytes: bytes,
    *,
    require_bundle: bool = True,
    max_bytes: int = 64 * 1024 * 1024,
) -> InspectedTarball:
    """Validate an npm `.tgz` archive, extract display metadata, and run static capability scan."""
    files = extract_tarball_files(tarball_bytes, max_bytes=max_bytes)
    pkg_raw = files.get("package.json")
    if pkg_raw is None:
        raise PackageValidationError("Missing package.json at archive root")
    if len(pkg_raw) > 1024 * 1024:
        raise PackageValidationError("package.json exceeds 1 MiB")

    try:
        manifest = json.loads(pkg_raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PackageValidationError(f"Malformed package.json: {exc}") from exc
    if not isinstance(manifest, dict):
        raise PackageValidationError("package.json must be a JSON object")

    raw_name = manifest.get("name")
    raw_version = manifest.get("version")
    if not isinstance(raw_name, str) or not isinstance(raw_version, str):
        raise PackageValidationError("package.json must declare string 'name' and 'version'")
    try:
        name = validate_package_name(raw_name)
        version = validate_semver(raw_version)
    except ValueError as exc:
        raise PackageValidationError(str(exc)) from exc

    warnings: list[str] = []
    dsh_meta = manifest.get("dsh")
    bundle_meta = dsh_meta.get("bundle") if isinstance(dsh_meta, dict) else None
    patch_decl = bundle_meta.get("patch") if isinstance(bundle_meta, dict) else None
    patch_files: list[str] = []
    if isinstance(patch_decl, str) and patch_decl.strip():
        patch_files = [patch_decl.strip()]
    elif isinstance(patch_decl, list) and patch_decl and all(isinstance(p, str) and p.strip() for p in patch_decl):
        patch_files = [p.strip() for p in patch_decl]

    is_bundle = bool(patch_files)
    if require_bundle and not is_bundle:
        raise PackageValidationError("package.json must declare dsh.bundle.patch pointing to at least one Cordis patch file")

    for patch_rel in patch_files:
        norm_patch = posixpath.normpath(patch_rel.lstrip("./"))
        if norm_patch.startswith("..") or norm_patch not in files:
            raise PackageValidationError(f"Declared dsh.bundle.patch file {patch_rel!r} is missing from tarball")
        try:
            # Allow Cordis !!js tags when checking YAML syntax.
            loader = yaml.SafeLoader
            class _CordisYamlLoader(loader):
                pass
            _CordisYamlLoader.add_multi_constructor("tag:yaml.org,2002:js", lambda l, suffix, node: l.construct_scalar(node))
            _CordisYamlLoader.add_constructor("tag:yaml.org,2002:js", lambda l, node: l.construct_scalar(node))
            parsed_yaml = yaml.load(files[norm_patch].decode("utf-8"), Loader=_CordisYamlLoader)
            if not isinstance(parsed_yaml, list):
                raise PackageValidationError(f"Cordis patch {patch_rel!r} must contain a top-level YAML sequence")
        except PackageValidationError:
            raise
        except Exception as exc:
            raise PackageValidationError(f"Invalid YAML in {patch_rel!r}: {exc}") from exc

    # Read locale files (`locale/<lang>.json`) for localized titles, descriptions, and detail pointers.
    titles: dict[str, str] = {}
    descriptions: dict[str, str] = {}
    locale_details: dict[str, str] = {}
    for path, content in sorted(files.items()):
        m = re.fullmatch(r"locale/([a-z]{2,8}(?:-[a-z0-9]{1,8})*)\.json", path)
        if not m or len(content) > 1024 * 1024:
            continue
        lang = m.group(1)
        try:
            loc_obj = json.loads(content.decode("utf-8"))
        except Exception:
            warnings.append(f"Malformed locale file: {path}")
            continue
        meta = loc_obj.get("meta") if isinstance(loc_obj, dict) else None
        if isinstance(meta, dict):
            if isinstance(meta.get("title"), str) and meta["title"].strip():
                titles[lang] = meta["title"].strip()
            if isinstance(meta.get("description"), str) and meta["description"].strip():
                descriptions[lang] = meta["description"].strip()
            if isinstance(meta.get("detail"), str) and meta["detail"].strip():
                det_rel = posixpath.normpath(posixpath.join("locale", meta["detail"].strip()))
                if not det_rel.startswith("..") and det_rel in files:
                    try:
                        locale_details[lang] = _strip_frontmatter(files[det_rel].decode("utf-8"))
                    except UnicodeDecodeError:
                        warnings.append(f"Non-UTF8 detail file: {det_rel}")

    fallback_desc = manifest.get("description") if isinstance(manifest.get("description"), str) else ""
    title_obj = normalize_localized_text(titles or None, name)
    desc_obj = normalize_localized_text(descriptions or None, fallback_desc.strip() or name)

    # Extract primary README markdown.
    readme_markdown = ""
    for candidate in ("README.zh.md", "README.md", "readme.md", "Readme.md", "README.markdown", "docs/DETAIL.zh.md", "docs/DETAIL.md"):
        if candidate in files:
            try:
                readme_markdown = _strip_frontmatter(files[candidate].decode("utf-8"))
                if readme_markdown.strip():
                    break
            except UnicodeDecodeError:
                continue
    if not readme_markdown and locale_details:
        readme_markdown = locale_details.get("zh") or locale_details.get("en") or next(iter(locale_details.values()))

    # Extract icon.
    icon_rel: str | None = None
    if isinstance(manifest.get("icon"), str) and manifest["icon"].strip():
        icon_rel = posixpath.normpath(manifest["icon"].strip().lstrip("./"))
    elif isinstance(manifest.get("exports"), dict) and isinstance(manifest["exports"].get("./icon"), str):
        icon_rel = posixpath.normpath(manifest["exports"]["./icon"].strip().lstrip("./"))
    else:
        for fallback_icon in ("icon.svg", "assets/logo.svg", "icon.png"):
            if fallback_icon in files:
                icon_rel = fallback_icon
                break

    icon_data_url: str | None = None
    icon_filename: str | None = None
    icon_bytes: bytes | None = None
    if icon_rel and not icon_rel.startswith("..") and icon_rel in files:
        ext = posixpath.splitext(icon_rel)[1].lower()
        media = ICON_MEDIA_TYPES.get(ext)
        raw_icon = files[icon_rel]
        if media and 0 < len(raw_icon) <= MAX_ICON_BYTES:
            if len(raw_icon) <= MAX_INLINE_ICON_BYTES:
                b64 = base64.b64encode(raw_icon).decode("ascii")
                icon_data_url = f"data:{media};base64,{b64}"
            icon_filename = f"icon{ext}"
            icon_bytes = raw_icon
        else:
            warnings.append(f"Ignored unsupported or oversized icon: {icon_rel}")

    # Static capability & lifecycle scan.
    scripts = manifest.get("scripts") if isinstance(manifest.get("scripts"), dict) else {}
    lifecycle_scripts = [k for k in LIFECYCLE_SCRIPT_KEYS if isinstance(scripts.get(k), str) and scripts[k].strip()]
    capabilities: set[str] = set()
    if lifecycle_scripts:
        capabilities.add("build-script")
    has_client_code = bool(isinstance(dsh_meta, dict) and dsh_meta.get("client") is not None)
    if has_client_code:
        capabilities.add("client-ui")
    has_host_code = False

    for path, content in files.items():
        lower = path.lower()
        if lower.endswith("skill.md"):
            capabilities.add("skill")
        if lower.endswith((".js", ".mjs", ".cjs", ".ts", ".tsx", ".yml", ".yaml")):
            if lower.endswith((".js", ".mjs", ".cjs", ".ts")) and not lower.startswith("client/"):
                has_host_code = True
            text = content.decode("utf-8", errors="ignore")
            for cap_name, pattern in _CAPABILITY_PATTERNS:
                if pattern.search(text):
                    capabilities.add(cap_name)

    license_str = manifest.get("license").strip() if isinstance(manifest.get("license"), str) and manifest.get("license").strip() else "UNLICENSED"
    engines_dsh = _derive_engines_dsh(manifest)
    raw_keywords = manifest.get("keywords")
    keywords = [kw.strip() for kw in raw_keywords if isinstance(kw, str) and kw.strip()] if isinstance(raw_keywords, list) else []
    homepage = manifest.get("homepage").strip() if isinstance(manifest.get("homepage"), str) and manifest.get("homepage").strip().startswith(("https://", "http://")) else None
    repository_url = _extract_repository_url(manifest.get("repository"))

    shasum = hashlib.sha1(tarball_bytes).hexdigest()
    integrity = "sha512-" + base64.b64encode(hashlib.sha512(tarball_bytes).digest()).decode("ascii")

    scan = ScanReport(
        is_bundle=is_bundle,
        has_client_code=has_client_code,
        has_host_code=has_host_code,
        has_build_scripts=bool(lifecycle_scripts),
        lifecycle_scripts=lifecycle_scripts,
        capabilities=sorted(capabilities),
        file_count=len(files),
        unpacked_bytes=sum(len(v) for v in files.values()),
        license=license_str,
        engines_dsh=engines_dsh,
        warnings=warnings,
    )

    return InspectedTarball(
        name=name,
        version=version,
        title=title_obj,
        description=desc_obj,
        author=_extract_author(manifest.get("author")),
        license=license_str,
        homepage=homepage,
        repository_url=repository_url,
        keywords=keywords,
        manifest=manifest,
        shasum=shasum,
        integrity=integrity,
        tarball_bytes=len(tarball_bytes),
        readme_markdown=readme_markdown,
        locale_details=locale_details,
        icon_data_url=icon_data_url,
        icon_filename=icon_filename,
        icon_bytes=icon_bytes,
        files=files,
        scan=scan,
    )
