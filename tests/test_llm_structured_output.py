import asyncio
import json
import sqlite3

import pytest

from app.config import settings
from app.models import MeetingReportExtraction
from app.services.llm import (
    LLMJSONSyntaxError,
    LLMReportValidationError,
    LLMService,
    LLMTruncatedResponseError,
)
from app.services.storage import UsageLimitExceeded

VALID_REPORT = {
    "summary": "The launch review confirmed the deployment plan.",
    "key_decisions": [
        {
            "decision_description": "Use the staged rollout.",
            "conditions": ["Complete security review first."],
            "supporting_evidence": "The team agreed to a staged rollout.",
        }
    ],
    "action_items": [
        {
            "task_description": "Send the deployment checklist.",
            "assigned_owner": None,
            "deadline": None,
            "dependencies": [],
            "supporting_evidence": "The team requested a deployment checklist.",
        }
    ],
    "open_questions": [
        {
            "question": "When will the security review finish?",
            "supporting_evidence": "The review date was not confirmed.",
        }
    ],
}


class FakeResponse:
    status_code = 200
    headers = {}

    def __init__(self, content, finish_reason="stop"):
        self.content = content
        self.finish_reason = finish_reason

    def raise_for_status(self):
        return None

    def json(self):
        return {
            "choices": [
                {
                    "message": {"content": self.content},
                    "finish_reason": self.finish_reason,
                }
            ],
            "usage": {
                "prompt_tokens": 40,
                "completion_tokens": 12,
                "total_tokens": 52,
            },
        }


