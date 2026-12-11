from datetime import datetime, timezone
from enum import Enum
import re
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class ActionStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    BLOCKED = "blocked"


class MeetingIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    meeting_date: Optional[datetime] = None
    participants: list[str] = Field(default_factory=list)
    transcript: str = Field(min_length=1)
    organization_id: str = Field(default="default")


class _StrictExtractionModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ActionItemExtraction(_StrictExtractionModel):
    task_description: str
    assigned_owner: str | None
    deadline: str | None
    dependencies: list[str]
    supporting_evidence: str


class DecisionExtraction(_StrictExtractionModel):
    decision_description: str
    conditions: list[str]
    supporting_evidence: str


class OpenQuestionExtraction(_StrictExtractionModel):
    question: str
    supporting_evidence: str


class MeetingReportExtraction(_StrictExtractionModel):
    summary: str
    key_decisions: list[DecisionExtraction]
    action_items: list[ActionItemExtraction]
    open_questions: list[OpenQuestionExtraction]


class ActionItem(ActionItemExtraction):
    model_config = ConfigDict(extra="ignore", strict=False)

    id: str
    meeting_id: str
    assigned_owner: Optional[str] = None
    deadline: Optional[str] = None
    status: ActionStatus = ActionStatus.OPEN
    dependencies: list[str] = Field(default_factory=list)


class Decision(DecisionExtraction):
    model_config = ConfigDict(extra="ignore", strict=False)

    id: str
    meeting_id: str
    conditions: list[str] = Field(default_factory=list)
    decision_timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class OpenQuestion(OpenQuestionExtraction):
    model_config = ConfigDict(extra="ignore", strict=False)


class MeetingReport(BaseModel):
    summary: str
    key_decisions: list[Decision] = Field(default_factory=list)
    action_items: list[ActionItem] = Field(default_factory=list)
    open_questions: list[OpenQuestion] = Field(default_factory=list)


class Meeting(BaseModel):
    id: str
    organization_id: str
    title: str
    meeting_date: datetime
    participants: list[str]
    transcript: str
    report: MeetingReport
    created_at: datetime


class MeetingResponse(BaseModel):
    id: str
    organization_id: str
    title: str
    meeting_date: datetime
    participants: list[str]
    report: MeetingReport
    created_at: datetime


class QueryIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    meeting_ids: list[str] | None = None


class Citation(BaseModel):
    meeting_id: str
    meeting_title: str
    chunk_id: str
    excerpt: str
    similarity: float


class QueryOut(BaseModel):
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    found: bool
    trace_id: str


class ActionItemUpdate(BaseModel):
    status: ActionStatus


class FollowUpIn(BaseModel):
    meeting_id: str
    recipient: Optional[str] = None
    tone: str = "professional"


class FollowUpOut(BaseModel):
    subject: str
    body: str
    approved: bool = False


class TraceOut(BaseModel):
    id: str
    workflow_name: str
    selected_tool: str
    approval_status: str
    execution_status: str
    latency_ms: int
    token_consumption: int
    estimated_cost: float
    details: dict
    created_at: datetime
    organization_id: Optional[str] = None


_EMAIL_PATTERN = re.compile(
    r"^[A-Z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?"
    r"(?:\.[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?)+$",
    re.IGNORECASE,
)


def _normalize_email(value: str) -> str:
    normalized = value.strip().lower()
    if len(normalized) > 254 or not _EMAIL_PATTERN.fullmatch(normalized):
        raise ValueError("Enter a valid email address.")
    local, _, _ = normalized.partition("@")
    if len(local) > 64 or ".." in local:
        raise ValueError("Enter a valid email address.")
    return normalized


class AccountCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Name cannot be blank.")
        return normalized

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return _normalize_email(value)

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 256:
            raise ValueError("Password must be 256 bytes or fewer.")
        return value


class AccountLogin(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return _normalize_email(value)

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 256:
            raise ValueError("Invalid email or password.")
        return value


class AuthenticatedUser(BaseModel):
    id: str
    name: str
    email: str
    organization_id: str
    is_demo: bool = False


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: AuthenticatedUser


class AuthLaunchToken(BaseModel):
    launch_token: str
    expires_at: datetime


class AuthLaunchConsume(BaseModel):
    launch_token: str = Field(min_length=1, max_length=256)
