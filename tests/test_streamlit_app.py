from pathlib import Path

from streamlit.testing.v1 import AppTest

from app.config import settings


def test_streamlit_signup_analysis_and_historical_qa_run_without_api(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "db_path", str(tmp_path / "streamlit.db"))
    monkeypatch.setattr(settings, "llm_api_key", "")
    monkeypatch.setattr(settings, "max_daily_meeting_analyses", 1)
    monkeypatch.setattr(settings, "max_daily_rag_questions", 1)

    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "streamlit_app.py"),
        default_timeout=20,
    ).run()
    assert not app.exception

    for key, value in (
        ("signup-name", "Streamlit User"),
        ("signup-email", "streamlit@example.com"),
        ("signup-password", "streamlit-test-password-123"),
    ):
        app.text_input(key=key).set_value(value)
    next(button for button in app.button if button.label == "Create account").click().run()
    assert not app.exception
    assert any("Signed in as Streamlit User" in item.value for item in app.caption)

    next(item for item in app.text_input if item.label == "Meeting title").set_value(
        "Launch review"
    )
    next(
        item for item in app.text_area if item.label == "Meeting transcript"
    ).set_value(
        "The team agreed to keep the launch plan private. "
        "Please follow up on the deployment by Friday."
    )
    next(button for button in app.button if button.label == "Analyze meeting").click().run()
    assert not app.exception
    assert any("Meeting analyzed: Launch review" in item.value for item in app.success)
    assert any("Deterministic fallback was used" in item.value for item in app.warning)
    assert [item.label for item in app.expander] == ["Launch review"]

    next(button for button in app.button if button.label == "Analyze meeting").click().run()
    assert not app.exception
    assert any("meeting analysis limit" in item.value.lower() for item in app.error)

    next(item for item in app.text_input if item.label == "Question").set_value(
        "What did the team agree about the launch plan?"
    )
    next(button for button in app.button if button.label == "Ask").click().run()
    assert not app.exception
    assert any("launch plan" in item.value.lower() for item in app.markdown)
    assert any("Supporting evidence" in item.value for item in app.subheader)

    next(button for button in app.button if button.label == "Ask").click().run()
    assert not app.exception
    assert any("rag question limit" in item.value.lower() for item in app.error)

    next(button for button in app.button if button.label == "Log out").click().run()
    assert not app.exception
    app.text_input(key="signin-email").set_value("streamlit@example.com")
    app.text_input(key="signin-password").set_value("streamlit-test-password-123")
    next(button for button in app.button if button.label == "Sign in").click().run()
    assert not app.exception
    assert any("Signed in as Streamlit User" in item.value for item in app.caption)
