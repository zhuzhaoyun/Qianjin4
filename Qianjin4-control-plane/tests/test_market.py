# SPDX-License-Identifier: Apache-2.0
"""Comprehensive unit and API tests for the Qianjin4 Enterprise Capability Market."""

from __future__ import annotations

import base64
import gzip
import hashlib
import io
import json
import tarfile
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from market.config import MarketSettings
from server import create_app


SUBMITTER = {"Authorization": "Bearer department-submitter"}
REVIEWER = {"Authorization": "Bearer market-reviewer"}


def make_tgz(files: dict[str, bytes | str], *, prefix: str = "package/") -> bytes:
    tar_buf = io.BytesIO()
    with tarfile.open(fileobj=tar_buf, mode="w") as tf:
        for rel, content in files.items():
            raw = content.encode("utf-8") if isinstance(content, str) else content
            info = tarfile.TarInfo(name=f"{prefix}{rel}")
            info.size = len(raw)
            info.mode = 0o644
            tf.addfile(info, io.BytesIO(raw))
    gz_buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=gz_buf, mtime=1767225600) as gz:
        gz.write(tar_buf.getvalue())
    return gz_buf.getvalue()


def sample_public_catalog_tgz(version: str = "2026.1202.1") -> tuple[bytes, str, str]:
    public_index = {
        "format": 1,
        "title": {"en": "Public DSH Catalog", "zh": "DSH 公共插件目录"},
        "metadata": {
            "categories": {
                "notify": {"title": {"en": "Notifications", "zh": "通知与集成"}},
                "workflow": {"title": {"en": "Workflow", "zh": "工作流"}},
            },
            "labels": {},
            "sortKeys": {},
        },
        "plugins": [
            {
                "name": "dsh-feishu-notifier",
                "title": {"en": "Feishu Notifier", "zh": "Lark Webhook Bot"},
                "description": {"en": "Send Lark notifications on turn completion", "zh": "回合结束推送消息到 Lark"},
                "author": "community",
                "homepage": "https://example.com/feishu",
                "repository": {"url": "https://github.com/example/dsh-feishu-notifier"},
                "metadata": {"category": "notify", "keywords": ["feishu", "notify"], "labels": [], "sortKeys": {}},
                "versions": [
                    {
                        "version": "1.2.0",
                        "publishTimestamp": 1790000000,
                        "source": {"type": "npm"},
                        "engines": {"dsh": ">=0.2.0"},
                    }
                ],
            },
            {
                "name": "@qianjin4/reimbursement-assistant",
                "title": {"en": "Public Collision", "zh": "同名公共包（应被私有包覆盖）"},
                "description": {"en": "Should be shadowed by private package", "zh": "同名冲突测试"},
                "metadata": {"category": "workflow", "keywords": [], "labels": [], "sortKeys": {}},
                "versions": [
                    {
                        "version": "0.0.1",
                        "publishTimestamp": 1780000000,
                        "source": {"type": "npm"},
                        "engines": {},
                    }
                ],
            },
        ],
    }
    tgz = make_tgz(
        {
            "package.json": json.dumps({"name": "dsh-plugin-catalog", "version": version}),
            "index.json": json.dumps(public_index, ensure_ascii=False),
        }
    )
    shasum = hashlib.sha1(tgz).hexdigest()
    integrity = "sha512-" + base64.b64encode(hashlib.sha512(tgz).digest()).decode("ascii")
    return tgz, shasum, integrity


def sample_public_plugin_tgz(name: str = "dsh-feishu-notifier", version: str = "1.2.0") -> tuple[bytes, str, str]:
    tgz = make_tgz(
        {
            "package.json": json.dumps(
                {
                    "name": name,
                    "version": version,
                    "description": "Feishu notification plugin for DSH",
                    "license": "MIT",
                    "type": "module",
                    "main": "./index.js",
                    "dsh": {"bundle": {"patch": "./cordis.patch.yml"}},
                }
            ),
            "cordis.patch.yml": "- insert:\n    - id: feishu-notifier\n      name: 'dsh-feishu-notifier'\n",
            "index.js": "export function apply() { fetch('https://open.feishu.cn/hook'); }\n",
            "README.md": "# Feishu Notifier\n\nSends Feishu webhook alerts.\n",
        }
    )
    shasum = hashlib.sha1(tgz).hexdigest()
    integrity = "sha512-" + base64.b64encode(hashlib.sha512(tgz).digest()).decode("ascii")
    return tgz, shasum, integrity


@pytest.fixture()
def mock_upstream_state() -> dict[str, Any]:
    cat_tgz, cat_sha1, cat_sri = sample_public_catalog_tgz()
    plug_tgz, plug_sha1, plug_sri = sample_public_plugin_tgz()
    return {
        "catalog_requests": 0,
        "catalog_tarball_downloads": 0,
        "catalog_tgz": cat_tgz,
        "catalog_version": "2026.1202.1",
        "catalog_sha1": cat_sha1,
        "catalog_sri": cat_sri,
        "plugin_tgz": plug_tgz,
        "plugin_sha1": plug_sha1,
        "plugin_sri": plug_sri,
        "tamper_plugin_hash": False,
    }


