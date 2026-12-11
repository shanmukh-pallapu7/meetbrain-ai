import streamlit as st

from app.models import ActionStatus
from app.services.storage import MeetingStorage
from app.services.workflows import update_action_item
from app.ui.components import render_page_heading


def render_actions(storage: MeetingStorage, context: dict) -> None:
    render_page_heading(
        "FOLLOW-THROUGH",
        "Action items",
        "Keep responsibilities and status close to the meeting that created them.",
    )
    meetings = {
        meeting.id: meeting
        for meeting in storage.list_meetings(context["organization_id"])
    }
    actions = storage.list_action_items(context["organization_id"])
    if not actions:
        st.markdown("### No action items yet.")
        st.markdown("When a meeting identifies a task, it will appear here.")
        return

    statuses = list(ActionStatus)
    for action in actions:
        meeting = meetings.get(action.meeting_id)
        with st.container(key=f"action-row-{action.id}"):
            st.text(action.task_description)
            meeting_title = meeting.title if meeting else "Meeting unavailable"
            st.caption(
                f"{meeting_title} · Owner: {action.assigned_owner or 'Unassigned'} · "
                f"Due: {action.deadline or 'Not specified'}"
            )
            status_col, save_col = st.columns([1.5, 1], vertical_alignment="bottom")
            with status_col:
                status = st.selectbox(
                    "Status",
                    statuses,
                    index=statuses.index(action.status),
                    format_func=lambda value: value.value.replace("_", " ").title(),
                    key=f"action-status-{action.id}",
                )
            with save_col:
                if st.button(
                    "Save status",
                    key=f"save-action-status-{action.id}",
                    disabled=status == action.status,
                ):
                    updated = update_action_item(
                        action.meeting_id,
                        action.id,
                        status,
                        context,
                        storage,
                    )
                    if updated:
                        st.toast("Action status updated.")
                        st.rerun()
                    else:
                        st.error("This action item is no longer available.")
