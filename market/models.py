# SPDX-License-Identifier: Apache-2.0
"""Data models and validation rules for the Qianjin4 Capability Market."""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, ValidationInfo, field_validator, model_validator
from pydantic_core import PydanticCustomError

PACKAGE_NAME_RE = re.compile(r"^(?:@[a-z0-9][a-z0-9._~-]*/)?[a-z0-9][a-z0-9._~-]*$")
PACKAGE_NAME_MAX_LEN = 214
_CREDENTIAL_REF = r"\$\{credential:[A-Za-z_][A-Za-z0-9_]*\}"
_AUTH_VALUE = re.compile(rf"(?:[A-Za-z][A-Za-z0-9._+-]*[ \t]+)?{_CREDENTIAL_REF}")
_API_KEY_VALUE = re.compile(_CREDENTIAL_REF)
_CREDENTIAL_HEADERS = {
    "authorization": _AUTH_VALUE,
    "proxy-authorization": _AUTH_VALUE,
    "x-api-key": _API_KEY_VALUE,
}

_NUMERIC = r"(?:0|[1-9]\d*)"
_PRERELEASE = rf"(?:{_NUMERIC}|\d*[a-zA-Z-][0-9a-zA-Z-]*)"
SEMVER_RE = re.compile(
    rf"^{_NUMERIC}\.{_NUMERIC}\.{_NUMERIC}"
    rf"(?:-{_PRERELEASE}(?:\.{_PRERELEASE})*)?"
    rf"(?:\+[0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*)?$"
)

PackageStatus = Literal["published", "pending", "disabled"]
DeclarativeKind = Literal["assistant", "skill", "connector"]


def validate_package_name(name: str) -> str:
    cleaned = name.strip()
    if not cleaned or len(cleaned) > PACKAGE_NAME_MAX_LEN or not PACKAGE_NAME_RE.match(cleaned):
        raise ValueError(f"Invalid npm package name: {name!r}")
    return cleaned


def validate_semver(version: str) -> str:
    cleaned = version.strip()
    if not SEMVER_RE.match(cleaned):
        raise ValueError(f"Invalid SemVer version: {version!r}")
    return cleaned


def normalize_localized_text(value: str | dict[str, str] | None, fallback: str) -> dict[str, str]:
    """Ensure localized text always contains both 'en' and 'zh' keys for DSH Format-1 indexes."""
    if isinstance(value, str):
        text = value.strip() or fallback
        return {"en": text, "zh": text}
    if isinstance(value, dict):
        cleaned = {
            str(lang).strip().lower(): str(member).strip()
            for lang, member in value.items()
            if str(lang).strip() and isinstance(member, str) and member.strip()
        }
        if not cleaned:
            return {"en": fallback, "zh": fallback}
        if "en" not in cleaned:
            first_val = cleaned.get("zh") or next(iter(cleaned.values()))
            cleaned["en"] = first_val
        if "zh" not in cleaned:
            cleaned["zh"] = cleaned["en"]
        return cleaned
    return {"en": fallback, "zh": fallback}


def semver_sort_key(version: str) -> tuple[int, int, int, int, tuple[tuple[int, int | str], ...]]:
    """Sortable key implementing SemVer 2.0.0 precedence (higher version -> larger key)."""
    core_and_pre = version.split("+", 1)[0]
    if "-" in core_and_pre:
        core, pre_str = core_and_pre.split("-", 1)
        has_no_pre = 0
        pre_parts: list[tuple[int, int | str]] = []
        for token in pre_str.split("."):
            if token.isdigit():
                pre_parts.append((0, int(token)))
            else:
                pre_parts.append((1, token))
        pre_tuple = tuple(pre_parts)
    else:
        core = core_and_pre
        has_no_pre = 1
        pre_tuple = ()
    major, minor, patch = (int(part) for part in core.split("."))
    return (major, minor, patch, has_no_pre, pre_tuple)


