from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException

from app.config import settings
from app.models import (
    ActionItemUpdate,
    AccountCreate,
    AccountLogin,
    AuthLaunchConsume,
    AuthLaunchToken,
    AuthTokenResponse,
    FollowUpIn,
    FollowUpOut,
    Meeting,
    MeetingIn,
    MeetingResponse,
    QueryIn,
)
from app.services.auth import DuplicateEmailError, RateLimitError
from app.services.llm import LLMProviderError, LLMRateLimitError, LLMService
from app.services.database import create_auth_service, create_storage
from app.services.storage import MeetingStorage, UsageLimitExceeded
from app.services.workflows import (
    WorkflowInputError,
    WorkflowRateLimitError,
    analyze_meeting,
    answer_historical_question,
    draft_follow_up,
    seed_demo_meeting,
    update_action_item as update_action_item_service,
)


def get_storage() -> MeetingStorage:
    return create_storage()


def _legacy_authorized_context(
    organization_id: str = Header(default="default", alias="X-Organization-ID"),
    user_id: str = Header(default="anonymous", alias="X-User-ID"),
    authorization: Optional[str] = Header(default=None),
) -> dict:
    if settings.auth_token:
        expected = f"Bearer {settings.auth_token}"
        if authorization != expected:
            raise HTTPException(status_code=401, detail="Unauthorized")
    return {"organization_id": organization_id, "user_id": user_id}


def authorized_context(
    organization_id: str = Header(default="default", alias="X-Organization-ID"),
    user_id: str = Header(default="anonymous", alias="X-User-ID"),
    authorization: Optional[str] = Header(default=None),
) -> dict:
    if authorization:
        scheme, separator, token = authorization.partition(" ")
        if not separator or scheme.lower() != "bearer" or not token.strip():
            raise HTTPException(status_code=401, detail="Unauthorized")
        authenticated_user = create_auth_service().get_session_user(token.strip())
        if authenticated_user:
            return {
                "organization_id": authenticated_user["organization_id"],
                "user_id": authenticated_user["id"],
                "is_demo": authenticated_user["is_demo"],
            }
        if settings.require_auth:
            raise HTTPException(status_code=401, detail="Unauthorized")
        if settings.auth_token and authorization != f"Bearer {settings.auth_token}":
            raise HTTPException(status_code=401, detail="Unauthorized")
        if settings.auth_token:
            return {
                "organization_id": organization_id,
                "user_id": user_id,
                "is_demo": False,
            }
    elif settings.require_auth:
        raise HTTPException(status_code=401, detail="Authentication required")
    return {"organization_id": organization_id, "user_id": user_id, "is_demo": False}


router = APIRouter()
llm = LLMService()


def _require_account_token(authorization: Optional[str]) -> str:
    if not authorization:
        raise HTTPException(status_code=401, detail="Authentication required")
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=401, detail="Unauthorized")
    return token.strip()


def _account_user(token: str) -> dict:
    user = create_auth_service().get_session_user(token)
    if not user:
        raise HTTPException(status_code=401, detail="Session expired or invalid")
    return user


@router.post("/api/v1/auth/signup", status_code=201, response_model=AuthTokenResponse)
def create_account(payload: AccountCreate):
    try:
        return create_auth_service().create_account(
            payload.name,
            payload.email,
            payload.password,
        )
    except DuplicateEmailError as exc:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists.",
        ) from exc


@router.post("/api/v1/auth/login", response_model=AuthTokenResponse)
def login(payload: AccountLogin):
    service = create_auth_service()
    try:
        result = service.authenticate(payload.email, payload.password)
    except RateLimitError as exc:
        raise HTTPException(
            status_code=429,
            detail="Too many sign-in attempts. Please try again in 15 minutes.",
            headers={"Retry-After": "900"},
        ) from exc
    if not result:
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    return result


@router.post("/api/v1/auth/demo", response_model=AuthTokenResponse)
def create_demo_session():
    storage = create_storage()
    try:
        storage.reserve_deployment_usage(
            "demo_session",
            settings.max_daily_demo_sessions,
        )
    except UsageLimitExceeded as exc:
        raise HTTPException(
            status_code=429,
            detail=str(exc),
            headers={"Retry-After": "86400"},
        ) from exc
    session = create_auth_service().create_demo_session()
    seed_demo_meeting(session["user"]["organization_id"], storage)
    return session


@router.get("/api/v1/auth/me")
def get_current_account(authorization: Optional[str] = Header(default=None)):
    token = _require_account_token(authorization)
    return _account_user(token)


@router.post("/api/v1/auth/logout", status_code=204)
def logout(authorization: Optional[str] = Header(default=None)):
    token = _require_account_token(authorization)
    service = create_auth_service()
    if not service.get_session_user(token):
        raise HTTPException(status_code=401, detail="Session expired or invalid")
    service.revoke_session(token)
    return None


@router.post("/api/v1/auth/launch", response_model=AuthLaunchToken)
def create_launch_token(context: dict = Depends(authorized_context)):
    token, expires_at = create_auth_service().create_launch_token(
        context["user_id"]
    )
    return {"launch_token": token, "expires_at": expires_at}


@router.post("/api/v1/auth/launch/consume", response_model=AuthTokenResponse)
def consume_launch_token(payload: AuthLaunchConsume):
    session = create_auth_service().consume_launch_token(payload.launch_token)
    if not session:
        raise HTTPException(
            status_code=401,
            detail="Launch link is invalid, expired, or already used.",
        )
    return session