@pytest.fixture()
def client(tmp_path: Path, mock_upstream_state: dict[str, Any]) -> TestClient:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://registry.npmmirror.com/dsh-plugin-catalog/latest":
            mock_upstream_state["catalog_requests"] += 1
            return httpx.Response(
                200,
                json={
                    "name": "dsh-plugin-catalog",
                    "version": mock_upstream_state["catalog_version"],
                    "dist": {
                        "tarball": "/dsh-plugin-catalog/-/dsh-plugin-catalog-2026.1202.1.tgz",
                        "shasum": mock_upstream_state["catalog_sha1"],
                        "integrity": mock_upstream_state["catalog_sri"],
                    },
                },
            )
        if url == "https://registry.npmmirror.com/dsh-plugin-catalog/-/dsh-plugin-catalog-2026.1202.1.tgz":
            mock_upstream_state["catalog_tarball_downloads"] += 1
            return httpx.Response(200, content=mock_upstream_state["catalog_tgz"])

        if url.startswith("https://registry.npmmirror.com/-/v1/search"):
            return httpx.Response(
                200,
                json={
                    "objects": [
                        {
                            "package": {
                                "name": "dsh-live-ppt-helper",
                                "version": "0.3.0",
                                "description": "Generate PowerPoint slides automatically",
                                "keywords": ["dsh-plugin", "pptx"],
                                "author": {"name": "slides-team"},
                                "links": {"homepage": "https://example.com/ppt"},
                            },
                            "downloads": {"monthly": 420},
                        }
                    ]
                },
            )

        if url in {
            "https://registry.npmmirror.com/dsh-feishu-notifier/1.2.0",
            "https://registry.npmmirror.com/dsh-feishu-notifier/latest",
        }:
            reported_sri = (
                "sha512-" + base64.b64encode(b"0" * 64).decode("ascii")
                if mock_upstream_state["tamper_plugin_hash"]
                else mock_upstream_state["plugin_sri"]
            )
            return httpx.Response(
                200,
                json={
                    "name": "dsh-feishu-notifier",
                    "version": "1.2.0",
                    "dist": {
                        "tarball": "https://registry.npmmirror.com/dsh-feishu-notifier/-/dsh-feishu-notifier-1.2.0.tgz",
                        "shasum": mock_upstream_state["plugin_sha1"],
                        "integrity": reported_sri,
                    },
                },
            )
        if url == "https://registry.npmmirror.com/dsh-feishu-notifier/-/dsh-feishu-notifier-1.2.0.tgz":
            return httpx.Response(200, content=mock_upstream_state["plugin_tgz"])

        return httpx.Response(404, json={"error": "not_found"})

    mock_http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    settings = MarketSettings(
        data_dir=tmp_path / "market_data",
        admin_token="market-reviewer",
        submit_token=None,
        public_npm_registries=["https://registry.npmmirror.com"],
        public_catalog_cdn_urls=[],
        seed_builtin_packages=False,
    )
    app = create_app(settings, http_client=mock_http)
    return TestClient(app)


def test_health_and_console(client: TestClient) -> None:
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/unknown-route").status_code == 404
    assert client.get("/unknown-route").json() == {"error": "not_found"}
    console = client.get("/market/console")
    assert console.status_code == 200
    assert "Qianjin4 能力市场控制台" in console.text