class ScanReport(BaseModel):
    """Static capability and supply-chain safety scan report for a package tarball."""

    is_bundle: bool = True
    has_client_code: bool = False
    has_host_code: bool = False
    has_build_scripts: bool = False
    lifecycle_scripts: list[str] = Field(default_factory=list)
    capabilities: list[str] = Field(default_factory=list)
    file_count: int = 0
    unpacked_bytes: int = 0
    license: str | None = None
    engines_dsh: str | None = None
    warnings: list[str] = Field(default_factory=list)


class PackageListing(BaseModel):
    """Display metadata supplied with a release and shown when that release is selected."""

    title: dict[str, str]
    description: dict[str, str]
    author: str = "Qianjin4 Enterprise"
    license: str = "Apache-2.0"
    homepage: str | None = None
    repository_url: str | None = None
    category: str = "tools"
    keywords: list[str] = Field(default_factory=list)
    labels: list[str] = Field(default_factory=list)
    origin: Literal["private", "declarative", "mirrored"] = "private"
    declarative_kind: DeclarativeKind | None = None


class StoredVersionRecord(BaseModel):
    """Metadata persisted per version of a private package."""

    version: str
    status: PackageStatus
    listing: PackageListing
    previously_published: bool = False
    # Draft replacements are staged separately until the record atomically switches to them.
    asset_revision: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    publish_timestamp: int
    tarball_filename: str
    tarball_bytes: int
    shasum: str
    integrity: str
    engines_dsh: str | None = None
    license: str | None = None
    manifest: dict[str, Any]
    readme_markdown: str = ""
    locale_details: dict[str, str] = Field(default_factory=dict)
    icon_filename: str | None = None
    icon_data_url: str | None = None
    scan: ScanReport = Field(default_factory=ScanReport)
    mirrored_from: str | None = None


class StoredPackageRecord(PackageListing):
    """Aggregate record for a managed private package across all its versions."""

    name: str
    status: PackageStatus = "published"
    pinned_version: str | None = None
    downloads: int = 0
    created_at: int
    updated_at: int
    listing_overrides: dict[str, Any] = Field(default_factory=dict)
    versions: dict[str, StoredVersionRecord] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def _read_legacy_versions(cls, data: Any) -> Any:
        # Older record.json files kept one approval decision and one listing for all versions.
        if isinstance(data, dict):
            for version in data.get("versions", {}).values():
                if isinstance(version, dict) and ("status" not in version or "listing" not in version):
                    version.setdefault("status", data.get("status", "published"))
                    version.setdefault("listing", {k: data[k] for k in PackageListing.model_fields if k in data})
                    # Legacy records have no evidence that their bytes were never served.
                    version.setdefault("previously_published", True)
        return data

    @property
    def display_version(self) -> StoredVersionRecord:
        pinned = self.versions.get(self.pinned_version) if self.pinned_version else None
        if pinned and pinned.status == "published":
            return pinned
        priority = {"disabled": 0, "pending": 1, "published": 2}
        return max(self.versions.values(), key=lambda v: (priority[v.status], semver_sort_key(v.version)))

    def with_versions(self, versions: dict[str, StoredVersionRecord]) -> StoredPackageRecord:
        record = self.model_copy(update={"versions": versions})
        selected = record.display_version
        return record.model_copy(update={
            **selected.listing.model_dump(), **self.listing_overrides, "status": selected.status,
        })

    def published_view(self) -> StoredPackageRecord | None:
        versions = {key: v for key, v in self.versions.items() if v.status == "published"}
        return self.with_versions(versions) if versions else None

    def matching_listings(
        self, status: PackageStatus | None, category: str | None, *, include_versions: bool
    ) -> Iterator[PackageListing]:
        if (not status or self.status == status) and (not category or self.category == category):
            yield self
        if include_versions:
            for version in self.versions.values():
                if (not status or version.status == status) and (not category or version.listing.category == category):
                    yield version.listing