@pytest.fixture
def llm_context(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_path", str(tmp_path / "llm.db"))
    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    monkeypatch.setattr(settings, "llm_model", "openai/gpt-oss-120b")
    monkeypatch.setattr(
        settings, "llm_base_url", "https://api.groq.com/openai/v1"
    )
    monkeypatch.setattr(settings, "llm_max_completion_tokens", 4_096)
    monkeypatch.setattr(settings, "max_daily_llm_calls", 100)


def install_responses(monkeypatch, response_data):
    requests = []
    responses = list(response_data)

    class Client:
        def __init__(self, timeout):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return False

        async def post(self, url, headers, json):
            requests.append({"url": url, "payload": json})
            content, finish_reason = responses.pop(0)
            return FakeResponse(content, finish_reason)

    monkeypatch.setattr("app.services.llm.httpx.AsyncClient", Client)
    return requests


def report_json():
    return json.dumps(VALID_REPORT, separators=(",", ":"))


def test_valid_structured_output_maps_only_model_extracted_fields():
    report = LLMService()._parse_report(report_json(), "meeting-123")

    assert report.summary == VALID_REPORT["summary"]
    assert report.key_decisions[0].decision_description == "Use the staged rollout."
    assert report.action_items[0].assigned_owner is None
    assert report.action_items[0].deadline is None
    assert report.action_items[0].meeting_id == "meeting-123"
    assert report.open_questions[0].question.startswith("When will")


def test_missing_comma_is_a_json_syntax_error():
    malformed = report_json().replace(',"key_decisions"', '"key_decisions"', 1)

    with pytest.raises(LLMJSONSyntaxError, match="invalid JSON"):
        LLMService()._parse_report(malformed, "meeting-123")


def test_truncated_json_is_a_json_syntax_error():
    truncated = report_json()[:-5]

    with pytest.raises(LLMJSONSyntaxError):
        LLMService()._parse_report(truncated, "meeting-123")


def test_markdown_wrapped_json_is_supported():
    report = LLMService()._parse_report(
        f"```json\n{report_json()}\n```", "meeting-123"
    )

    assert report.summary == VALID_REPORT["summary"]


def test_unescaped_quotation_mark_is_a_json_syntax_error():
    malformed = (
        '{"summary":"The team said "ship it"","key_decisions":[],"action_items":[],'
        '"open_questions":[]}'
    )

    with pytest.raises(LLMJSONSyntaxError):
        LLMService()._parse_report(malformed, "meeting-123")


def test_missing_required_pydantic_field_is_rejected():
    invalid = json.loads(report_json())
    del invalid["action_items"][0]["assigned_owner"]

    with pytest.raises(LLMReportValidationError) as error:
        LLMService()._parse_report(json.dumps(invalid), "meeting-123")

    assert ("action_items.0.assigned_owner", "missing") in error.value.issues


def test_corrective_retry_uses_generated_strict_schema(llm_context, monkeypatch):
    malformed = report_json().replace(',"key_decisions"', '"key_decisions"', 1)
    requests = install_responses(
        monkeypatch, [(malformed, "stop"), (report_json(), "stop")]
    )

    report = asyncio.run(
        LLMService().extract_report("Private transcript text.", "meeting-123")
    )

    assert report.summary == VALID_REPORT["summary"]
    assert len(requests) == 2
    first_payload, retry_payload = (
        requests[0]["payload"],
        requests[1]["payload"],
    )
    assert first_payload["response_format"]["type"] == "json_schema"
    assert first_payload["response_format"]["json_schema"]["strict"] is True
    assert (
        first_payload["response_format"]["json_schema"]["schema"]
        == MeetingReportExtraction.model_json_schema()
    )
    assert first_payload["max_completion_tokens"] == 4_096
    assert "invalid JSON" in retry_payload["messages"][0]["content"]


def test_unrecognized_model_uses_schema_guided_json_mode(
    llm_context, monkeypatch
):
    monkeypatch.setattr(settings, "llm_model", "provider/unrecognized-model")
    requests = install_responses(monkeypatch, [(report_json(), "stop")])

    asyncio.run(LLMService().extract_report("Transcript.", "meeting-123"))

    payload = requests[0]["payload"]
    assert payload["response_format"] == {"type": "json_object"}
    assert "JSON Schema" in payload["messages"][0]["content"]
    assert "assigned_owner" in payload["messages"][0]["content"]


def test_full_accepted_transcript_is_sent_without_legacy_truncation(
    llm_context, monkeypatch
):
    transcript = "A" * 20_000
    requests = install_responses(monkeypatch, [(report_json(), "stop")])

    asyncio.run(LLMService().extract_report(transcript, "meeting-123"))

    assert requests[0]["payload"]["messages"][1]["content"] == (
        f"Meeting transcript:\n{transcript}"
    )


def test_truncated_response_retries_with_larger_output_limit(llm_context, monkeypatch):
    requests = install_responses(
        monkeypatch, [('{"summary":"unfinished', "length"), (report_json(), "stop")]
    )

    report = asyncio.run(
        LLMService().extract_report("Transcript.", "meeting-123")
    )

    assert report.summary == VALID_REPORT["summary"]
    assert [request["payload"]["max_completion_tokens"] for request in requests] == [
        4_096,
        8_192,
    ]
    assert "truncated" in requests[1]["payload"]["messages"][0]["content"]


def test_diagnostics_include_metadata_without_response_or_transcript(
    llm_context, monkeypatch, caplog
):
    caplog.set_level("INFO")
    transcript = "PRIVATE_TRANSCRIPT_SHOULD_NOT_BE_LOGGED"
    response_text = "PRIVATE_RESPONSE_SHOULD_NOT_BE_LOGGED"
    install_responses(
        monkeypatch, [(response_text, "stop"), (response_text, "stop"), (response_text, "stop")]
    )

    with pytest.raises(LLMJSONSyntaxError):
        asyncio.run(LLMService().extract_report(transcript, "meeting-123"))

    assert "openai/gpt-oss-120b" in caplog.text
    assert "finish_reason=stop" in caplog.text
    assert "prompt_tokens=40" in caplog.text
    assert "completion_tokens=12" in caplog.text
    assert "category=json_syntax" in caplog.text
    assert transcript not in caplog.text
    assert response_text not in caplog.text
    assert "test-key" not in caplog.text


def test_truncated_response_at_cap_fails_explicitly(llm_context, monkeypatch):
    monkeypatch.setattr(settings, "llm_max_completion_tokens", 16_384)
    install_responses(monkeypatch, [(None, "length")])

    with pytest.raises(LLMTruncatedResponseError, match="truncated"):
        asyncio.run(LLMService().extract_report("Transcript.", "meeting-123"))


def test_exhausted_syntax_retries_raise_without_fallback(llm_context, monkeypatch):
    malformed = report_json().replace(',"key_decisions"', '"key_decisions"', 1)
    requests = install_responses(
        monkeypatch, [(malformed, "stop"), (malformed, "stop"), (malformed, "stop")]
    )

    with pytest.raises(LLMJSONSyntaxError):
        asyncio.run(
            LLMService().extract_report(
                "Transcript.", "meeting-123", max_retries=5
            )
        )

    assert len(requests) == 3


def test_usage_limit_counts_each_corrective_provider_call(
    llm_context, monkeypatch
):
    malformed = report_json().replace(',"key_decisions"', '"key_decisions"', 1)
    requests = install_responses(
        monkeypatch, [(malformed, "stop"), (report_json(), "stop")]
    )
    monkeypatch.setattr(settings, "max_daily_llm_calls", 1)

    with pytest.raises(UsageLimitExceeded):
        asyncio.run(LLMService().extract_report("Transcript.", "meeting-123"))

    assert len(requests) == 1
    with sqlite3.connect(settings.db_path) as db:
        assert db.execute(
            "SELECT count FROM daily_usage WHERE scope = 'deployment' "
            "AND meter = 'llm_call'"
        ).fetchone()[0] == 1