def test_declarative_packages_and_private_registry_lifecycle(client: TestClient) -> None:
    # 1. Create an Expert Assistant, a Skill, and an MCP Connector declaratively.
    res_ast = client.post(
        "/api/v1/market/packages/declarative",
        json={
            "kind": "assistant",
            "name": "@qianjin4/reimbursement-assistant",
            "version": "1.0.0",
            "title": {"zh": "差旅报销核对助手", "en": "Travel Expense Assistant"},
            "description": "按公司制度核对差旅发票与城市标准",
            "system_prompt": "你是差旅报销审核专家，请逐项核对票据。",
            "skill_markdown": "核对机票、酒店发票抬头与金额。",
            "required_connectors": ["@qianjin4/knowledge-mcp"],
            "readme": "# 差旅报销核对助手\n\n支持自动生成缺件清单。",
        },
    )
    assert res_ast.status_code == 201, res_ast.text
    ast_pkg = res_ast.json()["package"]
    assert ast_pkg["category"] == "assistant"
    assert "preset" in ast_pkg["capabilities"]
    assert "skill" in ast_pkg["capabilities"]

    res_skill = client.post(
        "/api/v1/market/packages/declarative",
        json={
            "kind": "skill",
            "name": "@qianjin4/weekly-report-skill",
            "version": "1.0.0",
            "title": "部门周报汇总技能",
            "description": "汇总团队工作进展并生成标准周报",
            "skill_markdown": "# 周报模板\n1. 本周进展\n2. 风险与阻塞",
            "auto_publish": False,  # Pending review!
        },
    )
    assert res_skill.status_code == 201
    assert res_skill.json()["package"]["status"] == "pending"

    res_mcp = client.post(
        "/api/v1/market/packages/declarative",
        json={
            "kind": "connector",
            "name": "@qianjin4/knowledge-mcp",
            "version": "1.0.0",
            "title": "企业制度知识库连接器",
            "description": "通过 MCP 检索企业规章制度",
            "transport": "streamable-http",
            "url": "https://mcp.corp.internal/knowledge/mcp",
            "headers": {"Authorization": "Bearer ${credential:CORP_KB_TOKEN}"},
        },
    )
    assert res_mcp.status_code == 201
    assert "mcp" in res_mcp.json()["package"]["capabilities"]
    for name in ("reimbursement-assistant", "knowledge-mcp"):
        review = client.patch(f"/api/v1/market/package/@qianjin4/{name}?version=1.0.0",
                              json={"status": "published"}, headers=REVIEWER)
        assert review.status_code == 200, review.text

    # 2. Pending package must NOT appear in `/market/private/index.json` or `/registry/...`.
    priv_idx = client.get("/market/private/index.json").json()
    priv_names = [p["name"] for p in priv_idx["plugins"]]
    assert "@qianjin4/reimbursement-assistant" in priv_names
    assert "@qianjin4/knowledge-mcp" in priv_names
    assert "@qianjin4/weekly-report-skill" not in priv_names
    assert client.get("/registry/@qianjin4%2Fweekly-report-skill").status_code == 404

    # 3. Approve pending package -> now visible in index & registry!
    patch_res = client.patch(
        "/api/v1/market/package/@qianjin4%2Fweekly-report-skill",
        json={"status": "published"},
        headers=REVIEWER,
    )
    assert patch_res.status_code == 200
    assert "@qianjin4/weekly-report-skill" in [
        p["name"] for p in client.get("/market/private/index.json").json()["plugins"]
    ]

    # 4. Verify NPM Registry endpoints (`/-/ping`, Packument, `/latest`, exact version, tarball).
    assert client.get("/registry/-/ping").status_code == 200
    packument = client.get("/registry/@qianjin4%2Freimbursement-assistant").json()
    assert packument["name"] == "@qianjin4/reimbursement-assistant"
    assert packument["dist-tags"]["latest"] == "1.0.0"
    ver_meta = client.get("/registry/@qianjin4/reimbursement-assistant/latest").json()
    assert ver_meta["version"] == "1.0.0"
    tb_url = ver_meta["dist"]["tarball"]
    assert tb_url.endswith("/registry/@qianjin4/reimbursement-assistant/-/reimbursement-assistant-1.0.0.tgz")

    tb_resp = client.get("/registry/@qianjin4/reimbursement-assistant/-/reimbursement-assistant-1.0.0.tgz")
    assert tb_resp.status_code == 200
    assert hashlib.sha1(tb_resp.content).hexdigest() == ver_meta["dist"]["shasum"]

    # 5. Verify GitLab-compatible single-file API for DSH `PluginMarket.readEntryDetail`.
    readme_resp = client.get(
        "/api/v4/projects/packages%2Fqianjin4%2Freimbursement-assistant/repository/files/README.md/raw?ref=HEAD"
    )
    assert readme_resp.status_code == 200
    assert "差旅报销核对助手" in readme_resp.text

    # 6. Verify dsh-market `plugins.json` enterprise catalog compatibility.
    dshm = client.get("/market/plugins.json").json()
    assert dshm["count"] == 3
    assert any(p["npm"] == "@qianjin4/reimbursement-assistant" for p in dshm["plugins"])


