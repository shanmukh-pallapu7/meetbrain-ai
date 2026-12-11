import asyncio
from datetime import date
from html import escape
import os
from pathlib import Path
from urllib.parse import urlencode

import streamlit as st

_SECRET_NAMES = (
    "MEETBRAIN_DB_BACKEND",
    "MEETBRAIN_DB_PATH",
    "MEETBRAIN_LLM_API_KEY",
    "MEETBRAIN_LLM_MODEL",
    "MEETBRAIN_LLM_BASE_URL",
    "MEETBRAIN_LLM_MAX_COMPLETION_TOKENS",
    "MEETBRAIN_MAX_TRANSCRIPT_CHARS",
    "MEETBRAIN_MAX_QUERY_CHARS",
    "MEETBRAIN_MAX_DAILY_MEETING_ANALYSES",
    "MEETBRAIN_MAX_DAILY_RAG_QUESTIONS",
    "MEETBRAIN_MAX_DAILY_LLM_CALLS",
    "MEETBRAIN_MAX_DAILY_DEMO_SESSIONS",
)
try:
    _cloud_secrets = st.secrets
except st.errors.StreamlitSecretNotFoundError:
    _cloud_secrets = {}
try:
    for _secret_name in _SECRET_NAMES:
        if _secret_name in _cloud_secrets and _secret_name not in os.environ:
            os.environ[_secret_name] = str(_cloud_secrets[_secret_name])
except st.errors.StreamlitSecretNotFoundError:
    pass

from pydantic import ValidationError

from app.config import settings
from app.models import AccountCreate, AccountLogin, ActionStatus, MeetingIn
from app.services.auth import DuplicateEmailError, RateLimitError
from app.services.database import create_auth_service, create_storage
from app.services.llm import LLMProviderError, LLMRateLimitError, LLMService
from app.services.storage import UsageLimitExceeded
from app.services.workflows import (
    WorkflowInputError,
    WorkflowRateLimitError,
    analyze_meeting,
    answer_historical_question,
    draft_follow_up,
    seed_demo_meeting,
    update_action_item,
)

SITE_URL = os.getenv("MEETBRAIN_SITE_URL", "").rstrip("/")
LOGIN_URL = os.getenv("MEETBRAIN_LOGIN_URL", "#meetbrain-auth")
st.set_page_config(page_title="MeetBrain AI", layout="wide")
if st.session_state.pop("_clear_auth_passwords", False):
    st.session_state.pop("signin-password", None)
    st.session_state.pop("signup-password", None)
requested_theme = st.query_params.get("theme")
if requested_theme in {"light", "dark"}:
    st.session_state.meetbrain_theme = requested_theme
style_directory = Path(__file__).parent
styles = (style_directory / "streamlit_styles.css").read_text(encoding="utf-8")
if st.session_state.get("meetbrain_theme") == "light":
    styles += "\n" + (style_directory / "streamlit_light_styles.css").read_text(
        encoding="utf-8"
    )
st.markdown(f"<style>{styles}</style>", unsafe_allow_html=True)


@st.cache_resource
def get_storage(db_backend: str, db_path: str):
    return create_storage(db_backend, db_path)


@st.cache_resource
def get_auth_service(db_path: str):
    return create_auth_service(settings.db_backend, db_path)


@st.cache_resource
def get_llm_service():
    return LLMService()


def current_account():
    token = st.session_state.get("meetbrain_access_token")
    if not token:
        return None
    user = get_auth_service(settings.db_path).get_session_user(token)
    if not user:
        st.session_state.pop("meetbrain_access_token", None)
        st.session_state.pop("meetbrain_user", None)
        return None
    st.session_state.meetbrain_user = user
    return user


def save_authentication(result):
    st.session_state.meetbrain_access_token = result["access_token"]
    st.session_state.meetbrain_user = result["user"]


