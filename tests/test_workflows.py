import asyncio
import sqlite3

import httpx
import pytest

from app.config import settings
from app.models import ActionStatus, MeetingIn
from app.services.auth import AuthService
from app.services.database import create_storage
from app.services.llm import LLMProviderError, LLMService
from app.services.storage import Storage, UsageLimitExceeded
from app.services.workflows import (
    WorkflowInputError,
    WorkflowRateLimitError,
    analyze_meeting,
    answer_historical_question,
    draft_follow_up,
    seed_demo_meeting,
    update_action_item,
)


@pytest.fixture
def workflow_context(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_path", str(tmp_path / "workflow.db"))
    monkeypatch.setattr(settings, "llm_api_key", "")
    monkeypatch.setattr(settings, "max_transcript_chars", 50_000)
    monkeypatch.setattr(settings, "max_query_chars", 2_000)
    monkeypatch.setattr(settings, "max_daily_meeting_analyses", 5)
    monkeypatch.setattr(settings, "max_daily_rag_questions", 20)
    monkeypatch.setattr(settings, "max_daily_llm_calls", 100)
    return Storage(settings.db_path), LLMService()


def test_direct_analysis_obeys_account_context_and_daily_limit(
    workflow_context, monkeypatch
):
    storage, llm = workflow_context
    monkeypatch.setattr(settings, "max_daily_meeting_analyses", 1)
    payload = MeetingIn(
        title="Planning",
        transcript="We agreed to keep the launch plan private.",
        organization_id="attacker-selected-org",
    )
    context = {"organization_id": "account-a"}

    meeting = asyncio.run(analyze_meeting(payload, context, storage, llm))

    assert meeting.organization_id == "account-a"
    assert storage.list_meetings("attacker-selected-org") == []
    with pytest.raises(WorkflowRateLimitError):
        asyncio.run(analyze_meeting(payload, context, storage, llm))


def test_transcript_and_question_limits_are_enforced(workflow_context, monkeypatch):
    storage, llm = workflow_context
    context = {"organization_id": "account-a"}
    monkeypatch.setattr(settings, "max_transcript_chars", 5)

    with pytest.raises(WorkflowInputError, match="5-character limit"):
        asyncio.run(
            analyze_meeting(
                MeetingIn(title="Long transcript", transcript="123456"),
                context,
                storage,
                llm,
            )
        )

    monkeypatch.setattr(settings, "max_query_chars", 4)
    with pytest.raises(WorkflowInputError, match="4-character limit"):
        asyncio.run(
            answer_historical_question("12345", context, storage, llm)
        )


def test_retrieval_action_items_and_follow_up_are_account_scoped(workflow_context):
    storage, llm = workflow_context
    meeting = asyncio.run(
        analyze_meeting(
            MeetingIn(
                title="Private planning",
                transcript=(
                    "The team agreed to retain the private launch plan. "
                    "Please follow up on the deployment by Friday."
                ),
            ),
            {"organization_id": "account-a"},
            storage,
            llm,
        )
    )

    own_result = asyncio.run(
        answer_historical_question(
            "What is the launch plan?",
            {"organization_id": "account-a"},
            storage,
            llm,
        )
    )
    assert own_result.found is True
    assert own_result.citations

    result = asyncio.run(
        answer_historical_question(
            "What is the private launch plan?",
            {"organization_id": "account-b"},
            storage,
            llm,
        )
    )
    assert result.found is False
    assert result.citations == []
    assert storage.list_action_items("account-b") == []
    assert (
        asyncio.run(
            draft_follow_up(
                meeting.id,
                None,
                "professional",
                {"organization_id": "account-b"},
                storage,
                llm,
            )
        )
        is None
    )
    action = meeting.report.action_items[0]
    draft = asyncio.run(
        draft_follow_up(
            meeting.id,
            "Asha",
            "professional",
            {"organization_id": "account-a"},
            storage,
            llm,
        )
    )
    assert draft and "Asha" in draft["body"]
    assert update_action_item(
        meeting.id,
        action.id,
        ActionStatus.DONE,
        {"organization_id": "account-a"},
        storage,
    )
    assert storage.get_meeting(meeting.id, "account-a").report.action_items[0].status == (
        ActionStatus.DONE
    )

    assert not update_action_item(
        meeting.id,
        action.id,
        ActionStatus.DONE,
        {"organization_id": "account-b"},
        storage,
    )
    assert storage.get_meeting(meeting.id, "account-a").report.action_items[0].status == (
        ActionStatus.DONE
    )


def test_cross_account_delete_does_not_remove_private_retrieval_chunks(
    workflow_context,
):
    storage, llm = workflow_context
    meeting = asyncio.run(
        analyze_meeting(
            MeetingIn(
                title="Private notes",
                transcript="The launch codename is Juniper.",
            ),
            {"organization_id": "account-a"},
            storage,
            llm,
        )
    )

    assert storage.delete_meeting(meeting.id, "account-b") is False
    assert storage.get_meeting(meeting.id, "account-a") is not None
    assert storage.get_chunks("account-a")


def test_demo_sessions_get_distinct_workspaces(workflow_context):
    storage, _ = workflow_context
    auth = AuthService(settings.db_path)

    first = auth.create_demo_session()
    second = auth.create_demo_session()
    first_meeting = seed_demo_meeting(first["user"]["organization_id"], storage)
    second_meeting = seed_demo_meeting(second["user"]["organization_id"], storage)

    assert first["user"]["organization_id"] != second["user"]["organization_id"]
    assert first_meeting.id != second_meeting.id
    assert storage.list_meetings(first["user"]["organization_id"]) == [first_meeting]
    assert storage.list_meetings(second["user"]["organization_id"]) == [second_meeting]


def test_internal_llm_retries_consume_deployment_quota(
    workflow_context, monkeypatch
):
    storage, _ = workflow_context
    calls = 0

    class Response:
        status_code = 200
        headers = {}

        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "not valid report JSON"}}]}

    class Client:
        def __init__(self, timeout):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return False

        async def post(self, url, headers, json):
            nonlocal calls
            calls += 1
            return Response()

    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    monkeypatch.setattr(settings, "max_daily_llm_calls", 2)
    monkeypatch.setattr("app.services.llm.httpx.AsyncClient", Client)

    with pytest.raises(UsageLimitExceeded):
        asyncio.run(
            LLMService().extract_report(
                "We agreed to keep the launch plan private.",
                "meeting-id",
                max_retries=5,
            )
        )

    assert calls == 2
    with sqlite3.connect(settings.db_path) as db:
        assert db.execute(
            "SELECT count FROM daily_usage WHERE scope = 'deployment' "
            "AND meter = 'llm_call'"
        ).fetchone()[0] == 2


