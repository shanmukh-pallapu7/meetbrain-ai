import asyncio

import streamlit as st

from app.config import settings
from app.services.llm import LLMStructuredOutputError, LLMProviderError, LLMRateLimitError
from app.services.storage import MeetingStorage, UsageLimitExceeded
from app.services.workflows import (
    WorkflowInputError,
    WorkflowRateLimitError,
    answer_historical_question,
)
from app.ui.components import render_page_heading

_SUGGESTED_QUESTIONS = (
    "What decisions are waiting on a condition?",
    "Which actions have no owner?",
    "What did we agree about the first release?",
)


def _set_question(value: str) -> None:
    st.session_state["ask-meetbrain-question"] = value


def render_ask(
    storage: MeetingStorage,
    llm,
    context: dict,
) -> None:
    render_page_heading(
        "MEETING MEMORY",
        "Ask MeetBrain",
        "Ask across your authorized meeting history. Answers rely on retrieved transcript evidence.",
    )
    meetings = storage.list_meetings(context["organization_id"])
    if not meetings:
        st.markdown("### Your meeting history is still empty.")
        st.markdown("Analyze a meeting first; then ask questions grounded in it.")
        return

    st.caption(
        f"Questions are limited to {settings.max_query_chars:,} characters. "
        "MeetBrain abstains when it cannot find supporting evidence."
    )
    st.markdown("Suggested questions")
    suggestions = st.columns(3)
    for column, question in zip(suggestions, _SUGGESTED_QUESTIONS):
        with column:
            if st.button(
                question,
                key=f"suggested-question-{question}",
                use_container_width=True,
            ):
                _set_question(question)
                st.rerun()

    question = st.text_area(
        "Your question",
        key="ask-meetbrain-question",
        max_chars=settings.max_query_chars,
        height=104,
        placeholder="What did we decide about the launch?",
    )
    if st.button(
        "Ask",
        type="primary",
        key="ask-meetbrain-submit",
        disabled=not (question or "").strip(),
        icon=":material/arrow_upward:",
    ):
        try:
            with st.spinner("Searching your meeting history…"):
                result = asyncio.run(
                    answer_historical_question(
                        (question or "").strip(),
                        context,
                        storage,
                        llm,
                    )
                )
            st.session_state["last_rag_result"] = result.model_dump(mode="json")
            st.session_state["last_rag_question"] = question.strip()
        except (
            LLMRateLimitError,
            LLMProviderError,
            UsageLimitExceeded,
            WorkflowInputError,
            WorkflowRateLimitError,
            LLMStructuredOutputError,
        ) as exc:
            st.error(f"Could not answer that question: {exc}")
        except ValueError:
            st.error("Could not validate the answer.")

    result_data = st.session_state.get("last_rag_result")
    if not result_data:
        return
    st.markdown('<div class="mb-section-rule"></div>', unsafe_allow_html=True)
    st.markdown("### Answer")
    if st.session_state.get("last_rag_question"):
        st.caption("Asked: " + st.session_state["last_rag_question"])
    if result_data["found"]:
        st.text(result_data["answer"])
        st.caption(
            "Provider-generated answer from retrieved excerpts" if settings.llm_api_key
            else "Local retrieval · verbatim transcript excerpt"
        )
    else:
        st.info(result_data["answer"])
    citations = result_data.get("citations", [])
    if citations:
        st.markdown("#### Sources")
        for citation in citations:
            with st.expander(citation["meeting_title"]):
                st.text(citation["excerpt"])
