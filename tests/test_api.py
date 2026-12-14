import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_path", str(tmp_path / "test.db"))
    monkeypatch.setattr(settings, "llm_api_key", "")
    monkeypatch.setattr(settings, "auth_token", "")
    monkeypatch.setattr(settings, "require_auth", False)
    with TestClient(app) as test_client:
        yield test_client


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_create_list_retrieve_delete(client):
    payload = {
        "title": "Architecture Review",
        "participants": ["Asha", "Ben"],
        "transcript": (
            "Asha: We agreed to use PostgreSQL. Ben: Please follow up on migration by Friday. "
            "Is the rollback plan approved?"
        ),
        "organization_id": "org-a",
    }
    response = client.post("/api/v1/meetings", json=payload)
    assert response.status_code == 201
    meeting = response.json()
    assert meeting["report"]["summary"]
    assert meeting["report"]["action_items"]

    response = client.get("/api/v1/meetings")
    assert response.status_code == 200
    assert len(response.json()) == 1

    response = client.get(f"/api/v1/meetings/{meeting['id']}")
    assert response.status_code == 200

    response = client.delete(f"/api/v1/meetings/{meeting['id']}")
    assert response.status_code == 204


def test_create_multiple_meetings_with_chunks(client):
    for title in ("First meeting", "Second meeting"):
        response = client.post(
            "/api/v1/meetings",
            json={"title": title, "transcript": f"Notes for {title}."},
        )
        assert response.status_code == 201


def test_create_meeting_uses_required_llm_report_fields(client, monkeypatch):
    from app.api import llm
    from app.services.llm import LLMCompletion

    requests = []

    async def mock_chat(prompt, temperature, **kwargs):
        requests.append((prompt, kwargs))
        return LLMCompletion(
            content=(
                '{"summary":"Review complete","key_decisions":[],"action_items":['
                '{"task_description":"Send meeting notes","assigned_owner":"Asha",'
                '"deadline":"Friday","dependencies":[],"supporting_evidence":"Asha will send notes by Friday."}'
                '],"open_questions":[]}'
            ),
            finish_reason="stop",
        )

    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    monkeypatch.setattr(llm, "_chat", mock_chat)
    response = client.post(
        "/api/v1/meetings",
        json={"title": "Review", "transcript": "Asha will send notes by Friday."},
    )

    assert response.status_code == 201
    assert (
        response.json()["report"]["action_items"][0]["task_description"]
        == "Send meeting notes"
    )
    request_options = requests[0][1]
    assert request_options["response_format"]["type"] == "json_schema"
    assert request_options["response_format"]["json_schema"]["strict"] is True
    assert request_options["max_completion_tokens"] == settings.llm_max_completion_tokens


def test_groq_rate_limit_returns_actionable_429_without_retry(client, monkeypatch):
    from app.api import llm
    from app.services.llm import LLMRateLimitError

    calls = 0

    async def rate_limited_chat(prompt, temperature, **kwargs):
        nonlocal calls
        calls += 1
        raise LLMRateLimitError("8")

    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    monkeypatch.setattr(llm, "_chat", rate_limited_chat)
    response = client.post(
        "/api/v1/meetings",
        json={"title": "Review", "transcript": "Meeting notes."},
    )

    assert response.status_code == 429
    assert "Groq rate limit or usage quota" in response.json()["detail"]
    assert response.headers["retry-after"] == "8"
    assert calls == 1


def test_meeting_provider_failure_is_reported_without_fallback(client, monkeypatch):
    from app.api import llm
    from app.services.llm import LLMProviderError

    async def failing_chat(prompt, temperature, **kwargs):
        raise LLMProviderError("The LLM provider request failed.")

    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    monkeypatch.setattr(llm, "_chat", failing_chat)

    response = client.post(
        "/api/v1/meetings",
        json={"title": "Review", "transcript": "Meeting notes."},
    )

    assert response.status_code == 502
    assert response.json()["detail"] == "The LLM provider request failed."


def test_query_abstains_when_evidence_is_missing(client):
    response = client.post(
        "/api/v1/query",
        json={"question": "What did the board decide about quantum computing?"},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["found"] is False
    assert result["answer"] == "No relevant information found in the meeting records"
    assert result["citations"] == []


def test_tenant_isolation(client):
    client.post(
        "/api/v1/meetings",
        json={
            "title": "Secret meeting",
            "transcript": "We decided to keep the pilot private.",
        },
        headers={"X-Organization-ID": "org-a"},
    )
    response = client.get(
        "/api/v1/meetings",
        headers={"X-Organization-ID": "org-b"},
    )
    assert response.json() == []


def test_signup_login_and_logout_require_valid_credentials(client):
    account = client.post(
        "/api/v1/auth/signup",
        json={
            "name": "Avery Example",
            "email": "Avery@Example.com",
            "password": "a-very-long-password-123",
        },
    )
    assert account.status_code == 201
    created = account.json()
    assert created["user"]["email"] == "avery@example.com"
    assert created["user"]["is_demo"] is False
    assert "password" not in created["user"]
    duplicate = client.post(
        "/api/v1/auth/signup",
        json={
            "name": "Duplicate User",
            "email": "avery@example.com",
            "password": "another-long-password",
        },
    )
    assert duplicate.status_code == 409

    wrong_password = client.post(
        "/api/v1/auth/login",
        json={"email": "avery@example.com", "password": "not-the-right-password"},
    )
    assert wrong_password.status_code == 401

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "AVERY@example.com", "password": "a-very-long-password-123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    assert (
        client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        ).json()["email"]
        == "avery@example.com"
    )

    assert (
        client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": f"Bearer {token}"},
        ).status_code
        == 204
    )
    assert (
        client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        ).status_code
        == 401
    )


def test_authentication_is_required_and_accounts_are_tenant_scoped(client, monkeypatch):
    monkeypatch.setattr(settings, "require_auth", True)
    assert client.get("/api/v1/meetings").status_code == 401
    assert client.get("/health").status_code == 200
    assert client.get("/api/v1/workflows/unknown/trace").status_code == 401
    assert client.post("/api/v1/workflows/unknown/approve").status_code == 401

    first = client.post(
        "/api/v1/auth/signup",
        json={
            "name": "First User",
            "email": "first@example.com",
            "password": "first-user-password",
        },
    ).json()
    first_token = first["access_token"]
    create_meeting = client.post(
        "/api/v1/meetings",
        headers={
            "Authorization": f"Bearer {first_token}",
            "X-Organization-ID": "attacker-selected-organization",
        },
        json={
            "title": "Private meeting",
            "transcript": "We agreed to keep the launch plan private.",
            "organization_id": "attacker-selected-organization",
        },
    )
    assert create_meeting.status_code == 201
    assert create_meeting.json()["organization_id"] == first["user"]["organization_id"]

    second = client.post(
        "/api/v1/auth/signup",
        json={
            "name": "Second User",
            "email": "second@example.com",
            "password": "second-user-password",
        },
    ).json()
    meetings = client.get(
        "/api/v1/meetings",
        headers={
            "Authorization": f"Bearer {second['access_token']}",
            "X-Organization-ID": first["user"]["organization_id"],
        },
    )
    assert meetings.status_code == 200
    assert meetings.json() == []


def test_demo_session_and_one_time_app_launch(client):
    demo = client.post("/api/v1/auth/demo")
    assert demo.status_code == 200
    demo_token = demo.json()["access_token"]
    assert demo.json()["user"]["is_demo"] is True
    assert (
        client.get(
            "/api/v1/meetings",
            headers={"Authorization": f"Bearer {demo_token}"},
        ).status_code
        == 200
    )
    demo_meetings = client.get(
        "/api/v1/meetings",
        headers={"Authorization": f"Bearer {demo_token}"},
    ).json()
    assert len(demo_meetings) == 1
    assert demo_meetings[0]["title"] == "Engineering Sprint Planning"

    account = client.post(
        "/api/v1/auth/signup",
        json={
            "name": "Launch User",
            "email": "launch@example.com",
            "password": "launch-user-password",
        },
    ).json()
    launch = client.post(
        "/api/v1/auth/launch",
        headers={"Authorization": f"Bearer {account['access_token']}"},
    )
    assert launch.status_code == 200
    launch_token = launch.json()["launch_token"]

    consumed = client.post(
        "/api/v1/auth/launch/consume",
        json={"launch_token": launch_token},
    )
    assert consumed.status_code == 200
    assert consumed.json()["user"]["email"] == "launch@example.com"
    assert (
        client.post(
            "/api/v1/auth/launch/consume",
            json={"launch_token": launch_token},
        ).status_code
        == 401
    )


def test_demo_sessions_are_limited_per_deployment(client, monkeypatch):
    monkeypatch.setattr(settings, "max_daily_demo_sessions", 1)

    assert client.post("/api/v1/auth/demo").status_code == 200
    response = client.post("/api/v1/auth/demo")

    assert response.status_code == 429
    assert "demo session limit" in response.json()["detail"].lower()


def test_rejected_password_is_omitted_from_validation_errors(client):
    response = client.post("/api/v1/auth/signup", json={
        "email": "test@example.com", "name": "Synthetic", "password": "short",
    })
    assert response.status_code == 422
    issue, = response.json()["detail"]
    assert issue["loc"] == ["body", "password"]
    assert set(issue) == {"loc", "msg", "type"}


def test_expired_launch_link_is_rejected(client, monkeypatch):
    from datetime import timedelta
    from app.services import auth

    session = client.post("/api/v1/auth/demo").json()
    link = client.post("/api/v1/auth/launch", headers={
        "Authorization": f"Bearer {session['access_token']}"
    }).json()
    after_expiry = auth.utc_now() + auth.LAUNCH_TOKEN_DURATION + timedelta(seconds=1)
    monkeypatch.setattr(auth, "utc_now", lambda: after_expiry)
    response = client.post("/api/v1/auth/launch/consume", json={"launch_token": link["launch_token"]})
    assert response.status_code == 401
    assert link["launch_token"] not in response.text


def test_analysis_validation_error_omits_private_input(client, monkeypatch):
    from app.api import llm

    async def invalid_report(transcript, meeting_id):
        raise ValueError(transcript)

    monkeypatch.setattr(llm, "extract_report", invalid_report)
    marker = "Synthetic private validation marker"
    response = client.post("/api/v1/meetings", json={"title": "Sample", "transcript": marker})
    assert response.status_code == 502
    assert marker not in response.text
