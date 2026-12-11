import asyncio
import re

import streamlit as st

from app.config import settings
from app.services.llm import LLMStructuredOutputError, LLMProviderError, LLMRateLimitError
from app.services.storage import MeetingStorage, UsageLimitExceeded
from app.services.workflows import (
    WorkflowRateLimitError,
    draft_follow_up,
)
from app.ui.components import render_page_heading


def render_followups(
    storage: MeetingStorage,
    llm,
    context: dict,
) -> None:
    render_page_heading(
        "THOUGHTFUL FOLLOW-THROUGH",
        "Follow-up drafts",
        "Prepare a reviewable note from a meeting. Nothing is sent automatically.",
    )
    meetings = storage.list_meetings(context["organization_id"])
    if not meetings:
        st.markdown("### No meetings to follow up on.")
        st.markdown("Analyze a meeting to create a grounded follow-up draft.")
        return

    selected_id = st.session_state.get("followup_meeting_id")
    meeting_ids = [meeting.id for meeting in meetings]
    if selected_id not in meeting_ids:
        selected_id = meeting_ids[0]
    selected = st.selectbox(
        "Meeting",
        meeting_ids,
        index=meeting_ids.index(selected_id),
        format_func=lambda meeting_id: next(
            meeting.title for meeting in meetings if meeting.id == meeting_id
        ),
        key="followup-meeting-select",
    )
    meeting = next(item for item in meetings if item.id == selected)
    st.caption("Draft content is based on this meeting's saved decisions and actions.")
    tone = st.selectbox(
        "Tone",
        ["professional", "concise", "friendly"],
        key="followup-tone",
    )
    recipient = st.text_input(
        "Recipient",
        key="followup-recipient",
        placeholder="Team (optional)",
    )

    draft_key = f"followup-draft-{meeting.id}"
    if draft_key not in st.session_state:
        st.session_state[draft_key] = ""
    if st.button(
        "Generate draft",
        type="primary",
        key="generate-followup",
        icon=":material/draft:",
    ):
        try:
            with st.spinner("Preparing a follow-up draft…"):
                result = asyncio.run(
                    draft_follow_up(
                        meeting.id,
                        recipient.strip() or None,
                        tone,
                        context,
                        storage,
                        llm,
                    )
                )
            if result is None:
                st.error("That meeting is no longer available in this workspace.")
            else:
                st.session_state[f"followup-subject-{meeting.id}"] = result["subject"]
                st.session_state[draft_key] = result["body"]
                st.session_state[f"followup-mode-{meeting.id}"] = (
                    "deterministic" if not settings.llm_api_key else "provider"
                )
        except (
            LLMRateLimitError,
            LLMProviderError,
            UsageLimitExceeded,
            WorkflowRateLimitError,
            LLMStructuredOutputError,
        ) as exc:
            st.error(f"Could not generate the draft: {exc}")
        except ValueError:
            st.error("Could not validate the draft.")

    subject_key = f"followup-subject-{meeting.id}"
    if subject_key in st.session_state:
        st.markdown('<div class="mb-section-rule"></div>', unsafe_allow_html=True)
        if st.session_state.get(f"followup-mode-{meeting.id}") == "deterministic":
            st.warning(
                "This is a deterministic draft template; no LLM key is configured."
            )
        st.caption("DRAFT · REVIEW BEFORE USE")
        st.text_input("Subject", key=subject_key)
        st.text_area("Draft", key=draft_key, height=300)
        safe_title = re.sub(
            r"[^a-z0-9]+",
            "-",
            meeting.title.casefold(),
        ).strip("-")[:60]
        st.download_button(
            "Download draft",
            data=f"{st.session_state[subject_key]}\n\n{st.session_state[draft_key]}",
            file_name=f"{safe_title or 'meeting'}-follow-up.txt",
            mime="text/plain",
            key=f"download-followup-{meeting.id}",
            icon=":material/download:",
        )
        with st.expander("Copy-ready draft"):
            st.code(
                f"{st.session_state[subject_key]}\n\n{st.session_state[draft_key]}",
                language=None,
                wrap_lines=True,
            )
    st.info("External email sending is not enabled. Review the draft before sharing.")
