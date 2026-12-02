# SPDX-License-Identifier: Apache-2.0
"""Contract between a declarative market assistant and the DSH preset loader."""

import json
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

import pytest
import yaml
from fastapi.testclient import TestClient
from pydantic import ValidationError

from market.builder import build_declarative_bundle_tarball
from market.config import MarketSettings
from market.models import DeclarativePackageRequest
from market.scanner import extract_tarball_files
from server import create_app


class CordisPatchLoader(yaml.SafeLoader):
    """Read the Cordis !!js scalars as data without evaluating them."""


CordisPatchLoader.add_constructor("tag:yaml.org,2002:js", yaml.SafeLoader.construct_scalar)


def assistant_files(**fields: Any) -> dict[str, bytes]:
    request = DeclarativePackageRequest.model_validate({
        "kind": "assistant",
        "name": "@qianjin4/expense-review",
        "title": "报销核对",
        "description": "核对差旅票据",
        "system_prompt": "请核对票据。",
        **fields,
    })
    return extract_tarball_files(build_declarative_bundle_tarball(request))


def preset_config(files: dict[str, bytes]) -> dict[str, Any]:
    patch = yaml.load(files["cordis.patch.yml"], Loader=CordisPatchLoader)
    return next(row["config"] for op in patch for row in op["insert"] if row["name"] == "@deepseek-ai/dsh-agent-preset")


@pytest.mark.parametrize(("plugin", "required_config"), [
    ("agent-instructions", {"maxBytes": 65536}),
    ("tool-fs-search", {"sampleOverCapGlobResults": False}),
])
def test_expert_uses_the_standard_dsh_plugin_limits(plugin: str, required_config: dict[str, Any]) -> None:
    row = next(row for row in preset_config(assistant_files())["plugins"] if row["id"] == plugin)
    assert row.get("config") == required_config


def test_preset_menu_uses_the_authors_business_name_and_description() -> None:
    title = '报销: “差旅” & 项目'
    description = '核对凭证 #1\n  列出 "缺件" 和金额。'
    config = preset_config(assistant_files(title={"zh": title, "en": "Travel review"}, description=description))
    assert (config.get("name"), config.get("description")) == (title, description)


def test_preset_preserves_the_literal_multiline_prompt() -> None:
    prompt = '  核对以下字段:\r\n\t发票号\r\n\r\n  - 金额 "¥"\r\n!!js 仅为文字'
    config = preset_config(assistant_files(system_prompt=prompt))
    persona = next(row for row in config["plugins"] if row["id"] == "persona")
    assert persona["config"]["prefix"] == prompt


def test_preset_identifier_stays_text_even_when_it_looks_like_a_yaml_scalar() -> None:
    assert preset_config(assistant_files(preset_id="true"))["id"] == "true"


def test_embedded_guide_has_a_name_the_skill_registry_accepts() -> None:
    files = assistant_files(preset_id="expense_review--2026", skill_markdown="# 出差核对清单")
    path = "skills/expense-review-2026/SKILL.md"
    assert path in files
    header = files[path].decode().split("---", 2)[1]
    assert yaml.safe_load(header)["name"] == "expense-review-2026"


def test_standalone_skill_with_an_npm_underscore_is_discoverable_by_an_assistant() -> None:
    request = DeclarativePackageRequest(
        kind="skill", name="@corp/travel_policy--v2", title="出差政策", description="读取政策", skill_markdown="交通标准",
    )
    files = extract_tarball_files(build_declarative_bundle_tarball(request))
    assert "skills/travel-policy-v2/SKILL.md" in files
    header = files["skills/travel-policy-v2/SKILL.md"].decode().split("---", 2)[1]
    assert yaml.safe_load(header)["name"] == "travel-policy-v2"


@pytest.mark.parametrize("guide", [
    "仅供检查使用的内容",
    "---\nname: travel-review\ndescription: 指引\nuser-invocable: true\n---\n仅供检查使用的内容",
])
def test_embedded_skill_respects_the_authors_invocation_opt_outs(guide: str) -> None:
    files = assistant_files(skill_markdown=guide, user_invocable=False, model_invocable=False)
    _, header, body = files["skills/expense-review/SKILL.md"].decode().split("---", 2)
    metadata = yaml.safe_load(header)
    assert metadata.get("user-invocable") is False
    assert metadata.get("disable-model-invocation") is True
    assert body.strip() == "仅供检查使用的内容"