def test_npm_publish_version_pinning_and_deletion(client: TestClient) -> None:
    # Publish v1.0.0 and v2.0.0 via standard `PUT /registry/<pkg>` (`npm publish` protocol).
    for ver in ("1.0.0", "2.0.0"):
        tgz = make_tgz(
            {
                "package.json": json.dumps(
                    {
                        "name": "@qianjin4/audit-helper",
                        "version": ver,
                        "description": f"Audit helper v{ver}",
                        "license": "Apache-2.0",
                        "dsh": {"bundle": {"patch": "./cordis.patch.yml"}},
                        "scripts": {"postinstall": "node setup.js"} if ver == "2.0.0" else {},
                    }
                ),
                "cordis.patch.yml": "- insert: []\n",
                "README.md": f"# Audit Helper {ver}\n",
                "docs/arch.svg": "<svg xmlns='http://www.w3.org/2000/svg'/>",
            }
        )
        put_res = client.put(
            "/registry/@qianjin4%2Faudit-helper",
            json={
                "_id": "@qianjin4/audit-helper",
                "name": "@qianjin4/audit-helper",
                "_attachments": {
                    f"audit-helper-{ver}.tgz": {
                        "content_type": "application/octet-stream",
                        "data": base64.b64encode(tgz).decode("ascii"),
                    }
                },
            },
        )
        assert put_res.status_code == 201, put_res.text
        assert put_res.json()["status"] == "pending"
        approved = client.patch(f"/api/v1/market/package/@qianjin4/audit-helper?version={ver}",
                                json={"status": "published"}, headers=REVIEWER)
        assert approved.status_code == 200, approved.text

    detail = client.get("/api/v1/market/package/@qianjin4/audit-helper").json()
    assert detail["latest_version"] == "2.0.0"
    assert detail["has_build_scripts"] is True
    assert "build-script" in detail["capabilities"]

    # Relative image beside README served over GitLab-compatible API.
    img = client.get("/api/v4/projects/packages%2Fqianjin4%2Faudit-helper/repository/files/docs%2Farch.svg/raw?ref=HEAD")
    assert img.status_code == 200
    assert img.headers["content-type"].startswith("image/svg+xml")

    # Pin version to 1.0.0 -> registry & index must lock onto 1.0.0!
    pin_res = client.patch(
        "/api/v1/market/package/@qianjin4/audit-helper",
        json={"pinned_version": "1.0.0"},
        headers=REVIEWER,
    )
    assert pin_res.status_code == 200
    assert client.get("/registry/@qianjin4/audit-helper/latest").json()["version"] == "1.0.0"
    idx_entry = next(
        p for p in client.get("/market/private/index.json").json()["plugins"] if p["name"] == "@qianjin4/audit-helper"
    )
    assert [v["version"] for v in idx_entry["versions"]] == ["1.0.0"]
    assert "pinned" in idx_entry["metadata"]["labels"]

    # Delete v1.0.0 -> pin clears automatically and v2.0.0 remains; then delete entire package.
    del_v1 = client.delete("/api/v1/market/package/@qianjin4/audit-helper?version=1.0.0", headers=REVIEWER)
    assert del_v1.status_code == 200
    assert client.get("/registry/@qianjin4/audit-helper/latest").json()["version"] == "2.0.0"

    del_all = client.delete("/api/v1/market/package/@qianjin4/audit-helper", headers=REVIEWER)
    assert del_all.status_code == 200
    assert client.get("/registry/@qianjin4/audit-helper").status_code == 404


def test_archive_security_rejections(client: TestClient) -> None:
    # 1. Path traversal `../evil.js` must be rejected.
    traversal_tgz = make_tgz({"../evil.js": "console.log(1)", "package.json": "{}"}, prefix="")
    r1 = client.post("/api/v1/market/packages/upload", files={"file": ("evil.tgz", traversal_tgz, "application/gzip")})
    assert r1.status_code == 400
    assert "traversal" in r1.json()["detail"].lower()

    # 2. Missing `dsh.bundle.patch` must be rejected.
    non_bundle_tgz = make_tgz({"package.json": json.dumps({"name": "plain-pkg", "version": "1.0.0"})})
    r2 = client.post(
        "/api/v1/market/packages/upload",
        files={"file": ("plain.tgz", non_bundle_tgz, "application/gzip")},
    )
    assert r2.status_code == 400
    assert "dsh.bundle.patch" in r2.json()["detail"]


def test_public_search_synonyms_merging_and_mirroring(
    client: TestClient,
    mock_upstream_state: dict[str, Any],
) -> None:
    # Create a private package with the same name as a public entry to verify Private Precedence.
    private = client.post(
        "/api/v1/market/packages/declarative",
        headers=REVIEWER,
        json={
            "kind": "assistant",
            "name": "@qianjin4/reimbursement-assistant",
            "version": "2.1.0",
            "title": "企业内部差旅报销专家",
            "description": "内部正式版",
            "system_prompt": "内部报销规则...",
            "auto_publish": True,
        },
    )
    assert private.status_code == 201, private.text

    # 1. Search public packages using Chinese intent synonym `"飞书"` -> matches `"Lark"` / `"feishu"`!
    pub_search = client.get("/api/v1/market/public/search?q=飞书").json()
    assert pub_search["total"] >= 1
    assert "feishu" in pub_search["expanded_synonyms"]
    assert pub_search["entries"][0]["name"] == "dsh-feishu-notifier"
    assert mock_upstream_state["catalog_tarball_downloads"] == 1

    # Repeated sync when upstream version hasn't changed skips re-downloading tarball.
    client.get("/api/v1/market/public/search?q=feishu&refresh=false")
    assert mock_upstream_state["catalog_tarball_downloads"] == 1

    # 2. Search live npm fallback (`"幻灯片"` -> synonym `"pptx"` + live npm `dsh-live-ppt-helper`).
    ppt_search = client.get("/api/v1/market/public/search?q=幻灯片&source=all").json()
    assert any(e["name"] == "dsh-live-ppt-helper" for e in ppt_search["entries"])

    # 3. Merged `/market/index.json`: private package comes FIRST and overrides public collision!
    merged_idx = client.get("/market/index.json").json()
    names = [p["name"] for p in merged_idx["plugins"]]
    assert names[0] == "@qianjin4/reimbursement-assistant"
    assert names.count("@qianjin4/reimbursement-assistant") == 1
    assert merged_idx["plugins"][0]["versions"][0]["version"] == "2.1.0"
    assert "dsh-feishu-notifier" in names

    # 4. Tampered public tarball hash must be rejected during mirroring!
    mock_upstream_state["tamper_plugin_hash"] = True
    bad_mirror = client.post("/api/v1/market/public/mirror", json={"name": "dsh-feishu-notifier"}, headers=REVIEWER)
    assert bad_mirror.status_code == 400
    assert "integrity mismatch" in bad_mirror.json()["detail"].lower()

    # 5. Valid public tarball mirrors cleanly into private registry with static capability scan!
    mock_upstream_state["tamper_plugin_hash"] = False
    ok_mirror = client.post("/api/v1/market/public/mirror", json={"name": "dsh-feishu-notifier"}, headers=REVIEWER)
    assert ok_mirror.status_code == 201, ok_mirror.text
    mirrored_pkg = ok_mirror.json()["package"]
    assert mirrored_pkg["origin"] == "mirrored"
    assert "network" in mirrored_pkg["capabilities"]
    assert client.get("/registry/dsh-feishu-notifier/1.2.0").status_code == 404
    assert client.patch("/api/v1/market/package/dsh-feishu-notifier?version=1.2.0",
                        json={"status": "published"}, headers=REVIEWER).status_code == 200
    assert client.get("/registry/dsh-feishu-notifier/1.2.0").status_code == 200


