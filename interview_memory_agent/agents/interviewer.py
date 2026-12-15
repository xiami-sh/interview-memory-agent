"""Mock interview workflow."""

from __future__ import annotations

from typing import List

from ..models import MemoryCard
from ..privacy import AuditLog, redact_card
from ..retrieval import HybridRetriever
from ..storage import MemoryStore
from .backend import BaseBackend
from .prompts import build_mock_prompt


def _dedupe(items: List[str]) -> List[str]:
    seen = set()
    out: List[str] = []
    for item in items:
        text = (item or "").strip()
        if text and text not in seen:
            seen.add(text)
            out.append(text)
    return out


def _offline_mock(role: str, round_name: str, focus: str, count: int, cards: List[MemoryCard]) -> str:
    weak_points = _dedupe([w for c in cards for w in c.weak_points])
    topics = _dedupe([t for c in cards for t in c.topics])
    historical_questions = _dedupe([q for c in cards for q in c.questions])
    focus_list = _dedupe([f.strip() for f in focus.replace("，", ",").split(",") if f.strip()])
    if not focus_list:
        focus_list = topics[:3] or weak_points[:2] or ["项目经历", "技术基础"]

    lines: List[str] = [
        f"# 模拟面试：{role or '目标岗位'} · {round_name or '综合面'}",
        "",
        f"**本轮重点**：{'、'.join(focus_list)}",
        f"**参考历史记忆**：{', '.join(c.id for c in cards) if cards else '暂无'}",
        "",
        "## 热身问题",
    ]
    warmup: List[str] = []
    if historical_questions:
        warmup.append(f"重新回答你之前被问过的问题：{historical_questions[0]}")
    warmup.append(f"请用 1 分钟介绍你在「{focus_list[0]}」上最有代表性的一个项目，结论先行。")
    lines.extend(f"{i + 1}. {q}" for i, q in enumerate(warmup[:2]))

    lines.extend(["", "## 深挖问题"])
    deep: List[str] = []
    for wp in weak_points:
        deep.append(
            f"你在历史复盘中提到「{wp}」，请结合具体项目说明：当时怎么做的、为什么这么设计、结果如何验证？"
        )
    for topic in focus_list:
        deep.append(f"如果面试官追问「{topic}」的边界情况或失败场景，你会怎么拆解和验证？")
    for q in historical_questions[1:]:
        deep.append(f"针对你之前遇到的问题「{q}」，如果约束条件变化（数据规模扩大 10 倍或工具失败率升高），你会如何调整？")
    while len(deep) < max(1, count - 2):
        topic = focus_list[len(deep) % len(focus_list)]
        deep.append(f"请设计一个「{topic}」方案，并说明关键指标、权衡和失败恢复。")
    lines.extend(f"{i + 1}. {q}" for i, q in enumerate(deep[:max(1, count - 2)]))

    lines.extend(["", "## 追问链"])
    evidence_pool = weak_points or focus_list
    for wp in evidence_pool[:3]:
        lines.append(f"- **{wp}**：① 你当时的方案是什么？→ ② 为什么不用其他方案？→ ③ 怎么证明有效？→ ④ 如果失败怎么恢复？")

    lines.extend(["", "## 复盘提示"])
    lines.append("- 回答时先给结论，再展开 STAR 与关键指标。")
    lines.append("- 把这次回答与历史记忆中的 weak_points 对照，记录新的改进点。")
    return "\n".join(lines)


def generate_mock_interview(store: MemoryStore, role: str = "", round_name: str = "", focus: str = "",
                            count: int = 5, backend: BaseBackend | None = None) -> str:
    query = " ".join(p for p in (role, round_name, focus) if p)
    retriever = HybridRetriever(store)
    results = retriever.search(query, k=6)
    cards = [r.card for r in results if r.score > 0][:5] or store.list(limit=5)
    if backend is None:
        return _offline_mock(role, round_name, focus, max(3, count), cards)
    redacted: List[MemoryCard] = []
    counts: dict[str, int] = {}
    for card in cards:
        rc, c = redact_card(card, anonymize_company=True)
        redacted.append(rc)
        for k, v in c.items():
            counts[k] = counts.get(k, 0) + v
    AuditLog(store.home).append(
        "external_model_call", backend=backend.name, purpose="mock_interview",
        memory_ids=[c.id for c in cards], redaction=counts,
    )
    prompt = build_mock_prompt(role, round_name, focus, redacted, max(3, count))
    return backend.generate(prompt)
