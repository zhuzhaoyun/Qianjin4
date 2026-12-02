# SPDX-License-Identifier: Apache-2.0
"""Builders for DSH Format-1 Market Indexes (`index.json`) and dsh-market Enterprise Catalogs (`plugins.json`)."""

from __future__ import annotations

import datetime as dt
from typing import Any

from .models import StoredPackageRecord, normalize_localized_text, semver_sort_key
from .storage import package_storage_key, package_to_project_path

DEFAULT_CATEGORIES: dict[str, dict[str, dict[str, str]]] = {
    "assistant": {"title": {"en": "Expert Assistants", "zh": "专家助手"}},
    "skill": {"title": {"en": "Skills", "zh": "技能包"}},
    "connector": {"title": {"en": "Plugins & Connectors", "zh": "插件与连接器"}},
    "tools": {"title": {"en": "Tools & Capabilities", "zh": "工具与能力"}},
    "workflow": {"title": {"en": "Workflow & Automation", "zh": "工作流与自动化"}},
    "docs": {"title": {"en": "Docs & Office", "zh": "文档与办公"}},
    "ui": {"title": {"en": "UI Enhancements", "zh": "界面增强"}},
    "theme": {"title": {"en": "Themes & Appearance", "zh": "主题与外观"}},
    "model": {"title": {"en": "Models & Providers", "zh": "模型与网关"}},
    "memory": {"title": {"en": "Memory & Knowledge", "zh": "记忆与知识库"}},
    "browser": {"title": {"en": "Browser & Web", "zh": "浏览器与网页"}},
    "notify": {"title": {"en": "Notifications & IM", "zh": "消息与协作集成"}},
    "git": {"title": {"en": "Git & Code Review", "zh": "Git 与代码评审"}},
    "dev": {"title": {"en": "Development & Runtime", "zh": "开发与运行时"}},
    "security": {"title": {"en": "Security & Permissions", "zh": "安全与权限"}},
    "market": {"title": {"en": "Plugin Markets & Managers", "zh": "市场与插件管理"}},
}

DEFAULT_LABELS: dict[str, dict[str, dict[str, str]]] = {
    "private": {"title": {"en": "Enterprise Private", "zh": "企业私有"}},
    "mirrored": {"title": {"en": "Enterprise Mirrored", "zh": "企业镜像"}},
    "public": {"title": {"en": "Public Community", "zh": "社区公共"}},
    "pinned": {"title": {"en": "Pinned Version", "zh": "组织锁定版本"}},
    "cap-preset": {"title": {"en": "Agent Preset", "zh": "含专家预设"}},
    "cap-skill": {"title": {"en": "Skill", "zh": "含技能"}},
    "cap-mcp": {"title": {"en": "MCP Connector", "zh": "含 MCP 连接器"}},
    "cap-fs": {"title": {"en": "Filesystem", "zh": "文件读写"}},
    "cap-shell": {"title": {"en": "Shell Execution", "zh": "命令执行"}},
    "cap-network": {"title": {"en": "Network Access", "zh": "联网访问"}},
    "cap-build-script": {"title": {"en": "Build Scripts", "zh": "含构建脚本"}},
}

CAPABILITY_TO_LABEL = {
    "preset": "cap-preset",
    "skill": "cap-skill",
    "mcp": "cap-mcp",
    "fs": "cap-fs",
    "shell": "cap-shell",
    "network": "cap-network",
    "build-script": "cap-build-script",
}


