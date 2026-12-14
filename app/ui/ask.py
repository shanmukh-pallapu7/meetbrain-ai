import asyncio
import re
from html import escape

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


_UUID = r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}"
# Match bracketed provider citations and standalone UUIDs. Ordinary square-
# bracketed transcript text stays literal unless it resembles a citation.
_REFERENCE = re.compile(
    rf"【(?P<wide>[^【】\n]*)】|\[(?P<square>[^\[\]\n]*)\]"
    rf"|(?<![\w【\[-])(?P<bare>{_UUID})(?![\w】\]-])",
    re.IGNORECASE,
)


def _set_question(value: str) -> None:
    st.session_state["ask-meetbrain-question"] = value


def _citation_link(number: int) -> str:
    return f'<a href="#meeting-source-{number}" target="_self">[{number}]</a>'


def _format_citations(answer: str, citations: list[dict]) -> tuple[str, list[dict]]:
    authorized = {
        source["chunk_id"].lower(): source for source in citations
        if re.fullmatch(_UUID, source.get("chunk_id") or "", re.IGNORECASE)
    }
    numbers = {}
    parts = []
    end = 0
    for match in _REFERENCE.finditer(answer):
        parts.append(escape(answer[end:match.start()]))
        end = match.end()
        marker = match.group(match.lastgroup).strip()
        if match.lastgroup == "square" and not re.search(
            rf"{_UUID}|[0-9a-f]{{6,}}-|^\d+$", marker, re.IGNORECASE
        ):
            parts.append(escape(match.group()))
            continue
        ids = re.split(r"\s*[,;]\s*", marker.lower())
        for chunk_id in ids:
            if chunk_id in authorized:
                number = numbers.setdefault(chunk_id, len(numbers) + 1)
                parts.append(_citation_link(number))
            else:
                parts.append("(unverified source)")
    parts.append(escape(answer[end:]))
    return "".join(parts), [authorized[chunk_id] for chunk_id in numbers]


def _render_answer(result: dict) -> None:
    if not result["found"]:
        st.info(result["answer"])
        return

    citations = result.get("citations") or []
    answer = result["answer"]
    if settings.llm_api_key:
        html, sources = _format_citations(answer, citations)
    else:
        # Keep user-authored bracketed text in a verbatim excerpt literal.
        html, sources = escape(answer), []
        if len(citations) == 1:
            source = citations[0]
            if (source.get("excerpt") and answer.startswith(source["excerpt"])
                    and re.fullmatch(_UUID, source.get("chunk_id") or "", re.IGNORECASE)):
                html += " " + _citation_link(1)
                sources = [source]
    st.html(f'<div style="white-space: pre-wrap">{html}</div>')
    st.caption(
        "Provider-generated answer from retrieved excerpts" if settings.llm_api_key
        else "Local retrieval · verbatim transcript excerpt"
    )
    if not sources:
        st.caption("No verified source citation.")
        return
    st.markdown("#### Sources")
    for number, source in enumerate(sources, start=1):
        title = escape(source.get("meeting_title") or "Meeting transcript")
        st.html(f'<h5 id="meeting-source-{number}">[{number}] {title}</h5>')
        st.text(source["excerpt"])
        if source.get("similarity") is not None:
            st.caption(f"Retrieval similarity {source['similarity']:.3f}")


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
    _render_answer(result_data)
