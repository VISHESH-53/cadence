"""User profile, preferences, password, avatar, session, and account endpoints (/api/v1/users)."""

from __future__ import annotations

from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, Request, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import (
    AuthContext,
    clear_auth_cookies,
    get_auth_context,
    get_client_ip,
    get_user_agent,
    verify_csrf,
)
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.schemas.auth import AuthUserResponse, UserPreferencesBrief
from app.schemas.common import MessageResponse
from app.schemas.user import (
    DeleteAccountRequest,
    SessionItemResponse,
    UpdateMeRequest,
    UpdatePasswordRequest,
    UpdatePreferencesRequest,
)
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users & Settings"])


@router.get("/me", response_model=AuthUserResponse)
def get_me(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthUserResponse:
    return UserService(db, settings).get_me(auth.user)


@router.patch("/me", response_model=AuthUserResponse, dependencies=[Depends(verify_csrf)])
def update_me(
    payload: UpdateMeRequest,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthUserResponse:
    user_resp, _ = UserService(db, settings).update_me(
        auth.user,
        payload,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    return user_resp


@router.patch("/me/password", response_model=MessageResponse, dependencies=[Depends(verify_csrf)])
def update_password(
    payload: UpdatePasswordRequest,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    UserService(db, settings).update_password(
        auth.user,
        payload,
        current_session_id=auth.session_id,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    return MessageResponse(message="Password updated successfully. Other sessions have been signed out.")


@router.post("/me/avatar", response_model=AuthUserResponse, dependencies=[Depends(verify_csrf)])
async def upload_avatar(
    file: UploadFile = File(...),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthUserResponse:
    content = await file.read(settings.max_avatar_bytes + 1)
    return UserService(db, settings).upload_avatar(
        auth.user, content=content, content_type=file.content_type
    )


@router.delete("/me/avatar", response_model=AuthUserResponse, dependencies=[Depends(verify_csrf)])
def remove_avatar(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthUserResponse:
    return UserService(db, settings).remove_avatar(auth.user)


@router.get("/avatars/{filename}")
def serve_avatar(filename: str, settings: Settings = Depends(get_settings)) -> FileResponse:
    safe_name = Path(filename).name
    if safe_name != filename or ".." in safe_name or not safe_name.endswith(".webp"):
        raise NotFoundError("Avatar not found.")
    avatar_dir = (Path(settings.upload_dir).resolve() / "avatars").resolve()
    target = (avatar_dir / safe_name).resolve()
    if target.parent != avatar_dir or not target.is_file():
        raise NotFoundError("Avatar not found.")
    return FileResponse(
        path=target,
        media_type="image/webp",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "public, max-age=86400"},
    )


@router.get("/me/preferences", response_model=UserPreferencesBrief)
def get_preferences(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UserPreferencesBrief:
    return UserService(db, settings).get_preferences(auth.user)


@router.patch("/me/preferences", response_model=UserPreferencesBrief, dependencies=[Depends(verify_csrf)])
def update_preferences(
    payload: UpdatePreferencesRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UserPreferencesBrief:
    return UserService(db, settings).update_preferences(auth.user, payload)


@router.get("/me/sessions", response_model=list[SessionItemResponse])
def list_sessions(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[SessionItemResponse]:
    return UserService(db, settings).list_sessions(auth.user, current_session_id=auth.session_id)


@router.delete("/me/sessions/{session_id}", response_model=MessageResponse, dependencies=[Depends(verify_csrf)])
def revoke_session(
    session_id: UUID,
    response: Response,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    UserService(db, settings).revoke_session(auth.user, session_id)
    if session_id == auth.session_id:
        clear_auth_cookies(response, settings)
    return MessageResponse(message="Session revoked.")


@router.delete("/me/sessions", response_model=MessageResponse, dependencies=[Depends(verify_csrf)])
def revoke_other_sessions(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    count = UserService(db, settings).revoke_other_sessions(
        auth.user, current_session_id=auth.session_id
    )
    return MessageResponse(message=f"Signed out of {count} other session(s).")


@router.delete("/me/google", response_model=AuthUserResponse, dependencies=[Depends(verify_csrf)])
def disconnect_google(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthUserResponse:
    return UserService(db, settings).disconnect_google(auth.user)


@router.delete("/me", response_model=MessageResponse, dependencies=[Depends(verify_csrf)])
def delete_me(
    payload: DeleteAccountRequest,
    response: Response,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    UserService(db, settings).delete_account(auth.user, payload)
    clear_auth_cookies(response, settings)
    return MessageResponse(message="Your account and associated data have been permanently deleted.")
