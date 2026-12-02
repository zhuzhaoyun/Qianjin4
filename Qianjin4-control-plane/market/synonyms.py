# SPDX-License-Identifier: Apache-2.0
"""Bilingual intent synonym expansion and weighted search scoring (inspired by dsh-market)."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class SynonymGroup:
    terms: tuple[str, ...]
    broad: tuple[str, ...] = ()


# Adapted from dsh-market's intent synonym table and extended with enterprise workplace domains.
SEARCH_SYNONYM_GROUPS: tuple[SynonymGroup, ...] = (
    SynonymGroup(("通知", "notify", "notification", "notifier", "消息提醒"), ("提醒", "reminder")),
    SynonymGroup(("生图", "画图", "绘图", "图片生成", "文生图", "image generation", "imagegen", "text2img")),
    SynonymGroup(("视频", "video")),
    SynonymGroup(("飞书", "feishu", "lark")),
    SynonymGroup(("微信", "wechat", "weixin")),
    SynonymGroup(("企业微信", "企微", "wecom")),
    SynonymGroup(("钉钉", "dingtalk")),
    SynonymGroup(("腾讯文档", "tencent docs", "tencent-docs")),
    SynonymGroup(("腾讯会议", "tencent meeting", "tmeet")),
    SynonymGroup(("记忆", "长期记忆", "记忆库", "memory", "long term memory")),
    SynonymGroup(("主题", "皮肤", "配色", "换肤", "theme", "skin", "color scheme")),
    SynonymGroup(("语音", "voice", "speech"), ("tts", "stt", "朗读", "语音识别", "语音合成")),
    SynonymGroup(("tts", "text to speech", "朗读", "语音合成", "文字转语音")),
    SynonymGroup(("stt", "asr", "speech to text", "语音识别", "语音转文字", "听写")),
    SynonymGroup(("翻译", "translate", "translation", "translator", "双语", "bilingual")),
    SynonymGroup(("搜索", "检索", "search", "联网搜索", "网页搜索", "web search")),
    SynonymGroup(("浏览器", "browser"), ("chrome", "cdp", "playwright", "puppeteer", "网页自动化")),
    SynonymGroup(("mcp", "model context protocol", "模型上下文协议", "连接器", "connector")),
    SynonymGroup(("模型接入", "模型供应商", "模型提供商", "自定义模型", "provider")),
    SynonymGroup(("费用", "花费", "计费", "账单", "cost", "billing", "用量", "额度", "usage", "quota")),
    SynonymGroup(("上下文", "上下文窗口", "context window"), ("上下文压缩", "compaction")),
    SynonymGroup(("ppt", "pptx", "powerpoint", "幻灯片", "slides", "演示文稿")),
    SynonymGroup(("excel", "xlsx", "spreadsheet", "表格", "电子表格")),
    SynonymGroup(("docx", "word 文档", "microsoft word", "合同", "公文")),
    SynonymGroup(("邮件", "邮箱", "email", "mail")),
    SynonymGroup(("定时", "定时任务", "计划任务", "cron", "schedule")),
    SynonymGroup(("git", "版本控制", "代码评审", "code review")),
    SynonymGroup(("终端", "terminal", "shell", "命令行"), ("pty", "tmux", "tui")),
    # Enterprise workflow synonyms
    SynonymGroup(("报销", "差旅", "费用报销", "reimbursement", "expense", "travel")),
    SynonymGroup(("审批", "工单", "oa", "approval", "ticket", "workflow")),
    SynonymGroup(("知识库", "制度", "问答", "rag", "knowledge", "wiki")),
    SynonymGroup(("专家", "专家助手", "助手", "预设", "assistant", "preset", "persona")),
    SynonymGroup(("技能", "技能包", "skill", "skills")),
    SynonymGroup(("周报", "日报", "汇报", "总结", "report", "weekly")),
)

_LATIN_WORD_RE = re.compile(r"[a-z0-9][a-z0-9._-]*")
_CJK_RUN_RE = re.compile(r"[\u3400-\u9fff]+")


def normalize_text(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold().strip()


def expand_query_synonyms(query: str) -> list[str]:
    """Return synonym phrases triggered by the query (excluding the query itself)."""
    norm_q = normalize_text(query)
    if len(norm_q) < 2:
        return []
    latin_tokens = set(_LATIN_WORD_RE.findall(norm_q))
    expanded: list[str] = []
    seen: set[str] = {norm_q}

    for group in SEARCH_SYNONYM_GROUPS:
        matched = False
        for term in group.terms:
            nt = normalize_text(term)
            if len(nt) < 2:
                continue
            if _CJK_RUN_RE.search(nt):
                if nt in norm_q or norm_q in nt:
                    matched = True
                    break
            else:
                if " " in nt:
                    if nt in norm_q:
                        matched = True
                        break
                elif nt in latin_tokens or f"{nt}s" in latin_tokens:
                    matched = True
                    break
        if matched:
            for candidate in (*group.terms, *group.broad):
                nc = normalize_text(candidate)
                if len(nc) >= 2 and nc not in seen:
                    seen.add(nc)
                    expanded.append(nc)
    return expanded


def _extract_field_strings(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [normalize_text(value)]
    if isinstance(value, dict):
        return [normalize_text(str(v)) for v in value.values() if isinstance(v, (str, int, float))]
    if isinstance(value, (list, tuple, set)):
        out: list[str] = []
        for item in value:
            out.extend(_extract_field_strings(item))
        return out
    return [normalize_text(str(value))]


def _term_matches_haystack(term: str, haystacks: list[str], latin_words: set[str]) -> bool:
    if not term:
        return True
    if _CJK_RUN_RE.search(term):
        # Match full CJK term, or if >= 3 chars, require all overlapping bigrams to appear.
        if any(term in h for h in haystacks):
            return True
        if len(term) >= 3 and _CJK_RUN_RE.fullmatch(term):
            bigrams = [term[i : i + 2] for i in range(len(term) - 1)]
            combined = " ".join(haystacks)
            return all(bg in combined for bg in bigrams)
        return False

    if " " in term:
        return any(term in h for h in haystacks)

    # Single Latin/numeric token: prefix match on word boundaries.
    for word in latin_words:
        if word == term or word.startswith(term):
            return True
        # Strip scope/punctuation segments (e.g. @qianjin4/reimbursement-assistant -> reimbursement, assistant)
        for sub in re.split(r"[/@._-]+", word):
            if sub == term or (len(term) >= 3 and sub.startswith(term)):
                return True
    return False


def score_plugin_match(
    query: str,
    *,
    name: str,
    title: Any = None,
    description: Any = None,
    keywords: list[str] | tuple[str, ...] = (),
    author: str | None = None,
    category: str | None = None,
    labels: list[str] | tuple[str, ...] = (),
) -> float:
    """
    Compute relevance score > 0 when a plugin matches `query`, or 0.0 when it does not.
    Literal hits always outrank synonym-only hits (`literal_score + 100.0` vs `synonym_score`).
    """
    norm_q = normalize_text(query)
    if not norm_q:
        return 1.0

    high_fields = [normalize_text(name), *_extract_field_strings(title)]
    mid_fields = _extract_field_strings(list(keywords))
    low_fields = [
        *_extract_field_strings(description),
        *(_extract_field_strings(author) if author else []),
        *(_extract_field_strings(category) if category else []),
        *_extract_field_strings(list(labels)),
    ]
    all_fields = high_fields + mid_fields + low_fields

    high_words = {w for f in high_fields for w in _LATIN_WORD_RE.findall(f)}
    mid_words = {w for f in mid_fields for w in _LATIN_WORD_RE.findall(f)}
    low_words = {w for f in low_fields for w in _LATIN_WORD_RE.findall(f)}
    all_words = high_words | mid_words | low_words

    # Split query into whitespace-separated tokens (keep CJK runs and Latin words).
    tokens = [tok for tok in norm_q.split() if tok]
    if not tokens:
        return 1.0

    # 1. Check literal match (every token must match somewhere).
    if all(_term_matches_haystack(tok, all_fields, all_words) for tok in tokens):
        score = 100.0
        if norm_q == normalize_text(name) or any(norm_q == f for f in high_fields):
            score += 50.0
        for tok in tokens:
            if _term_matches_haystack(tok, high_fields, high_words):
                score += 15.0
            elif _term_matches_haystack(tok, mid_fields, mid_words):
                score += 8.0
            else:
                score += 3.0
        return score

    # 2. Check synonym expansion (any synonym of the full query or individual tokens).
    synonyms = expand_query_synonyms(norm_q)
    best_syn = 0.0
    for syn in synonyms:
        if _term_matches_haystack(syn, high_fields, high_words):
            best_syn = max(best_syn, 18.0)
        elif _term_matches_haystack(syn, mid_fields, mid_words):
            best_syn = max(best_syn, 10.0)
        elif _term_matches_haystack(syn, low_fields, low_words):
            best_syn = max(best_syn, 4.0)
    return best_syn
