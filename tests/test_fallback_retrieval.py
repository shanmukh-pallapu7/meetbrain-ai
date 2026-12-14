import pytest

from app.config import settings
from app.services.llm import LLMService
from app.services.storage import Storage
from app.services.workflows import answer_historical_question, seed_demo_meeting


@pytest.fixture
def demo(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "")
    storage = Storage(str(tmp_path / "demo.db"))
    meeting = seed_demo_meeting("engineering", storage)

    async def ask(question, account="engineering"):
        return await answer_historical_question(
            question, {"organization_id": account}, storage, LLMService(), [meeting.id]
        )

    return ask, meeting


@pytest.mark.parametrize("question", [
    "What did the board decide about Mars colony funding?",
    "Is the colony on Mars?",  # Only stopwords occur in the transcript.
    "Is it the?",
    "Does the migration fund a Mars colony?",  # One incidental content term.
    "",
    "   ",
    "?!",
])
async def test_insufficient_local_evidence(demo, question):
    ask, _ = demo
    result = await ask(question)
    assert result.answer == "No relevant information found in the meeting records"
    assert result.found is False
    assert result.citations == []


@pytest.mark.parametrize("question", [
    "Who will complete the migration test?",
    "Who is responsible for TESTING migrations?",
])
async def test_local_match_is_cited_and_account_scoped(demo, question):
    ask, meeting = demo
    result = await ask(question)
    assert result.found
    assert "Jordan will complete the migration test" in result.answer
    source, = result.citations
    assert source.meeting_id == meeting.id
    assert source.meeting_title == meeting.title
    assert source.chunk_id and source.excerpt in result.answer
    assert source.similarity >= settings.fallback_min_relevance

    other = await ask(question, "other-account")
    assert not other.found
    assert other.citations == []


async def test_configured_threshold_and_zero_overlap(demo, monkeypatch):
    ask, _ = demo
    monkeypatch.setattr(settings, "fallback_min_relevance", 1.0)
    assert not (await ask("Which migration test?")).found
    monkeypatch.setattr(settings, "fallback_min_relevance", 0.0)
    assert (await ask("Which migration test?")).found
    assert not (await ask("the Mars colony")).found


async def test_no_key_answer_checks_raw_candidates(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "")
    chunks = [{"id": "old", "chunk_text": "The migration passed testing."}]
    answer, found, tokens = await LLMService().answer_question("Who funds the colony?", chunks)
    assert (answer, found, tokens) == ("No relevant information found in the meeting records", False, 0)
