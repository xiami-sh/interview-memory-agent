"""Import interview notes from Markdown or JSON into MemoryCard."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import List, Optional

from .models import MemoryCard

BULLET_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)、])\s+(.*)$")
SECTION_KEYS = {
    "问题": "questions",
    "questions": "questions",
    "追问": "questions",
    "回答": "answers",
    "answers": "answers",
    "反馈": "feedback",
    "feedback": "feedback",
    "复盘": "feedback",
    "薄弱点": "weak_points",
    "弱点": "weak_points",
    "weak_points": "weak_points",
    "待改进": "weak_points",
}


def _split_title(title: str) -> tuple[str, str, str]:
    parts = [p.strip() for p in re.split(r"\s*(?:-|—|\||｜)\s*", title) if p.strip()]
    if len(parts) >= 3:
        return parts[0], parts[1], " - ".join(parts[2:])
    if len(parts) == 2:
        return parts[0], parts[1], ""
    return (parts[0] if parts else ""), "", ""


def parse_markdown_text(text: str) -> MemoryCard:
    lines = text.splitlines()
    company = role = round_name = ""
    topics: List[str] = []
    sections = {"questions": [], "answers": [], "feedback": [], "weak_points": []}
    current: Optional[str] = None

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith("# "):
            if not (company or role or round_name):
                company, role, round_name = _split_title(line[2:].strip())
            continue
        if line.startswith("## ") or line.startswith("### "):
            heading = line.lstrip("#").strip()
            current = None
            for key, field_name in SECTION_KEYS.items():
                if key.lower() in heading.lower():
                    current = field_name
                    break
            continue
        lower = line.lower()
        if lower.startswith("topics:") or lower.startswith("主题:") or lower.startswith("主题："):
            raw_topics = re.split(r"[:：]", line, maxsplit=1)[1]
            topics = [t.strip() for t in re.split(r"[,，、;；]", raw_topics) if t.strip()]
            continue
        if lower.startswith("company:") or lower.startswith("公司:"):
            company = re.split(r"[:：]", line, maxsplit=1)[1].strip()
            continue
        if lower.startswith("role:") or lower.startswith("岗位:"):
            role = re.split(r"[:：]", line, maxsplit=1)[1].strip()
            continue
        if lower.startswith("round:") or lower.startswith("轮次:"):
            round_name = re.split(r"[:：]", line, maxsplit=1)[1].strip()
            continue

        match = BULLET_RE.match(line)
        if match and current:
            sections[current].append(match.group(1).strip())
        elif current and not line.startswith(">"):
            sections[current].append(line)

    return MemoryCard(
        type="interview_record",
        company=company,
        role=role,
        round=round_name,
        topics=topics,
        questions=sections["questions"],
        answers=sections["answers"],
        feedback=sections["feedback"],
        weak_points=sections["weak_points"],
        source="markdown_import",
        raw_text=text if not sections["questions"] else "",
    )


def parse_import_file(path: str | Path) -> MemoryCard:
    p = Path(path).expanduser()
    if not p.exists():
        raise FileNotFoundError(f"Input file not found: {p}")
    text = p.read_text(encoding="utf-8")
    if p.suffix.lower() == ".json":
        data = json.loads(text)
        if isinstance(data, dict) and "cards" in data and isinstance(data["cards"], list):
            raise ValueError("JSON file contains multiple cards; import them one by one or use the API.")
        card = MemoryCard.from_dict(data)
        card.source = "json_import" if card.source == "manual" else card.source
        return card
    return parse_markdown_text(text)
