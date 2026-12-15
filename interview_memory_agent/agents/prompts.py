"""Prompt templates shared by agent workflows."""

from __future__ import annotations

from typing import List

from ..models import MemoryCard


def format_card_context(card: MemoryCard) -> str:
    lines = [
        f"- memory_id: {card.id}",
        f"  company: {card.company or '未填写'} | role: {card.role or '未填写'} | round: {card.round or '未填写'}",
        f"  topics: {', '.join(card.topics) or '无'}",
    ]
    if card.questions:
        lines.append("  questions: " + "；".join(card.questions))
    if card.feedback:
        lines.append("  feedback: " + "；".join(card.feedback))
    if card.weak_points:
        lines.append("  weak_points: " + "；".join(card.weak_points))
    return "\n".join(lines)


def build_mock_prompt(role: str, round_name: str, focus: str, cards: List[MemoryCard], count: int) -> str:
    context = "\n".join(format_card_context(c) for c in cards) or "（无历史记忆）"
    return f"""你是严格但友善的模拟面试官。请基于候选人的个人面试记忆生成 {count} 道面试题和追问链。

目标岗位：{role or '未指定'}
面试轮次：{round_name or '综合面'}
本轮重点：{focus or '综合能力'}

候选人的历史记忆（已脱敏，只能把这些当作事实，不要编造不存在的经历）：
{context}

要求：
1. 先出热身题，再针对历史薄弱点深挖，最后给出追问链。
2. 引用记忆中的 memory_id 作为出题依据。
3. 不要直接给出答案，只给问题和追问方向。
4. 输出 Markdown，分为：热身问题、深挖问题、追问链、复盘提示。"""


def build_review_prompt(card: MemoryCard, similar: List[MemoryCard]) -> str:
    similar_text = "\n".join(format_card_context(c) for c in similar) or "（无相似历史记录）"
    return f"""你是面试复盘教练。请根据下面这次面试记录和相似历史记录，给出具体、可执行的复盘。

本次记录：
{format_card_context(card)}

相似历史记录（已脱敏）：
{similar_text}

要求：
1. 总结已经做得好或已记录清楚的部分。
2. 针对 feedback 与 weak_points 给出具体改法，尽量用“结论先行 / STAR / 补充指标”等可执行结构。
3. 标出同类问题在历史记忆中的出现情况。
4. 给出下一步 2-3 个练习动作。
5. 不要编造本次记录中没有的经历或数据。输出 Markdown。"""


def build_plan_prompt(cards: List[MemoryCard], days: int) -> str:
    context = "\n".join(format_card_context(c) for c in cards) or "（无历史记忆）"
    return f"""你是面试复习规划师。请根据候选人的历史薄弱点与主题，生成未来 {days} 天的复习计划。

历史记忆（已脱敏）：
{context}

要求：
1. 按出现频率和重要程度选出本周重点。
2. 给出每天的具体练习任务，避免只写“复习 XX”。
3. 说明计划依据的 memory_id。
4. 输出 Markdown。"""


def build_match_prompt(jd_text: str, cards: List[MemoryCard]) -> str:
    context = "\n".join(format_card_context(c) for c in cards) or "（无历史记忆）"
    return f"""你是岗位匹配顾问。请对照下面的岗位 JD 和候选人的个人面试记忆，给出匹配分析。

岗位 JD（已脱敏）：
{jd_text}

候选人的历史记忆（已脱敏）：
{context}

要求：
1. 列出已有优势：哪些 JD 要求能在记忆中找到证据（引用 memory_id）。
2. 列出待补齐项：JD 要求但记忆中没有证据的能力。
3. 结合历史薄弱点给出准备优先级。
4. 给出 2-3 条可执行练习建议。
5. 不要编造记忆中没有的项目或经历。输出 Markdown。"""
