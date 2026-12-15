"""Weekly study plan workflow."""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Tuple

from ..models import MemoryCard
from ..privacy import AuditLog, redact_card
from ..storage import MemoryStore
from .backend import BaseBackend
from .prompts import build_plan_prompt


def _aggregate(cards: List[MemoryCard]) -> Tuple[List[Tuple[str, int, List[str]]], List[Tuple[str, int]]]:
    weak_counts: Dict[str, int] = defaultdict(int)
    weak_sources: Dict[str, List[str]] = defaultdict(list)
    topic_counts: Dict[str, int] = defaultdict(int)
    for card in cards:
        for wp in card.weak_points:
            wp = wp.strip()
            if wp:
                weak_counts[wp] += 1
                if card.id not in weak_sources[wp]:
                    weak_sources[wp].append(card.id)
        for topic in card.topics:
            topic = topic.strip()
            if topic:
                topic_counts[topic] += 1
    weak_sorted = sorted(
        [(wp, count, weak_sources[wp]) for wp, count in weak_counts.items()],
        key=lambda x: (-x[1], x[0]),
    )
    topic_sorted = sorted(topic_counts.items(), key=lambda x: (-x[1], x[0]))
    return weak_sorted, topic_sorted


def _offline_plan(cards: List[MemoryCard], days: int) -> str:
    if not cards:
        return "# 复习计划\n\n还没有历史记忆。先用 `ima add` 记录一次面试或练习，再生成复习计划。"
    weak_sorted, topic_sorted = _aggregate(cards)
    focuses: List[Tuple[str, List[str]]] = []
    for wp, _, sources in weak_sorted[:5]:
        focuses.append((wp, sources))
    for topic, _ in topic_sorted:
        if len(focuses) >= 5:
            break
        if topic not in [f[0] for f in focuses]:
            sources = [c.id for c in cards if topic in c.topics]
            focuses.append((topic, sources))
    if not focuses:
        focuses = [("项目复盘", [cards[0].id])]

    lines: List[str] = [f"# 未来 {days} 天复习计划", ""]
    lines.append(f"**依据**：共 {len(cards)} 条记忆（{', '.join(c.id for c in cards[:6])}{'…' if len(cards) > 6 else ''}）")
    lines.append("")
    lines.extend(["## 本周重点", ""])
    for i, (focus, sources) in enumerate(focuses, 1):
        count = sum(1 for c in cards if focus in c.weak_points or focus in c.topics)
        lines.append(f"{i}. **{focus}**（出现 {count} 次；来源：{', '.join(sources[:3])}）")
    lines.append("")
    lines.extend(["## 每日安排", ""])
    for day in range(1, days + 1):
        focus, _ = focuses[(day - 1) % len(focuses)]
        style = day % 3
        if style == 1:
            task = f"围绕「{focus}」用 STAR 写出 1 个 1 分钟回答，并标注可量化指标。"
        elif style == 2:
            task = f"用 `ima mock --focus \"{focus}\" --count 3` 生成 3 道题，口述并记录卡壳点。"
        else:
            task = f"复盘「{focus}」：对比历史回答，写下 1 条新的改进点和 1 个待验证问题。"
        lines.append(f"- **Day {day}**：{task}")
    lines.append("")
    lines.extend(["## 练习提醒", ""])
    lines.append("- 每天结束后用 `ima add` 记录新的薄弱点，让计划随记忆更新。")
    lines.append("- 先保证回答结构清晰，再补充技术细节与指标。")
    return "\n".join(lines)


def build_weekly_plan(store: MemoryStore, days: int = 7, backend: BaseBackend | None = None) -> str:
    cards = store.list()
    if backend is None:
        return _offline_plan(cards, days)
    redacted: List[MemoryCard] = []
    counts: dict[str, int] = {}
    for card in cards:
        rc, c = redact_card(card, anonymize_company=True)
        redacted.append(rc)
        for k, v in c.items():
            counts[k] = counts.get(k, 0) + v
    AuditLog(store.home).append(
        "external_model_call", backend=backend.name, purpose="weekly_plan",
        memory_ids=[c.id for c in cards], redaction=counts,
    )
    return backend.generate(build_plan_prompt(redacted, days))