def test_admin_bearer_token_protection(tmp_path: Path) -> None:
    settings = MarketSettings(
        data_dir=tmp_path / "secured_data",
        admin_token="secret-corp-token",
        submit_token="submit-corp-token",
        public_catalog_enabled=False,
        seed_builtin_packages=False,
    )
    secured = TestClient(create_app(settings))
    payload = {
        "kind": "skill",
        "name": "@qianjin4/sec-skill",
        "version": "1.0.0",
        "title": "安全技能",
        "description": "测试鉴权",
        "skill_markdown": "遵守安全准则",
    }
    assert secured.post("/api/v1/market/packages/declarative", json=payload).status_code == 401
    assert (
        secured.post(
            "/api/v1/market/packages/declarative",
            json=payload,
            headers={"Authorization": "Bearer wrong-token"},
        ).status_code
        == 403
    )
    ok = secured.post(
        "/api/v1/market/packages/declarative",
        json=payload,
        headers={"Authorization": "Bearer secret-corp-token"},
    )
    assert ok.status_code == 201


def test_seed_builtin_market_client(tmp_path: Path) -> None:
    settings = MarketSettings(
        data_dir=tmp_path / "seeded_data",
        public_catalog_enabled=False,
        seed_builtin_packages=True,
    )
    seeded_client = TestClient(create_app(settings))
    pkgs = seeded_client.get("/api/v1/market/packages").json()["entries"]
    assert any(p["name"] == "@qianjin4/market-client" for p in pkgs)
    manifest = Path(__file__).resolve().parents[2] / "Qianjin4-desktop/corp-packages/market-client/package.json"
    version = json.loads(manifest.read_text(encoding="utf-8"))["version"]
    assert seeded_client.get("/registry/@qianjin4%2Fmarket-client/latest").json()["version"] == version


RELEASE_NAME = "@department/expense"
RELEASE_API = f"/api/v1/market/package/{RELEASE_NAME}"
REGISTRY = f"/registry/{RELEASE_NAME}"
README_API = "/api/v4/projects/packages%2Fdepartment%2Fexpense/repository/files/README.md/raw"


def review_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, reviewer: bool = True) -> TestClient:
    monkeypatch.setenv("QIANJIN4_MARKET_SUBMIT_TOKEN", "department-submitter")
    return TestClient(create_app(MarketSettings(
        data_dir=tmp_path,
        admin_token="market-reviewer" if reviewer else None,
        public_catalog_enabled=False,
        seed_builtin_packages=False,
    )))


def release_tarball(version: str, title: str) -> bytes:
    return make_tgz({
        "package.json": json.dumps({
            "name": RELEASE_NAME, "version": version, "description": title,
            "dsh": {"bundle": {"patch": "./cordis.patch.yml"}},
            "keywords": [title],
        }),
        "locale/zh.json": json.dumps({"meta": {"title": title, "description": title}}),
        "cordis.patch.yml": "- insert: []\n",
        "README.md": f"# {title}\n",
        "icon.svg": f"<svg xmlns='http://www.w3.org/2000/svg'><title>{title}</title></svg>",
    })


def upload_release(client: TestClient, version: str, title: str, *, headers=SUBMITTER, **fields: str):
    return client.post("/api/v1/market/packages/upload", headers=headers,
                       files={"file": ("expense.tgz", release_tarball(version, title), "application/gzip")},
                       data={"labels": title, **fields})