def meeting_response(meeting: Meeting) -> MeetingResponse:
    return MeetingResponse(
        id=meeting.id,
        organization_id=meeting.organization_id,
        title=meeting.title,
        meeting_date=meeting.meeting_date,
        participants=meeting.participants,
        report=meeting.report,
        created_at=meeting.created_at,
    )


@router.get("/health")
def health(storage: MeetingStorage = Depends(get_storage)):
    return {"status": "ok", "service": "MeetBrain AI", "version": "2.0"}


@router.post("/api/v1/meetings", status_code=201)
async def create_meeting(
    payload: MeetingIn,
    context: dict = Depends(authorized_context),
    storage: MeetingStorage = Depends(get_storage),
):
    try:
        meeting = await analyze_meeting(payload, context, storage, llm)
    except LLMRateLimitError as exc:
        raise HTTPException(
            status_code=429,
            detail="Groq rate limit or usage quota reached. Check your Groq limits and retry later.",
            headers={"Retry-After": exc.retry_after} if exc.retry_after else None,
        ) from exc
    except (UsageLimitExceeded, WorkflowRateLimitError) as exc:
        raise HTTPException(
            status_code=429,
            detail=str(exc),
            headers={"Retry-After": "86400"},
        ) from exc
    except WorkflowInputError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except LLMProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="Meeting analysis failed report validation.",
        ) from exc
    return meeting_response(meeting)


@router.get("/api/v1/meetings")
def list_meetings(
    context: dict = Depends(authorized_context),
    storage: MeetingStorage = Depends(get_storage),
):
    return [
        meeting_response(item)
        for item in storage.list_meetings(context["organization_id"])
    ]


@router.get("/api/v1/meetings/{meeting_id}")
def get_meeting(
    meeting_id: str,
    context: dict = Depends(authorized_context),
    storage: MeetingStorage = Depends(get_storage),
):
    meeting = storage.get_meeting(meeting_id, context["organization_id"])
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return meeting_response(meeting)


@router.delete("/api/v1/meetings/{meeting_id}", status_code=204)
def delete_meeting(
    meeting_id: str,
    context: dict = Depends(authorized_context),
    storage: MeetingStorage = Depends(get_storage),
):
    if not storage.delete_meeting(meeting_id, context["organization_id"]):
        raise HTTPException(status_code=404, detail="Meeting not found")
    return None


@router.post("/api/v1/query")
async def query_meetings(
    payload: QueryIn,
    context: dict = Depends(authorized_context),
    storage: MeetingStorage = Depends(get_storage),
):
    try:
        return await answer_historical_question(
            payload.question,
            context,
            storage,
            llm,
            payload.meeting_ids,
        )
    except (UsageLimitExceeded, WorkflowRateLimitError) as exc:
        raise HTTPException(
            status_code=429,
            detail=str(exc),
            headers={"Retry-After": "86400"},
        ) from exc
    except WorkflowInputError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except LLMRateLimitError as exc:
        raise HTTPException(
            status_code=429,
            detail="Groq rate limit or usage quota reached. Check your Groq limits and retry later.",
            headers={"Retry-After": exc.retry_after} if exc.retry_after else None,
        ) from exc
    except LLMProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/api/v1/action-items")
def list_action_items(
    owner: str | None = None,
    context: dict = Depends(authorized_context),
    storage: MeetingStorage = Depends(get_storage),
):
    return storage.list_action_items(context["organization_id"], owner)


@router.patch("/api/v1/action-items/{action_id}")
def update_action_item(
    action_id: str,
    payload: ActionItemUpdate,
    meeting_id: str,
    context: dict = Depends(authorized_context),
    storage: MeetingStorage = Depends(get_storage),
):
    if not update_action_item_service(
        meeting_id, action_id, payload.status, context, storage
    ):
        raise HTTPException(status_code=404, detail="Action item or meeting not found")
    return {"id": action_id, "meeting_id": meeting_id, "status": payload.status}


@router.post("/api/v1/follow-ups")
async def create_follow_up(
    payload: FollowUpIn,
    context: dict = Depends(authorized_context),
    storage: MeetingStorage = Depends(get_storage),
):
    try:
        draft = await draft_follow_up(
            payload.meeting_id,
            payload.recipient,
            payload.tone,
            context,
            storage,
            llm,
        )
    except UsageLimitExceeded as exc:
        raise HTTPException(
            status_code=429,
            detail=str(exc),
            headers={"Retry-After": "86400"},
        ) from exc
    except LLMRateLimitError as exc:
        raise HTTPException(
            status_code=429,
            detail="Groq rate limit or usage quota reached. Check your Groq limits and retry later.",
            headers={"Retry-After": exc.retry_after} if exc.retry_after else None,
        ) from exc
    except LLMProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if not draft:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return FollowUpOut(subject=draft["subject"], body=draft["body"], approved=False)


@router.post("/api/v1/workflows/{workflow_id}/approve")
def approve_workflow(workflow_id: str, context: dict = Depends(authorized_context)):
    return {
        "workflow_id": workflow_id,
        "approval_status": "approved",
        "execution_status": "ready",
    }


@router.get("/api/v1/workflows/{workflow_id}/trace")
def get_trace(
    workflow_id: str,
    context: dict = Depends(authorized_context),
    storage: MeetingStorage = Depends(get_storage),
):
    trace = storage.get_trace(workflow_id, context["organization_id"])
    if not trace:
        raise HTTPException(status_code=404, detail="Trace not found")
    return trace
