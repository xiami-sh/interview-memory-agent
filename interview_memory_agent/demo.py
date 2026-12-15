"""Built-in one-command demo that never touches the user's real data directory."""

from __future__ import annotations

import tempfile
from typing import List

from .agents import build_weekly_plan, generate_mock_interview, match_job, review_interview
from .models import MemoryCard
from .parsing import parse_markdown_text
from .retrieval import HybridRetriever
from .storage import MemoryStore

SAMPLE_INTERVIEW = """# 示例公司 - LLM Agent 算法实习生 - 一面

topics: Agent, 工具调用, 故障恢复, 项目追问

## 问题
1. 介绍一下你做的 Agent 项目，为什么这么设计？
2. 工具调用失败时，你的系统怎么恢复？
3. 你怎么评估 Agent 的效果？

## 回答
- 项目采用需求解析—工具调用—结果校验的流程，失败时按状态持久化重试。
- 评估时结合最终答案和调用轨迹，人工抽检失败样本。

## 反馈
- 项目背景讲得太长，结论不够前置。
- 故障恢复只讲了重试，没有讲清楚状态持久化和幂等。

## 薄弱点
- 回答结构
- 失败恢复
- 指标口径
"""

SAMPLE_JD = """岗位要求：
1. 熟悉 Python、PyTorch，有 LLM Agent / 工具调用 / RAG 相关项目经验；
2. 理解上下文管理、失败恢复和评测方法，有 Prompt Cache 经验优先；
3. 能够清晰表达项目背景、指标口径和方案权衡。"""


def _trim(text: str, max_lines: int) -> str:
    lines = text.strip().splitlines()
    if len(lines) <= max_lines:
        return "\n".join(lines)
    return "\n".join(lines[:max_lines] + [f"...（已截断，共 {len(lines)} 行）"])


def run_demo() -> str:
    out: List[str] = []
    with tempfile.TemporaryDirectory(prefix="ima-demo-") as tmp:
        store = MemoryStore(home=tmp)
        card = parse_markdown_text(SAMPLE_INTERVIEW)
        store.add(card)
        out.append("$ ima demo   # 使用临时数据目录，不污染真实记忆\n")
        out.append("[1/6] 导入一次面试记录")
        out.append(f"Created {card.id}: {card.title()}")
        out.append(f"  topics: {', '.join(card.topics)} | questions: {len(card.questions)} | weak_points: {card.weak_points}")
        out.append("")

        out.append("[2/6] 混合检索：标签 + 关键词 + 本地哈希向量")
        results = HybridRetriever(store).search("工具调用失败恢复", k=2)
        for i, r in enumerate(results, 1):
            out.append(f"  {i}. [{r.score:.3f}] {r.card.id} — {r.card.title()}")
            out.append("     " + " | ".join(r.reasons[:2]))
        out.append("")

        out.append("[3/6] 模拟面试（离线模式，无需 API Key）")
        mock = generate_mock_interview(store, role="LLM Agent 算法实习生", round_name="二面",
                                       focus="工具调用,失败恢复", count=4)
        out.append(_trim(mock, 8))
        out.append("")

        out.append("[4/6] 复盘教练")
        review, new_card = review_interview(store, card.id, save=True)
        out.append(_trim(review, 7))
        if new_card:
            out.append(f"Saved review as {new_card.id}")
        out.append("")

        out.append("[5/6] 岗位匹配")
        out.append(_trim(match_job(store, SAMPLE_JD, role="LLM Agent 算法实习生"), 8))
        out.append("")

        out.append("[6/6] 复习计划 + SM-2 间隔复习")
        sched = store.mark_reviewed(card.id, 5)
        out.append(f"Reviewed {card.id}: repetitions={sched['repetitions']}, interval={sched['interval_days']}d, next due={sched['due_at']}")
        out.append(_trim(build_weekly_plan(store, days=3), 6))
        out.append("")
        out.append("Demo complete. 真实使用：ima add / mock / review / plan / match / eval")
    return "\n".join(out)