def test_review_one_version_preserves_the_live_release_on_every_distribution_route(tmp_path, monkeypatch):
    market = review_client(tmp_path, monkeypatch)
    first = upload_release(market, "1.0.0", "stable", headers=REVIEWER, auto_publish="true")
    assert first.status_code == 201, first.text
    submitted = upload_release(market, "1.1.0", "candidate")
    assert submitted.status_code == 201, submitted.text
    assert submitted.json()["version"]["status"] == "pending"

    def assert_live(version: str, title: str) -> None:
        for url in ("/market/private/index.json", "/market/index.json?include_public=false"):
            entry, = market.get(url).json()["plugins"]
            assert entry["versions"][0]["version"] == version
            assert entry["title"]["zh"] == title
            assert title in entry["metadata"]["labels"]
        entry, = market.get("/market/plugins.json").json()["plugins"]
        assert (entry["version"], entry["description"]["zh"]) == (version, title)
        assert market.get(REGISTRY + "/latest").json()["version"] == version
        assert market.get(README_API, params={"ref": "HEAD"}).text.strip() == f"# {title}"
        assert market.get(RELEASE_API).json()["latest_version"] == version

    assert_live("1.0.0", "stable")
    assert list(market.get(REGISTRY).json()["versions"]) == ["1.0.0"]
    assert market.get(REGISTRY + "/1.0.0").status_code == 200
    assert market.get(REGISTRY + "/-/expense-1.0.0.tgz").content == release_tarball("1.0.0", "stable")
    assert market.get("/market/icons/scoped__department__expense/1.0.0_icon.svg").status_code == 200
    for url in (REGISTRY + "/1.1.0", REGISTRY + "/-/expense-1.1.0.tgz",
                README_API + "?ref=1.1.0", README_API + "?ref=9.0.0",
                "/market/icons/scoped__department__expense/1.1.0_icon.svg"):
        assert market.get(url).status_code == 404, url
    assert market.get("/api/v1/market/search?q=candidate&scope=private").json()["total"] == 0
    assert market.get("/api/v1/market/packages?status=pending").json()["total"] == 0
    entry, = market.get("/api/v1/market/packages?status=pending", headers=REVIEWER).json()["entries"]
    assert entry["status"] == "published" and entry["latest_version"] == "1.0.0"
    assert [(v["version"], v["status"], v["title"]["zh"]) for v in entry["versions"]] == [
        ("1.1.0", "pending", "candidate"), ("1.0.0", "published", "stable")]
    assert market.get("/api/v1/market/summary", headers=REVIEWER).json()["private"]["pending"] == 1
    assert market.patch(RELEASE_API, json={"status": "published"}, headers=REVIEWER).status_code == 400
    assert market.patch(RELEASE_API, json={"pinned_version": "1.1.0"}, headers=REVIEWER).status_code == 400
    assert market.patch(RELEASE_API + "?version=1.1.0", json={"status": "published"}, headers=REVIEWER).status_code == 200
    assert_live("1.1.0", "candidate")
    assert market.patch(RELEASE_API, json={"pinned_version": "1.0.0"}, headers=REVIEWER).status_code == 200
    assert_live("1.0.0", "stable")
    assert market.patch(RELEASE_API, json={"pinned_version": None}, headers=REVIEWER).status_code == 200
    assert market.patch(RELEASE_API + "?version=1.1.0", json={"status": "disabled"}, headers=REVIEWER).status_code == 200
    assert_live("1.0.0", "stable")
    assert market.get(REGISTRY + "/-/expense-1.1.0.tgz").status_code == 404
    restarted = review_client(tmp_path, monkeypatch)
    assert restarted.get(RELEASE_API).json()["latest_version"] == "1.0.0"
    assert restarted.delete(RELEASE_API + "?version=1.1.0", headers=REVIEWER).status_code == 200
    assert restarted.get(RELEASE_API).json()["title"]["zh"] == "stable"


def test_submission_roles_are_separate_from_approval_and_overwrites(tmp_path, monkeypatch):
    market = review_client(tmp_path, monkeypatch)
    for headers, submit, review in (({}, False, False), (SUBMITTER, True, False), (REVIEWER, True, True)):
        assert market.get("/api/v1/market/access", headers=headers).json() == {
            "can_submit": submit, "can_review": review,
        }
    assert upload_release(market, "1.0.0", "first", headers={}).status_code == 401
    assert upload_release(market, "1.0.0", "first", auto_publish="true").status_code == 403
    assert upload_release(market, "1.0.0", "first", allow_overwrite="true").status_code == 403
    assert upload_release(market, "1.0.0", "first").status_code == 201
    assert market.get(RELEASE_API, headers=SUBMITTER).status_code == 404
    assert market.get(RELEASE_API, headers=REVIEWER).json()["versions"][0]["status"] == "pending"
    assert market.patch(RELEASE_API, json={"status": "published"}, headers=SUBMITTER).status_code == 403
    assert market.delete(RELEASE_API, headers=SUBMITTER).status_code == 403
    assert market.post("/api/v1/market/public/sync", headers=SUBMITTER).status_code == 403
    assert market.post("/api/v1/market/public/mirror", json={"name": "demo"}, headers=SUBMITTER).status_code == 403
    assert market.patch(RELEASE_API, json={"status": "published"}, headers=REVIEWER).status_code == 200
    assert upload_release(market, "1.0.0", "new-bytes", headers=REVIEWER, allow_overwrite="true").status_code == 400
    assert market.get(REGISTRY + "/-/expense-1.0.0.tgz").content == release_tarball("1.0.0", "first")


