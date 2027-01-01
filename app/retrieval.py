"""Hybrid lexical + semantic retrieval. Small-dataset vector fallback is deliberate."""
from collections.abc import Sequence
import json
import math
import re

from .db import Database


def chunks_from_text(text: str, size: int = 900, overlap: int = 140) -> list[str]:
    if size <= overlap or overlap < 0:
        raise ValueError("Chunk size must exceed overlap")
    clean = " ".join(text.split())
    if not clean:
        return []
    result = []
    start = 0
    while start < len(clean):
        end = min(start + size, len(clean))
        if end < len(clean):
            space = clean.rfind(" ", start + size // 2, end)
            if space != -1:
                end = space
        result.append(clean[start:end].strip())
        if end >= len(clean):
            break
        start = max(start + 1, end - overlap)
    return [c for c in result if c]


def fts_query(text: str) -> str:
    # Safe FTS MATCH expression: no raw operators or user-supplied quote tokens.
    words = re.findall(r"[\w]{2,}", text.lower(), flags=re.UNICODE)[:10]
    return " OR ".join(f'"{w}"' for w in words)


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    denom = math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))
    return sum(x * y for x, y in zip(a, b)) / denom if denom else 0.0


class Retriever:
    def __init__(self, db: Database, embedder=None):
        self.db = db
        self.embedder = embedder

    def search(self, tenant: str, question: str, top_k: int = 4) -> list[dict]:
        ranks: dict[int, dict] = {}
        for i, hit in enumerate(self.db.lexical_search(tenant, fts_query(question), 12)):
            ranks[hit["id"]] = {**hit, "rank_score": 0.40 / (i + 1)}

        if self.embedder:
            vector = self.embedder.embed_query(question)
            scored = []
            for hit in self.db.vector_candidates(tenant):
                similarity = cosine(vector, json.loads(hit["embedding"]))
                if similarity > 0.20:
                    scored.append((similarity, hit))
            scored.sort(key=lambda item: item[0], reverse=True)
            for similarity, hit in scored[:12]:
                existing = ranks.get(hit["id"], {**hit, "rank_score": 0.0})
                existing["rank_score"] += 0.60 * max(0.0, similarity)
                ranks[hit["id"]] = existing

        best = sorted(ranks.values(), key=lambda item: item["rank_score"], reverse=True)[:top_k]
        return [{"document_id": hit["document_id"], "filename": hit["filename"],
                 "chunk_index": hit["chunk_index"], "content": hit["content"],
                 "score": round(hit["rank_score"], 4)} for hit in best]