def test_business_name_with_xml_punctuation_has_a_displayable_icon() -> None:
    icon = ElementTree.fromstring(assistant_files(title="Q&A 咨询")["icon.svg"])
    assert "".join(icon.itertext()) == "Q&"


def test_connector_requirements_use_registry_dependencies_and_preserve_authors_ranges() -> None:
    files = assistant_files(
        required_connectors=["@corp/finance", " @corp/policy ", "@corp/finance"],
        bundle_dependencies={"@corp/finance": "1.4.0", "@corp/review-skill": ">=1.2.0 <2 || ~3.1"},
    )
    manifest = json.loads(files["package.json"])
    assert manifest["dependencies"] == {
        "@corp/finance": "1.4.0",
        "@corp/policy": "*",
        "@corp/review-skill": ">=1.2.0 <2 || ~3.1",
    }
    assert manifest["qianjin4"]["requiredConnectors"] == ["@corp/finance", "@corp/policy"]


def test_preset_names_its_dependencies_without_registering_additional_tools() -> None:
    files = assistant_files(
        required_connectors=["@corp/policy"],
        bundle_dependencies={"@corp/review-skill": "beta"},
    )
    plugins = preset_config(files)["plugins"]
    assert [row["name"] for row in plugins] == [row["name"] for row in preset_config(assistant_files())["plugins"]]
    persona = next(row["config"] for row in plugins if row["id"] == "persona")
    assert persona["prefix"] == "请核对票据。"
    assert "@corp/policy" in persona.get("suffix", "")
    assert "@corp/review-skill" in persona["suffix"]


@pytest.mark.parametrize("fields", [
    {"required_connectors": ["../policy"]},
    {"bundle_dependencies": {"@corp/invalid package": "1"}},
    {"bundle_dependencies": {"@corp/review": "file:../review"}},
    {"bundle_dependencies": {"@corp/review": "https://example.org/review.tgz"}},
    {"required_connectors": ["@qianjin4/expense-review"]},
    {"bundle_dependencies": {"@qianjin4/expense-review": "*"}},
])
def test_assistant_rejects_prerequisites_that_cannot_be_selected_from_the_registry(fields: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        assistant_files(**fields)


def connector_payload(**fields: Any) -> dict[str, Any]:
    return {
        "kind": "connector",
        "name": "@corp/policy",
        "title": "制度查询",
        "description": "读取已经发布的规章",
        "url": "https://example.org/mcp",
        **fields,
    }


def test_legacy_sse_is_rejected_at_publication() -> None:
    with pytest.raises(ValidationError, match="streamable-http"):
        DeclarativePackageRequest.model_validate(connector_payload(transport="sse"))


@pytest.mark.parametrize(("header", "value"), [
    ("Authorization", "Bearer fixture-raw-value"),
    ("prOXy-authORIZATION", "Basic fixture-raw-value"),
    ("X-API-Key", "fixture-raw-value"),
    ("Authorization", "Bearer ${credential:WRONG.NAME}"),
    ("X-API-Key", "fixture-raw-value${credential:API_KEY}"),
])
def test_publication_rejects_unprotected_auth_headers_without_echoing_them(
    tmp_path: Path, header: str, value: str,
) -> None:
    settings = MarketSettings(
        data_dir=tmp_path, submit_token=None, seed_builtin_packages=False, public_catalog_enabled=False,
    )
    with TestClient(create_app(settings)) as client:
        response = client.post("/api/v1/market/packages/declarative", json=connector_payload(headers={header: value}))
    assert response.status_code == 422
    issue = response.json()["detail"][0]
    assert issue["loc"] == ["body", "headers", header]
    assert "${credential:REF}" in issue["msg"]
    assert value not in response.text
    assert not list(tmp_path.rglob("*.tgz"))


def test_authorized_http_connector_keeps_credential_references_and_ordinary_headers() -> None:
    headers = {
        "Authorization": "Bearer ${credential:POLICY_TOKEN}",
        "Proxy-Authorization": "Basic ${credential:PROXY_AUTH}",
        "x-api-key": "${credential:_POLICY_API7}",
        "X-Department": "finance",
    }
    request = DeclarativePackageRequest.model_validate(connector_payload(headers=headers))
    script = extract_tarball_files(build_declarative_bundle_tarball(request))["index.js"].decode()
    for value in headers.values():
        assert value in script
