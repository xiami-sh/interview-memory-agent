"""SQLite-backed local storage for memory cards."""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from .models import MemoryCard, utc_now_iso
from .srs import next_review


def default_home() -> Path:
    return Path(os.environ.get("IMA_HOME", str(Path.home() / ".interview-memory-agent"))).expanduser()


class MemoryStore:
    """Local-first store. All data stays in a single SQLite database under home."""

    def __init__(self, home: Optional[Path | str] = None, db_path: Optional[Path | str] = None):
        self.home = Path(home).expanduser() if home is not None else default_home()
        self.home.mkdir(parents=True, exist_ok=True)
        self.db_path = Path(db_path).expanduser() if db_path is not None else self.home / "memory.db"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    type TEXT NOT NULL,
                    company TEXT NOT NULL DEFAULT '',
                    role TEXT NOT NULL DEFAULT '',
                    round TEXT NOT NULL DEFAULT '',
                    topics TEXT NOT NULL DEFAULT '[]',
                    questions TEXT NOT NULL DEFAULT '[]',
                    answers TEXT NOT NULL DEFAULT '[]',
                    feedback TEXT NOT NULL DEFAULT '[]',
                    weak_points TEXT NOT NULL DEFAULT '[]',
                    source TEXT NOT NULL DEFAULT 'manual',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    raw_text TEXT NOT NULL DEFAULT ''
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_type ON memories(type)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_company ON memories(company)")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS review_schedule (
                    memory_id TEXT PRIMARY KEY,
                    repetitions INTEGER NOT NULL DEFAULT 0,
                    interval_days INTEGER NOT NULL DEFAULT 1,
                    ease REAL NOT NULL DEFAULT 2.5,
                    due_at TEXT NOT NULL,
                    last_reviewed_at TEXT
                )
                """
            )

    @staticmethod
    def _row_to_card(row: sqlite3.Row) -> MemoryCard:
        return MemoryCard(
            id=row["id"],
            type=row["type"],
            company=row["company"],
            role=row["role"],
            round=row["round"],
            topics=json.loads(row["topics"]),
            questions=json.loads(row["questions"]),
            answers=json.loads(row["answers"]),
            feedback=json.loads(row["feedback"]),
            weak_points=json.loads(row["weak_points"]),
            source=row["source"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            raw_text=row["raw_text"],
        )

    def add(self, card: MemoryCard, overwrite: bool = False) -> MemoryCard:
        data = card.to_dict()
        with self._connect() as conn:
            try:
                conn.execute(
                    """
                    INSERT INTO memories (id, type, company, role, round, topics, questions, answers,
                                          feedback, weak_points, source, created_at, updated_at, raw_text)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        data["id"], data["type"], data["company"], data["role"], data["round"],
                        json.dumps(data["topics"], ensure_ascii=False),
                        json.dumps(data["questions"], ensure_ascii=False),
                        json.dumps(data["answers"], ensure_ascii=False),
                        json.dumps(data["feedback"], ensure_ascii=False),
                        json.dumps(data["weak_points"], ensure_ascii=False),
                        data["source"], data["created_at"], data["updated_at"], data["raw_text"],
                    ),
                )
            except sqlite3.IntegrityError as exc:
                if not overwrite:
                    raise ValueError(f"Memory already exists: {card.id}") from exc
                conn.execute(
                    """
                    UPDATE memories SET type=?, company=?, role=?, round=?, topics=?, questions=?,
                        answers=?, feedback=?, weak_points=?, source=?, created_at=?, updated_at=?, raw_text=?
                    WHERE id=?
                    """,
                    (
                        data["type"], data["company"], data["role"], data["round"],
                        json.dumps(data["topics"], ensure_ascii=False),
                        json.dumps(data["questions"], ensure_ascii=False),
                        json.dumps(data["answers"], ensure_ascii=False),
                        json.dumps(data["feedback"], ensure_ascii=False),
                        json.dumps(data["weak_points"], ensure_ascii=False),
                        data["source"], data["created_at"], data["updated_at"], data["raw_text"], data["id"],
                    ),
                )
        return card

    def get(self, memory_id: str) -> Optional[MemoryCard]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
        return self._row_to_card(row) if row else None

    def update(self, card: MemoryCard) -> MemoryCard:
        card.touch()
        data = card.to_dict()
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE memories SET type=?, company=?, role=?, round=?, topics=?, questions=?,
                    answers=?, feedback=?, weak_points=?, source=?, created_at=?, updated_at=?, raw_text=?
                WHERE id=?
                """,
                (
                    data["type"], data["company"], data["role"], data["round"],
                    json.dumps(data["topics"], ensure_ascii=False),
                    json.dumps(data["questions"], ensure_ascii=False),
                    json.dumps(data["answers"], ensure_ascii=False),
                    json.dumps(data["feedback"], ensure_ascii=False),
                    json.dumps(data["weak_points"], ensure_ascii=False),
                    data["source"], data["created_at"], data["updated_at"], data["raw_text"], data["id"],
                ),
            )
            if cur.rowcount == 0:
                raise KeyError(f"Memory not found: {card.id}")
        return card

    def delete(self, memory_id: str) -> bool:
        with self._connect() as conn:
            conn.execute("DELETE FROM review_schedule WHERE memory_id = ?", (memory_id,))
            cur = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        return cur.rowcount > 0

    @staticmethod
    def _row_to_schedule(row: sqlite3.Row) -> Dict[str, object]:
        return {
            "memory_id": row["memory_id"],
            "repetitions": row["repetitions"],
            "interval_days": row["interval_days"],
            "ease": row["ease"],
            "due_at": row["due_at"],
            "last_reviewed_at": row["last_reviewed_at"],
        }

    def get_schedule(self, memory_id: str) -> Optional[Dict[str, object]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM review_schedule WHERE memory_id = ?", (memory_id,)).fetchone()
        return self._row_to_schedule(row) if row else None

    def ensure_schedule(self, memory_id: str) -> Dict[str, object]:
        existing = self.get_schedule(memory_id)
        if existing:
            return existing
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO review_schedule (memory_id, repetitions, interval_days, ease, due_at, last_reviewed_at) "
                "VALUES (?, 0, 1, 2.5, ?, NULL)",
                (memory_id, now),
            )
        return self.get_schedule(memory_id)  # type: ignore[return-value]

    def due_memories(self, now_iso: Optional[str] = None) -> List[Tuple[MemoryCard, Dict[str, object]]]:
        now_iso = now_iso or utc_now_iso()
        cards = [c for c in self.list() if c.type != "review"]
        for card in cards:
            self.ensure_schedule(card.id)
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM review_schedule WHERE due_at <= ? ORDER BY due_at ASC", (now_iso,)
            ).fetchall()
        result: List[Tuple[MemoryCard, Dict[str, object]]] = []
        for row in rows:
            card = self.get(row["memory_id"])
            if card:
                result.append((card, self._row_to_schedule(row)))
        return result

    def mark_reviewed(self, memory_id: str, quality: int) -> Dict[str, object]:
        if self.get(memory_id) is None:
            raise KeyError(f"Memory not found: {memory_id}")
        state = self.ensure_schedule(memory_id)
        reps, interval, ease, due_at = next_review(
            int(state["repetitions"]), int(state["interval_days"]), float(state["ease"]), quality
        )
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                "UPDATE review_schedule SET repetitions=?, interval_days=?, ease=?, due_at=?, last_reviewed_at=? WHERE memory_id=?",
                (reps, interval, ease, due_at, now, memory_id),
            )
        return self.get_schedule(memory_id)  # type: ignore[return-value]

    def list(self, type: Optional[str] = None, company: Optional[str] = None, limit: Optional[int] = None) -> List[MemoryCard]:
        query = "SELECT * FROM memories"
        clauses: List[str] = []
        params: List[object] = []
        if type:
            clauses.append("type = ?")
            params.append(type)
        if company:
            clauses.append("company LIKE ?")
            params.append(f"%{company}%")
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY created_at DESC, id DESC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(int(limit))
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_card(r) for r in rows]

    def all(self) -> List[MemoryCard]:
        return self.list()

    def count(self) -> int:
        with self._connect() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0])

    def delete_many(self, ids: Iterable[str]) -> int:
        ids = list(ids)
        if not ids:
            return 0
        placeholders = ",".join("?" for _ in ids)
        with self._connect() as conn:
            cur = conn.execute(f"DELETE FROM memories WHERE id IN ({placeholders})", ids)
        return cur.rowcount
