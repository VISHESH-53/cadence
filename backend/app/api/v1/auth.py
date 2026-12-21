"""Authentication REST endpoints (/api/v1/auth)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import (
    clear_auth_cookies,
    enforce_auth_rate_limit,
    enforce_reset_rate_limit,
    get_client_ip,
    get_optional_user,
    get_user_agent,
    set_auth_cookies,
    set_csrf_cookie,
    verify_csrf,
)
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import decode_access_token, generate_csrf_token
from app.models.user import User
from app.schemas.auth import (
    AuthProvidersResponse,
    AuthSessionResponse,
    CsrfResponse,
    ForgotPasswordRequest,
    GoogleAuthRequest,
    LoginRequest,
    RegisterRequest,
    ResendVerificationRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
from app.schemas.common import MessageResponse
from app.services.auth_service import AuthService, serialize_auth_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/csrf", response_model=CsrfResponse)
def issue_csrf_token(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
) -> CsrfResponse:
    existing = request.cookies.get(settings.csrf_cookie_name)
    token = existing if existing and len(existing) >= 32 else generate_csrf_token()
    set_csrf_cookie(response, token, settings)
    return CsrfResponse(csrf_token=token)


@router.get("/providers", response_model=AuthProvidersResponse)
def get_auth_providers(settings: Settings = Depends(get_settings)) -> AuthProvidersResponse:
    return AuthProvidersResponse(
        email_password=True,
        google_oauth=settings.google_oauth_configured,
        google_client_id=settings.google_client_id if settings.google_oauth_configured else None,
        smtp_configured=settings.smtp_configured,
    )


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_auth_rate_limit), Depends(verify_csrf)],
)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    service = AuthService(db, settings)
    user, tokens, sent = service.register(
        payload,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    set_auth_cookies(response, tokens, settings)
    msg = (
        "Account created. Please check your inbox to verify your email address."
        if sent
        else "Account created. Email verification delivery requires SMTP configuration on this server."
    )
    return AuthSessionResponse(
        user=serialize_auth_user(user),
        csrf_token=tokens.csrf_token,
        email_verification_sent=sent,
        message=msg,
    )


@router.post(
    "/login",
    response_model=AuthSessionResponse,
    dependencies=[Depends(enforce_auth_rate_limit), Depends(verify_csrf)],
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    service = AuthService(db, settings)
    user, tokens = service.login(
        payload,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    set_auth_cookies(response, tokens, settings)
    return AuthSessionResponse(user=serialize_auth_user(user), csrf_token=tokens.csrf_token)


@router.post(
    "/google",
    response_model=AuthSessionResponse,
    dependencies=[Depends(enforce_auth_rate_limit), Depends(verify_csrf)],
)
def google_login(
    payload: GoogleAuthRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    service = AuthService(db, settings)
    user, tokens = service.authenticate_google(
        payload.id_token,
        remember_me=payload.remember_me,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    set_auth_cookies(response, tokens, settings)
    return AuthSessionResponse(user=serialize_auth_user(user), csrf_token=tokens.csrf_token)


@router.post(
    "/refresh",
    response_model=AuthSessionResponse,
    dependencies=[Depends(verify_csrf)],
)
def refresh_tokens(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    service = AuthService(db, settings)
    raw_refresh = request.cookies.get(settings.refresh_cookie_name)
    try:
        user, tokens = service.refresh_session(
            raw_refresh,
            ip_address=get_client_ip(request),
            user_agent=get_user_agent(request),
        )
    except Exception:
        clear_auth_cookies(response, settings)
        raise
    set_auth_cookies(response, tokens, settings)
    return AuthSessionResponse(user=serialize_auth_user(user), csrf_token=tokens.csrf_token)


@router.post(
    "/logout",
    response_model=MessageResponse,
    dependencies=[Depends(verify_csrf)],
)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    raw_refresh = request.cookies.get(settings.refresh_cookie_name)
    raw_access = request.cookies.get(settings.access_cookie_name)
    sid = uid = None
    if raw_access:
        try:
            from uuid import UUID

            claims = decode_access_token(raw_access, settings)
            sid = UUID(str(claims["sid"]))
            uid = UUID(str(claims["sub"]))
        except Exception:
            pass
    AuthService(db, settings).logout(raw_refresh, session_id=sid, user_id=uid)
    clear_auth_cookies(response, settings)
    return MessageResponse(message="Signed out successfully.")


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    dependencies=[Depends(enforce_reset_rate_limit), Depends(verify_csrf)],
)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    AuthService(db, settings).forgot_password(payload, ip_address=get_client_ip(request))
    return MessageResponse(
        message="If an account matches that email address, a password reset link has been sent."
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    dependencies=[Depends(enforce_auth_rate_limit), Depends(verify_csrf)],
)
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    AuthService(db, settings).reset_password(
        payload,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    clear_auth_cookies(response, settings)
    return MessageResponse(message="Password updated. You can now sign in with your new password.")


@router.post(
    "/verify-email",
    response_model=MessageResponse,
    dependencies=[Depends(enforce_auth_rate_limit), Depends(verify_csrf)],
)
def verify_email(
    payload: VerifyEmailRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    AuthService(db, settings).verify_email(payload.token)
    return MessageResponse(message="Your email address has been verified.")


@router.post(
    "/resend-verification",
    response_model=MessageResponse,
    dependencies=[Depends(enforce_reset_rate_limit), Depends(verify_csrf)],
)
def resend_verification(
    payload: ResendVerificationRequest,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    sent = AuthService(db, settings).resend_verification(
        user=current_user, email=payload.email
    )
    if not settings.smtp_configured:
        return MessageResponse(
            message="Email delivery is not configured on this server (missing SMTP settings)."
        )
    return MessageResponse(
        message=(
            "A new verification email has been sent."
            if sent
            else "If the account exists and is unverified, a verification email has been sent."
        )
    )