class DeclarativePackageRequest(BaseModel):
    """Zero-code bundle creation request for business departments."""

    kind: DeclarativeKind
    name: str
    version: str = "1.0.0"
    title: str | dict[str, str]
    description: str | dict[str, str]
    author: str = "Qianjin4 Enterprise"
    license: str = "Apache-2.0"
    category: str | None = None
    keywords: list[str] = Field(default_factory=list)
    labels: list[str] = Field(default_factory=list)
    readme: str | None = None
    engines_dsh: str | None = "*"
    auto_publish: bool = False

    # Skill fields
    skill_name: str | None = None
    skill_markdown: str | None = None
    user_invocable: bool = True
    model_invocable: bool = True

    # Assistant connectors are package names. bundle_dependencies can pin their versions.
    preset_id: str | None = None
    system_prompt: str | None = None
    required_connectors: list[str] = Field(default_factory=list)
    bundle_dependencies: dict[str, str] = Field(default_factory=dict)

    # MCP connector fields
    mcp_server_id: str | None = None
    transport: Literal["stdio", "streamable-http"] = "streamable-http"
    url: str | None = None
    command: str | None = None
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    headers: dict[str, str] = Field(default_factory=dict)

    @field_validator("name")
    @classmethod
    def _check_name(cls, v: str) -> str:
        return validate_package_name(v)

    @field_validator("version")
    @classmethod
    def _check_version(cls, v: str) -> str:
        return validate_semver(v)

    @field_validator("headers", mode="before")
    @classmethod
    def _check_credential_headers(cls, headers: Any, info: ValidationInfo) -> Any:
        if info.data.get("kind") != "connector" or info.data.get("transport") == "stdio" or not isinstance(headers, dict):
            return headers
        for name, value in headers.items():
            pattern = _CREDENTIAL_HEADERS.get(str(name).strip().lower())
            if pattern and not (isinstance(value, str) and pattern.fullmatch(value.strip(" \t"))):
                # FastAPI includes validation inputs in its response.
                error = PydanticCustomError(
                    "credential_reference", "Use a DSH credential reference ${credential:REF} in this header",
                )
                raise ValidationError.from_exception_data(
                    cls.__name__, [{"type": error, "loc": (str(name),), "input": "[redacted]"}],
                )
        return headers

    @model_validator(mode="after")
    def _check_kind_fields(self) -> DeclarativePackageRequest:
        if self.kind == "skill":
            if not (self.skill_markdown and self.skill_markdown.strip()):
                raise ValueError("skill_markdown is required when kind='skill'")
        elif self.kind == "assistant":
            if not (self.system_prompt and self.system_prompt.strip()):
                raise ValueError("system_prompt is required when kind='assistant'")
            connectors = (validate_package_name(name) for name in self.required_connectors)
            self.required_connectors = list(dict.fromkeys(connectors))
            dependencies: dict[str, str] = {}
            for name, selector in self.bundle_dependencies.items():
                name = validate_package_name(name)
                selector = selector.strip()
                # pnpm resolves ranges and tags against the registry selected at installation.
                if selector in {".", "..", "~"} or not re.fullmatch(r"[a-zA-Z0-9_.*+~^<>=| \t-]+", selector):
                    raise ValueError(f"Dependency {name!r} requires an npm registry version, range or tag")
                dependencies[name] = selector
            for name in self.required_connectors:
                dependencies.setdefault(name, "*")
            if self.name in dependencies:
                raise ValueError("An assistant cannot depend on its own package")
            self.bundle_dependencies = dependencies
        elif self.kind == "connector":
            if self.transport == "stdio":
                if not (self.command and self.command.strip()):
                    raise ValueError("command is required when kind='connector' and transport='stdio'")
            else:
                if not (self.url and self.url.strip()):
                    raise ValueError("url is required when kind='connector' and transport='streamable-http'")
        return self


class PackageUpdateRequest(BaseModel):
    """Mutable governance fields of a private package."""

    status: PackageStatus | None = None
    category: str | None = None
    labels: list[str] | None = None
    keywords: list[str] | None = None
    pinned_version: str | None = Field(default=None)
    title: str | dict[str, str] | None = None
    description: str | dict[str, str] | None = None


class MirrorPublicPackageRequest(BaseModel):
    """Request to import/mirror a public npm DSH bundle into the private registry."""

    name: str
    version: str | None = None
    registry: str | None = None
    category: str | None = None
    labels: list[str] = Field(default_factory=list)
    auto_publish: bool = False

    @field_validator("name")
    @classmethod
    def _check_name(cls, v: str) -> str:
        return validate_package_name(v)
