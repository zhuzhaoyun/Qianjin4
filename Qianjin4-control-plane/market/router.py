# SPDX-License-Identifier: Apache-2.0
"""FastAPI router for the Qianjin4 Enterprise Capability Market & Private NPM Registry."""

from __future__ import annotations

import base64
import datetime as dt
import hmac
import mimetypes
import urllib.parse
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import HTMLResponse

from .builder import build_declarative_bundle_tarball
from .config import MarketSettings
from .index_builder import (
    DEFAULT_CATEGORIES,
    build_dsh_market_catalog_json,
    build_format1_index,
)
from .models import (
    DeclarativePackageRequest,
    MirrorPublicPackageRequest,
    PackageStatus,
    PackageUpdateRequest,
    StoredPackageRecord,
    StoredVersionRecord,
    semver_sort_key,
    validate_package_name,
)
from .public_catalog import PublicCatalogService
from .scanner import ICON_MEDIA_TYPES, PackageValidationError
from .storage import MarketStore, project_path_to_package_name
from .synonyms import expand_query_synonyms, score_plugin_match
from .ui import MARKET_CONSOLE_HTML


def _iso_utc(timestamp: int) -> str:
    return dt.datetime.fromtimestamp(max(0, timestamp), dt.UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _resolve_base_url(request: Request, settings: MarketSettings) -> str:
    if settings.public_base_url:
        return settings.public_base_url
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    return f"{proto}://{host}".rstrip("/")


def _bundle_requirements(version: StoredVersionRecord) -> dict[str, Any]:
    manifest = version.manifest
    enterprise = manifest.get("qianjin4")
    enterprise = enterprise if isinstance(enterprise, dict) else {}
    connectors = enterprise.get("requiredConnectors", [])
    dependencies = enterprise.get("bundleDependencies", {})
    if "bundleDependencies" not in enterprise and enterprise.get("kind") == "assistant":
        dependencies = manifest.get("dependencies", {})
    return {
        "required_connectors": [c for c in connectors if isinstance(c, str)] if isinstance(connectors, list) else [],
        "bundle_dependencies": {k: v for k, v in dependencies.items() if isinstance(v, str)}
        if isinstance(dependencies, dict) else {},
    }


def _serialize_package_summary(pkg: StoredPackageRecord, base_url: str) -> dict[str, Any]:
    versions_sorted = sorted(
        pkg.versions.values(),
        key=lambda v: semver_sort_key(v.version),
        reverse=True,
    )
    top = pkg.display_version
    effective_ver = top.version
    return {
        "name": pkg.name,
        "title": pkg.title,
        "description": pkg.description,
        "author": pkg.author,
        "license": pkg.license,
        "homepage": pkg.homepage,
        "repository_url": pkg.repository_url,
        "category": pkg.category,
        "keywords": pkg.keywords,
        "labels": pkg.labels,
        "status": pkg.status,
        "origin": pkg.origin,
        "declarative_kind": pkg.declarative_kind,
        "pinned_version": pkg.pinned_version,
        "latest_version": effective_ver,
        "version_count": len(versions_sorted),
        "versions": [
            {
                "version": v.version,
                "status": v.status,
                "title": v.listing.title,
                "description": v.listing.description,
                "category": v.listing.category,
                "labels": v.listing.labels,
                **_bundle_requirements(v),
                "publish_timestamp": v.publish_timestamp,
                "tarball_bytes": v.tarball_bytes,
                "shasum": v.shasum,
                "integrity": v.integrity,
                "engines_dsh": v.engines_dsh,
                "license": v.license,
                "mirrored_from": v.mirrored_from,
                "scan": v.scan.model_dump(mode="json"),
            }
            for v in versions_sorted
        ],
        "capabilities": top.scan.capabilities,
        **_bundle_requirements(top),
        "has_build_scripts": top.scan.has_build_scripts,
        "downloads": pkg.downloads,
        "created_at": pkg.created_at,
        "updated_at": pkg.updated_at,
        "install": {
            "spec": f"{pkg.name}@{effective_ver}",
            "registry": f"{base_url.rstrip('/')}/registry/",
        },
    }


def _parse_registry_path(raw_rest: str) -> tuple[str, str | None, str | None]:
    """
    Parse `/registry/{rest}` into `(kind, package_name, version_or_tarball)`.
    `kind` is one of `'ping'`, `'tarball'`, `'version'`, `'packument'`, or `'invalid'`.
    """
    unquoted = urllib.parse.unquote(raw_rest).strip("/")
    if unquoted == "-/ping":
        return "ping", None, None
    if "/-/" in unquoted:
        pkg_part, tb_part = unquoted.split("/-/", 1)
        if not pkg_part or not tb_part or "/" in tb_part:
            return "invalid", None, None
        return "tarball", pkg_part, tb_part

    parts = [p for p in unquoted.split("/") if p]
    if not parts:
        return "invalid", None, None
    if parts[0].startswith("@"):
        if len(parts) == 2:
            return "packument", f"{parts[0]}/{parts[1]}", None
        if len(parts) == 3:
            return "version", f"{parts[0]}/{parts[1]}", parts[2]
        return "invalid", None, None
    if len(parts) == 1:
        return "packument", parts[0], None
    if len(parts) == 2:
        return "version", parts[0], parts[1]
    return "invalid", None, None


def _build_packument(pkg: StoredPackageRecord, base_url: str) -> dict[str, Any]:
    root = base_url.rstrip("/")
    if pkg.pinned_version and pkg.pinned_version in pkg.versions:
        visible_versions = [pkg.versions[pkg.pinned_version]]
    else:
        visible_versions = sorted(
            pkg.versions.values(),
            key=lambda v: semver_sort_key(v.version),
        )
    latest_ver = visible_versions[-1].version

    versions_dict: dict[str, Any] = {}
    time_dict: dict[str, str] = {
        "created": _iso_utc(pkg.created_at),
        "modified": _iso_utc(pkg.updated_at),
    }
    for ver in visible_versions:
        time_dict[ver.version] = _iso_utc(ver.publish_timestamp)
        manifest_copy = dict(ver.manifest)
        manifest_copy["_id"] = f"{pkg.name}@{ver.version}"
        manifest_copy["name"] = pkg.name
        manifest_copy["version"] = ver.version
        manifest_copy["dist"] = {
            "shasum": ver.shasum,
            "integrity": ver.integrity,
            "tarball": f"{root}/registry/{pkg.name}/-/{ver.tarball_filename}",
        }
        versions_dict[ver.version] = manifest_copy

    return {
        "_id": pkg.name,
        "name": pkg.name,
        "description": pkg.description.get("zh") or pkg.description.get("en") or pkg.name,
        "dist-tags": {"latest": latest_ver},
        "versions": versions_dict,
        "time": time_dict,
        "readme": visible_versions[-1].readme_markdown,
    }


def create_market_router(
    settings: MarketSettings,
    store: MarketStore,
    public_service: PublicCatalogService,
) -> APIRouter:
    router = APIRouter()

    def matches_token(request: Request, expected: str | None) -> bool:
        scheme, _, supplied = request.headers.get("authorization", "").partition(" ")
        return bool(
            expected and scheme.lower() == "bearer"
            and hmac.compare_digest(supplied.strip().encode(), expected.encode())
        )

    def can_review(request: Request) -> bool:
        return matches_token(request, settings.admin_token)

    def can_submit(request: Request) -> bool:
        return not settings.submit_token or can_review(request) or matches_token(request, settings.submit_token)

    def deny(request: Request) -> None:
        if not request.headers.get("authorization"):
            raise HTTPException(status_code=401, detail="Missing Bearer authorization token")
        raise HTTPException(status_code=403, detail="Token does not grant this permission")

    def require_admin(request: Request) -> None:
        if not settings.admin_token:
            raise HTTPException(status_code=503, detail="Market review requires QIANJIN4_MARKET_ADMIN_TOKEN")
        if not can_review(request):
            deny(request)

    def require_submitter(request: Request) -> None:
        if not can_submit(request):
            deny(request)

    def private_response(response: Response) -> None:
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Vary"] = "Authorization"

    def submission_receipt(request: Request, rec: StoredPackageRecord, ver: StoredVersionRecord) -> dict[str, Any]:
        if not can_review(request):
            rec = rec.with_versions({
                key: release for key, release in rec.versions.items()
                if key == ver.version or release.status == "published"
            })
        return {
            "package": _serialize_package_summary(rec, _resolve_base_url(request, settings)),
            "version": ver.model_dump(mode="json", exclude={"manifest", "listing", "asset_revision", "previously_published"}),
        }

    @router.get("/api/v1/market/access", dependencies=[Depends(private_response)])
    async def market_access(request: Request) -> dict[str, bool]:
        return {"can_submit": can_submit(request), "can_review": can_review(request)}

    # ── 1. Web Console & Indexes ─────────────────────────────────────────────

    @router.get("/market/console", response_class=HTMLResponse)
    async def market_console() -> HTMLResponse:
        return HTMLResponse(content=MARKET_CONSOLE_HTML)

    @router.get("/market/private/index.json")
    async def market_private_index(request: Request) -> dict[str, Any]:
        base_url = _resolve_base_url(request, settings)
        private_pkgs = store.list_packages(published_only=True)
        return build_format1_index(
            base_url=base_url,
            title={"en": "Qianjin4 Private Market", "zh": "Qianjin4 企业私有能力库"},
            description={
                "en": "Enterprise-approved assistants, skills, and connectors",
                "zh": "企业内部审核上架的专家助手、技能包与连接器",
            },
            private_packages=private_pkgs,
            public_index=None,
        )

    @router.get("/market/public/index.json")
    async def market_public_index(
        request: Request,
        refresh: bool = Query(default=False),
    ) -> dict[str, Any]:
        if refresh:
            require_admin(request)
        base_url = _resolve_base_url(request, settings)
        pub_catalog = await public_service.get_catalog(force_refresh=refresh)
        return build_format1_index(
            base_url=base_url,
            title={"en": "DSH Public Community Catalog", "zh": "DSH 社区公共能力目录"},
            description={
                "en": "Mirrored public DSH community bundles",
                "zh": "经企业服务端镜像加速的 DSH 社区公共插件目录",
            },
            private_packages=[],
            public_index=pub_catalog,
        )

    @router.get("/market/index.json")
    async def market_merged_index(
        request: Request,
        include_public: bool | None = Query(default=None),
    ) -> dict[str, Any]:
        base_url = _resolve_base_url(request, settings)
        private_pkgs = store.list_packages(published_only=True)
        with_public = settings.merged_index_include_public if include_public is None else include_public
        pub_catalog = (await public_service.get_catalog(force_refresh=False)) if with_public else None
        return build_format1_index(
            base_url=base_url,
            title={"en": "Qianjin4 Capability Market", "zh": "Qianjin4 企业能力市场"},
            description={
                "en": "Unified enterprise private capabilities and curated community plugins",
                "zh": "统一聚合企业私有专家助手、技能包、连接器与社区公共插件（私有包优先）",
            },
            private_packages=private_pkgs,
            public_index=pub_catalog,
        )

    @router.get("/market/plugins.json")
    async def market_dshmarket_catalog(request: Request) -> dict[str, Any]:
        base_url = _resolve_base_url(request, settings)
        private_pkgs = store.list_packages(published_only=True)
        return build_dsh_market_catalog_json(base_url=base_url, private_packages=private_pkgs)

    @router.get("/market/icons/{pkg_key}/{icon_filename}")
    async def market_icon(pkg_key: str, icon_filename: str) -> Response:
        data = store.read_icon(pkg_key, icon_filename)
        if data is None:
            raise HTTPException(status_code=404, detail="Icon not found")
        ext = "." + icon_filename.rsplit(".", 1)[-1].lower() if "." in icon_filename else ""
        media = ICON_MEDIA_TYPES.get(ext, "application/octet-stream")
        return Response(
            content=data,
            media_type=media,
            headers={
                "Content-Security-Policy": "sandbox",
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "public, max-age=3600",
            },
        )

    # ── 2. GitLab-Compatible Single-File API for DSH `PluginMarket.readEntryDetail` ──

    @router.get("/api/v4/projects/{rest:path}")
    async def gitlab_compatible_detail_file(
        rest: str,
        ref: str | None = Query(default=None),
    ) -> Response:
        unquoted = urllib.parse.unquote(rest).strip("/")
        marker = "/repository/files/"
        if marker not in unquoted or not unquoted.endswith("/raw"):
            raise HTTPException(status_code=404, detail="Not found")
        project_part, tail = unquoted.split(marker, 1)
        file_rel = tail[: -len("/raw")].strip("/")
        pkg_name = project_path_to_package_name(project_part)
        if not pkg_name or not file_rel:
            raise HTTPException(status_code=404, detail="Not found")
        ver_hint = None if ref in {None, "", "HEAD", "main", "master"} else ref
        content = store.read_detail_file(pkg_name, file_rel, version=ver_hint)
        if content is None:
            raise HTTPException(status_code=404, detail="File not found")

        guessed, _ = mimetypes.guess_type(file_rel)
        if file_rel.lower().endswith((".md", ".markdown")):
            media_type = "text/markdown; charset=utf-8"
        else:
            media_type = guessed or "application/octet-stream"
        return Response(
            content=content,
            media_type=media_type,
            headers={
                "Content-Security-Policy": "sandbox",
                "X-Content-Type-Options": "nosniff",
            },
        )

    # ── 3. Built-in NPM-Compatible Private Registry (`/registry/...`) ────────

    @router.get("/registry/{rest:path}")
    async def npm_registry_get(rest: str, request: Request) -> Response:
        kind, pkg_name, extra = _parse_registry_path(rest)
        if kind == "ping":
            return Response(content=b"{}", media_type="application/json")
        if kind == "invalid" or pkg_name is None:
            raise HTTPException(status_code=404, detail="Not found")

        if kind == "tarball":
            assert extra is not None
            tb_bytes = store.read_tarball(pkg_name, extra, record_download=True)
            if tb_bytes is None:
                raise HTTPException(status_code=404, detail="Tarball not found")
            return Response(content=tb_bytes, media_type="application/octet-stream")

        pkg = store.get_package(pkg_name, published_only=True)
        if pkg is None:
            raise HTTPException(status_code=404, detail="Package not found")
        packument = _build_packument(pkg, _resolve_base_url(request, settings))
        if kind == "packument":
            return Response(
                content=(__import__("json").dumps(packument, ensure_ascii=False)).encode("utf-8"),
                media_type="application/json",
            )

        # `kind == "version"` (exact version or dist-tag like `latest`)
        assert extra is not None
        resolved_ver = packument["dist-tags"].get(extra, extra)
        ver_manifest = packument["versions"].get(resolved_ver)
        if ver_manifest is None:
            raise HTTPException(status_code=404, detail=f"Version {extra} not found")
        return Response(
            content=(__import__("json").dumps(ver_manifest, ensure_ascii=False)).encode("utf-8"),
            media_type="application/json",
        )

    @router.put("/registry/{rest:path}", status_code=201, dependencies=[Depends(require_submitter)])
    async def npm_registry_publish(rest: str, request: Request) -> dict[str, Any]:
        kind, pkg_name, _ = _parse_registry_path(rest)
        if kind != "packument" or pkg_name is None:
            raise HTTPException(status_code=400, detail="Invalid npm publish target")
        try:
            validate_package_name(pkg_name)
            body = await request.json()
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid npm publish payload: {exc}") from exc

        if not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="Publish body must be a JSON object")
        attachments = body.get("_attachments")
        if not isinstance(attachments, dict) or not attachments:
            raise HTTPException(status_code=400, detail="Missing _attachments in npm publish body")

        first_att = next(iter(attachments.values()))
        b64_data = first_att.get("data") if isinstance(first_att, dict) else None
        if not isinstance(b64_data, str) or not b64_data:
            raise HTTPException(status_code=400, detail="Missing base64 attachment data")

        try:
            tarball_bytes = base64.b64decode(b64_data, validate=True)
            rec, ver = store.publish_tarball(tarball_bytes, status="pending", origin="private", expected_name=pkg_name)
        except (ValueError, PackageValidationError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        return {"ok": True, "id": rec.name, "version": ver.version, "status": ver.status}

    # ── 4. Private Package Management REST API (`/api/v1/market/...`) ────────

    @router.get("/api/v1/market/summary", dependencies=[Depends(private_response)])
    async def market_summary(request: Request) -> dict[str, Any]:
        all_priv = store.list_packages(published_only=not can_review(request))
        return {
            "private": {
                "total": len(all_priv),
                **{status: sum(any(v.status == status for v in p.versions.values()) for p in all_priv)
                   for status in ("published", "pending", "disabled")},
            },
            "public": public_service.status(),
            "categories": DEFAULT_CATEGORIES,
        }

    @router.get("/api/v1/market/packages", dependencies=[Depends(private_response)])
    async def list_private_packages(
        request: Request,
        q: str = Query(default=""),
        status: PackageStatus | None = Query(default=None),
        category: str | None = Query(default=None),
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=50, ge=1, le=200),
    ) -> dict[str, Any]:
        base_url = _resolve_base_url(request, settings)
        review = can_review(request)
        candidates = store.list_packages(status=status, category=category, published_only=not review)
        query = q.strip()
        scored: list[tuple[float, StoredPackageRecord]] = []
        for pkg in candidates:
            if not query:
                scored.append((1.0, pkg))
                continue
            sc = max(
                score_plugin_match(
                    query, name=pkg.name, title=listing.title, description=listing.description,
                    keywords=listing.keywords, author=listing.author, category=listing.category, labels=listing.labels,
                )
                for listing in pkg.matching_listings(status, category, include_versions=review)
            )
            if sc > 0.0:
                scored.append((sc, pkg))

        if query:
            scored.sort(key=lambda item: (item[0], item[1].updated_at), reverse=True)
        total = len(scored)
        page = [_serialize_package_summary(pkg, base_url) for _, pkg in scored[offset : offset + limit]]
        return {
            "query": query,
            "expanded_synonyms": expand_query_synonyms(query) if query else [],
            "total": total,
            "offset": offset,
            "limit": limit,
            "entries": page,
        }

    @router.post("/api/v1/market/packages/upload", status_code=201, dependencies=[Depends(require_submitter)])
    async def upload_private_package(
        request: Request,
        file: UploadFile = File(...),
        category: str | None = Form(default=None),
        labels: str | None = Form(default=None),
        auto_publish: bool = Form(default=False),
        allow_overwrite: bool = Form(default=False),
    ) -> dict[str, Any]:
        if auto_publish or allow_overwrite:
            require_admin(request)
        tarball_bytes = await file.read(settings.max_tarball_bytes + 1)
        if len(tarball_bytes) > settings.max_tarball_bytes:
            raise HTTPException(status_code=413, detail="Tarball exceeds maximum allowed size")
        label_list = [lbl.strip() for lbl in labels.split(",") if lbl.strip()] if labels else None
        try:
            rec, ver = store.publish_tarball(
                tarball_bytes,
                category=category.strip() if category and category.strip() else None,
                labels=label_list,
                status="published" if auto_publish else "pending",
                origin="private",
                allow_overwrite=allow_overwrite,
            )
        except PackageValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return submission_receipt(request, rec, ver)

    @router.post("/api/v1/market/packages/declarative", status_code=201, dependencies=[Depends(require_submitter)])
    async def create_declarative_package(
        payload: DeclarativePackageRequest,
        request: Request,
    ) -> dict[str, Any]:
        if payload.auto_publish:
            require_admin(request)
        try:
            tarball_bytes = build_declarative_bundle_tarball(payload)
            rec, ver = store.publish_tarball(
                tarball_bytes,
                category=payload.category or payload.kind,
                labels=payload.labels or None,
                status="published" if payload.auto_publish else "pending",
                origin="declarative",
                declarative_kind=payload.kind,
            )
        except PackageValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return submission_receipt(request, rec, ver)

    @router.get("/api/v1/market/package/{pkg_name:path}", dependencies=[Depends(private_response)])
    async def get_private_package_detail(
        pkg_name: str, request: Request, version: str | None = Query(default=None)
    ) -> dict[str, Any]:
        base_url = _resolve_base_url(request, settings)
        decoded = urllib.parse.unquote(pkg_name).strip("/")
        rec = store.get_package(decoded, published_only=not can_review(request))
        if rec is None or (version and version not in rec.versions):
            raise HTTPException(status_code=404, detail="Package or version not found")
        summary = _serialize_package_summary(rec, base_url)
        selected = rec.versions[version] if version else rec.display_version
        summary["detail_version"] = selected.version
        summary["readme_markdown"] = selected.readme_markdown
        return summary

    @router.patch("/api/v1/market/package/{pkg_name:path}", dependencies=[Depends(require_admin)])
    async def update_private_package(
        pkg_name: str,
        patch: PackageUpdateRequest,
        request: Request,
        version: str | None = Query(default=None),
    ) -> dict[str, Any]:
        base_url = _resolve_base_url(request, settings)
        decoded = urllib.parse.unquote(pkg_name).strip("/")
        try:
            updated = store.update_package(decoded, patch, version=version)
        except (ValueError, PackageValidationError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if updated is None:
            raise HTTPException(status_code=404, detail=f"Package {decoded!r} not found")
        return _serialize_package_summary(updated, base_url)

    @router.delete("/api/v1/market/package/{pkg_name:path}", dependencies=[Depends(require_admin)])
    async def delete_private_package(
        pkg_name: str,
        version: str | None = Query(default=None),
    ) -> dict[str, Any]:
        decoded = urllib.parse.unquote(pkg_name).strip("/")
        removed = store.delete_package(decoded, version=version)
        if not removed:
            raise HTTPException(status_code=404, detail="Package or version not found")
        return {"deleted": True, "name": decoded, "version": version}

    # ── 5. Public Package Discovery, Sync & Mirroring (`/api/v1/market/public/...`) ──

    @router.get("/api/v1/market/public/status")
    async def get_public_status() -> dict[str, Any]:
        return public_service.status()

    @router.post("/api/v1/market/public/sync", dependencies=[Depends(require_admin)])
    async def trigger_public_sync() -> dict[str, Any]:
        return await public_service.sync_catalog(force=True)

    @router.get("/api/v1/market/public/search")
    async def search_public_packages(
        request: Request,
        q: str = Query(default=""),
        category: str | None = Query(default=None),
        source: str = Query(default="all", pattern="^(all|catalog|npm)$"),
        sort: str = Query(default="relevance", pattern="^(relevance|published|downloads)$"),
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=20, ge=1, le=100),
        refresh: bool = Query(default=False),
    ) -> dict[str, Any]:
        if refresh:
            require_admin(request)
        return await public_service.search_public(
            query=q,
            category=category,
            source=source,
            sort=sort,
            offset=offset,
            limit=limit,
            refresh=refresh,
        )

    @router.post("/api/v1/market/public/mirror", status_code=201, dependencies=[Depends(require_admin)])
    async def mirror_public_package(
        payload: MirrorPublicPackageRequest,
        request: Request,
    ) -> dict[str, Any]:
        try:
            tb_bytes, _, tb_url = await public_service.fetch_public_tarball(
                payload.name,
                version=payload.version,
                registry=payload.registry,
            )
            rec, ver = store.publish_tarball(
                tb_bytes,
                category=payload.category,
                labels=payload.labels or None,
                status="published" if payload.auto_publish else "pending",
                origin="mirrored",
                mirrored_from=tb_url,
                allow_overwrite=True,
                expected_name=payload.name,
            )
        except PackageValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {**submission_receipt(request, rec, ver), "mirrored_from": tb_url}

    # ── 6. Unified Search Across Private + Public (`/api/v1/market/search`) ──

    @router.get("/api/v1/market/search")
    async def unified_market_search(
        request: Request,
        q: str = Query(default=""),
        scope: str = Query(default="all", pattern="^(all|private|public)$"),
        category: str | None = Query(default=None),
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=20, ge=1, le=100),
    ) -> dict[str, Any]:
        base_url = _resolve_base_url(request, settings)
        query = q.strip()
        combined: list[dict[str, Any]] = []
        seen_names: set[str] = set()

        if scope in {"all", "private"}:
            priv_candidates = store.list_packages(published_only=True, category=category)
            priv_scored: list[tuple[float, StoredPackageRecord]] = []
            for pkg in priv_candidates:
                sc = (
                    score_plugin_match(
                        query,
                        name=pkg.name,
                        title=pkg.title,
                        description=pkg.description,
                        keywords=pkg.keywords,
                        author=pkg.author,
                        category=pkg.category,
                        labels=pkg.labels,
                    )
                    if query
                    else 1.0
                )
                if sc > 0.0:
                    priv_scored.append((sc, pkg))
            priv_scored.sort(key=lambda item: (item[0], item[1].updated_at), reverse=True)
            for _, pkg in priv_scored:
                seen_names.add(pkg.name)
                entry = _serialize_package_summary(pkg, base_url)
                entry["scope"] = "private"
                combined.append(entry)

        if scope in {"all", "public"}:
            pub_res = await public_service.search_public(
                query=query,
                category=category,
                source="all",
                sort="relevance",
                offset=0,
                limit=offset + limit,
            )
            for pub_entry in pub_res["entries"]:
                if pub_entry["name"] in seen_names:
                    continue
                pub_copy = dict(pub_entry)
                pub_copy["scope"] = "public"
                ver = pub_copy.get("latest_version")
                pub_copy["install"] = {
                    "spec": f"{pub_copy['name']}@{ver}" if ver else pub_copy["name"],
                }
                combined.append(pub_copy)

        total = len(combined)
        page = combined[offset : offset + limit]
        return {
            "query": query,
            "scope": scope,
            "expanded_synonyms": expand_query_synonyms(query) if query else [],
            "total": total,
            "offset": offset,
            "limit": limit,
            "entries": page,
        }

    return router
