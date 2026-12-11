import math
import re
import uuid
from collections import Counter

from app.services.storage import MeetingStorage


def _terms(text: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9]+", text.lower())


def _vector(text: str) -> dict[str, int]:
    return dict(Counter(_terms(text)))


def cosine_similarity(left: dict[str, int], right: dict[str, int]) -> float:
    dot = sum(left.get(term, 0) * right.get(term, 0) for term in set(left) & set(right))
    left_norm = math.sqrt(sum(value * value for value in left.values()))
    right_norm = math.sqrt(sum(value * value for value in right.values()))
    if not left_norm or not right_norm:
        return 0.0
    return dot / (left_norm * right_norm)


class RetrievalService:
    def __init__(self, storage: MeetingStorage):
        self.storage = storage

    def chunk_transcript(self, transcript: str, chunk_words: int = 180):
        chunks = []
        words = transcript.split()
        offset = 0
        for index in range(0, len(words), chunk_words):
            chunk_words_text = words[index : index + chunk_words]
            text = " ".join(chunk_words_text)
            chunks.append(
                {
                    "id": str(uuid.uuid4()),
                    "text": text,
                    "offset": offset,
                    "embedding": _vector(text),
                }
            )
            offset += len(text) + 1
        return chunks

    def retrieve(
        self,
        organization_id: str,
        question: str,
        meeting_ids: list[str] | None = None,
        limit: int = 5,
    ):
        chunks = self.storage.get_chunks(organization_id, meeting_ids)
        query_vector = _vector(question)
        scored = []
        question_terms = set(_terms(question))
        for chunk in chunks:
            chunk_vector = _vector(chunk["chunk_text"])
            semantic = cosine_similarity(query_vector, chunk_vector)
            chunk_terms = set(_terms(chunk["chunk_text"]))
            bm25 = len(question_terms & chunk_terms) / max(1, len(question_terms))
            score = 0.65 * semantic + 0.35 * bm25
            if score > 0:
                scored.append((score, chunk))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [
            {"retrieval_score": round(score, 4), **chunk}
            for score, chunk in scored[:limit]
        ]
