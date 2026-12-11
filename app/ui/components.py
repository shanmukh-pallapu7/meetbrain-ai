import html
import re
from datetime import timezone

import streamlit as st

from app.models import Meeting


def render_brand() -> None:
    st.markdown(
        """
        <div class="mb-brand" aria-label="MeetBrain AI">
          <span class="mb-brand-mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none">
              <path d="M4.5 8.5a3 3 0 0 1 3-3h9a3 3 0 0 1 3 3v5a3 3 0 0 1-3 3h-5l-4.5 3v-3h-.5a3 3 0 0 1-3-3v-5Z"
                stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>
              <path d="M8 9.5h8M8 12.5h5" stroke="currentColor"
                stroke-width="1.5" stroke-linecap="round"/>
            </svg>
          </span>
          <span>meetbrain<span class="mb-brand-ai"> ai</span></span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_page_heading(
    eyebrow: str,
    title: str,
    description: str | None = None,
) -> None:
    st.markdown(
        f'<p class="mb-eyebrow">{html.escape(eyebrow)}</p>',
        unsafe_allow_html=True,
    )
    st.title(title)
    if description:
        st.markdown(
            f'<p class="mb-lede">{html.escape(description)}</p>',
            unsafe_allow_html=True,
        )


def format_meeting_date(meeting: Meeting) -> str:
    value = meeting.meeting_date
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone().strftime("%b %d, %Y").replace(" 0", " ")


def report_markdown(meeting: Meeting) -> str:
    report = meeting.report
    sections = [
        f"# {meeting.title}",
        f"**Meeting date:** {format_meeting_date(meeting)}",
        "",
        "## Executive summary",
        report.summary,
        "",
        "## Key decisions",
    ]
    if report.key_decisions:
        for decision in report.key_decisions:
            sections.extend(
                [
                    f"- {decision.decision_description}",
                    f"  - Conditions: {', '.join(decision.conditions) or 'None stated'}",
                    f"  - Evidence: {decision.supporting_evidence}",
                ]
            )
    else:
        sections.append("No key decisions identified.")

    sections.extend(["", "## Action items"])
    if report.action_items:
        for action in report.action_items:
            sections.extend(
                [
                    f"- {action.task_description}",
                    f"  - Owner: {action.assigned_owner or 'Unassigned'}",
                    f"  - Deadline: {action.deadline or 'Not specified'}",
                    f"  - Status: {action.status.value.replace('_', ' ').title()}",
                    f"  - Evidence: {action.supporting_evidence}",
                ]
            )
    else:
        sections.append("No action items identified.")

    sections.extend(["", "## Open questions"])
    if report.open_questions:
        for question in report.open_questions:
            sections.extend(
                [
                    f"- {question.question}",
                    f"  - Evidence: {question.supporting_evidence}",
                ]
            )
    else:
        sections.append("No open questions identified.")
    return "\n".join(sections)


def report_file_name(meeting: Meeting) -> str:
    title = re.sub(r"[^a-z0-9]+", "-", meeting.title.casefold()).strip("-")
    return f"{title or 'meeting'}-report.md"


def render_report(meeting: Meeting) -> None:
    st.markdown(
        f'<p class="mb-eyebrow">MEETING INTELLIGENCE · {format_meeting_date(meeting)}</p>',
        unsafe_allow_html=True,
    )
    st.title(meeting.title)
    people = ", ".join(meeting.participants) if meeting.participants else "No participants listed"
    st.caption(people)

    st.markdown("### Executive summary")
    st.text(meeting.report.summary)

    st.markdown('<div class="mb-section-rule"></div>', unsafe_allow_html=True)
    st.markdown("### Decisions")
    if not meeting.report.key_decisions:
        st.caption("No key decisions were identified.")
    for index, decision in enumerate(meeting.report.key_decisions, start=1):
        st.text(f"{index:02d}   {decision.decision_description}")
        if decision.conditions:
            st.markdown("Conditions")
            for condition in decision.conditions:
                st.text(condition)
        with st.expander("View source evidence"):
            st.text(decision.supporting_evidence)

    st.markdown('<div class="mb-section-rule"></div>', unsafe_allow_html=True)
    st.markdown("### Action items")
    if not meeting.report.action_items:
        st.caption("No action items were identified.")
    for action in meeting.report.action_items:
        with st.container(key=f"action-report-{action.id}"):
            st.text(action.task_description)
            owner, deadline, status = st.columns([1.2, 1.2, 1])
            with owner:
                st.caption("OWNER")
                st.write(action.assigned_owner or "Unassigned")
            with deadline:
                st.caption("DEADLINE")
                st.write(action.deadline or "Not specified")
            with status:
                st.caption("STATUS")
                st.write(action.status.value.replace("_", " ").title())
            with st.expander("View source evidence"):
                st.text(action.supporting_evidence)

    st.markdown('<div class="mb-section-rule"></div>', unsafe_allow_html=True)
    st.markdown("### Open questions")
    if not meeting.report.open_questions:
        st.caption("No open questions were identified.")
    for question in meeting.report.open_questions:
        st.text(question.question)
        with st.expander("View source evidence"):
            st.text(question.supporting_evidence)

    st.markdown('<div class="mb-section-rule"></div>', unsafe_allow_html=True)
    st.markdown("### Original transcript")
    with st.expander("Read transcript"):
        st.text(meeting.transcript)

    st.download_button(
        "Download report as Markdown",
        data=report_markdown(meeting),
        file_name=report_file_name(meeting),
        mime="text/markdown",
        icon=":material/download:",
        key=f"download-report-{meeting.id}",
    )
    with st.expander("Copy-ready report text"):
        st.code(report_markdown(meeting), language=None, wrap_lines=True)
