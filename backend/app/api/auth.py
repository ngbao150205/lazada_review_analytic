"""Authentication HTTP endpoints; workflows and persistence live in auth_service."""

import os

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response

from app.api.dependencies import get_current_user, get_db, get_session_user
from app.schemas.auth import (
    ApiTokenResponse,
    AuthUserResponse,
    EmailRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
)
from app.schemas.common import MessageResponse
from app.security.auth import COOKIE_NAME, check_origin, set_session_cookie
from app.services.accounts import auth_service
from app.services.accounts.auth_mail import send_reset_email


router = APIRouter(prefix="/auth", tags=["Authentication"])


def client_ip(request):
    # Do not trust arbitrary X-Forwarded-For from the caller.
    return request.client.host if request.client else "unknown"


@router.post("/register", status_code=201, response_model=AuthUserResponse)
def register(data: RegisterRequest, request: Request, response: Response, db=Depends(get_db)):
    check_origin(request)
    user, raw = auth_service.register_user(db, email=str(data.email), full_name=data.full_name,
                                           password=data.password, client_ip=client_ip(request))
    set_session_cookie(response, raw)
    return {"user": user}


@router.post("/login", response_model=AuthUserResponse)
def login(data: LoginRequest, request: Request, response: Response, db=Depends(get_db)):
    check_origin(request)
    user, raw = auth_service.login_user(db, email=str(data.email), password=data.password,
                                       client_ip=client_ip(request))
    set_session_cookie(response, raw)
    return {"user": user}


@router.get("/me", response_model=AuthUserResponse)
def me(user=Depends(get_current_user)):
    return {"user": auth_service.public_user(user)}


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db=Depends(get_db)):
    check_origin(request)
    auth_service.logout_session(db, request.cookies.get(COOKIE_NAME))
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="lax",
                           secure=os.getenv("AUTH_COOKIE_SECURE", "false").lower() == "true")


@router.post("/forgot-password", status_code=202, response_model=MessageResponse)
def forgot_password(data: EmailRequest, request: Request, tasks: BackgroundTasks, db=Depends(get_db)):
    check_origin(request)
    email = auth_service.prepare_password_reset(db, email=str(data.email), client_ip=client_ip(request))
    if email:
        tasks.add_task(send_reset_email, email.address, email.name, email.link)
    return {"message": "Nếu email đã được đăng ký, bạn sẽ nhận được liên kết đặt lại mật khẩu."}


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(data: ResetPasswordRequest, request: Request, db=Depends(get_db)):
    check_origin(request)
    auth_service.reset_user_password(db, token=data.token, password=data.password, client_ip=client_ip(request))
    return {"message": "Đã đặt lại mật khẩu. Vui lòng đăng nhập bằng mật khẩu mới."}


@router.post("/api-token", response_model=ApiTokenResponse)
def create_api_token(request: Request, user=Depends(get_session_user), db=Depends(get_db)):
    return auth_service.issue_api_token(db, user_id=user.id, session_token=request.cookies.get(COOKIE_NAME))


@router.delete("/api-token", status_code=204)
def revoke_api_token(request: Request, user=Depends(get_session_user), db=Depends(get_db)):
    auth_service.revoke_api_token(db, user_id=user.id, session_token=request.cookies.get(COOKIE_NAME))
