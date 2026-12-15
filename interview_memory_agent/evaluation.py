"""Offline retrieval evaluation: Recall@k and MRR on a fixed synthetic set."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .models import MemoryCard
from .retrieval import HybridRetriever
from .storage import MemoryStore

DEFAULT_CASES_PATH = Path(__file__).resolve().parent.parent / "evaluation" / "retrieval_cases.json"
DEFAULT_K_VALUES = (1, 3, 5)


def load_cases(cases_path: Optional[Path | str] = None) -> Dict[str, object]:
    path = Path(cases_path) if cases_path else DEFAULT_CASES_PATH
    if not path.exists():
        raise FileNotFoundError(f"Evaluation cases not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "cards" not in data or "queries" not in data:
        raise ValueError("Evaluation dataset must contain 'cards' and 'queries'")
    return data


def compute_metrics(rankings: Sequence[Sequence[str]], relevants: Sequence[Sequence[str]],
                    k_values: Sequence[int] = DEFAULT_K_VALUES) -> Dict[str, object]:
    """Compute Recall@k and MRR from ranked ids and relevant id lists."""
    if len(rankings) != len(relevants):
        raise ValueError("rankings and relevants must have the same length")
    if not rankings:
        return {"queries": 0, "recall_at": {str(k): 0.0 for k in k_values}, "mrr": 0.0}
    recall_sums = {k: 0.0 for k in k_values}
    rr_sum = 0.0
    per_query: List[Dict[str, object]] = []
    for ranked, relevant in zip(rankings, relevants):
        rel = set(relevant)
        ranked_list = list(ranked)
        row: Dict[str, object] = {}
        for k in k_values:
            hit = len(rel & set(ranked_list[:k]))
            score = hit / len(rel) if rel else 0.0
            recall_sums[k] += score
            row[f"recall@{k}"] = round(score, 4)
        rr = 0.0
        for i, item in enumerate(ranked_list, 1):
            if item in rel:
                rr = 1.0 / i
                break
        rr_sum += rr
        row["reciprocal_rank"] = round(rr, 4)
        per_query.append(row)
    n = len(rankings)
    return {
        "queries": n,
        "recall_at": {str(k): round(recall_sums[k] / n, 4) for k in k_values},
        "mrr": round(rr_sum / n, 4),
        "per_query": per_query,
    }


def evaluate_retrieval(cases_path: Optional[Path | str] = None,
                       k_values: Sequence[int] = DEFAULT_K_VALUES) -> Dict[str, object]:
    data = load_cases(cases_path)
    max_k = max(k_values)
    cards = [MemoryCard.from_dict(c) for c in data["cards"]]  # type: ignore[index]
    queries = list(data["queries"])  # type: ignore[index]
    rankings: List[List[str]] = []
    relevants: List[List[str]] = []
    per_query_report: List[Dict[str, object]] = []
    with tempfile.TemporaryDirectory() as tmp:
        store = MemoryStore(home=tmp)
        for card in cards:
            store.add(card)
        retriever = HybridRetriever(store)
        for query in queries:
            q_text = str(query["query"])
            relevant_ids = list(query.get("relevant_ids", []))
            results = retriever.search(q_text, k=max_k)
            ranked_ids = [r.card.id for r in results]
            rankings.append(ranked_ids)
            relevants.append(relevant_ids)
            per_query_report.append({
                "query": q_text,
                "relevant_ids": relevant_ids,
                "retrieved_ids": ranked_ids,
                "scores": [r.score for r in results],
            })
    metrics = compute_metrics(rankings, relevants, k_values)
    for report_row, metric_row in zip(per_query_report, metrics["per_query"]):  # type: ignore[index]
        report_row.update(metric_row)
    return {
        "dataset": data.get("name", "unnamed"),
        "num_cards": len(cards),
        "num_queries": len(queries),
        "k_values": list(k_values),
        "metrics": {
            "recall_at": metrics["recall_at"],
            "mrr": metrics["mrr"],
        },
        "per_query": per_query_report,
    }


def format_report(result: Dict[str, object]) -> str:
    metrics = result["metrics"]
    recall_at = metrics["recall_at"]  # type: ignore[index]
    lines: List[str] = [
        f"# 离线检索评估：{result['dataset']}",
        "",
        f"- 记忆卡片：{result['num_cards']} 条",
        f"- 查询：{result['num_queries']} 条",
        f"- MRR：{metrics['mrr']:.4f}",
    ]
    for k in result["k_values"]:  # type: ignore[union-attr]
        lines.append(f"- Recall@{k}：{recall_at[str(k)]:.4f}")
    lines.extend(["", "## 查询明细", "", "| Query | RR | Recall@1 | Recall@3 | Recall@5 | Top-1 |",
                  "| --- | ---: | ---: | ---: | ---: | --- |"])
    for row in result["per_query"]:  # type: ignore[union-attr]
        top1 = row["retrieved_ids"][0] if row["retrieved_ids"] else "-"
        lines.append(
            f"| {row['query']} | {row['reciprocal_rank']:.2f} | {row.get('recall@1', 0):.2f} | "
            f"{row.get('recall@3', 0):.2f} | {row.get('recall@5', 0):.2f} | {top1} |"
        )
    return "\n".join(lines)
