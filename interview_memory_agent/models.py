"""Data models for Interview Memory Agent."""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List

ALLOWED_TYPES = {
    "interview_record",
    "question_card",
    "review",
    "job_note",
    "skill_profile",
}

ALLOWED_SOURCES = {"manual", "markdown_import", "json_import", "mock_agent", "review_agent", "voice_transcript"}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def new_memory_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"mem_{stamp}_{secrets.token_hex(3)}"


def _clean_str(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _clean_list(values: Any) -> List[str]:
    if values is None:
        return []
    if isinstance(values, str):
        values = [values]
    result: List[str] = []
    for item in values:
        text = _clean_str(item)
        if text:
            result.append(text)
    return result


@dataclass
class MemoryCard:
    """A structured memory card — the core unit of personal interview memory."""

    id: str = field(default_factory=new_memory_id)
    type: str = "interview_record"
    company: str = ""
    role: str = ""
    round: str = ""
    topics: List[str] = field(default_factory=list)
    questions: List[str] = field(default_factory=list)
    answers: List[str] = field(default_factory=list)
    feedback: List[str] = field(default_factory=list)
    weak_points: List[str] = field(default_factory=list)
    source: str = "manual"
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)
    raw_text: str = ""

    def __post_init__(self) -> None:
        self.id = _clean_str(self.id) or new_memory_id()
        self.type = _clean_str(self.type) or "interview_record"
        if self.type not in ALLOWED_TYPES:
            raise ValueError(f"Unsupported memory type: {self.type!r}. Allowed: {sorted(ALLOWED_TYPES)}")
        self.source = _clean_str(self.source) or "manual"
        if self.source not in ALLOWED_SOURCES:
            raise ValueError(f"Unsupported source: {self.source!r}. Allowed: {sorted(ALLOWED_SOURCES)}")
        self.company = _clean_str(self.company)
        self.role = _clean_str(self.role)
        self.round = _clean_str(self.round)
        self.topics = _clean_list(self.topics)
        self.questions = _clean_list(self.questions)
        self.answers = _clean_list(self.answers)
        self.feedback = _clean_list(self.feedback)
        self.weak_points = _clean_list(self.weak_points)
        self.created_at = _clean_str(self.created_at) or utc_now_iso()
        self.updated_at = _clean_str(self.updated_at) or self.created_at
        self.raw_text = "" if self.raw_text is None else str(self.raw_text)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "company": self.company,
            "role": self.role,
            "round": self.round,
            "topics": list(self.topics),
            "questions": list(self.questions),
            "answers": list(self.answers),
            "feedback": list(self.feedback),
            "weak_points": list(self.weak_points),
            "source": self.source,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "raw_text": self.raw_text,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MemoryCard":
        if not isinstance(data, dict):
            raise ValueError("MemoryCard data must be a dict")
        return cls(
            id=data.get("id") or new_memory_id(),
            type=data.get("type", "interview_record"),
            company=data.get("company", ""),
            role=data.get("role", ""),
            round=data.get("round", ""),
            topics=data.get("topics", []),
            questions=data.get("questions", []),
            answers=data.get("answers", []),
            feedback=data.get("feedback", []),
            weak_points=data.get("weak_points", []),
            source=data.get("source", "manual"),
            created_at=data.get("created_at") or utc_now_iso(),
            updated_at=data.get("updated_at") or data.get("created_at") or utc_now_iso(),
            raw_text=data.get("raw_text", ""),
        )

    def touch(self) -> None:
        self.updated_at = utc_now_iso()

    def title(self) -> str:
        parts = [p for p in (self.company, self.role, self.round) if p]
        return " · ".join(parts) if parts else self.id