def finish_auth_attempt(error=None):
    if error:
        st.session_state.meetbrain_auth_error = error
    st.session_state["_clear_auth_passwords"] = True
    st.rerun()


def create_recruiter_demo_session():
    storage = get_storage(settings.db_backend, settings.db_path)
    storage.reserve_deployment_usage(
        "demo_session",
        settings.max_daily_demo_sessions,
    )
    result = get_auth_service(settings.db_path).create_demo_session()
    seed_demo_meeting(result["user"]["organization_id"], storage)
    return result


def render_authentication():
    st.markdown('<div id="meetbrain-auth"></div>', unsafe_allow_html=True)
    st.subheader("Sign in to your private workspace")
    auth_error = st.session_state.pop("meetbrain_auth_error", None)
    if auth_error:
        st.error(auth_error)
    sign_in_tab, sign_up_tab, demo_tab = st.tabs(
        ["Sign in", "Create account", "Try recruiter demo"]
    )

    with sign_in_tab:
        with st.form("meetbrain-sign-in"):
            email = st.text_input("Email", key="signin-email")
            password = st.text_input("Password", type="password", key="signin-password")
            submitted = st.form_submit_button("Sign in", type="primary")
        if submitted:
            try:
                payload = AccountLogin(email=email, password=password)
                result = get_auth_service(settings.db_path).authenticate(
                    payload.email, payload.password
                )
                if not result:
                    finish_auth_attempt("Invalid email or password.")
                else:
                    save_authentication(result)
                    finish_auth_attempt()
            except RateLimitError:
                finish_auth_attempt(
                    "Too many sign-in attempts. Try again in 15 minutes."
                )
            except ValidationError as exc:
                finish_auth_attempt(exc.errors()[0]["msg"])

    with sign_up_tab:
        with st.form("meetbrain-sign-up"):
            name = st.text_input("Name", key="signup-name")
            email = st.text_input("Email", key="signup-email")
            password = st.text_input(
                "Password (at least 12 characters)",
                type="password",
                key="signup-password",
            )
            submitted = st.form_submit_button("Create account", type="primary")
        if submitted:
            try:
                payload = AccountCreate(name=name, email=email, password=password)
                result = get_auth_service(settings.db_path).create_account(
                    payload.name, payload.email, payload.password
                )
                save_authentication(result)
                finish_auth_attempt()
            except DuplicateEmailError:
                finish_auth_attempt("An account with this email already exists.")
            except ValidationError as exc:
                finish_auth_attempt(exc.errors()[0]["msg"])

    with demo_tab:
        st.write(
            "Explore MeetBrain with a separate workspace seeded only with "
            "non-confidential sample meeting data."
        )
        if st.button("Start recruiter demo", type="primary"):
            try:
                result = create_recruiter_demo_session()
                save_authentication(result)
                st.rerun()
            except UsageLimitExceeded as exc:
                st.error(str(exc))


def render_brand_header(subtitle):
    site_url = escape(SITE_URL, quote=True)
    login_url = escape(LOGIN_URL, quote=True)
    signup_url = escape(
        f"{SITE_URL}/signup" if SITE_URL else "#meetbrain-auth",
        quote=True,
    )
    theme = st.session_state.get("meetbrain_theme", "dark")
    next_theme = "dark" if theme == "light" else "light"
    query_params = st.query_params.to_dict()
    query_params["theme"] = next_theme
    theme_url = escape("?" + urlencode(query_params), quote=True)
    st.markdown(
        f"""<header class="meetbrain-header" aria-label="{escape(subtitle, quote=True)}">
          <div class="meetbrain-topbar">
            <a class="meetbrain-lockup" href="{site_url}/" target="_self" aria-label="MeetBrain AI home">
              <span class="meetbrain-logo">
                <svg class="meetbrain-logo-symbol" width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                  <path d="M7.25 4.75h9.5a3 3 0 0 1 3 3v5.5a3 3 0 0 1-3 3h-4.9l-4.6 3.25v-3.25h-.5a3 3 0 0 1-3-3v-5.5a3 3 0 0 1 3.5-3Z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/>
                  <path d="M8.25 9.5h7.5M8.25 12.5h4.5" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>
                </svg>
              </span>
              <span class="meetbrain-wordmark">meetbrain<span>ai</span></span>
            </a>
            <nav class="meetbrain-nav" aria-label="Main navigation">
              <a href="{site_url}/#product" target="_self">Product</a>
              <a href="{site_url}/#features" target="_self">Features</a>
              <a href="{site_url}/#how-it-works" target="_self">How it works</a>
              <a href="{site_url}/#integrations" target="_self">Integrations</a>
              <a href="{site_url}/#security" target="_self">Security</a>
            </nav>
            <div class="meetbrain-actions">
              <a class="meetbrain-theme-toggle" href="{theme_url}" target="_self" aria-label="Switch to {next_theme} mode" title="Switch to {next_theme} mode">
                <span class="meetbrain-theme-dot"></span>
              </a>
              <a class="meetbrain-sign-in" href="{login_url}" target="_self">Sign in</a>
              <a class="meetbrain-nav-cta" href="{signup_url}" target="_self">Get started
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                  <path d="M5 12h14m-7-7 7 7-7 7" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
              </a>
              <a class="meetbrain-nav-home" href="{site_url}/" target="_self">
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                  <path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-6v-7H10v7H4a1 1 0 0 1-1-1V10Z" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
                Home
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                  <path d="M7 17 17 7M7 7h10v10" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
              </a>
              <details class="meetbrain-mobile-menu">
                <summary class="meetbrain-menu-button" aria-label="Open navigation menu">
                  <svg class="meetbrain-menu-open" width="19" height="19" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                    <path d="M4 6h16M4 12h16M4 18h16" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
                  </svg>
                  <svg class="meetbrain-menu-close" width="19" height="19" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                    <path d="m18 6-12 12M6 6l12 12" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
                  </svg>
                </summary>
                <nav class="meetbrain-mobile-links" aria-label="Mobile navigation">
                  <a href="{site_url}/#product" target="_self">Product</a>
                  <a href="{site_url}/#features" target="_self">Features</a>
                  <a href="{site_url}/#how-it-works" target="_self">How it works</a>
                  <a href="{site_url}/#integrations" target="_self">Integrations</a>
                  <a href="{site_url}/#security" target="_self">Security</a>
                  <a class="meetbrain-mobile-cta" href="{signup_url}" target="_self">Create account
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                      <path d="M5 12h14m-7-7 7 7-7 7" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                    </svg>
                  </a>
                  <a class="meetbrain-mobile-home" href="{site_url}/" target="_self">
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                      <path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-6v-7H10v7H4a1 1 0 0 1-1-1V10Z" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
                    </svg>
                    Home
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                      <path d="M7 17 17 7M7 7h10v10" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                    </svg>
                  </a>
                </nav>
              </details>
            </div>
          </div>
        </header>
        """,
        unsafe_allow_html=True,
    )


def render_brand_footer():
    site_url = escape(SITE_URL, quote=True)
    st.markdown(
        f"""
        <footer class="meetbrain-footer">
          <div class="meetbrain-footer-container">
            <div class="meetbrain-footer-main">
              <div class="meetbrain-footer-brand">
                <a class="meetbrain-lockup" href="{site_url}/" target="_self" aria-label="MeetBrain AI home">
                  <span class="meetbrain-logo">
                    <svg class="meetbrain-logo-symbol" width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                      <path d="M7.25 4.75h9.5a3 3 0 0 1 3 3v5.5a3 3 0 0 1-3 3h-4.9l-4.6 3.25v-3.25h-.5a3 3 0 0 1-3-3v-5.5a3 3 0 0 1 3.5-3Z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/>
                      <path d="M8.25 9.5h7.5M8.25 12.5h4.5" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>
                    </svg>
                  </span>
                  <span class="meetbrain-wordmark">meetbrain<span>ai</span></span>
                </a>
                <p>Turn conversations into intelligence.<br/>A clearer memory for work that matters.</p>
                <span class="meetbrain-footer-status"><i></i>Built with care, still evolving</span>
              </div>
              <div class="meetbrain-footer-links">
                <div>
                  <b>Explore</b>
                  <a href="{site_url}/#product" target="_self">Product</a>
                  <a href="{site_url}/#how-it-works" target="_self">How it works</a>
                  <a href="{site_url}/#integrations" target="_self">Integrations</a>
                  <a href="{site_url}/#security" target="_self">Security</a>
                </div>
                <div>
                  <b>Resources</b>
                  <a href="{site_url}/#demo" target="_self">Interactive demo</a>
                  <a href="{site_url}/#faq" target="_self">FAQs</a>
                  <span class="meetbrain-footer-muted">Contact details not provided</span>
                </div>
                <div>
                  <b>Project</b>
                  <span class="meetbrain-footer-muted">GitHub repository not provided</span>
                </div>
              </div>
            </div>
            <div class="meetbrain-footer-bottom">
              <span>© {date.today().year} MeetBrain AI</span>
              <span>Thoughtful software for thoughtful teams.</span>
              <div>
                <span>Privacy policy not provided</span>
                <span>Terms not provided</span>
              </div>
            </div>
          </div>
        </footer>
        """,
        unsafe_allow_html=True,
    )


render_brand_header("Meeting intelligence and organizational knowledge")

if not st.session_state.get("meetbrain_access_token"):
    launch_token = st.query_params.get("launch_token")
    try_demo = st.query_params.get("try_demo")
    if launch_token:
        result = get_auth_service(settings.db_path).consume_launch_token(launch_token)
        st.query_params.clear()
        if result:
            save_authentication(result)
        else:
            st.session_state.meetbrain_auth_error = (
                "The sign-in link is invalid, expired, or already used."
            )
    elif try_demo:
        st.query_params.clear()
        try:
            save_authentication(create_recruiter_demo_session())
        except UsageLimitExceeded as exc:
            st.session_state.meetbrain_auth_error = str(exc)

account = current_account()
if not account:
    render_authentication()
    render_brand_footer()
    st.stop()

with st.sidebar:
    st.caption(f"Signed in as {account.get('name', 'MeetBrain user')}")
    if account.get("is_demo"):
        st.caption("Recruiter demo · isolated sample workspace")
    if st.button("Log out"):
        get_auth_service(settings.db_path).revoke_session(
            st.session_state.meetbrain_access_token
        )
        st.session_state.pop("meetbrain_access_token", None)
        st.session_state.pop("meetbrain_user", None)
        st.rerun()

context = {"organization_id": account["organization_id"]}
storage = get_storage(settings.db_backend, settings.db_path)
llm = get_llm_service()


tabs = st.tabs(["Meetings", "Ask", "Action Items", "Follow-up"])