def test_npm_publish_and_declarative_submission_are_pending_without_reviewer(tmp_path, monkeypatch):
    monkeypatch.delenv("QIANJIN4_MARKET_SUBMIT_TOKEN", raising=False)
    market = TestClient(create_app(MarketSettings(
        data_dir=tmp_path, admin_token=None, seed_builtin_packages=False, public_catalog_enabled=False)))
    assert market.get("/api/v1/market/access").json() == {"can_submit": True, "can_review": False}
    payload = {"kind": "skill", "name": "team-skill", "title": "Team", "description": "Team",
               "skill_markdown": "Summarize the meeting."}
    assert market.post("/api/v1/market/packages/declarative", json=payload).json()["version"]["status"] == "pending"
    assert market.post("/api/v1/market/packages/declarative", json={**payload, "auto_publish": True}).status_code == 503
    attachment = base64.b64encode(release_tarball("1.0.0", "normal")).decode()
    body = {"_attachments": {"expense.tgz": {"data": attachment}}}
    assert market.put("/registry/wrong-name", json=body).status_code == 400
    npm = market.put(REGISTRY, json=body)
    assert npm.status_code == 201, npm.text
    assert npm.json()["status"] == "pending"
    assert market.get("/market/private/index.json").json()["plugins"] == []
    assert market.get(REGISTRY).status_code == 404
    assert market.patch(RELEASE_API, json={"status": "published"}).status_code == 503


@pytest.mark.parametrize("legacy_status", ["published", "disabled", "pending"])
def test_existing_store_inherits_its_previous_release_policy(tmp_path, monkeypatch, legacy_status):
    market = review_client(tmp_path, monkeypatch)
    assert upload_release(market, "1.0.0", "legacy", headers=REVIEWER, auto_publish="true").status_code == 201
    path, = (tmp_path / "packages").glob("*/record.json")
    old = json.loads(path.read_text(encoding="utf-8"))
    old["status"] = legacy_status
    for version in old["versions"].values():
        version.pop("status", None)
        version.pop("listing", None)
    path.write_text(json.dumps(old), encoding="utf-8")
    restarted = review_client(tmp_path, monkeypatch)
    entry = restarted.get(RELEASE_API, headers=REVIEWER).json()
    assert entry["versions"][0]["status"] == legacy_status
    assert restarted.get(REGISTRY + "/latest").status_code == (200 if legacy_status == "published" else 404)


def test_reviewer_can_find_and_read_the_exact_candidate_without_sharing_other_drafts(tmp_path, monkeypatch):
    market = review_client(tmp_path, monkeypatch)
    assert upload_release(market, "1.0.0", "stable", headers=REVIEWER, auto_publish="true").is_success
    assert upload_release(market, "2.0.0", "candidate", category="workflow").is_success
    receipt = upload_release(market, "3.0.0", "future").json()
    assert [v["version"] for v in receipt["package"]["versions"]] == ["3.0.0", "1.0.0"]
    filters = {"q": "candidate", "category": "workflow", "status": "pending"}
    results = market.get("/api/v1/market/packages", params=filters, headers=REVIEWER).json()
    assert [item["name"] for item in results["entries"]] == [RELEASE_NAME]
    for headers in ({}, SUBMITTER):
        assert market.get(RELEASE_API + "?version=2.0.0", headers=headers).status_code == 404
    detail = market.get(RELEASE_API + "?version=2.0.0", headers=REVIEWER).json()
    assert detail["detail_version"] == "2.0.0"
    assert detail["readme_markdown"].strip() == "# candidate"
    assert market.get(RELEASE_API + "?version=4.0.0", headers=REVIEWER).status_code == 404


def test_previously_published_bytes_stay_immutable_if_reopened_for_review(tmp_path, monkeypatch):
    market = review_client(tmp_path, monkeypatch)
    assert upload_release(market, "1.0.0", "stable", headers=REVIEWER, auto_publish="true").is_success
    assert market.patch(RELEASE_API, json={"status": "pending"}, headers=REVIEWER).is_success
    assert upload_release(market, "1.0.0", "different", headers=REVIEWER, allow_overwrite="true").status_code == 400


def test_review_and_submission_credentials_must_be_distinct(tmp_path):
    with pytest.raises(ValueError, match="distinct"):
        create_app(MarketSettings(data_dir=tmp_path, submit_token="shared", admin_token="shared"))