def private_package_to_format1_entry(pkg: StoredPackageRecord, base_url: str) -> dict[str, Any] | None:
    """Project one published `StoredPackageRecord` into a DSH Format-1 `MarketPlugin` object."""
    if pkg.status != "published" or not pkg.versions:
        return None

    root = base_url.rstrip("/")
    registry_url = f"{root}/registry/"

    if pkg.pinned_version and pkg.pinned_version in pkg.versions:
        selected_versions = [pkg.versions[pkg.pinned_version]]
    else:
        selected_versions = sorted(
            pkg.versions.values(),
            key=lambda v: semver_sort_key(v.version),
            reverse=True,
        )

    top_ver = selected_versions[0]
    versions_json: list[dict[str, Any]] = []
    for ver in selected_versions:
        ver_entry: dict[str, Any] = {
            "version": ver.version,
            "publishTimestamp": max(0, int(ver.publish_timestamp)),
            "source": {
                "type": "npm",
                "registry": registry_url,
            },
        }
        if ver.engines_dsh and ver.engines_dsh != "*" and not ver.engines_dsh.startswith("workspace:"):
            ver_entry["engines"] = {"dsh": ver.engines_dsh}
        else:
            ver_entry["engines"] = {}
        versions_json.append(ver_entry)

    # Resolve icon: inline data URL preferred, otherwise absolute URL on the same index origin.
    icon_url: str | None = top_ver.icon_data_url
    if not icon_url and top_ver.icon_filename:
        pkg_key = package_storage_key(pkg.name)
        icon_url = f"{root}/market/icons/{pkg_key}/{top_ver.icon_filename}"

    # Build deduplicated labels: origin badge + capability scan badges + user labels.
    labels: list[str] = ["mirrored" if pkg.origin == "mirrored" else "private"]
    if pkg.pinned_version and pkg.pinned_version in pkg.versions:
        labels.append("pinned")
    for cap in top_ver.scan.capabilities:
        mapped = CAPABILITY_TO_LABEL.get(cap)
        if mapped:
            labels.append(mapped)
    for custom_label in pkg.labels:
        if custom_label and custom_label != "public":
            labels.append(custom_label)
    dedup_labels = list(dict.fromkeys(labels))

    entry: dict[str, Any] = {
        "name": pkg.name,
        "title": normalize_localized_text(pkg.title, pkg.name),
        "description": normalize_localized_text(pkg.description, pkg.name),
        "author": pkg.author or "Qianjin4 Enterprise",
        "repository": {
            "url": f"{root}/{package_to_project_path(pkg.name)}",
        },
        "metadata": {
            "category": pkg.category or "tools",
            "keywords": list(pkg.keywords),
            "labels": dedup_labels,
            "sortKeys": {"downloads": int(pkg.downloads)},
        },
        "versions": versions_json,
    }
    if icon_url:
        entry["icon"] = icon_url
    if pkg.homepage and pkg.homepage.startswith(("https://", "http://")):
        entry["homepage"] = pkg.homepage
    return entry