def test_llm_provider_errors_are_reported_without_raw_transport_details(
    workflow_context, monkeypatch
):
    _, _ = workflow_context

    class Client:
        def __init__(self, timeout):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return False

        async def post(self, url, headers, json):
            raise httpx.ConnectError("private transport detail")

    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    monkeypatch.setattr("app.services.llm.httpx.AsyncClient", Client)

    with pytest.raises(LLMProviderError, match="provider request failed") as error:
        asyncio.run(
            LLMService().answer_question(
                "What was decided?",
                [{"id": "chunk-a", "chunk_text": "The launch was approved."}],
            )
        )

    assert "private transport detail" not in str(error.value)


def test_unsupported_database_backend_fails_explicitly(monkeypatch):
    monkeypatch.setattr(settings, "db_backend", "postgresql")

    with pytest.raises(ValueError, match="Only SQLite is currently implemented"):
        create_storage()


def test_draft_and_report_export_preserve_explicit_conditions(workflow_context):
    from app.ui.components import report_markdown

    storage, llm = workflow_context
    meeting = seed_demo_meeting("conditional-demo", storage)
    decision = meeting.report.key_decisions[0]
    decision.decision_description = "Release the synthetic build."
    decision.conditions = ["Only after staging approval."]
    draft = asyncio.run(llm.follow_up(meeting.title, meeting.report, None, "professional"))
    assert decision.conditions[0] in draft["body"]
    assert decision.conditions[0] in report_markdown(meeting)
