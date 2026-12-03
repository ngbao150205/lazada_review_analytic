"""Authentication workflows and transactions; HTTP requests/cookies stay in the API."""

from dataclasses import dataclass
from datetime import timedelta
import hashlib
import math
import os
import secrets
from urllib.parse import urlencode

from pwdlib import PasswordHash
from sqlalchemy import case, delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError

from app.errors import AuthenticationRequired, Conflict, InvalidInput, RateLimited
from app.security.auth import SESSION_SECONDS, is_admin, is_admin_email, token_hash, utcnow
from database.models import AuthSession, AuthThrottle, PasswordResetToken, User, UserApiToken


passwords = PasswordHash.recommended()
# Perform the same password verification for unknown users.
DUMMY_HASH = passwords.hash(secrets.token_urlsafe(24))


def public_user(user):
    return {"id": user.id, "email": user.email, "full_name": user.full_name, "is_admin": is_admin(user)}


def rate_limit(db, scope, identifier, *, limit, seconds):
    now = utcnow()
    key = hashlib.sha256(f"{scope}:{identifier}".encode()).hexdigest()
    table = AuthThrottle.__table__
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    expired = table.c.window_start <= now - timedelta(seconds=seconds)
    statement = insert(table).values(key=key, window_start=now, attempts=1)
    statement = statement.on_conflict_do_update(index_elements=["key"], set_={
        "window_start": case((expired, now), else_=table.c.window_start),
        "attempts": case((expired, 1), else_=table.c.attempts + 1),
    }).returning(table.c.attempts, table.c.window_start)
    attempts, started = db.execute(statement).one()
    db.commit()  # Failed sign-ins must not roll back their throttle counter.
    if attempts > limit:
        retry = max(1, math.ceil(seconds - (now - started).total_seconds()))
        raise RateLimited("Bạn thao tác quá nhiều lần. Vui lòng thử lại sau.", retry_after=retry)


def create_session(db, user):
    raw = secrets.token_urlsafe(32)
    db.add(AuthSession(user_id=user.id, token_hash=token_hash(raw),
                       expires_at=utcnow() + timedelta(seconds=SESSION_SECONDS)))
    db.execute(delete(AuthSession).where(AuthSession.expires_at <= utcnow()))
    return raw


def revoke_credentials(db, user_id):
    db.execute(delete(AuthSession).where(AuthSession.user_id == user_id))
    db.execute(delete(UserApiToken).where(UserApiToken.user_id == user_id))


@dataclass(frozen=True)
class PasswordResetEmail:
    address: str
    name: str
    link: str


def register_user(db, *, email, full_name, password, client_ip):
    if is_admin_email(email):
        raise Conflict("Email quản trị được cấp qua công cụ quản lý tài khoản, không đăng ký công khai.")
    rate_limit(db, "register-ip", client_ip, limit=10, seconds=3600)
    user = User(email=email, full_name=full_name, password_hash=passwords.hash(password))
    try:
        db.add(user)
        db.flush()
        raw = create_session(db, user)
        result = public_user(user)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise Conflict("Email không thể đăng ký. Hãy đăng nhập hoặc dùng chức năng quên mật khẩu.") from error
    return result, raw


def login_user(db, *, email, password, client_ip):
    rate_limit(db, "login-ip", client_ip, limit=30, seconds=300)
    rate_limit(db, "login-email", email, limit=10, seconds=300)
    user = db.query(User).filter_by(email=email).with_for_update().first()
    valid = passwords.verify(password, user.password_hash if user else DUMMY_HASH)
    if not valid or not user or not user.is_active:
        raise AuthenticationRequired("Email hoặc mật khẩu không đúng.")
    raw = create_session(db, user)
    result = public_user(user)
    db.commit()
    return result, raw


def logout_session(db, raw):
    if raw:
        db.execute(delete(AuthSession).where(AuthSession.token_hash == token_hash(raw)))
        db.commit()


def prepare_password_reset(db, *, email, client_ip):
    """Commit a replacement reset token before returning the email to enqueue."""
    rate_limit(db, "forgot-ip", client_ip, limit=10, seconds=900)
    rate_limit(db, "forgot-email", email, limit=3, seconds=900)
    user = db.query(User).filter_by(email=email, is_active=True).with_for_update().first()
    if not user:
        return None
    raw = secrets.token_urlsafe(32)
    db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
    db.add(PasswordResetToken(user_id=user.id, token_hash=token_hash(raw), expires_at=utcnow() + timedelta(minutes=15)))
    address, name = user.email, user.full_name
    db.commit()
    # Fragment keeps the raw token out of HTTP request URLs and referrers.
    base = os.getenv("AUTH_FRONTEND_URL", "http://localhost:5173").rstrip("/")
    return PasswordResetEmail(address, name, f"{base}/reset-password#{urlencode({'token': raw})}")


def reset_user_password(db, *, token, password, client_ip):
    rate_limit(db, "reset-ip", client_ip, limit=20, seconds=900)
    user_id = db.query(PasswordResetToken.user_id).filter_by(token_hash=token_hash(token)).scalar()
    if user_id is None:
        raise InvalidInput("Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn.")
    # User first, then reset token: same lock order as forgot-password/key rotation.
    user = db.query(User).filter_by(id=user_id, is_active=True).with_for_update().first()
    if not user:
        raise InvalidInput("Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn.")
    reset = db.query(PasswordResetToken).filter_by(token_hash=token_hash(token)).with_for_update().first()
    if not reset or reset.used_at or reset.expires_at <= utcnow():
        raise InvalidInput("Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn.")
    user.password_hash = passwords.hash(password)
    reset.used_at = utcnow()
    revoke_credentials(db, user.id)
    db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id, PasswordResetToken.id != reset.id))
    db.commit()


def _lock_session_user(db, user_id, raw):
    """Recheck the session after the user lock, preventing revoked key rotation."""
    user = db.query(User).filter_by(id=user_id).with_for_update().one_or_none()
    session = db.query(AuthSession).filter(
        AuthSession.user_id == user_id,
        AuthSession.token_hash == token_hash(raw), AuthSession.expires_at > utcnow(),
    ).first() if raw and len(raw) <= 200 else None
    if not user or not user.is_active or not session:
        raise AuthenticationRequired("Vui lòng đăng nhập hoặc dùng khóa API cá nhân hợp lệ.")


def issue_api_token(db, *, user_id, session_token):
    _lock_session_user(db, user_id, session_token)
    db.execute(delete(UserApiToken).where(UserApiToken.user_id == user_id))
    raw = secrets.token_urlsafe(32)
    expires = utcnow() + timedelta(days=90)
    db.add(UserApiToken(user_id=user_id, token_hash=token_hash(raw), expires_at=expires))
    db.commit()
    return {"token": raw, "expires_at": expires.isoformat() + "Z"}


def revoke_api_token(db, *, user_id, session_token):
    _lock_session_user(db, user_id, session_token)
    db.execute(delete(UserApiToken).where(UserApiToken.user_id == user_id))
    db.commit()