def build_format1_index(
    *,
    base_url: str,
    title: dict[str, str],
    description: dict[str, str],
    private_packages: list[StoredPackageRecord] = (),
    public_index: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Construct a DSH Format-1 MarketIndex JSON document.
    When both `private_packages` and `public_index` are provided, private entries appear first
    and take precedence over identically named public entries (matching dsh-market enterprise semantics).
    """
    categories: dict[str, Any] = {k: v for k, v in DEFAULT_CATEGORIES.items()}
    labels: dict[str, Any] = {k: v for k, v in DEFAULT_LABELS.items()}
    sort_keys: dict[str, Any] = {
        "downloads": {
            "title": {"en": "Downloads", "zh": "安装量"},
            "order": "desc",
        }
    }

    if public_index and isinstance(public_index.get("metadata"), dict):
        pub_meta = public_index["metadata"]
        if isinstance(pub_meta.get("categories"), dict):
            for cid, cdecl in pub_meta["categories"].items():
                if cid and cid not in categories and isinstance(cdecl, dict) and "title" in cdecl:
                    categories[cid] = {"title": normalize_localized_text(cdecl["title"], cid)}
        if isinstance(pub_meta.get("labels"), dict):
            for lid, ldecl in pub_meta["labels"].items():
                if lid and lid not in labels and isinstance(ldecl, dict) and "title" in ldecl:
                    labels[lid] = {"title": normalize_localized_text(ldecl["title"], lid)}
        if isinstance(pub_meta.get("sortKeys"), dict):
            for sid, sdecl in pub_meta["sortKeys"].items():
                if (
                    sid
                    and sid not in sort_keys
                    and isinstance(sdecl, dict)
                    and sdecl.get("order") in {"asc", "desc"}
                    and "title" in sdecl
                ):
                    sort_keys[sid] = {
                        "title": normalize_localized_text(sdecl["title"], sid),
                        "order": sdecl["order"],
                    }

    plugins: list[dict[str, Any]] = []
    seen_names: set[str] = set()

    for pkg in private_packages:
        entry = private_package_to_format1_entry(pkg, base_url)
        if entry is None or entry["name"] in seen_names:
            continue
        seen_names.add(entry["name"])
        cat_id = entry["metadata"].get("category")
        if cat_id and cat_id not in categories:
            categories[cat_id] = {"title": {"en": cat_id, "zh": cat_id}}
        for lbl_id in entry["metadata"].get("labels", []):
            if lbl_id and lbl_id not in labels:
                labels[lbl_id] = {"title": {"en": lbl_id, "zh": lbl_id}}
        plugins.append(entry)

    if public_index and isinstance(public_index.get("plugins"), list):
        for raw_pub in public_index["plugins"]:
            if not isinstance(raw_pub, dict):
                continue
            pub_name = raw_pub.get("name")
            if not isinstance(pub_name, str) or pub_name in seen_names:
                continue
            pub_versions = raw_pub.get("versions")
            if not isinstance(pub_versions, list) or not pub_versions:
                continue
            seen_names.add(pub_name)

            pub_meta_in = raw_pub.get("metadata") if isinstance(raw_pub.get("metadata"), dict) else {}
            pub_cat = pub_meta_in.get("category") if isinstance(pub_meta_in.get("category"), str) else None
            if pub_cat and pub_cat not in categories:
                categories[pub_cat] = {"title": {"en": pub_cat, "zh": pub_cat}}

            raw_labels = pub_meta_in.get("labels") if isinstance(pub_meta_in.get("labels"), list) else []
            pub_labels = list(dict.fromkeys(["public", *(l for l in raw_labels if isinstance(l, str) and l)]))
            for lbl_id in pub_labels:
                if lbl_id not in labels:
                    labels[lbl_id] = {"title": {"en": lbl_id, "zh": lbl_id}}

            raw_kw = pub_meta_in.get("keywords") if isinstance(pub_meta_in.get("keywords"), list) else []
            raw_sk = pub_meta_in.get("sortKeys") if isinstance(pub_meta_in.get("sortKeys"), dict) else {}
            clean_sk = {
                k: v for k, v in raw_sk.items() if k in sort_keys and isinstance(v, (int, float)) and not isinstance(v, bool)
            }

            cloned = dict(raw_pub)
            # Strip relative icons from external public indexes so they do not mis-resolve against our origin.
            icon_val = cloned.get("icon")
            if isinstance(icon_val, str) and not icon_val.startswith(("https://", "data:")):
                cloned.pop("icon", None)
            cloned["metadata"] = {
                **({"category": pub_cat} if pub_cat else {}),
                "keywords": [kw for kw in raw_kw if isinstance(kw, str)],
                "labels": pub_labels,
                "sortKeys": clean_sk,
            }
            plugins.append(cloned)

    return {
        "format": 1,
        "title": normalize_localized_text(title, "Qianjin4 Market"),
        "description": normalize_localized_text(description, "Qianjin4 Enterprise Capability Market"),
        "metadata": {
            "categories": categories,
            "labels": labels,
            "sortKeys": sort_keys,
        },
        "plugins": plugins,
    }


def build_dsh_market_catalog_json(
    *,
    base_url: str,
    private_packages: list[StoredPackageRecord],
    label: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Generate a `plugins.json` catalog compatible with `dsh-market`'s Enterprise private catalog spec."""
    root = base_url.rstrip("/")
    today = dt.datetime.now(dt.UTC).strftime("%Y-%m-%d")
    categories: dict[str, dict[str, str]] = {}
    entries: list[dict[str, Any]] = []

    for pkg in private_packages:
        if pkg.status != "published" or not pkg.versions:
            continue
        target_ver = (
            pkg.pinned_version
            if pkg.pinned_version and pkg.pinned_version in pkg.versions
            else max(pkg.versions.keys(), key=semver_sort_key)
        )
        cat = pkg.category or "tools"
        cat_decl = DEFAULT_CATEGORIES.get(cat, {"title": {"en": cat, "zh": cat}})["title"]
        categories[cat] = {"zh": cat_decl["zh"], "en": cat_decl["en"]}

        display_name = pkg.name.split("/", 1)[1] if pkg.name.startswith("@") and "/" in pkg.name else pkg.name
        owner = pkg.name[1:].split("/", 1)[0] if pkg.name.startswith("@") and "/" in pkg.name else pkg.author
        created_day = dt.datetime.fromtimestamp(pkg.created_at, dt.UTC).strftime("%Y-%m-%d")

        entries.append(
            {
                "name": display_name,
                "owner": owner,
                "url": pkg.homepage or pkg.repository_url or f"{root}/{package_to_project_path(pkg.name)}",
                "category": cat,
                "description": {"zh": pkg.description["zh"], "en": pkg.description["en"]},
                "npm": pkg.name,
                "install": pkg.name,
                "version": target_ver,
                "added": created_day,
            }
        )

    return {
        "updated": today,
        "count": len(entries),
        "label": label or {"zh": "Qianjin4 企业内部", "en": "Qianjin4 Enterprise"},
        "categories": categories,
        "plugins": entries,
    }
