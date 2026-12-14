import math
import re
import uuid
from collections import Counter

from app.config import settings
from app.services.storage import MeetingStorage


_STOPWORDS = frozenset("""
    a about after again all am an and any are as at be because been before being
    between both but by can could did do does doing during each for from had has
    have having he her here him his how i if in into is it its just me more most
    must my of on or our out over please she should so some such than that the
    their them then there these they this those through to under until up us was
    we were what when where which while who whom whose why will with would you your
    happen happens happened no nor not only really say tell very
    s t re ve ll d m
""".split())

# Canonical forms for common meeting vocabulary and its inflections.
_TERM_FORMS = {
    "tests": "test", "tested": "test", "testing": "test",
    "migrate": "migration", "migrating": "migration", "migrations": "migration",
    "approved": "approve", "approval": "approve", "approves": "approve",
    "deadlines": "deadline", "due": "deadline",
    "owner": "own", "owns": "own", "responsible": "own",
    "deploy": "deployment", "deployed": "deployment", "deploying": "deployment",
}


def _raw_vector(text: str) -> dict[str, int]:
    return dict(Counter(re.findall(r"[A-Za-z0-9]+", text.lower())))


def term_vector(text: str) -> dict[str, int]:
    normalized = re.sub(r"\bmov(?:e|es|ed|ing) forward\b", "proceed", text.casefold())
    terms = re.findall(r"[^\W_]+", normalized)
    return dict(Counter(
        _TERM_FORMS.get(term, term) for term in terms if term not in _STOPWORDS
    ))


def cosine_similarity(left: dict[str, int], right: dict[str, int]) -> float:
    dot = sum(left.get(term, 0) * right.get(term, 0) for term in set(left) & set(right))
    left_norm = math.sqrt(sum(value * value for value in left.values()))
    right_norm = math.sqrt(sum(value * value for value in right.values()))
    if not left_norm or not right_norm:
        return 0.0
    return dot / (left_norm * right_norm)


def _relevance(
    query: dict[str, int], candidate: dict[str, int], coverage_weight: float
) -> float:
    overlap = query.keys() & candidate.keys()
    if not overlap:
        return 0.0
    coverage = len(overlap) / len(query)
    return coverage_weight * coverage + (1 - coverage_weight) * cosine_similarity(query, candidate)


def fallback_score(question_vector: dict[str, int], text: str) -> float:
    score = _relevance(question_vector, term_vector(text), coverage_weight=0.65)
    return score if score >= settings.fallback_min_relevance else 0.0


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
                    "embedding": _raw_vector(text),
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
        local = not settings.llm_api_key
        query_vector = term_vector(question) if local else _raw_vector(question)
        scored = []
        for chunk in chunks:
            text = chunk["chunk_text"]
            if local:
                score = fallback_score(query_vector, text)
            else:
                score = _relevance(query_vector, _raw_vector(text), coverage_weight=0.35)
            if score > 0:
                scored.append((score, chunk))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [
            {"retrieval_score": round(score, 4), **chunk}
            for score, chunk in scored[:limit]
        ]
