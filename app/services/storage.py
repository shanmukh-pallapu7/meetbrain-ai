import json
import sqlite3
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Protocol

from app.models import (
    ActionStatus,
    Meeting,
    MeetingReport,
    TraceOut,
)


class UsageLimitExceeded(Exception):
    def __init__(self, meter: str, limit: int):
        super().__init__(f"Daily {meter.replace('_', ' ')} limit reached ({limit}).")
        self.meter = meter
        self.limit = limit


class MeetingStorage(Protocol):
    def save_meeting(self, meeting: Meeting, chunks: list[dict]): ...

    def get_meeting(self, meeting_id: str, organization_id: str) -> Meeting | None: ...

    def list_meetings(self, organization_id: str) -> list[Meeting]: ...

    def delete_meeting(self, meeting_id: str, organization_id: str) -> bool: ...

    def get_chunks(self, organization_id: str, meeting_ids: list[str] | None = None): ...

    def update_action_status(
        self,
        meeting_id: str,
        action_id: str,
        organization_id: str,
        status: ActionStatus,
    ) -> bool: ...

    def save_trace(self, trace: TraceOut): ...

    def get_trace(
        self, trace_id: str, organization_id: str | None = None
    ) -> TraceOut | None: ...

    def list_action_items(self, organization_id: str, owner: str | None = None): ...

    def reserve_account_usage(
        self,
        organization_id: str,
        meter: str,
        limit: int,
        usage_date: str | None = None,
    ) -> None: ...

    def reserve_deployment_usage(
        self, meter: str, limit: int, usage_date: str | None = None
    ) -> None: ...


