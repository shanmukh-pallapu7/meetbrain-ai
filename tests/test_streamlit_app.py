from pathlib import Path

from streamlit.testing.v1 import AppTest

from app.config import settings


_APP = Path(__file__).parents[1] / "streamlit_app.py"


def _start_app(tmp_path, monkeypatch) -> AppTest:
    monkeypatch.setattr(settings, "db_path", str(tmp_path / "streamlit.db"))
    monkeypatch.setattr(settings, "llm_api_key", "")
    monkeypatch.setattr(settings, "max_daily_meeting_analyses", 1)
    monkeypatch.setattr(settings, "max_daily_rag_questions", 1)
    app = AppTest.from_file(str(_APP), default_timeout=30).run()
    assert not app.exception
    return app


def _navigate(app: AppTest, page_name: str) -> AppTest:
    if page_name == "new-meeting":
        next(
            button
            for button in app.button
            if button.key == "sidebar-new-meeting"
        ).click().run()
        assert not app.exception
        return app
    page_link = next(
        link
        for link in app.get("page_link")
        if link.proto.page == page_name
    )
    app._page_hash = page_link.proto.page_script_hash
    app.run()
    assert not app.exception
    return app


def test_public_landing_and_recruiter_demo_run_without_provider(
    tmp_path, monkeypatch
):
    app = _start_app(tmp_path, monkeypatch)
    assert any("Meetings end." in item.value for item in app.markdown)
    assert any("synthetic" in item.value.lower() for item in app.markdown)

    next(button for button in app.button if button.label == "Try MeetBrain").click().run()
    assert not app.exception
    assert any("Welcome, Recruiter." in item.value for item in app.title)
    assert any("Engineering Sprint Planning" in item.value for item in app.markdown)
    assert "meetbrain_access_token" in app.session_state


def test_signup_analysis_history_rag_limit_logout_and_login(
    tmp_path, monkeypatch
):
    app = _start_app(tmp_path, monkeypatch)
    _navigate(app, "signup")

    for key, value in (
        ("signup-name", "Streamlit User"),
        ("signup-email", "streamlit@example.com"),
        ("signup-password", "streamlit-test-password-123"),
        ("signup-confirm-password", "streamlit-test-password-123"),
    ):
        app.text_input(key=key).set_value(value)
    next(button for button in app.button if button.label == "Create account").click().run()
    assert not app.exception
    assert any("Welcome, Streamlit." in item.value for item in app.title)

    next(button for button in app.button if button.label == "Bring in a meeting").click().run()
    assert not app.exception
    next(button for button in app.button if button.label == "Load synthetic sample").click().run()
    assert not app.exception
    next(button for button in app.button if button.label == "Analyze meeting").click().run()
    assert not app.exception
    assert any("Synthetic product launch review" in item.value for item in app.title)
    assert any("Deterministic fallback was used" in item.value for item in app.warning)
    assert any("Executive summary" in item.value for item in app.markdown)
    assert not any(item.value.lstrip().startswith("{") for item in app.code)

    _navigate(app, "new-meeting")
    next(button for button in app.button if button.label == "Load synthetic sample").click().run()
    next(button for button in app.button if button.label == "Analyze meeting").click().run()
    assert not app.exception
    assert any(
        "limit" in item.value.lower() and "meeting" in item.value.lower()
        for item in app.error
    )

    _navigate(app, "ask")
    app.text_area(key="ask-meetbrain-question").set_value(
        "What must happen before the release moves forward?"
    ).run()
    next(button for button in app.button if button.label == "Ask").click().run()
    assert not app.exception
    assert any("security checklist" in item.value.lower() for item in app.text)
    assert any("Sources" in item.value for item in app.markdown)

    next(button for button in app.button if button.label == "Ask").click().run()
    assert not app.exception
    assert any("rag question limit" in item.value.lower() for item in app.error)

    next(button for button in app.button if button.label == "Log out").click().run()
    assert not app.exception
    assert "last_rag_result" not in app.session_state
    _navigate(app, "login")
    app.text_input(key="login-email").set_value("streamlit@example.com")
    app.text_input(key="login-password").set_value("streamlit-test-password-123")
    next(button for button in app.button if button.label == "Sign in").click().run()
    assert not app.exception
    assert any("Welcome, Streamlit." in item.value for item in app.title)


def test_demo_actions_drafts_themes_and_session_isolation(tmp_path, monkeypatch):
    from app.models import ActionStatus
    from app.services.llm import LLMService
    from app.services.storage import Storage

    async def forbidden_provider(*args, **kwargs):
        raise AssertionError('UI tests must never call a live provider')

    monkeypatch.setattr(LLMService, '_chat', forbidden_provider)
    app = _start_app(tmp_path, monkeypatch)
    app.button(key='hero-demo').click().run()
    first_org = app.session_state['meetbrain_user']['organization_id']
    _navigate(app, 'actions')
    status = app.selectbox[0]
    status.set_value(ActionStatus.DONE).run()
    next(b for b in app.button if b.label == 'Save status' and not b.disabled).click().run()
    assert not app.exception
    assert any(a.status == ActionStatus.DONE for a in Storage(settings.db_path).list_action_items(first_org))
    _navigate(app, 'follow-ups')
    app.button(key='generate-followup').click().run()
    assert not app.exception
    assert app.text_area[0].value
    assert any('External email sending is not enabled' in i.value for i in app.info)
    app.button(key='workspace-theme-toggle').click().run()
    assert app.session_state['meetbrain_theme'] == 'light'
    assert not app.exception
    _navigate(app, 'meetings')
    assert not app.exception
    app.button(key='workspace-logout').click().run()
    assert not any(k.startswith(('followup-', 'action-status-')) for k in app.session_state._state.filtered_state)
    app.button(key='hero-demo').click().run()
    second_org = app.session_state['meetbrain_user']['organization_id']
    assert second_org != first_org
    assert all(a.status != ActionStatus.DONE for a in Storage(settings.db_path).list_action_items(second_org))


def test_one_time_launch_link_is_consumed_and_cannot_be_replayed(tmp_path, monkeypatch):
    from app.services.auth import AuthService

    app = _start_app(tmp_path, monkeypatch)
    auth = AuthService(settings.db_path)
    account = auth.create_account('Synthetic Link User', 'link@example.com', 'synthetic-password-123')
    token, _ = auth.create_launch_token(account['user']['id'])
    app.query_params['launch_token'] = token
    app.run()
    assert not app.exception
    assert app.session_state['meetbrain_user']['id'] == account['user']['id']
    assert 'launch_token' not in app.query_params
    app.button(key='workspace-logout').click().run()
    app.query_params['launch_token'] = token
    app.run()
    assert 'meetbrain_access_token' not in app.session_state
    assert any('already used' in item.value for item in app.error)


def test_static_preview_never_calls_provider_or_creates_workspace(tmp_path, monkeypatch):
    from app.services.llm import LLMService

    app = _start_app(tmp_path, monkeypatch)
    monkeypatch.setattr(settings, "llm_api_key", "synthetic-test-credential")
    async def unexpected_call(*args, **kwargs):
        raise AssertionError("Public preview invoked the provider")
    monkeypatch.setattr(LLMService, "_chat", unexpected_call)
    for section in ("Summary", "Decisions", "Actions", "Ask"):
        app.radio(key="landing-demo-section").set_value(section).run()
        assert not app.exception
        assert "meetbrain_access_token" not in app.session_state
    for destination in ("signup", "login"):
        _navigate(app, destination)
        _navigate(app, "")


def test_literal_transcript_and_evidence_in_report(tmp_path, monkeypatch):
    app = _start_app(tmp_path, monkeypatch)
    app.button(key="hero-demo").click().run()
    _navigate(app, "new-meeting")
    transcript = "We agreed to display the literal <b>sample</b> in the notes."
    app.text_input(key="new-meeting-title").set_value("Formatting notes")
    app.text_area(key="new-meeting-transcript").set_value(transcript)
    app.button(key="analyze-meeting").click().run()
    assert not app.exception
    assert sum(item.value == transcript for item in app.text) >= 3
    assert not any(transcript in item.value for item in app.markdown)
