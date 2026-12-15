"""Local hybrid retrieval: tags + keyword overlap + hashing-vector cosine."""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Set

from .models import MemoryCard
from .storage import MemoryStore

WORD_RE = re.compile(r"[a-z0-9_+#.-]+")
CJK_RE = re.compile(r"[一-鿿]+")
DEFAULT_DIM = 256


def tokenize(text: str) -> Set[str]:
    text = (text or "").lower()
    tokens: Set[str] = set(WORD_RE.findall(text))
    for run in CJK_RE.findall(text):
        if len(run) == 1:
            tokens.add(run)
        for i in range(len(run) - 1):
            tokens.add(run[i : i + 2])
    return tokens


class HashingEmbedder:
    """Deterministic local hashing embedder; no external model required."""

    def __init__(self, dim: int = DEFAULT_DIM):
        self.dim = dim

    def embed(self, tokens: Set[str]) -> List[float]:
        vec = [0.0] * self.dim
        for token in tokens:
            digest = hashlib.md5(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self.dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[index] += sign
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    return float(sum(x * y for x, y in zip(a, b)))


def card_text(card: MemoryCard) -> str:
    parts = [
        card.company, card.role, card.round,
        " ".join(card.topics), " ".join(card.questions), " ".join(card.answers),
        " ".join(card.feedback), " ".join(card.weak_points), card.raw_text,
    ]
    return " ".join(p for p in parts if p)


@dataclass
class SearchResult:
    card: MemoryCard
    score: float
    reasons: List[str]


class HybridRetriever:
    def __init__(self, store: MemoryStore, embedder: Optional[HashingEmbedder] = None):
        self.store = store
        self.embedder = embedder or HashingEmbedder()

    def search(self, query: str, k: int = 5, type: Optional[str] = None, exclude_id: Optional[str] = None,
               cards: Optional[List[MemoryCard]] = None) -> List[SearchResult]:
        q_tokens = tokenize(query)
        q_vec = self.embedder.embed(q_tokens)
        pool = cards if cards is not None else self.store.list(type=type)
        results: List[SearchResult] = []
        for card in pool:
            if exclude_id and card.id == exclude_id:
                continue
            topic_tokens = tokenize(" ".join(card.topics))
            text_tokens = tokenize(card_text(card))
            if not q_tokens:
                tag_score = keyword_score = semantic = 0.0
            else:
                tag_score = len(q_tokens & topic_tokens) / max(1, len(q_tokens))
                keyword_score = len(q_tokens & text_tokens) / max(1, len(q_tokens))
                semantic = max(0.0, cosine(q_vec, self.embedder.embed(text_tokens)))
            score = round(0.35 * tag_score + 0.35 * keyword_score + 0.30 * semantic, 4)
            reasons: List[str] = []
            matched_topic_names = [t for t in card.topics if tokenize(t) & q_tokens]
            if matched_topic_names:
                reasons.append("topic: " + ", ".join(matched_topic_names[:4]))
            matched_words = sorted(q_tokens & text_tokens, key=lambda x: (-len(x), x))
            if matched_words and not matched_topic_names:
                reasons.append("keyword: " + ", ".join(matched_words[:4]))
            reasons.append(f"semantic: {semantic:.3f}")
            results.append(SearchResult(card=card, score=score, reasons=reasons))
        results.sort(key=lambda r: (r.score, r.card.updated_at, r.card.id), reverse=True)
        return results[:k]

    def search_card(self, card: MemoryCard, k: int = 4) -> List[SearchResult]:
        return self.search(card_text(card), k=k, exclude_id=card.id)
