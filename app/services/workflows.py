import time
import uuid
from datetime import datetime, timezone

from app.config import settings
from app.models import (
    ActionStatus,
    Citation,
    Decision,
    Meeting,
    MeetingIn,
    MeetingReport,
    OpenQuestion,
    QueryOut,
    TraceOut,
)
from app.services.llm import LLMService
from app.services.rag import RetrievalService
from app.services.storage import MeetingStorage, UsageLimitExceeded


class WorkflowRateLimitError(Exception):
    pass


class WorkflowInputError(Exception):
    pass


def _validate_transcript(transcript: str) -> None:
    if len(transcript) > settings.max_transcript_chars:
        raise WorkflowInputError(
            f"Transcript exceeds the {settings.max_transcript_chars:,}-character limit."
        )


def _validate_question(question: str) -> None:
    if len(question) > settings.max_query_chars:
        raise WorkflowInputError(
            f"Question exceeds the {settings.max_query_chars:,}-character limit."
        )


async def analyze_meeting(
    payload: MeetingIn,
    context: dict,
    storage: MeetingStorage,
    llm: LLMService,
) -> Meeting:
    _validate_transcript(payload.transcript)
    try:
        storage.reserve_account_usage(
            context["organization_id"],
            "meeting_analysis",
            settings.max_daily_meeting_analyses,
        )
    except UsageLimitExceeded as exc:
        raise WorkflowRateLimitError(str(exc)) from exc

    meeting_id = str(uuid.uuid4())
    report = await llm.extract_report(payload.transcript, meeting_id)
    meeting = Meeting(
        id=meeting_id,
        organization_id=context["organization_id"],
        title=payload.title,
        meeting_date=payload.meeting_date or datetime.now(timezone.utc),
        participants=payload.participants,
        transcript=payload.transcript,
        report=report,
        created_at=datetime.now(timezone.utc),
    )
    storage.save_meeting(
        meeting,
        RetrievalService(storage).chunk_transcript(payload.transcript),
    )
    return meeting


async def answer_historical_question(
    question: str,
    context: dict,
    storage: MeetingStorage,
    llm: LLMService,
    meeting_ids: list[str] | None = None,
) -> QueryOut:
    _validate_question(question)
    try:
        storage.reserve_account_usage(
            context["organization_id"],
            "rag_question",
            settings.max_daily_rag_questions,
        )
    except UsageLimitExceeded as exc:
        raise WorkflowRateLimitError(str(exc)) from exc

    trace_id = str(uuid.uuid4())
    started = time.perf_counter()
    rag = RetrievalService(storage)
    results = rag.retrieve(
        context["organization_id"],
        question,
        meeting_ids,
        limit=5 if settings.llm_api_key else 1,
    )
    answer, found, tokens = await llm.answer_question(question, results)
    citations = (
        [
            Citation(
                meeting_id=result["meeting_id"],
                meeting_title=result["title"],
                chunk_id=result["id"],
                excerpt=result["chunk_text"][:500],
                similarity=float(result["retrieval_score"]),
            )
            for result in results
        ]
        if found
        else []
    )
    storage.save_trace(
        TraceOut(
            id=trace_id,
            workflow_name="historical_qa",
            selected_tool="hybrid_retrieval",
            approval_status="not_required",
            execution_status="completed" if found else "abstained",
            latency_ms=int((time.perf_counter() - started) * 1000),
            token_consumption=tokens,
            estimated_cost=round(tokens * 0.0000002, 8),
            details={"retrieved_chunks": len(results), "found": found},
            created_at=datetime.now(timezone.utc),
            organization_id=context["organization_id"],
        )
    )
    return QueryOut(answer=answer, citations=citations, found=found, trace_id=trace_id)


def update_action_item(
    meeting_id: str,
    action_id: str,
    status: ActionStatus,
    context: dict,
    storage: MeetingStorage,
) -> bool:
    return storage.update_action_status(
        meeting_id, action_id, context["organization_id"], status
    )


async def draft_follow_up(
    meeting_id: str,
    recipient: str | None,
    tone: str,
    context: dict,
    storage: MeetingStorage,
    llm: LLMService,
) -> dict | None:
    meeting = storage.get_meeting(meeting_id, context["organization_id"])
    if not meeting:
        return None
    return await llm.follow_up(
        meeting.title, meeting.report, recipient, tone
    )


def seed_demo_meeting(organization_id: str, storage: MeetingStorage) -> Meeting:
    existing = storage.list_meetings(organization_id)
    if existing:
        return existing[0]

    meeting_id = str(
        uuid.uuid5(uuid.NAMESPACE_URL, f"meetbrain-ai-demo:{organization_id}")
    )
    transcript = (
        "Maya: Let's keep the current REST contract for the first release and revisit "
        "GraphQL after the public beta. Alex: Agreed. Maya will finalize the API contract "
        "and share it with the frontend team by Thursday. Jordan will complete the "
        "migration test in staging before deployment. Alex: We should confirm whether "
        "the migration tool is required for launch. The team agreed that the staging "
        "migration test must pass before the release can proceed."
    )
    meeting = Meeting(
        id=meeting_id,
        organization_id=organization_id,
        title="Engineering Sprint Planning",
        meeting_date=datetime.now(timezone.utc),
        participants=["Maya Chen", "Alex Rivera", "Jordan Taylor"],
        transcript=transcript,
        report=MeetingReport(
            summary=(
                "The team aligned on the Q3 deployment plan, agreed to keep the current "
                "REST contract for v1, and identified a staging migration test as a "
                "release dependency."
            ),
            key_decisions=[
                Decision(
                    id=f"{meeting_id}-decision-rest-v1",
                    meeting_id=meeting_id,
                    decision_description=(
                        "Keep the current REST contract for v1; revisit GraphQL after "
                        "the public beta."
                    ),
                    conditions=["Revisit after the public beta."],
                    supporting_evidence=(
                        "Let's keep the current REST contract for the first release and "
                        "revisit GraphQL after the public beta."
                    ),
                )
            ],
            action_items=[
                {
                    "id": f"{meeting_id}-action-api-contract",
                    "meeting_id": meeting_id,
                    "task_description": (
                        "Finalize the API contract and share it with the frontend team."
                    ),
                    "assigned_owner": "Maya Chen",
                    "deadline": "Thursday",
                    "status": ActionStatus.OPEN,
                    "supporting_evidence": (
                        "Maya will finalize the API contract and share it with the "
                        "frontend team by Thursday."
                    ),
                },
                {
                    "id": f"{meeting_id}-action-migration-test",
                    "meeting_id": meeting_id,
                    "task_description": "Complete the migration test in staging.",
                    "assigned_owner": "Jordan Taylor",
                    "deadline": "Before deployment",
                    "status": ActionStatus.OPEN,
                    "supporting_evidence": (
                        "Jordan will complete the migration test in staging before "
                        "deployment."
                    ),
                },
            ],
            open_questions=[
                OpenQuestion(
                    question="Is the migration tool required for launch?",
                    supporting_evidence=(
                        "We should confirm whether the migration tool is required for launch."
                    ),
                )
            ],
        ),
        created_at=datetime.now(timezone.utc),
    )
    storage.save_meeting(
        meeting,
        RetrievalService(storage).chunk_transcript(transcript),
    )
    return meeting
