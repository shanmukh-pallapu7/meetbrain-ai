import asyncio

import streamlit as st

from app.config import settings
from app.models import MeetingIn
from app.services.llm import LLMStructuredOutputError, LLMProviderError, LLMRateLimitError, LLMService
from app.services.storage import MeetingStorage, UsageLimitExceeded
from app.services.workflows import (
    WorkflowInputError,
    WorkflowRateLimitError,
    analyze_meeting,
)
from app.ui.components import format_meeting_date, render_page_heading, render_report

_SAMPLE_TITLE = "Synthetic product launch review"
_SAMPLE_TRANSCRIPT = (
    "Synthetic planning sync: The team agreed to deploy the Marzipan feature to "
    "staging only after the security checklist is approved. Asha will send the "
    "checklist by Friday. No owner or deadline was assigned to the dashboard "
    "refresh, and it was not a decision. Who will review the release notes?"
)


def _load_sample() -> None:
    st.session_state["new-meeting-title"] = _SAMPLE_TITLE
    st.session_state["new-meeting-participants"] = "Asha, Jordan"
    st.session_state["new-meeting-transcript"] = _SAMPLE_TRANSCRIPT


def render_new_meeting(
    storage: MeetingStorage,
    llm: LLMService,
    context: dict,
    pages,
) -> None:
    render_page_heading(
        "NEW MEETING",
        "Bring the conversation in.",
        "Paste a transcript to create a structured, searchable meeting record.",
    )
    st.caption(
        "Use synthetic or non-confidential text. Your transcript is sent to the "
        "configured model when provider-backed analysis is enabled."
    )
    if st.button("Load synthetic sample", key="load-sample-transcript"):
        _load_sample()

    title = st.text_input(
        "Meeting title",
        key="new-meeting-title",
        max_chars=300,
        placeholder="e.g. Product launch review",
    )
    participants = st.text_input(
        "Participants",
        key="new-meeting-participants",
        placeholder="Names separated by commas (optional)",
    )
    transcript = st.text_area(
        "Transcript",
        key="new-meeting-transcript",
        height=320,
        max_chars=settings.max_transcript_chars,
        placeholder="Paste your meeting transcript here…",
        help=f"Maximum {settings.max_transcript_chars:,} characters.",
    )
    character_count = len(transcript or "")
    st.caption(
        f"{character_count:,} / {settings.max_transcript_chars:,} characters"
    )

    if st.button(
        "Analyze meeting",
        type="primary",
        key="analyze-meeting",
        disabled=st.session_state.get("analysis_in_progress", False),
        icon=":material/auto_awesome:",
    ):
        if not title.strip():
            st.error("Add a meeting title to continue.")
        elif not (transcript or "").strip():
            st.error("Add a transcript to continue.")
        else:
            st.session_state["analysis_in_progress"] = True
            try:
                with st.spinner("Analyzing transcript and validating the report…"):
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
                st.session_state["selected_meeting_id"] = meeting.id
                st.session_state.pop("analysis_in_progress", None)
                if not settings.llm_api_key:
                    st.session_state["fallback_notice_for"] = meeting.id
                st.switch_page(pages["report"])
            except (
                LLMRateLimitError,
                LLMProviderError,
                UsageLimitExceeded,
                WorkflowInputError,
                WorkflowRateLimitError,
                LLMStructuredOutputError,
            ) as exc:
                st.session_state.pop("analysis_in_progress", None)
                st.error(f"Could not analyze meeting: {exc}")
            except ValueError:
                st.session_state.pop("analysis_in_progress", None)
                st.error("Could not validate the meeting report. Check the transcript and try again.")


def render_meeting_library(
    storage: MeetingStorage,
    context: dict,
    pages,
) -> None:
    meetings = storage.list_meetings(context["organization_id"])
    render_page_heading(
        "YOUR LIBRARY",
        "Meetings",
        "A searchable record of the conversations in this workspace.",
    )
    search = st.text_input(
        "Search meetings",
        key="meeting-search",
        placeholder="Search title or participant",
    )
    top_left, _ = st.columns([1, 4])
    with top_left:
        if st.button("New meeting", type="primary", key="library-new-meeting"):
            st.switch_page(pages["new_meeting"])

    query = search.casefold().strip()
    visible = [
        meeting
        for meeting in meetings
        if not query
        or query in meeting.title.casefold()
        or any(query in person.casefold() for person in meeting.participants)
    ]
    if not visible:
        if meetings:
            st.info("No meetings match that search.")
        else:
            st.markdown("### Nothing here yet.")
            st.markdown("Your analyzed meetings will appear in this library.")
            if st.button(
                "Analyze your first meeting",
                type="primary",
                key="empty-library-new-meeting",
            ):
                st.switch_page(pages["new_meeting"])
        return

    for meeting in visible:
        with st.container(key=f"meeting-row-{meeting.id}"):
            main, date_col, open_col, delete_col = st.columns(
                [4.1, 1.2, 1.15, 0.9],
                vertical_alignment="center",
            )
            with main:
                st.markdown(f"**{meeting.title}**")
                st.caption(
                    ", ".join(meeting.participants)
                    if meeting.participants
                    else "No participants listed"
                )
            with date_col:
                st.caption(format_meeting_date(meeting))
            with open_col:
                if st.button(
                    "Open",
                    key=f"open-meeting-{meeting.id}",
                    icon=":material/arrow_forward:",
                ):
                    st.session_state["selected_meeting_id"] = meeting.id
                    st.switch_page(pages["report"])
            with delete_col:
                if st.button(
                    "Delete",
                    key=f"delete-meeting-{meeting.id}",
                ):
                    _confirm_delete_dialog(storage, meeting.id, meeting.title)


@st.dialog("Delete this meeting?")
def _confirm_delete_dialog(
    storage: MeetingStorage,
    meeting_id: str,
    meeting_title: str,
) -> None:
    st.write(f"Delete **{meeting_title}** and its searchable transcript?")
    st.caption("This cannot be undone.")
    cancel, confirm = st.columns(2)
    with cancel:
        if st.button("Keep meeting", key="cancel-delete"):
            st.rerun()
    with confirm:
        if st.button(
            "Delete meeting",
            type="primary",
            key="confirm-delete",
        ):
            deleted = storage.delete_meeting(
                meeting_id,
                st.session_state["meetbrain_user"]["organization_id"],
            )
            if deleted and st.session_state.get("selected_meeting_id") == meeting_id:
                st.session_state.pop("selected_meeting_id", None)
            st.rerun()


def render_meeting_report(
    storage: MeetingStorage,
    context: dict,
    pages,
) -> None:
    meeting_id = st.session_state.get("selected_meeting_id")
    meeting = (
        storage.get_meeting(meeting_id, context["organization_id"])
        if meeting_id
        else None
    )
    if meeting is None:
        st.info("Choose a meeting from your library to open its report.")
        st.page_link(pages["meetings"], label="Go to meetings")
        return

    if st.session_state.pop("fallback_notice_for", None) == meeting.id:
        st.warning(
            "Deterministic fallback was used because no LLM key is configured. "
            "This is not provider-backed extraction."
        )
    back, followup = st.columns([1, 4])
    with back:
        st.page_link(pages["meetings"], label="All meetings")
    with followup:
        if st.button(
            "Draft follow-up",
            key="report-draft-followup",
            icon=":material/draft:",
        ):
            st.session_state["followup_meeting_id"] = meeting.id
            st.switch_page(pages["followups"])
    render_report(meeting)
