"""Interview review workflow."""

from __future__ import annotations

from typing import List

from ..models import MemoryCard
from ..privacy import AuditLog, redact_card
from ..retrieval import HybridRetriever
from ..storage import MemoryStore
from .backend import BaseBackend
from .prompts import build_review_prompt


def _unique(items: List[str]) -> List[str]:
    seen = set()
    out = []
    for item in items:
        text = (item or "").strip()
        if text and text not in seen:
            seen.add(text)
            out.append(text)
    return out


def _offline_review(card: MemoryCard, similar: List[MemoryCard]) -> str:
    lines: List[str] = [f"# 复盘：{card.title()}（{card.id}）", ""]
    lines.extend(["## 记录摘要", f"- 主题：{'、'.join(card.topics) if card.topics else '未填写'}",
                  f"- 问题数：{len(card.questions)}", f"- 反馈数：{len(card.feedback)}",
                  f"- 已记录薄弱点：{'、'.join(card.weak_points) if card.weak_points else '无'}", ""])

    lines.extend(["## 做得好的地方"])
    if card.feedback or card.answers or card.questions:
        if card.questions:
            lines.append(f"- 已把 {len(card.questions)} 个面试问题记录下来，便于后续复现和对比。")
        if card.answers:
            lines.append("- 保留了当时的回答要点，可以对照后续复盘观察改进。")
    else:
        lines.append("- 当前记录信息较少；建议先补充问题、回答与反馈。")
    lines.append("")

    lines.extend(["## 需要改进"])
    improvements: List[str] = []
    for fb in card.feedback:
        improvements.append(f"- 反馈「{fb}」：把这条改写成可验证的改进项，并在下一次模拟面试中刻意练习。")
    for wp in card.weak_points:
        improvements.append(
            f"- 薄弱点「{wp}」：用结论先行 + STAR 准备 1 分钟回答，补充 1 个可量化结果和 1 个失败/权衡案例。"
        )
    if not improvements:
        improvements.append("- 当前没有 feedback / weak_points，建议先补充具体观察，再做针对性复盘。")
    lines.extend(improvements)
    lines.append("")

    lines.extend(["## 历史关联"])
    if similar:
        for other in similar[:3]:
            shared_topics = sorted(set(card.topics) & set(other.topics))
            shared_weak = sorted(set(card.weak_points) & set(other.weak_points))
            notes = []
            if shared_topics:
                notes.append("共同主题：" + "、".join(shared_topics))
            if shared_weak:
                notes.append("共同薄弱点：" + "、".join(shared_weak))
            lines.append(f"- {other.id}（{other.title()}）" + ("：" + "；".join(notes) if notes else ""))
    else:
        lines.append("- 暂无相似历史记录，后续多记录几次面试可以获得关联分析。")
    lines.append("")

    lines.extend(["## 下一步练习"])
    focus = "、".join(card.weak_points or card.topics or ["项目经历"])
    lines.append(f"- 用 `ima mock --role \"{card.role}\" --round \"{card.round}\" --focus \"{focus}\"` 生成针对练习。")
    lines.append("- 对每个问题用「结论 → 依据 → 指标 → 权衡」四段式重新回答一遍。")
    lines.append("- 完成后把新的反馈和薄弱点写回新的 Memory Card。")
    return "\n".join(lines)


def review_interview(store: MemoryStore, memory_id: str, backend: BaseBackend | None = None,
                     save: bool = False) -> tuple[str, MemoryCard | None]:
    card = store.get(memory_id)
    if card is None:
        raise KeyError(f"Memory not found: {memory_id}")
    retriever = HybridRetriever(store)
    similar = [r.card for r in retriever.search_card(card, k=4) if r.score > 0]
    if backend is None:
        output = _offline_review(card, similar)
    else:
        redacted_card, _ = redact_card(card, anonymize_company=True)
        redacted_similar: List[MemoryCard] = []
        counts: dict[str, int] = {}
        for other in similar:
            rc, c = redact_card(other, anonymize_company=True)
            redacted_similar.append(rc)
            for k, v in c.items():
                counts[k] = counts.get(k, 0) + v
        AuditLog(store.home).append(
            "external_model_call", backend=backend.name, purpose="review_interview",
            memory_ids=[card.id] + [c.id for c in similar], redaction=counts,
        )
        output = backend.generate(build_review_prompt(redacted_card, redacted_similar))

    new_card: MemoryCard | None = None
    if save:
        new_card = MemoryCard(
            type="review",
            company=card.company,
            role=card.role,
            round="复盘",
            topics=_unique(card.topics + card.weak_points),
            questions=list(card.questions),
            feedback=list(card.feedback),
            weak_points=list(card.weak_points),
            source="review_agent",
            raw_text=output,
        )
        store.add(new_card)
    return output, new_card