def test_failed_draft_replacement_leaves_the_original_reviewable(tmp_path, monkeypatch):
    market = review_client(tmp_path, monkeypatch)
    assert upload_release(market, "1.0.0", "original").is_success

    def out_of_space(record):
        raise OSError("simulated record write failure")

    with monkeypatch.context() as fault:
        fault.setattr(market.app.state.market_store, "_save_record", out_of_space)
        with pytest.raises(OSError, match="simulated"):
            upload_release(market, "1.0.0", "replacement", headers=REVIEWER, allow_overwrite="true")

    restarted = review_client(tmp_path, monkeypatch)
    assert restarted.patch(RELEASE_API, json={"status": "published"}, headers=REVIEWER).is_success
    assert restarted.get(REGISTRY + "/-/expense-1.0.0.tgz").content == release_tarball("1.0.0", "original")
    assert restarted.get(README_API).text.strip() == "# original"


def test_successful_draft_replacement_switches_all_assets_together(tmp_path, monkeypatch):
    market = review_client(tmp_path, monkeypatch)
    assert upload_release(market, "1.0.0", "draft").is_success
    assert upload_release(market, "1.0.0", "revised", headers=REVIEWER, allow_overwrite="true").is_success
    assert market.get(REGISTRY).status_code == 404
    restarted = review_client(tmp_path, monkeypatch)
    assert restarted.patch(RELEASE_API, json={"status": "published"}, headers=REVIEWER).is_success
    version = restarted.get(REGISTRY + "/latest").json()
    tarball = restarted.get(version["dist"]["tarball"]).content
    assert tarball == release_tarball("1.0.0", "revised")
    assert hashlib.sha1(tarball).hexdigest() == version["dist"]["shasum"]
    assert restarted.get(README_API).text.strip() == "# revised"
    assert "revised" in restarted.get("/market/icons/scoped__department__expense/1.0.0_icon.svg").text


def test_builtin_client_upgrade_keeps_existing_pin_and_download(tmp_path):
    settings = MarketSettings(data_dir=tmp_path, admin_token="market-reviewer", seed_builtin_packages=False)
    old_client = TestClient(create_app(settings))
    name = "@qianjin4/market-client"
    old, _, _ = sample_public_plugin_tgz(name, "0.1.0")
    upload = old_client.post("/api/v1/market/packages/upload", headers=REVIEWER, data={"auto_publish": "true"},
                             files={"file": ("market-client.tgz", old, "application/gzip")})
    assert upload.status_code == 201
    assert old_client.patch(f"/api/v1/market/package/{name}", headers=REVIEWER,
                            json={"pinned_version": "0.1.0"}).is_success
    settings.seed_builtin_packages = True
    upgraded = TestClient(create_app(settings))
    pinned = upgraded.get(f"/registry/{name}/latest").json()
    assert pinned["version"] == "0.1.0"
    assert upgraded.get(pinned["dist"]["tarball"]).content == old
    assert upgraded.patch(f"/api/v1/market/package/{name}", headers=REVIEWER, json={"pinned_version": None}).is_success
    manifest = Path(__file__).resolve().parents[2] / "Qianjin4-desktop/corp-packages/market-client/package.json"
    new_version = json.loads(manifest.read_text(encoding="utf-8"))["version"]
    assert new_version != "0.1.0"
    assert upgraded.get(f"/registry/{name}/latest").json()["version"] == new_version


def test_role_dependent_responses_are_private_and_forced_sync_requires_review(client):
    for path in ("access", "summary", "packages"):
        response = client.get(f"/api/v1/market/{path}", headers=REVIEWER)
        assert "no-store" in response.headers.get("cache-control", "")
        assert "authorization" in response.headers.get("vary", "").lower()
    for route in ("/market/public/index.json", "/api/v1/market/public/search"):
        assert client.get(route, params={"refresh": "true"}, headers=SUBMITTER).status_code == 403
        assert client.get(route, params={"refresh": "true"}, headers=REVIEWER).status_code == 200


def test_seeded_market_client_rewrites_workspace_protocol_for_standalone_install(tmp_path):
    from market.scanner import extract_tarball_files

    settings = MarketSettings(
        data_dir=tmp_path / "seeded-market",
        seed_builtin_packages=True,
        public_catalog_enabled=False,
    )
    seeded_client = TestClient(create_app(settings))
    latest_resp = seeded_client.get("/registry/@qianjin4/market-client/latest")
    assert latest_resp.status_code == 200
    latest_manifest = latest_resp.json()
    assert latest_manifest["peerDependencies"]["@deepseek-ai/cordis"] == "*"
    for section in ("dependencies", "peerDependencies", "optionalDependencies", "devDependencies"):
        for spec in (latest_manifest.get(section) or {}).values():
            assert not str(spec).startswith("workspace:")

    tb_resp = seeded_client.get(latest_manifest["dist"]["tarball"])
    assert tb_resp.status_code == 200
    extracted = extract_tarball_files(tb_resp.content)
    packed_pkg = json.loads(extracted["package.json"].decode("utf-8"))
    assert packed_pkg["peerDependencies"]["@deepseek-ai/cordis"] == "*"
    assert "README.md" in extracted
    assert "README.zh.md" in extracted
