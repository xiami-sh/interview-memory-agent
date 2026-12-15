"""Command line interface for Interview Memory Agent."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from .agents import BackendError, build_weekly_plan, create_backend, generate_mock_interview, match_job, review_interview
from .demo import run_demo
from .evaluation import DEFAULT_CASES_PATH, evaluate_retrieval, format_report
from .models import MemoryCard, new_memory_id
from .parsing import parse_import_file
from .privacy import AuditLog, PrivacyError
from .retrieval import HybridRetriever
from .storage import MemoryStore


def _split_values(values: Optional[List[str]]) -> List[str]:
    out: List[str] = []
    for value in values or []:
        for part in str(value).replace("，", ",").split(","):
            part = part.strip()
            if part:
                out.append(part)
    return out


def _add_home(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--home", default=None, help="本地数据目录（默认 ~/.interview-memory-agent 或 IMA_HOME）")


def _card_to_markdown(card: MemoryCard) -> str:
    lines = [f"# {card.title() or card.id}", "",
             f"- id: `{card.id}`", f"- type: `{card.type}`", f"- source: `{card.source}`",
             f"- created_at: `{card.created_at}`", ""]
    if card.topics:
        lines += ["**主题**：" + "、".join(card.topics), ""]
    for heading, key in (("问题", "questions"), ("回答", "answers"), ("反馈", "feedback"), ("薄弱点", "weak_points")):
        items = getattr(card, key)
        if items:
            lines.append(f"## {heading}")
            lines.extend(f"- {item}" for item in items)
            lines.append("")
    if card.raw_text:
        lines += ["## 原文", "", card.raw_text, ""]
    return "\n".join(lines).rstrip() + "\n"


def cmd_add(args: argparse.Namespace) -> int:
    store = MemoryStore(home=args.home)
    if args.file:
        card = parse_import_file(args.file)
    else:
        card = MemoryCard(id=new_memory_id(), type=args.type or "interview_record")
    if args.type:
        card.type = args.type
        card.__post_init__()
    for field in ("company", "role", "round"):
        value = getattr(args, field)
        if value:
            setattr(card, field, value)
    topics = _split_values(args.topic)
    if topics:
        card.topics = topics
    if args.question:
        card.questions = list(args.question)
    if args.answer:
        card.answers = list(args.answer)
    if args.feedback:
        card.feedback = list(args.feedback)
    if args.weak_point:
        card.weak_points = list(args.weak_point)
    if args.raw_text:
        card.raw_text = args.raw_text
    if args.source:
        card.source = args.source
        card.__post_init__()
    store.add(card)
    print(f"Created {card.id}: {card.title()}")
    print(f"  topics: {', '.join(card.topics) or '-'}")
    print(f"  questions: {len(card.questions)}, feedback: {len(card.feedback)}, weak_points: {len(card.weak_points)}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    store = MemoryStore(home=args.home)
    cards = store.list(type=args.type, company=args.company, limit=args.limit)
    if not cards:
        print("No memories found.")
        return 0
    print(f"{'ID':<32} {'TYPE':<18} {'TITLE':<36} {'Q':>2} {'W':>2}")
    for card in cards:
        title = card.title()[:34]
        print(f"{card.id:<32} {card.type:<18} {title:<36} {len(card.questions):>2} {len(card.weak_points):>2}")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    store = MemoryStore(home=args.home)
    card = store.get(args.id)
    if card is None:
        print(f"Memory not found: {args.id}", file=sys.stderr)
        return 1
    print(json.dumps(card.to_dict(), ensure_ascii=False, indent=2))
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    store = MemoryStore(home=args.home)
    retriever = HybridRetriever(store)
    results = retriever.search(args.query, k=args.k, type=args.type)
    if not results:
        print("No results.")
        return 0
    for i, result in enumerate(results, 1):
        print(f"{i}. [{result.score:.3f}] {result.card.id} — {result.card.title()}")
        print("   " + " | ".join(result.reasons))
    return 0


def cmd_mock(args: argparse.Namespace) -> int:
    store = MemoryStore(home=args.home)
    backend = create_backend(args.backend, allow_cloud=args.allow_cloud, model=args.model, source=args.source)
    print(generate_mock_interview(store, role=args.role, round_name=args.round, focus=args.focus,
                                  count=args.count, backend=backend))
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    store = MemoryStore(home=args.home)
    backend = create_backend(args.backend, allow_cloud=args.allow_cloud, model=args.model, source=args.source)
    output, new_card = review_interview(store, args.id, backend=backend, save=args.save)
    print(output)
    if new_card:
        print(f"\nSaved review as {new_card.id}")
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    store = MemoryStore(home=args.home)
    backend = create_backend(args.backend, allow_cloud=args.allow_cloud, model=args.model, source=args.source)
    print(build_weekly_plan(store, days=args.days, backend=backend))
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    print(run_demo())
    return 0


def cmd_match(args: argparse.Namespace) -> int:
    store = MemoryStore(home=args.home)
    jd_text = args.jd_text or ""
    if args.jd_file:
        jd_text = Path(args.jd_file).expanduser().read_text(encoding="utf-8")
    if not jd_text.strip():
        print("Error: provide --jd-file or --jd-text", file=sys.stderr)
        return 1
    backend = create_backend(args.backend, allow_cloud=args.allow_cloud, model=args.model, source=args.source)
    print(match_job(store, jd_text, role=args.role, backend=backend))
    return 0


def cmd_due(args: argparse.Namespace) -> int:
    store = MemoryStore(home=args.home)
    due = store.due_memories()
    if not due:
        print("No memories due for review.")
        return 0
    print(f"{'ID':<32} {'TITLE':<36} {'DUE_AT':<26} {'REPS':>4} {'INTERVAL':>8}")
    for card, sched in due[: args.limit]:
        print(f"{card.id:<32} {card.title()[:34]:<36} {str(sched['due_at']):<26} {int(sched['repetitions']):>4} {int(sched['interval_days']):>7}d")
    return 0


def cmd_done(args: argparse.Namespace) -> int:
    store = MemoryStore(home=args.home)
    sched = store.mark_reviewed(args.id, args.quality)
    print(f"Reviewed {args.id}: repetitions={sched['repetitions']}, interval={sched['interval_days']}d, next due={sched['due_at']}")
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    store = MemoryStore(home=args.home)
    entries = AuditLog(store.home).tail(args.tail)
    if not entries:
        print("No audit entries.")
        return 0
    for entry in entries:
        print(json.dumps(entry, ensure_ascii=False))
    return 0


def cmd_eval(args: argparse.Namespace) -> int:
    cases = Path(args.cases) if args.cases else DEFAULT_CASES_PATH
    result = evaluate_retrieval(cases)
    if args.format == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(format_report(result))
    metrics = result["metrics"]
    recall5 = metrics["recall_at"]["5"]
    mrr = metrics["mrr"]
    failed = False
    if args.min_recall5 is not None and recall5 < args.min_recall5:
        print(f"Error: Recall@5 {recall5:.4f} < threshold {args.min_recall5:.4f}", file=sys.stderr)
        failed = True
    if args.min_mrr is not None and mrr < args.min_mrr:
        print(f"Error: MRR {mrr:.4f} < threshold {args.min_mrr:.4f}", file=sys.stderr)
        failed = True
    return 1 if failed else 0


def cmd_export(args: argparse.Namespace) -> int:
    store = MemoryStore(home=args.home)
    cards = store.list()
    out = Path(args.output).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    if args.format == "json":
        path = out / "memories.json"
        path.write_text(json.dumps([c.to_dict() for c in cards], ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Exported {len(cards)} memories to {path}")
        return 0
    index = [f"# Interview Memory Export", "", f"Total: {len(cards)}", ""]
    for card in cards:
        filename = f"{card.id}.md"
        (out / filename).write_text(_card_to_markdown(card), encoding="utf-8")
        index.append(f"- [{card.title() or card.id}]({filename}) — `{card.type}` — {card.created_at}")
    (out / "index.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    print(f"Exported {len(cards)} memories to {out / 'index.md'}")
    return 0


def cmd_delete(args: argparse.Namespace) -> int:
    store = MemoryStore(home=args.home)
    card = store.get(args.id)
    if card is None:
        print(f"Memory not found: {args.id}", file=sys.stderr)
        return 1
    if not args.yes:
        answer = input(f"Delete {card.id} ({card.title()})? [y/N] ").strip().lower()
        if answer not in {"y", "yes"}:
            print("Cancelled.")
            return 0
    store.delete(args.id)
    print(f"Deleted {args.id}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ima", description="Interview Memory Agent — 本地优先的个人面试记忆与 Agent")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("add", help="添加一条面试记忆")
    _add_home(p)
    p.add_argument("--file", help="导入 Markdown 或 JSON 文件")
    p.add_argument("--type", default=None, help="interview_record / question_card / review / job_note / skill_profile")
    p.add_argument("--company", default="")
    p.add_argument("--role", default="")
    p.add_argument("--round", default="")
    p.add_argument("--topic", action="append", default=[])
    p.add_argument("--question", action="append", default=[])
    p.add_argument("--answer", action="append", default=[])
    p.add_argument("--feedback", action="append", default=[])
    p.add_argument("--weak-point", action="append", default=[])
    p.add_argument("--raw-text", default="")
    p.add_argument("--source", default=None)
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("list", help="列出记忆")
    _add_home(p)
    p.add_argument("--type", default=None)
    p.add_argument("--company", default=None)
    p.add_argument("--limit", type=int, default=50)
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("show", help="查看一条记忆")
    _add_home(p)
    p.add_argument("id")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("search", help="检索记忆")
    _add_home(p)
    p.add_argument("query")
    p.add_argument("--k", type=int, default=5)
    p.add_argument("--type", default=None)
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("mock", help="生成模拟面试题")
    _add_home(p)
    p.add_argument("--role", default="")
    p.add_argument("--round", default="")
    p.add_argument("--focus", default="")
    p.add_argument("--count", type=int, default=5)
    p.add_argument("--backend", choices=["offline", "lazyllm"], default=None)
    p.add_argument("--allow-cloud", action="store_true")
    p.add_argument("--model", default=None)
    p.add_argument("--source", default=None)
    p.set_defaults(func=cmd_mock)

    p = sub.add_parser("review", help="复盘一次面试")
    _add_home(p)
    p.add_argument("id")
    p.add_argument("--save", action="store_true", help="把复盘保存为一条 review 记忆")
    p.add_argument("--backend", choices=["offline", "lazyllm"], default=None)
    p.add_argument("--allow-cloud", action="store_true")
    p.add_argument("--model", default=None)
    p.add_argument("--source", default=None)
    p.set_defaults(func=cmd_review)

    p = sub.add_parser("plan", help="生成复习计划")
    _add_home(p)
    p.add_argument("--days", type=int, default=7)
    p.add_argument("--backend", choices=["offline", "lazyllm"], default=None)
    p.add_argument("--allow-cloud", action="store_true")
    p.add_argument("--model", default=None)
    p.add_argument("--source", default=None)
    p.set_defaults(func=cmd_plan)

    p = sub.add_parser("demo", help="一键演示完整流程（使用临时数据目录）")
    p.set_defaults(func=cmd_demo)

    p = sub.add_parser("match", help="对照 JD 做岗位匹配分析")
    _add_home(p)
    p.add_argument("--jd-file", default=None)
    p.add_argument("--jd-text", default=None)
    p.add_argument("--role", default="")
    p.add_argument("--backend", choices=["offline", "lazyllm"], default=None)
    p.add_argument("--allow-cloud", action="store_true")
    p.add_argument("--model", default=None)
    p.add_argument("--source", default=None)
    p.set_defaults(func=cmd_match)

    p = sub.add_parser("due", help="列出到期需要复习的记忆")
    _add_home(p)
    p.add_argument("--limit", type=int, default=50)
    p.set_defaults(func=cmd_due)

    p = sub.add_parser("done", help="完成一次间隔复习并更新下次到期时间")
    _add_home(p)
    p.add_argument("id")
    p.add_argument("--quality", type=int, default=4, help="回忆质量 0-5，>=3 表示记住")
    p.set_defaults(func=cmd_done)

    p = sub.add_parser("audit", help="查看本地外部调用审计日志")
    _add_home(p)
    p.add_argument("--tail", type=int, default=20)
    p.set_defaults(func=cmd_audit)

    p = sub.add_parser("eval", help="运行离线检索评估（Recall@k / MRR）")
    p.add_argument("--cases", default=None, help="评估集 JSON 路径")
    p.add_argument("--format", choices=["text", "json"], default="text")
    p.add_argument("--min-recall5", type=float, default=None, help="Recall@5 最低阈值")
    p.add_argument("--min-mrr", type=float, default=None, help="MRR 最低阈值")
    p.set_defaults(func=cmd_eval)

    p = sub.add_parser("export", help="导出全部记忆")
    _add_home(p)
    p.add_argument("--format", choices=["markdown", "json"], default="markdown")
    p.add_argument("--output", default="./interview-memory-export")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("delete", help="删除一条记忆")
    _add_home(p)
    p.add_argument("id")
    p.add_argument("--yes", action="store_true")
    p.set_defaults(func=cmd_delete)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, KeyError, FileNotFoundError, PrivacyError, BackendError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