class Storage:
    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    def _init_db(self):
        with self._connect() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS meetings (
                    id TEXT PRIMARY KEY,
                    organization_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    meeting_date TEXT NOT NULL,
                    participants TEXT NOT NULL,
                    transcript TEXT NOT NULL,
                    report TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS chunks (
                    id TEXT PRIMARY KEY,
                    meeting_id TEXT NOT NULL,
                    organization_id TEXT NOT NULL,
                    chunk_text TEXT NOT NULL,
                    source_offset INTEGER NOT NULL,
                    embedding TEXT,
                    FOREIGN KEY(meeting_id) REFERENCES meetings(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS traces (
                    id TEXT PRIMARY KEY,
                    workflow_name TEXT NOT NULL,
                    selected_tool TEXT NOT NULL,
                    approval_status TEXT NOT NULL,
                    execution_status TEXT NOT NULL,
                    latency_ms INTEGER NOT NULL,
                    token_consumption INTEGER NOT NULL,
                    estimated_cost REAL NOT NULL,
                    details TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    organization_id TEXT
                );
                CREATE TABLE IF NOT EXISTS daily_usage (
                    usage_date TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    scope_id TEXT NOT NULL,
                    meter TEXT NOT NULL,
                    count INTEGER NOT NULL,
                    PRIMARY KEY (usage_date, scope, scope_id, meter)
                );
                """
            )
            trace_columns = {
                row["name"] for row in db.execute("PRAGMA table_info(traces)").fetchall()
            }
            if "organization_id" not in trace_columns:
                db.execute("ALTER TABLE traces ADD COLUMN organization_id TEXT")

    @staticmethod
    def _today_utc() -> str:
        return datetime.now(timezone.utc).date().isoformat()

    def _reserve_usage(
        self,
        scope: str,
        scope_id: str,
        meter: str,
        limit: int,
        usage_date: str | None = None,
    ) -> None:
        usage_date = usage_date or self._today_utc()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if limit <= 0:
                raise UsageLimitExceeded(meter, limit)
            row = db.execute(
                "SELECT count FROM daily_usage "
                "WHERE usage_date = ? AND scope = ? AND scope_id = ? AND meter = ?",
                (usage_date, scope, scope_id, meter),
            ).fetchone()
            if row and row["count"] >= limit:
                raise UsageLimitExceeded(meter, limit)
            db.execute(
                "INSERT INTO daily_usage (usage_date, scope, scope_id, meter, count) "
                "VALUES (?, ?, ?, ?, 1) "
                "ON CONFLICT (usage_date, scope, scope_id, meter) "
                "DO UPDATE SET count = count + 1",
                (usage_date, scope, scope_id, meter),
            )

    def reserve_account_usage(
        self,
        organization_id: str,
        meter: str,
        limit: int,
        usage_date: str | None = None,
    ) -> None:
        self._reserve_usage("account", organization_id, meter, limit, usage_date)

    def reserve_deployment_llm_call(
        self, limit: int, usage_date: str | None = None
    ) -> None:
        self.reserve_deployment_usage("llm_call", limit, usage_date)

    def reserve_deployment_usage(
        self, meter: str, limit: int, usage_date: str | None = None
    ) -> None:
        self._reserve_usage("deployment", "all", meter, limit, usage_date)

    def save_meeting(self, meeting: Meeting, chunks: list[dict]):
        with self._connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO meetings VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    meeting.id,
                    meeting.organization_id,
                    meeting.title,
                    meeting.meeting_date.isoformat(),
                    json.dumps(meeting.participants),
                    meeting.transcript,
                    meeting.report.model_dump_json(),
                    meeting.created_at.isoformat(),
                ),
            )
            db.execute("DELETE FROM chunks WHERE meeting_id = ?", (meeting.id,))
            db.executemany(
                "INSERT INTO chunks (id, meeting_id, organization_id, chunk_text, source_offset, embedding) VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (
                        chunk["id"],
                        meeting.id,
                        meeting.organization_id,
                        chunk["text"],
                        chunk["offset"],
                        json.dumps(chunk.get("embedding", [])),
                    )
                    for chunk in chunks
                ],
            )
        return meeting

    def get_meeting(self, meeting_id: str, organization_id: str) -> Meeting | None:
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM meetings WHERE id = ? AND organization_id = ?",
                (meeting_id, organization_id),
            ).fetchone()
        return self._meeting_from_row(row) if row else None

    def list_meetings(self, organization_id: str) -> list[Meeting]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT * FROM meetings WHERE organization_id = ? ORDER BY created_at DESC",
                (organization_id,),
            ).fetchall()
        return [self._meeting_from_row(row) for row in rows]

    def delete_meeting(self, meeting_id: str, organization_id: str) -> bool:
        with self._connect() as db:
            cursor = db.execute(
                "DELETE FROM meetings WHERE id = ? AND organization_id = ?",
                (meeting_id, organization_id),
            )
            if cursor.rowcount:
                db.execute(
                    "DELETE FROM chunks WHERE meeting_id = ? AND organization_id = ?",
                    (meeting_id, organization_id),
                )
            return cursor.rowcount > 0

    def get_chunks(self, organization_id: str, meeting_ids: list[str] | None = None):
        with self._connect() as db:
            if meeting_ids:
                placeholders = ",".join("?" for _ in meeting_ids)
                rows = db.execute(
                    f"SELECT c.*, m.title FROM chunks c JOIN meetings m ON m.id = c.meeting_id "
                    f"WHERE c.organization_id = ? AND c.meeting_id IN ({placeholders})",
                    (organization_id, *meeting_ids),
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT c.*, m.title FROM chunks c JOIN meetings m ON m.id = c.meeting_id "
                    "WHERE c.organization_id = ?",
                    (organization_id,),
                ).fetchall()
        return [dict(row) for row in rows]

    def update_action_status(self, meeting_id: str, action_id: str, organization_id: str, status: ActionStatus) -> bool:
        meeting = self.get_meeting(meeting_id, organization_id)
        if not meeting:
            return False
        changed = False
        for action in meeting.report.action_items:
            if action.id == action_id:
                action.status = status
                changed = True
                break
        if changed:
            with self._connect() as db:
                db.execute(
                    "UPDATE meetings SET report = ? WHERE id = ? AND organization_id = ?",
                    (
                        meeting.report.model_dump_json(),
                        meeting.id,
                        organization_id,
                    ),
                )
        return changed

    def save_trace(self, trace: TraceOut):
        with self._connect() as db:
            db.execute(
                "INSERT INTO traces "
                "(id, workflow_name, selected_tool, approval_status, execution_status, "
                "latency_ms, token_consumption, estimated_cost, details, created_at, organization_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    trace.id,
                    trace.workflow_name,
                    trace.selected_tool,
                    trace.approval_status,
                    trace.execution_status,
                    trace.latency_ms,
                    trace.token_consumption,
                    trace.estimated_cost,
                    json.dumps(trace.details),
                    trace.created_at.isoformat(),
                    trace.organization_id,
                ),
            )

    def get_trace(self, trace_id: str, organization_id: str | None = None) -> TraceOut | None:
        with self._connect() as db:
            if organization_id is None:
                row = db.execute("SELECT * FROM traces WHERE id = ?", (trace_id,)).fetchone()
            else:
                row = db.execute(
                    "SELECT * FROM traces WHERE id = ? AND organization_id = ?",
                    (trace_id, organization_id),
                ).fetchone()
        if not row:
            return None
        return TraceOut(
            id=row["id"],
            workflow_name=row["workflow_name"],
            selected_tool=row["selected_tool"],
            approval_status=row["approval_status"],
            execution_status=row["execution_status"],
            latency_ms=row["latency_ms"],
            token_consumption=row["token_consumption"],
            estimated_cost=row["estimated_cost"],
            details=json.loads(row["details"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            organization_id=row["organization_id"],
        )

    def list_action_items(self, organization_id: str, owner: str | None = None):
        items = []
        for meeting in self.list_meetings(organization_id):
            for action in meeting.report.action_items:
                if owner is None or (action.assigned_owner or "").lower() == owner.lower():
                    items.append(action)
        return items

    def _meeting_from_row(self, row):
        return Meeting(
            id=row["id"],
            organization_id=row["organization_id"],
            title=row["title"],
            meeting_date=datetime.fromisoformat(row["meeting_date"]),
            participants=json.loads(row["participants"]),
            transcript=row["transcript"],
            report=MeetingReport.model_validate_json(row["report"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )
