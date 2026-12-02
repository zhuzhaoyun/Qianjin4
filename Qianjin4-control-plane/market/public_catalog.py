# SPDX-License-Identifier: Apache-2.0
"""Public DSH package catalog synchronization, live npm search, and supply-chain verified mirroring."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import time
import urllib.parse
from typing import Any

import httpx

from .config import MarketSettings
from .scanner import PackageValidationError, extract_tarball_files
from .storage import MarketStore
from .synonyms import expand_query_synonyms, score_plugin_match


def resolve_tarball_url(tarball: str, registry: str) -> str:
    """Resolve relative `dist.tarball` paths returned by mirrors/proxies against the registry URL."""
    parsed = urllib.parse.urlparse(tarball)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return tarball
    base = registry.rstrip("/") + "/"
    return urllib.parse.urljoin(base, tarball)


def _encode_npm_package_for_url(name: str) -> str:
    if name.startswith("@") and "/" in name:
        scope, pkg = name[1:].split("/", 1)
        return f"@{urllib.parse.quote(scope, safe='')}%2F{urllib.parse.quote(pkg, safe='')}"
    return urllib.parse.quote(name, safe="")


class PublicCatalogService:
    """Syncs `dsh-plugin-catalog`, searches public packages with bilingual synonyms, and mirrors packages."""

    def __init__(
        self,
        settings: MarketSettings,
        store: MarketStore,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self.store = store
        self._external_client = http_client
        self._sync_lock = asyncio.Lock()
        self._memory_catalog: dict[str, Any] | None = None
        self._memory_meta: dict[str, Any] = {}
        cached_cat, cached_meta = self.store.load_cached_public_catalog()
        if cached_cat is not None:
            self._memory_catalog = cached_cat
            self._memory_meta = cached_meta

    def _client(self) -> tuple[httpx.AsyncClient, bool]:
        if self._external_client is not None:
            return self._external_client, False
        client = httpx.AsyncClient(
            timeout=httpx.Timeout(self.settings.http_timeout_seconds),
            follow_redirects=True,
            headers={"User-Agent": "Qianjin4-ControlPlane/0.1.0"},
        )
        return client, True

    def status(self) -> dict[str, Any]:
        plugins = self._memory_catalog.get("plugins", []) if isinstance(self._memory_catalog, dict) else []
        return {
            "enabled": self.settings.public_catalog_enabled,
            "cached": self._memory_catalog is not None,
            "version": self._memory_meta.get("version"),
            "source": self._memory_meta.get("source"),
            "synced_at": self._memory_meta.get("synced_at"),
            "plugin_count": len(plugins) if isinstance(plugins, list) else 0,
            "last_error": self._memory_meta.get("last_error"),
        }

    async def get_catalog(self, *, force_refresh: bool = False) -> dict[str, Any] | None:
        if not self.settings.public_catalog_enabled:
            return None
        now = int(time.time())
        synced_at = int(self._memory_meta.get("synced_at") or 0)
        if (
            not force_refresh
            and self._memory_catalog is not None
            and (now - synced_at) < self.settings.public_catalog_ttl_seconds
        ):
            return self._memory_catalog
        await self.sync_catalog(force=force_refresh)
        return self._memory_catalog

    async def sync_catalog(self, *, force: bool = False) -> dict[str, Any]:
        if not self.settings.public_catalog_enabled:
            return self.status()

        async with self._sync_lock:
            now = int(time.time())
            synced_at = int(self._memory_meta.get("synced_at") or 0)
            if (
                not force
                and self._memory_catalog is not None
                and (now - synced_at) < self.settings.public_catalog_ttl_seconds
            ):
                return self.status()

            client, owns_client = self._client()
            errors: list[str] = []
            try:
                # 1. Preferred: npmmirror / npmjs `dsh-plugin-catalog` tarball with version validator.
                pkg_encoded = _encode_npm_package_for_url(self.settings.public_catalog_package)
                for reg in self.settings.public_npm_registries:
                    meta_url = f"{reg.rstrip('/')}/{pkg_encoded}/latest"
                    try:
                        resp = await client.get(meta_url, headers={"Accept": "application/json"})
                        if resp.status_code != 200:
                            errors.append(f"{meta_url} -> HTTP {resp.status_code}")
                            continue
                        pack_ver = resp.json()
                        latest_ver = pack_ver.get("version") if isinstance(pack_ver, dict) else None
                        dist = pack_ver.get("dist") if isinstance(pack_ver, dict) else None
                        tarball_raw = dist.get("tarball") if isinstance(dist, dict) else None
                        if not isinstance(latest_ver, str) or not isinstance(tarball_raw, str):
                            errors.append(f"{meta_url} -> missing version or dist.tarball")
                            continue

                        if (
                            not force
                            and self._memory_catalog is not None
                            and self._memory_meta.get("version") == latest_ver
                        ):
                            self._memory_meta = {
                                **self._memory_meta,
                                "synced_at": int(time.time()),
                                "source": reg,
                                "last_error": None,
                            }
                            self.store.save_cached_public_catalog(self._memory_catalog, self._memory_meta)
                            return self.status()

                        tb_url = resolve_tarball_url(tarball_raw, reg)
                        tb_resp = await client.get(tb_url)
                        if tb_resp.status_code != 200:
                            errors.append(f"{tb_url} -> HTTP {tb_resp.status_code}")
                            continue

                        files = extract_tarball_files(tb_resp.content, max_bytes=self.settings.max_tarball_bytes)
                        idx_bytes = files.get("index.json")
                        if idx_bytes is None:
                            errors.append(f"{tb_url} -> missing index.json")
                            continue
                        idx_doc = json.loads(idx_bytes.decode("utf-8"))
                        if not isinstance(idx_doc, dict) or idx_doc.get("format") != 1 or not isinstance(idx_doc.get("plugins"), list):
                            errors.append(f"{tb_url} -> invalid format-1 index.json")
                            continue

                        meta = {
                            "version": latest_ver,
                            "source": reg,
                            "synced_at": int(time.time()),
                            "plugin_count": len(idx_doc["plugins"]),
                            "last_error": None,
                        }
                        self._memory_catalog = idx_doc
                        self._memory_meta = meta
                        self.store.save_cached_public_catalog(idx_doc, meta)
                        return self.status()
                    except Exception as exc:
                        errors.append(f"{reg}: {exc}")

                # 2. Fallback: direct CDN Format-1 JSON URLs (`cdn.jsdelivr.net/...`).
                for cdn_url in self.settings.public_catalog_cdn_urls:
                    try:
                        resp = await client.get(cdn_url, headers={"Accept": "application/json"})
                        if resp.status_code != 200:
                            errors.append(f"{cdn_url} -> HTTP {resp.status_code}")
                            continue
                        idx_doc = resp.json()
                        if not isinstance(idx_doc, dict) or idx_doc.get("format") != 1 or not isinstance(idx_doc.get("plugins"), list):
                            errors.append(f"{cdn_url} -> invalid format-1 index.json")
                            continue
                        meta = {
                            "version": self._memory_meta.get("version") or "cdn-latest",
                            "source": cdn_url,
                            "synced_at": int(time.time()),
                            "plugin_count": len(idx_doc["plugins"]),
                            "last_error": None,
                        }
                        self._memory_catalog = idx_doc
                        self._memory_meta = meta
                        self.store.save_cached_public_catalog(idx_doc, meta)
                        return self.status()
                    except Exception as exc:
                        errors.append(f"{cdn_url}: {exc}")

                self._memory_meta = {
                    **self._memory_meta,
                    "last_error": "; ".join(errors) if errors else "No public catalog sources configured",
                }
                return self.status()
            finally:
                if owns_client:
                    await client.aclose()

    async def _search_live_npm(self, query: str, size: int = 25) -> list[dict[str, Any]]:
        """Query public npm `/-/v1/search` for DSH plugins matching `query`."""
        q_clean = query.strip()
        search_term = f"{q_clean} keywords:dsh-plugin" if q_clean else "keywords:dsh-plugin"
        client, owns_client = self._client()
        try:
            for reg in self.settings.public_npm_registries:
                url = f"{reg.rstrip('/')}/-/v1/search"
                try:
                    resp = await client.get(
                        url,
                        params={"text": search_term, "size": min(50, max(1, size))},
                        headers={"Accept": "application/json"},
                    )
                    if resp.status_code != 200:
                        continue
                    data = resp.json()
                    objects = data.get("objects") if isinstance(data, dict) else None
                    if not isinstance(objects, list):
                        continue
                    results: list[dict[str, Any]] = []
                    for obj in objects:
                        pkg = obj.get("package") if isinstance(obj, dict) else None
                        if not isinstance(pkg, dict):
                            continue
                        name = pkg.get("name")
                        ver = pkg.get("version")
                        if not isinstance(name, str) or not isinstance(ver, str):
                            continue
                        desc = pkg.get("description") if isinstance(pkg.get("description"), str) else ""
                        publisher = pkg.get("publisher") if isinstance(pkg.get("publisher"), dict) else {}
                        author_obj = pkg.get("author") if isinstance(pkg.get("author"), dict) else {}
                        author = author_obj.get("name") or publisher.get("username") or "npm"
                        links = pkg.get("links") if isinstance(pkg.get("links"), dict) else {}
                        keywords = pkg.get("keywords") if isinstance(pkg.get("keywords"), list) else []
                        downloads_obj = obj.get("downloads") if isinstance(obj, dict) else {}
                        monthly = downloads_obj.get("monthly") if isinstance(downloads_obj, dict) else None
                        results.append(
                            {
                                "name": name,
                                "title": {"en": name, "zh": name},
                                "description": {"en": desc or name, "zh": desc or name},
                                "author": str(author),
                                "homepage": links.get("homepage") or links.get("npm"),
                                "repository": {"url": links["repository"]} if isinstance(links.get("repository"), str) else None,
                                "category": "tools",
                                "keywords": [str(k) for k in keywords if isinstance(k, str)],
                                "labels": ["public", "npm-live"],
                                "latest_version": ver,
                                "downloads": int(monthly) if isinstance(monthly, (int, float)) else None,
                                "source": "npm-live",
                            }
                        )
                    return results
                except Exception:
                    continue
            return []
        finally:
            if owns_client:
                await client.aclose()

    async def search_public(
        self,
        *,
        query: str = "",
        category: str | None = None,
        source: str = "all",
        sort: str = "relevance",
        offset: int = 0,
        limit: int = 20,
        refresh: bool = False,
    ) -> dict[str, Any]:
        """Search synced public catalog and/or live npm registry with bilingual synonym expansion."""
        offset = max(0, offset)
        limit = min(100, max(1, limit))
        q = query.strip()

        scored_entries: list[tuple[float, int, dict[str, Any]]] = []
        seen_names: set[str] = set()
        categories_map: dict[str, Any] = {}

        if source in {"all", "catalog"}:
            catalog = await self.get_catalog(force_refresh=refresh)
            if isinstance(catalog, dict):
                meta = catalog.get("metadata") if isinstance(catalog.get("metadata"), dict) else {}
                if isinstance(meta.get("categories"), dict):
                    categories_map = dict(meta["categories"])
                plugins = catalog.get("plugins") if isinstance(catalog.get("plugins"), list) else []
                for idx, item in enumerate(plugins):
                    if not isinstance(item, dict):
                        continue
                    name = item.get("name")
                    if not isinstance(name, str):
                        continue
                    pmeta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
                    pcat = pmeta.get("category") if isinstance(pmeta.get("category"), str) else None
                    if category and pcat != category:
                        continue
                    pkw = pmeta.get("keywords") if isinstance(pmeta.get("keywords"), list) else []
                    plabels = pmeta.get("labels") if isinstance(pmeta.get("labels"), list) else []
                    score = (
                        score_plugin_match(
                            q,
                            name=name,
                            title=item.get("title"),
                            description=item.get("description"),
                            keywords=pkw,
                            author=item.get("author"),
                            category=pcat,
                            labels=plabels,
                        )
                        if q
                        else 1.0
                    )
                    if score <= 0.0:
                        continue
                    versions = item.get("versions") if isinstance(item.get("versions"), list) else []
                    top_v = versions[0] if versions and isinstance(versions[0], dict) else {}
                    sort_vals = pmeta.get("sortKeys") if isinstance(pmeta.get("sortKeys"), dict) else {}
                    downloads = sort_vals.get("npm_weekly_downloads") or sort_vals.get("downloads")
                    pub_ts = int(top_v.get("publishTimestamp") or 0)

                    normalized_entry = {
                        "name": name,
                        "title": item.get("title") or {"en": name, "zh": name},
                        "description": item.get("description") or {"en": name, "zh": name},
                        "icon": item.get("icon"),
                        "author": item.get("author"),
                        "homepage": item.get("homepage"),
                        "repository": item.get("repository"),
                        "category": pcat,
                        "keywords": pkw,
                        "labels": list(dict.fromkeys(["public", *plabels])),
                        "latest_version": top_v.get("version"),
                        "publish_timestamp": pub_ts,
                        "engines": top_v.get("engines") or {},
                        "downloads": downloads,
                        "source": "catalog",
                    }
                    seen_names.add(name)
                    scored_entries.append((score, -idx, normalized_entry))

        if source == "npm" or (source == "all" and q and len(scored_entries) < limit):
            live_items = await self._search_live_npm(q, size=max(20, limit))
            for idx, live in enumerate(live_items):
                name = live["name"]
                if name in seen_names:
                    continue
                if category and live.get("category") != category:
                    continue
                score = (
                    score_plugin_match(
                        q,
                        name=name,
                        title=live.get("title"),
                        description=live.get("description"),
                        keywords=live.get("keywords") or [],
                        author=live.get("author"),
                        category=live.get("category"),
                    )
                    if q
                    else 0.5
                )
                if q and score <= 0.0:
                    score = 1.0  # Returned by npm search directly
                seen_names.add(name)
                scored_entries.append((score * 0.9, -100000 - idx, live))

        if sort == "published":
            scored_entries.sort(key=lambda t: (int(t[2].get("publish_timestamp") or 0), t[0], t[1]), reverse=True)
        elif sort == "downloads":
            scored_entries.sort(key=lambda t: (int(t[2].get("downloads") or -1), t[0], t[1]), reverse=True)
        elif q:
            scored_entries.sort(key=lambda t: (t[0], int(t[2].get("publish_timestamp") or 0), t[1]), reverse=True)
        else:
            scored_entries.sort(key=lambda t: t[1], reverse=True)

        total = len(scored_entries)
        page = [entry for _, _, entry in scored_entries[offset : offset + limit]]
        next_offset = offset + len(page) if (offset + len(page)) < total else None

        return {
            "query": q,
            "expanded_synonyms": expand_query_synonyms(q) if q else [],
            "total": total,
            "offset": offset,
            "limit": limit,
            "next_offset": next_offset,
            "categories": categories_map,
            "catalog_status": self.status(),
            "entries": page,
        }

    async def fetch_public_tarball(
        self,
        name: str,
        *,
        version: str | None = None,
        registry: str | None = None,
    ) -> tuple[bytes, str, str]:
        """Download a public npm package version tarball and verify its declared shasum/integrity."""
        registries = [registry.rstrip("/")] if registry and registry.strip() else list(self.settings.public_npm_registries)
        encoded = _encode_npm_package_for_url(name)
        ver_segment = urllib.parse.quote(version.strip(), safe="") if version and version.strip() else "latest"

        client, owns_client = self._client()
        errors: list[str] = []
        try:
            for reg in registries:
                meta_url = f"{reg}/{encoded}/{ver_segment}"
                try:
                    resp = await client.get(meta_url, headers={"Accept": "application/json"})
                    if resp.status_code != 200:
                        errors.append(f"{meta_url} -> HTTP {resp.status_code}")
                        continue
                    manifest = resp.json()
                    resolved_version = manifest.get("version") if isinstance(manifest, dict) else None
                    dist = manifest.get("dist") if isinstance(manifest, dict) else None
                    tarball_raw = dist.get("tarball") if isinstance(dist, dict) else None
                    if not isinstance(resolved_version, str) or not isinstance(tarball_raw, str):
                        errors.append(f"{meta_url} -> missing version or dist.tarball")
                        continue

                    tb_url = resolve_tarball_url(tarball_raw, reg)
                    tb_resp = await client.get(tb_url)
                    if tb_resp.status_code != 200:
                        errors.append(f"{tb_url} -> HTTP {tb_resp.status_code}")
                        continue
                    tb_bytes = tb_resp.content
                    if len(tb_bytes) > self.settings.max_tarball_bytes:
                        raise PackageValidationError("Downloaded public tarball exceeds size limit")

                    # Verify supply-chain integrity hash (`dist.integrity` sha512 or `dist.shasum` sha1).
                    expected_shasum = dist.get("shasum") if isinstance(dist, dict) else None
                    if isinstance(expected_shasum, str) and expected_shasum.strip():
                        actual_sha1 = hashlib.sha1(tb_bytes).hexdigest()
                        if actual_sha1.lower() != expected_shasum.strip().lower():
                            raise PackageValidationError(
                                f"Tarball SHA-1 mismatch for {name}@{resolved_version}: expected {expected_shasum}, got {actual_sha1}"
                            )
                    expected_integrity = dist.get("integrity") if isinstance(dist, dict) else None
                    if isinstance(expected_integrity, str) and expected_integrity.startswith("sha512-"):
                        actual_sri = "sha512-" + base64.b64encode(hashlib.sha512(tb_bytes).digest()).decode("ascii")
                        if actual_sri != expected_integrity.strip():
                            raise PackageValidationError(
                                f"Tarball SHA-512 integrity mismatch for {name}@{resolved_version}"
                            )

                    return tb_bytes, resolved_version, tb_url
                except PackageValidationError:
                    raise
                except Exception as exc:
                    errors.append(f"{reg}: {exc}")

            raise PackageValidationError(
                f"Could not fetch public package {name}@{version or 'latest'}: {'; '.join(errors)}"
            )
        finally:
            if owns_client:
                await client.aclose()
