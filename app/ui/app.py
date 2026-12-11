import streamlit as st

from app.config import settings
from app.services.database import create_auth_service, create_storage
from app.services.llm import LLMService
from app.services.storage import UsageLimitExceeded
from app.services.workflows import seed_demo_meeting
from app.ui import actions, ask, auth, followups, landing, meetings, workspace
from app.ui.styles import apply_styles


@st.cache_resource
def get_storage(db_backend: str, db_path: str):
    return create_storage(db_backend, db_path)


@st.cache_resource
def get_auth_service(db_backend: str, db_path: str):
    return create_auth_service(db_backend, db_path)


def _clear_private_ui_state() -> None:
    prefixes = (
        "new-meeting-",
        "followup-",
        "ask-meetbrain-",
        "action-status-",
        "login-",
    )
    exact_keys = {
        "selected_meeting_id",
        "fallback_notice_for",
        "last_rag_result",
        "last_rag_question",
        "last_rag_org",
        "followup_meeting_id",
        "analysis_in_progress",
        "meeting-search",
        "workspace_org_id",
        "signin-email",
        "signin-password",
        "signup-name",
        "signup-email",
        "signup-password",
        "signup-confirm-password",
    }
    for key in list(st.session_state.keys()):
        if key in exact_keys or key.startswith(prefixes):
            st.session_state.pop(key, None)


def _current_account() -> dict | None:
    token = st.session_state.get("meetbrain_access_token")
    if not token:
        return None
    user = get_auth_service(settings.db_backend, settings.db_path).get_session_user(
        token
    )
    if user is None:
        st.session_state.pop("meetbrain_access_token", None)
        st.session_state.pop("meetbrain_user", None)
        _clear_private_ui_state()
        return None
    st.session_state["meetbrain_user"] = user
    return user


def _save_authentication(result: dict) -> None:
    _clear_private_ui_state()
    st.session_state["meetbrain_access_token"] = result["access_token"]
    st.session_state["meetbrain_user"] = result["user"]


def _logout() -> None:
    token = st.session_state.get("meetbrain_access_token")
    if token:
        get_auth_service(settings.db_backend, settings.db_path).revoke_session(token)
    st.session_state.pop("meetbrain_access_token", None)
    st.session_state.pop("meetbrain_user", None)
    _clear_private_ui_state()
    st.rerun()


def _start_demo() -> None:
    storage = get_storage(settings.db_backend, settings.db_path)
    try:
        storage.reserve_deployment_usage(
            "demo_session",
            settings.max_daily_demo_sessions,
        )
    except UsageLimitExceeded as exc:
        st.error(str(exc))
        return
    result = get_auth_service(
        settings.db_backend, settings.db_path
    ).create_demo_session()
    seed_demo_meeting(result["user"]["organization_id"], storage)
    _save_authentication(result)
    st.rerun()


def _toggle_theme() -> None:
    current = st.session_state.get("meetbrain_theme", "dark")
    next_theme = "light" if current == "dark" else "dark"
    st.session_state["meetbrain_theme"] = next_theme
    st.query_params["theme"] = next_theme
    st.rerun()


def _set_theme_from_query() -> str:
    requested = st.query_params.get("theme")
    if requested in {"light", "dark"}:
        st.session_state["meetbrain_theme"] = requested
    return st.session_state.get("meetbrain_theme", "dark")


def _page_renderer(name: str, render):
    def run_page() -> None:
        render()

    run_page.__name__ = f"render_{name}"
    return run_page


def _build_public_pages(theme: str) -> dict:
    pages = {}
    pages["home"] = st.Page(
        _page_renderer(
            "landing",
            lambda: landing.render_landing(pages, theme, _toggle_theme),
        ),
        title="MeetBrain",
        icon=":material/forum:",
        default=True,
    )
    pages["login"] = st.Page(
        _page_renderer(
            "login",
            lambda: auth.render_auth(
                "login",
                get_auth_service(settings.db_backend, settings.db_path),
                pages,
                _save_authentication,
                _start_demo,
            ),
        ),
        title="Sign in",
        icon=":material/login:",
        url_path="login",
    )
    pages["signup"] = st.Page(
        _page_renderer(
            "signup",
            lambda: auth.render_auth(
                "signup",
                get_auth_service(settings.db_backend, settings.db_path),
                pages,
                _save_authentication,
                _start_demo,
            ),
        ),
        title="Create account",
        icon=":material/person_add:",
        url_path="signup",
    )
    pages["start_demo"] = _start_demo
    return pages


