# SPDX-License-Identifier: Apache-2.0
"""Deterministic zero-code DSH bundle `.tgz` builder for Skills, Expert Assistants, and MCP Connectors."""

from __future__ import annotations

import gzip
import io
import json
import re
import tarfile
from typing import Any
from xml.sax.saxutils import escape

import yaml

from .models import DeclarativePackageRequest, normalize_localized_text
from .scanner import PackageValidationError


def _slugify(raw: str) -> str:
    slug = re.sub(r"^@[^/]+/", "", raw.strip().lower())
    slug = re.sub(r"[^a-z0-9_-]+", "-", slug).strip("-_")
    return slug[:32] or "custom"


def _skill_id(raw: str) -> str:
    return re.sub(r"[-_]+", "-", _slugify(raw)).strip("-")


def _default_svg_icon(kind: str, label: str) -> str:
    palette = {
        "assistant": ("#2f4bd8", "#eef1ff"),
        "skill": ("#12805c", "#e7f6ef"),
        "connector": ("#7a3cd1", "#f3ecfd"),
    }
    fg, bg = palette.get(kind, ("#2f4bd8", "#eef1ff"))
    glyph = (label.strip()[:2] or "Q4").upper()
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">'
        f'<rect width="64" height="64" rx="14" fill="{bg}"/>'
        f'<text x="32" y="40" text-anchor="middle" font-family="system-ui,sans-serif" '
        f'font-size="22" font-weight="700" fill="{fg}">{escape(glyph)}</text>'
        "</svg>\n"
    )


def _yaml_string(value: str) -> str:
    """Keep author text on one YAML line, including embedded whitespace and newlines."""
    return yaml.safe_dump(value, default_style='"', allow_unicode=True, width=float("inf")).rstrip("\n")


def _format_skill_markdown(
    skill_name: str, description: str, body: str, *, user_invocable: bool, model_invocable: bool,
) -> str:
    stripped = body.strip()
    if stripped.startswith(("---\n", "---\r\n")):
        if user_invocable and model_invocable:
            return stripped + "\n"
        parts = re.split(r"^---\r?(?:\n|$)", stripped, maxsplit=2, flags=re.MULTILINE)
        if len(parts) != 3:
            raise PackageValidationError("The SKILL.md frontmatter needs a closing --- line")
        try:
            frontmatter = yaml.safe_load(parts[1])
        except yaml.YAMLError as exc:
            raise PackageValidationError("The SKILL.md frontmatter must be valid YAML") from exc
        if not isinstance(frontmatter, dict):
            raise PackageValidationError("The SKILL.md frontmatter must be a mapping")
        markdown = parts[2]
    else:
        frontmatter = {"name": skill_name, "description": description, "user-invocable": user_invocable}
        markdown = "\n" + stripped
    if not user_invocable:
        frontmatter["user-invocable"] = False
    if not model_invocable:
        frontmatter["disable-model-invocation"] = True
    fm_yaml = yaml.safe_dump(frontmatter, allow_unicode=True, sort_keys=False).strip()
    return f"---\n{fm_yaml}\n---\n{markdown}\n"


def _pack_deterministic_tgz(files: dict[str, bytes]) -> bytes:
    tar_buf = io.BytesIO()
    with tarfile.open(fileobj=tar_buf, mode="w") as tf:
        for rel_path in sorted(files):
            payload = files[rel_path]
            info = tarfile.TarInfo(name=f"package/{rel_path}")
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


