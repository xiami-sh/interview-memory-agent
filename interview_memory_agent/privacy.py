"""Privacy helpers: local redaction, audit logging and cloud-call guard."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .models import MemoryCard, utc_now_iso

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_CN_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
ID_CARD_RE = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
URL_RE = re.compile(r"https?://[^\s]+")


class PrivacyError(RuntimeError):
    """Raised when an external model call is attempted without explicit consent."""


@dataclass
class RedactionResult:
    text: str
    counts: Dict[str, int] = field(default_factory=dict)

    @property
    def total(self) -> int:
        return sum(self.counts.values())


def redact_text(text: str) -> RedactionResult:
    """Redact common personal identifiers from text."""
    if not text:
        return RedactionResult("", {})
    counts: Dict[str, int] = {}
    value = text
    for name, pattern, token in (
        ("email", EMAIL_RE, "[EMAIL]"),
        ("phone", PHONE_CN_RE, "[PHONE]"),
        ("id_card", ID_CARD_RE, "[ID]"),
        ("url", URL_RE, "[URL]"),
    ):
        value, n = pattern.subn(token, value)
        if n:
            counts[name] = n
    return RedactionResult(value, counts)


def redact_list(values: List[str]) -> Tuple[List[str], Dict[str, int]]:
    result: List[str] = []
    counts: Dict[str, int] = {}
    for item in values:
        r = redact_text(item)
        result.append(r.text)
        for k, v in r.counts.items():
            counts[k] = counts.get(k, 0) + v
    return result, counts


def redact_card(card: MemoryCard, anonymize_company: bool = False) -> tuple[MemoryCard, Dict[str, int]]:
    """Return a redacted copy of a memory card for external model prompts."""
    counts: Dict[str, int] = {}
    company = "[COMPANY]" if anonymize_company and card.company else redact_text(card.company).text
    role = redact_text(card.role).text
    round_name = redact_text(card.round).text
    topics, c1 = redact_list(card.topics)
    questions, c2 = redact_list(card.questions)
    answers, c3 = redact_list(card.answers)
    feedback, c4 = redact_list(card.feedback)
    weak_points, c5 = redact_list(card.weak_points)
    raw = redact_text(card.raw_text).text
    for c in (c1, c2, c3, c4, c5):
        for k, v in c.items():
            counts[k] = counts.get(k, 0) + v
    for k, v in redact_text(card.company).counts.items():
        if not anonymize_company:
            counts[k] = counts.get(k, 0) + v
    out = MemoryCard(
        id=card.id,
        type=card.type,
        company=company,
        role=role,
        round=round_name,
        topics=topics,
        questions=questions,
        answers=answers,
        feedback=feedback,
        weak_points=weak_points,
        source=card.source,
        created_at=card.created_at,
        updated_at=card.updated_at,
        raw_text=raw,
    )
    return out, counts


class AuditLog:
    """Append-only local audit log for external model calls and exports."""

    def __init__(self, home: Path | str):
        self.path = Path(home).expanduser() / "audit.log"

    def append(self, event: str, **details: Any) -> None:
        record = {"time": utc_now_iso(), "event": event, **details}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    def tail(self, n: int = 20) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()[-n:]
        out: List[Dict[str, Any]] = []
        for line in lines:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return out


def require_cloud_consent(allow_cloud: bool, env_flag: Optional[str] = None) -> None:
    """External model backends must be explicitly enabled."""
    import os

    env_ok = os.environ.get("IMA_ALLOW_CLOUD", "").lower() in {"1", "true", "yes", "on"}
    if not allow_cloud and not env_ok:
        raise PrivacyError(
            "External model call blocked. Pass --allow-cloud or set IMA_ALLOW_CLOUD=1 after confirming what data will be sent."
        )
