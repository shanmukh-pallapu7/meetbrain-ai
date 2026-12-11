import streamlit as st

from app.services.storage import MeetingStorage
from app.ui.components import format_meeting_date, render_brand, render_page_heading


def render_workspace_sidebar(account: dict, pages, storage: MeetingStorage, on_logout, active_path: str) -> None:
    with st.sidebar:
        render_brand()
        st.markdown('<div class="mb-sidebar-label">WORKSPACE</div>', unsafe_allow_html=True)
        if st.button(
            "New meeting",
            type="primary",
            use_container_width=True,
            icon=":material/add:",
            key="sidebar-new-meeting",
        ):
            st.switch_page(pages["new_meeting"])

        for key, label, icon in (
            ("overview", "Overview", ":material/home:"),
            ("meetings", "Meetings", ":material/description:"),
            ("ask", "Ask MeetBrain", ":material/search:"),
            ("actions", "Action items", ":material/checklist:"),
            ("followups", "Follow-ups", ":material/draft:"),
        ):
            if pages[key].url_path == active_path or (key == "meetings" and active_path == "meeting-report"):
                with st.container(key="current-workspace-page"):
                    st.page_link(pages[key], label=label, icon=icon)
            else:
                st.page_link(pages[key], label=label, icon=icon)

        st.markdown('<div class="mb-sidebar-label">RECENT</div>', unsafe_allow_html=True)
        meetings = storage.list_meetings(account["organization_id"])[:5]
        if not meetings:
            st.caption("Your meetings will appear here.")
        for meeting in meetings:
            if st.button(
                meeting.title,
                key=f"sidebar-recent-{meeting.id}",
                use_container_width=True,
            ):
                st.session_state["selected_meeting_id"] = meeting.id
                st.switch_page(pages["report"])

        st.markdown('<div class="mb-sidebar-account"></div>', unsafe_allow_html=True)
        st.markdown(f"**{account.get('name', 'MeetBrain user')}**")
        st.caption(
            "Recruiter demo · isolated workspace"
            if account.get("is_demo")
            else "Private workspace"
        )
        if st.button(
            "Log out",
            key="workspace-logout",
            use_container_width=True,
            icon=":material/logout:",
        ):
            on_logout()


def render_workspace_topbar(account: dict, theme: str, toggle_theme) -> None:
    left, right = st.columns([4, 1], vertical_alignment="center")
    with left:
        st.caption(
            "MEETBRAIN  /  RECRUITER DEMO"
            if account.get("is_demo")
            else "MEETBRAIN  /  PRIVATE WORKSPACE"
        )
    with right:
        label = "Light theme" if theme == "dark" else "Dark theme"
        if st.button(label, key="workspace-theme-toggle"):
            toggle_theme()


def render_overview(account: dict, storage: MeetingStorage, pages) -> None:
    name = (
        "Recruiter"
        if account.get("is_demo")
        else account.get("name", "").split()[0] or "there"
    )
    render_page_heading(
        "YOUR WORKSPACE",
        f"Welcome, {name}.",
        "The important context from your meetings, in one place.",
    )
    left, right, _ = st.columns([1.1, 1.25, 2])
    with left:
        if st.button(
            "Bring in a meeting",
            type="primary",
            key="overview-new-meeting",
            icon=":material/add:",
        ):
            st.switch_page(pages["new_meeting"])
    with right:
        st.page_link(pages["meetings"], label="Browse meeting library")

    meetings = storage.list_meetings(account["organization_id"])
    st.markdown('<div class="mb-section-rule"></div>', unsafe_allow_html=True)
    st.markdown("### Recent meetings")
    if not meetings:
        st.markdown("#### A fresh page.")
        st.markdown("Your analyzed conversations will appear here.")
        st.page_link(
            pages["new_meeting"],
            label="Analyze your first meeting",
            icon=":material/arrow_forward:",
        )
        return

    for meeting in meetings[:6]:
        title_col, meta_col, open_col = st.columns(
            [3.3, 1.7, 1],
            vertical_alignment="center",
        )
        with title_col:
            st.markdown(f"**{meeting.title}**")
            st.caption(
                ", ".join(meeting.participants)
                if meeting.participants
                else "No participants listed"
            )
        with meta_col:
            st.caption(format_meeting_date(meeting))
        with open_col:
            if st.button(
                "Open",
                key=f"overview-open-{meeting.id}",
                icon=":material/arrow_forward:",
            ):
                st.session_state["selected_meeting_id"] = meeting.id
                st.switch_page(pages["report"])
        st.markdown('<div class="mb-row-rule"></div>', unsafe_allow_html=True)

    st.info(
        "Portfolio demonstration: use synthetic or non-confidential meeting "
        "transcripts. Cloud storage may not persist across app restarts."
    )