def _build_workspace_pages(account: dict, storage, llm) -> dict:
    context = {"organization_id": account["organization_id"]}
    pages = {}
    pages["overview"] = st.Page(
        _page_renderer(
            "overview",
            lambda: workspace.render_overview(account, storage, pages),
        ),
        title="Overview",
        icon=":material/home:",
        default=True,
    )
    pages["new_meeting"] = st.Page(
        _page_renderer(
            "new_meeting",
            lambda: meetings.render_new_meeting(storage, llm, context, pages),
        ),
        title="New meeting",
        icon=":material/add:",
        url_path="new-meeting",
    )
    pages["meetings"] = st.Page(
        _page_renderer(
            "meetings",
            lambda: meetings.render_meeting_library(storage, context, pages),
        ),
        title="Meetings",
        icon=":material/description:",
        url_path="meetings",
    )
    pages["report"] = st.Page(
        _page_renderer(
            "meeting_report",
            lambda: meetings.render_meeting_report(storage, context, pages),
        ),
        title="Meeting report",
        icon=":material/article:",
        url_path="meeting-report",
    )
    pages["ask"] = st.Page(
        _page_renderer(
            "ask",
            lambda: ask.render_ask(storage, llm, context),
        ),
        title="Ask MeetBrain",
        icon=":material/search:",
        url_path="ask",
    )
    pages["actions"] = st.Page(
        _page_renderer(
            "actions",
            lambda: actions.render_actions(storage, context),
        ),
        title="Action items",
        icon=":material/checklist:",
        url_path="actions",
    )
    pages["followups"] = st.Page(
        _page_renderer(
            "followups",
            lambda: followups.render_followups(storage, llm, context),
        ),
        title="Follow-ups",
        icon=":material/draft:",
        url_path="follow-ups",
    )
    return pages


def run_app() -> None:
    st.set_page_config(
        page_title="MeetBrain AI",
        page_icon="assets/favicon.png",
        layout="wide",
        initial_sidebar_state="auto",
    )
    theme = _set_theme_from_query()
    apply_styles(theme)
    account = _current_account()

    if account is None:
        # Preserve the existing API-to-Streamlit one-time sign-in flow.
        launch_token = st.query_params.get("launch_token")
        if launch_token:
            del st.query_params["launch_token"]
            result = get_auth_service(
                settings.db_backend, settings.db_path
            ).consume_launch_token(launch_token)
            if result:
                _save_authentication(result)
                st.rerun()
            st.error("The sign-in link is invalid, expired, or already used.")
        elif st.query_params.get("try_demo"):
            del st.query_params["try_demo"]
            _start_demo()
        pages = _build_public_pages(theme)
        navigation = st.navigation(
            [pages["home"], pages["login"], pages["signup"]],
            position="hidden",
        )
        navigation.run()
        return

    previous_org = st.session_state.get("workspace_org_id")
    if previous_org != account["organization_id"]:
        _clear_private_ui_state()
        st.session_state["workspace_org_id"] = account["organization_id"]

    storage = get_storage(settings.db_backend, settings.db_path)
    llm = LLMService()
    pages = _build_workspace_pages(account, storage, llm)
    navigation = st.navigation(
        {
            "Workspace": [
                pages["overview"],
                pages["meetings"],
                pages["new_meeting"],
                pages["report"],
            ],
            "Tools": [pages["ask"], pages["actions"], pages["followups"]],
        },
        position="hidden",
    )
    workspace.render_workspace_sidebar(
        account, pages, storage, _logout, navigation.url_path
    )
    workspace.render_workspace_topbar(account, theme, _toggle_theme)
    navigation.run()