with tabs[0]:
    st.subheader("Submit a meeting")
    title = st.text_input("Meeting title")
    participants = st.text_input("Participants (comma separated)")
    transcript = st.text_area(
        "Meeting transcript",
        height=300,
        max_chars=settings.max_transcript_chars,
        help=f"Up to {settings.max_transcript_chars:,} characters.",
    )
    if st.button("Analyze meeting", type="primary"):
        if not title.strip() or not transcript.strip():
            st.error("Meeting title and transcript are required.")
        else:
            try:
                meeting = asyncio.run(
                    analyze_meeting(
                        MeetingIn(
                            title=title.strip(),
                            participants=[
                                item.strip()
                                for item in participants.split(",")
                                if item.strip()
                            ],
                            transcript=transcript,
                        ),
                        context,
                        storage,
                        llm,
                    )
                )
                st.success(f"Meeting analyzed: {meeting.title}")
                if not settings.llm_api_key:
                    st.warning(
                        "Deterministic fallback was used; configure an LLM API key "
                        "for provider-backed extraction."
                    )
                st.json(meeting.report.model_dump(mode="json"))
            except (
                LLMRateLimitError,
                LLMProviderError,
                UsageLimitExceeded,
                WorkflowInputError,
                WorkflowRateLimitError,
                ValueError,
            ) as exc:
                st.error(f"Could not analyze meeting: {exc}")

    st.subheader("Saved meetings")
    meetings = storage.list_meetings(account["organization_id"])
    if meetings:
        for meeting in meetings:
            with st.expander(meeting.title):
                st.write(meeting.participants)
                st.json(meeting.report.model_dump(mode="json"))
                if st.button("Delete", key=f"delete-{meeting.id}"):
                    storage.delete_meeting(meeting.id, account["organization_id"])
                    st.rerun()
    else:
        st.info("No meetings submitted yet.")

with tabs[1]:
    st.subheader("Ask historical meetings")
    question = st.text_input(
        "Question",
        max_chars=settings.max_query_chars,
        help=f"Up to {settings.max_query_chars:,} characters.",
    )
    if st.button("Ask", type="primary") and question.strip():
        try:
            result = asyncio.run(
                answer_historical_question(
                    question.strip(),
                    context,
                    storage,
                    llm,
                )
            )
            if result.found:
                st.markdown(result.answer)
            else:
                st.warning(result.answer)
            if result.citations:
                st.subheader("Supporting evidence")
                for citation in result.citations:
                    with st.expander(
                        f"{citation.meeting_title} · {citation.chunk_id} · "
                        f"score {citation.similarity:.3f}"
                    ):
                        st.write(citation.excerpt)
        except (
            LLMRateLimitError,
            LLMProviderError,
            UsageLimitExceeded,
            WorkflowInputError,
            WorkflowRateLimitError,
            ValueError,
        ) as exc:
            st.error(f"Could not answer question: {exc}")

with tabs[2]:
    st.subheader("Action items")
    actions = storage.list_action_items(account["organization_id"])
    if not actions:
        st.info("No action items found.")
    for action in actions:
        with st.container(border=True):
            st.write(action.task_description)
            st.caption(
                f"Owner: {action.assigned_owner or 'Unassigned'} · "
                f"Deadline: {action.deadline or 'Not specified'}"
            )
            status = st.selectbox(
                "Status",
                [item.value for item in ActionStatus],
                index=[item.value for item in ActionStatus].index(action.status.value),
                key=f"status-{action.id}",
            )
            if st.button("Update", key=f"update-{action.id}"):
                update_action_item(
                    action.meeting_id,
                    action.id,
                    ActionStatus(status),
                    context,
                    storage,
                )
                st.rerun()

with tabs[3]:
    st.subheader("Generate follow-up draft")
    meeting_id = st.text_input("Meeting ID")
    recipient = st.text_input("Recipient")
    tone = st.selectbox("Tone", ["professional", "concise", "friendly"])
    if st.button("Generate draft", type="primary") and meeting_id:
        try:
            draft = asyncio.run(
                draft_follow_up(
                    meeting_id,
                    recipient or None,
                    tone,
                    context,
                    storage,
                    llm,
                )
            )
            if draft is None:
                st.error("Meeting not found in your workspace.")
            else:
                st.text_input("Subject", draft["subject"])
                st.text_area("Draft", draft["body"], height=260)
            st.info("External sending is disabled. Human approval is required.")
        except (
            LLMRateLimitError,
            LLMProviderError,
            UsageLimitExceeded,
            WorkflowRateLimitError,
            ValueError,
        ) as exc:
            st.error(f"Could not generate draft: {exc}")

render_brand_footer()
