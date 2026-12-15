"""Job description matching workflow."""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

from ..models import MemoryCard
from ..privacy import AuditLog, redact_card, redact_text
from ..retrieval import card_text
from ..storage import MemoryStore
from .backend import BaseBackend
from .prompts import build_match_prompt

# A small deterministic lexicon for offline matching; users can extend it in code.
SKILL_LEXICON = [
    "Python", "PyTorch", "Transformers", "Agent", "RAG", "LLM", "GRPO", "RL", "SFT", "LoRA",
    "veRL", "SGLang", "Ray", "MCP", "Tool Calling", "Function Calling", "FastAPI", "PostgreSQL",
    "Redis", "SQL", "Linux", "Git", "Docker", "向量检索", "工具调用", "上下文", "评测", "微调",
    "多轮", "记忆", "推理", "部署", "分布式", "失败恢复", "故障恢复", "检索", "数据分析", "模型训练",
]
STOPWORDS = {
    "the", "and", "for", "with", "you", "are", "will", "have", "our", "your", "this", "that",
    "from", "into", "not", "but", "can", "all", "any", "more", "about", "team", "work", "role",
    "preferred", "required", "responsibilities", "requirements", "qualifications", "job",
}


def _keyword_pattern(keyword: str) -> re.Pattern:
    if keyword.isascii():
        return re.compile(r"(?<![A-Za-z0-9+#.-])" + re.escape(keyword) + r"(?![A-Za-z0-9+#.-])", re.IGNORECASE)
    return re.compile(re.escape(keyword))


def extract_jd_keywords(jd_text: str) -> List[str]:
    found: List[str] = []
    seen = set()
    for keyword in SKILL_LEXICON:
        if _keyword_pattern(keyword).search(jd_text):
            key = keyword.lower()
            if key not in seen:
                seen.add(key)
                found.append(keyword)
    # Fallback: ASCII tokens from JD (e.g. unfamiliar framework names).
    for token in re.findall(r"[A-Za-z][A-Za-z0-9+#.-]{1,}", jd_text):
        if token.lower() in STOPWORDS or token.lower() in seen:
            continue
        seen.add(token.lower())
        found.append(token)
    return found


def _covered_by(keyword: str, cards: List[MemoryCard]) -> List[MemoryCard]:
    pattern = _keyword_pattern(keyword)
    matched: List[MemoryCard] = []
    for card in cards:
        if pattern.search(card_text(card)):
            matched.append(card)
    return matched


def _offline_match(jd_text: str, cards: List[MemoryCard], role: str = "") -> str:
    keywords = extract_jd_keywords(jd_text)
    matched: List[Tuple[str, List[MemoryCard]]] = []
    gaps: List[str] = []
    for kw in keywords:
        hits = _covered_by(kw, cards)
        if hits:
            matched.append((kw, hits))
        else:
            gaps.append(kw)

    # Also treat stored topics mentioned in the JD as matched signals.
    jd_lower = jd_text.lower()
    for topic in sorted({t for c in cards for t in c.topics}):
        if topic.lower() in jd_lower and not any(k.lower() == topic.lower() for k, _ in matched):
            hits = [c for c in cards if topic in c.topics]
            matched.append((topic, hits))

    related_cards = []
    for _, hits in matched:
        for card in hits:
            if card not in related_cards:
                related_cards.append(card)
    weak_points: Dict[str, List[str]] = {}
    for card in (related_cards or cards):
        for wp in card.weak_points:
            weak_points.setdefault(wp, [])
            if card.id not in weak_points[wp]:
                weak_points[wp].append(card.id)

    lines: List[str] = [f"# 岗位匹配：{role or '目标岗位'}", ""]
    lines.extend(["## 匹配概览"])
    lines.append(f"- JD 关键词（识别到 {len(keywords)} 个）：{'、'.join(keywords) if keywords else '未识别到常见技能关键词'}")
    lines.append(f"- 已覆盖（{len(matched)}/{len(keywords) if keywords else 0}）：{'、'.join(k for k, _ in matched) if matched else '暂无'}")
    lines.append(f"- 待补齐：{'、'.join(gaps) if gaps else '暂无'}")

    lines.extend(["", "## 已有优势（来自记忆）"])
    if matched:
        for kw, hits in matched:
            ids = "；".join(f"{c.id}（{c.title()}）" for c in hits[:3])
            lines.append(f"- 「{kw}」：命中 {len(hits)} 条记忆 — {ids}")
    else:
        lines.append("- 当前记忆中没有与 JD 关键词直接对应的记录。")

    lines.extend(["", "## 待补齐"])
    if gaps:
        for kw in gaps:
            lines.append(f"- 「{kw}」：建议准备 1 个项目案例或知识点总结，并用 `ima mock --focus \"{kw}\"` 练习。")
    else:
        lines.append("- 暂无明确缺口，建议继续用模拟面试检查深挖问题。")

    lines.extend(["", "## 历史薄弱点提醒"])
    if weak_points:
        for wp, ids in sorted(weak_points.items(), key=lambda x: (-len(x[1]), x[0]))[:6]:
            lines.append(f"- 「{wp}」：出现在 {len(ids)} 条记忆（{', '.join(ids[:3])}）")
    else:
        lines.append("- 暂无历史薄弱点记录。")

    lines.extend(["", "## 建议练习"])
    focus = "、".join(gaps[:3] + list(weak_points.keys())[:2]) if (gaps or weak_points) else "综合能力"
    lines.append(f"- `ima mock --role \"{role or '目标岗位'}\" --focus \"{focus}\"`")
    lines.append("- 针对每个待补齐项，用「结论 → 依据 → 指标 → 权衡」四段式准备 1 分钟回答。")
    lines.append("- 把练习中新发现的薄弱点用 `ima add` 写回记忆。")
    return "\n".join(lines)


def match_job(store: MemoryStore, jd_text: str, role: str = "", backend: BaseBackend | None = None) -> str:
    cards = store.list()
    if backend is None:
        return _offline_match(jd_text, cards, role)
    redacted_jd = redact_text(jd_text)
    redacted_cards: List[MemoryCard] = []
    counts: Dict[str, int] = {}
    for card in cards:
        rc, c = redact_card(card, anonymize_company=True)
        redacted_cards.append(rc)
        for k, v in c.items():
            counts[k] = counts.get(k, 0) + v
    AuditLog(store.home).append(
        "external_model_call", backend=backend.name, purpose="match_job",
        memory_ids=[c.id for c in cards], redaction=counts,
    )
    return backend.generate(build_match_prompt(redacted_jd.text, redacted_cards))