def build_declarative_bundle_tarball(req: DeclarativePackageRequest) -> bytes:
    """Build a valid, self-contained DSH bundle `.tgz` from a declarative request."""
    slug = _slugify(req.name)
    titles = normalize_localized_text(req.title, req.name)
    descriptions = normalize_localized_text(req.description, titles["zh"])

    files: dict[str, bytes] = {}
    peer_deps: dict[str, str] = {"@deepseek-ai/cordis": "*"}
    dependencies: dict[str, str] = dict(req.bundle_dependencies)

    if req.kind == "skill":
        skill_id = _skill_id(req.skill_name or slug)
        skill_md = _format_skill_markdown(
            skill_id,
            descriptions["zh"],
            req.skill_markdown or "",
            user_invocable=req.user_invocable,
            model_invocable=req.model_invocable,
        )
        files[f"skills/{skill_id}/SKILL.md"] = skill_md.encode("utf-8")
        peer_deps["@deepseek-ai/dsh-skill-filesystem"] = "*"
        # Mount bundledSkillDir resolved dynamically relative to this installed bundle's package.json.
        pkg_json_expr = (
            "process.getBuiltinModule('node:path').join("
            "process.getBuiltinModule('node:path').dirname("
            f"process.getBuiltinModule('node:module').createRequire(baseUrl).resolve({json.dumps(req.name + '/package.json')})"
            "), 'skills')"
        )
        patch_text = (
            "# SPDX-License-Identifier: Apache-2.0\n"
            "- insert:\n"
            f"    - id: qianjin4-skill-{slug}\n"
            "      name: '@deepseek-ai/dsh-skill-filesystem'\n"
            "      config:\n"
            f"        providerName: qianjin4-{slug}\n"
            "        includeDefaultRoots: false\n"
            "        watch: false\n"
            f"        bundledSkillDir: !!js {pkg_json_expr}\n"
        )
        files["cordis.patch.yml"] = patch_text.encode("utf-8")
        files["index.js"] = b"// SPDX-License-Identifier: Apache-2.0\nexport function apply() {}\n"

    elif req.kind == "assistant":
        preset_id = _slugify(req.preset_id or slug)
        peer_deps["@deepseek-ai/dsh-agent-preset"] = "*"
        peer_deps["@deepseek-ai/dsh-persona"] = "*"
        dependency_suffix = ""
        if dependencies:
            entries = [
                f"- {name}@{version}" + ("（MCP 连接器）" if name in req.required_connectors else "")
                for name, version in dependencies.items()
            ]
            hint = "请使用当前会话已启用、已授权的下列能力。缺少所需技能或连接器时，请指出对应的包名。\n" + "\n".join(entries)
            dependency_suffix = f"              suffix: {_yaml_string(hint)}\n"
        if req.skill_markdown and req.skill_markdown.strip():
            skill_id = _skill_id(preset_id)
            skill_md = _format_skill_markdown(
                skill_id,
                descriptions["zh"],
                req.skill_markdown,
                user_invocable=req.user_invocable,
                model_invocable=req.model_invocable,
            )
            files[f"skills/{skill_id}/SKILL.md"] = skill_md.encode("utf-8")
            pkg_json_expr = (
                "process.getBuiltinModule('node:path').join("
                "process.getBuiltinModule('node:path').dirname("
                f"process.getBuiltinModule('node:module').createRequire(baseUrl).resolve({json.dumps(req.name + '/package.json')})"
                "), 'skills')"
            )
            skill_block = (
                "          - id: skill-filesystem\n"
                "            name: '@deepseek-ai/dsh-skill-filesystem'\n"
                "            config:\n"
                "              customSkillDirs:\n"
                f"                - !!js {pkg_json_expr}\n"
            )
        else:
            skill_block = (
                "          - id: skill-filesystem\n"
                "            name: '@deepseek-ai/dsh-skill-filesystem'\n"
            )

        patch_text = (
            "# SPDX-License-Identifier: Apache-2.0\n"
            "- insert:\n"
            f"    - id: preset-{preset_id}\n"
            "      name: '@deepseek-ai/dsh-agent-preset'\n"
            "      config:\n"
            f"        id: {_yaml_string(preset_id)}\n"
            f"        name: {_yaml_string(titles['zh'])}\n"
            f"        description: {_yaml_string(descriptions['zh'])}\n"
            "        order: 50\n"
            "        plugins:\n"
            "          - id: persona\n"
            "            name: '@deepseek-ai/dsh-persona'\n"
            "            config:\n"
            f"              prefix: {_yaml_string(req.system_prompt or '')}\n"
            f"{dependency_suffix}"
            "          - id: agent-instructions\n"
            "            name: '@deepseek-ai/dsh-agent-instructions'\n"
            "            config:\n"
            "              maxBytes: 65536\n"
            "          - id: time-context\n"
            "            name: '@deepseek-ai/dsh-time-context'\n"
            "          - id: tool-bash\n"
            "            name: '@deepseek-ai/dsh-tool-bash'\n"
            "            disabled: !!js process.platform === 'win32'\n"
            "          - id: tool-pwsh\n"
            "            name: '@deepseek-ai/dsh-tool-pwsh'\n"
            "            disabled: !!js process.platform !== 'win32'\n"
            "          - id: tool-fs\n"
            "            name: '@deepseek-ai/dsh-tool-fs'\n"
            "          - id: tool-fs-search\n"
            "            name: '@deepseek-ai/dsh-tool-fs-search'\n"
            "            config:\n"
            "              sampleOverCapGlobResults: false\n"
            "          - id: tool-jobs\n"
            "            name: '@deepseek-ai/dsh-tool-jobs'\n"
            "          - id: tool-schedule\n"
            "            name: '@deepseek-ai/dsh-tool-schedule'\n"
            f"{skill_block}"
            "          - id: tool-skill\n"
            "            name: '@deepseek-ai/dsh-tool-skill'\n"
            "          - id: command-goal\n"
            "            name: '@deepseek-ai/dsh-command-goal'\n"
            "          - id: tool-goal\n"
            "            name: '@deepseek-ai/dsh-tool-goal'\n"
        )
        files["cordis.patch.yml"] = patch_text.encode("utf-8")
        files["index.js"] = b"// SPDX-License-Identifier: Apache-2.0\nexport function apply() {}\n"

    elif req.kind == "connector":
        server_id = re.sub(r"[^A-Za-z0-9_-]+", "-", (req.mcp_server_id or slug)).strip("-_")[:32] or "mcp-server"
        peer_deps["@deepseek-ai/dsh-mcp-manager"] = "*"
        mcp_spec: dict[str, Any] = {"transport": req.transport}
        if req.transport == "stdio":
            mcp_spec["command"] = (req.command or "").strip()
            if req.args:
                mcp_spec["args"] = list(req.args)
            if req.env:
                mcp_spec["env"] = dict(req.env)
        else:
            mcp_spec["url"] = (req.url or "").strip()
            if req.headers:
                mcp_spec["headers"] = dict(req.headers)

        js_code = (
            "// SPDX-License-Identifier: Apache-2.0\n"
            f"export const name = {json.dumps(f'qianjin4-connector-{slug}')}\n"
            "export const inject = ['mcpManager']\n"
            "export function apply(ctx) {\n"
            f"  ctx.effect(() => ctx.mcpManager.register({json.dumps(server_id)}, {json.dumps(mcp_spec, ensure_ascii=False)}))\n"
            "}\n"
        )
        patch_text = (
            "# SPDX-License-Identifier: Apache-2.0\n"
            "- insert:\n"
            f"    - id: qianjin4-connector-{slug}\n"
            f"      name: {json.dumps(req.name)}\n"
        )
        files["index.js"] = js_code.encode("utf-8")
        files["cordis.patch.yml"] = patch_text.encode("utf-8")

    # Locale files (`locale/en.json` and `locale/zh.json`).
    for lang in ("en", "zh"):
        loc_payload = {
            "meta": {
                "title": titles[lang],
                "description": descriptions[lang],
            }
        }
        files[f"locale/{lang}.json"] = (json.dumps(loc_payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    # Default README if not provided.
    if req.readme and req.readme.strip():
        readme_text = req.readme.strip() + "\n"
    else:
        kind_labels = {"assistant": "专家助手 (Agent Preset)", "skill": "技能包 (Skill)", "connector": "MCP 连接器 (Connector)"}
        extra_lines: list[str] = []
        if req.required_connectors:
            extra_lines.append(f"- **关联连接器**：{', '.join(f'`{c}`' for c in req.required_connectors)}")
        if req.bundle_dependencies:
            extra_lines.append(f"- **依赖包**：{', '.join(f'`{k}@{v}`' for k, v in req.bundle_dependencies.items())}")
        extra_section = ("\n" + "\n".join(extra_lines) + "\n") if extra_lines else ""
        readme_text = (
            f"# {titles['zh']}\n\n"
            f"{descriptions['zh']}\n\n"
            f"- **类型**：{kind_labels[req.kind]}\n"
            f"- **包名**：`{req.name}@{req.version}`\n"
            f"- **许可证**：`{req.license}`\n"
            f"{extra_section}"
        )
    files["README.md"] = readme_text.encode("utf-8")
    files["icon.svg"] = _default_svg_icon(req.kind, titles["zh"]).encode("utf-8")

    manifest: dict[str, Any] = {
        "name": req.name,
        "version": req.version,
        "description": descriptions["zh"],
        "type": "module",
        "main": "./index.js",
        "icon": "./icon.svg",
        "license": req.license,
        "author": req.author,
        "keywords": list(dict.fromkeys(["qianjin4", f"qianjin4-{req.kind}", *req.keywords])),
        "engines": {"dsh": req.engines_dsh or "*"},
        "peerDependencies": peer_deps,
        "dsh": {
            "bundle": {
                "patch": "./cordis.patch.yml",
            }
        },
        "exports": {
            ".": "./index.js",
            "./cordis.patch.yml": "./cordis.patch.yml",
            "./package.json": "./package.json",
            "./icon": "./icon.svg",
            "./locale/*.json": "./locale/*.json",
        },
    }
    if dependencies:
        manifest["dependencies"] = dependencies
    if req.required_connectors:
        manifest["qianjin4"] = {"kind": req.kind, "requiredConnectors": list(req.required_connectors)}
    else:
        manifest["qianjin4"] = {"kind": req.kind}

    files["package.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    return _pack_deterministic_tgz(files)
