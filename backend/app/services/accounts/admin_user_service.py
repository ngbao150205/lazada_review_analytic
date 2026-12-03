"""Account administration without exposing credentials or granting admin roles."""

from sqlalchemy import delete, func, or_
from sqlalchemy.exc import IntegrityError

from app.errors import Conflict, NotFound
from app.security.auth import is_admin, is_admin_email
from app.services.accounts.auth_service import revoke_credentials
from database.models import LabelReport, PasswordResetToken, Product, User


def user_json(user):
    return {"id": user.id, "email": user.email, "full_name": user.full_name,
            "is_active": user.is_active, "is_admin": is_admin(user), "created_at": user.created_at}


def list_users(db, search, status, page):
    query = db.query(User)
    if search.strip():
        pattern = "%" + search.strip() + "%"
        query = query.filter(or_(User.email.ilike(pattern), User.full_name.ilike(pattern)))
    if status != "all":
        query = query.filter(User.is_active == (status == "active"))
    total = query.count()
    users = query.order_by(User.created_at.desc(), User.id.desc()).offset((page - 1) * 20).limit(20).all()
    ids = [user.id for user in users]
    products = dict(db.query(Product.owner_id, func.count(Product.id)).filter(Product.owner_id.in_(ids))
                    .group_by(Product.owner_id).all()) if ids else {}
    reports = dict(db.query(LabelReport.reporter_id, func.count(LabelReport.id)).filter(
        LabelReport.reporter_id.in_(ids), LabelReport.status != "cancelled").group_by(LabelReport.reporter_id).all()) if ids else {}
    return {"users": [{**user_json(user), "product_count": products.get(user.id, 0),
                       "report_count": reports.get(user.id, 0)} for user in users],
            "total": total, "page": page, "total_pages": (total + 19) // 20,
            "summary": {"total": db.query(User).count(),
                        "active": db.query(User).filter_by(is_active=True).count(),
                        "disabled": db.query(User).filter_by(is_active=False).count()}}


def update_user(db, user_id, data):
    row = db.query(User).filter_by(id=user_id).with_for_update().first()
    if not row:
        raise NotFound("Không tìm thấy người dùng.")
    email = str(data.email).strip().lower() if data.email is not None else row.email
    active = data.is_active if data.is_active is not None else row.is_active
    if is_admin(row) and (not active or email != row.email):
        raise Conflict("Không thể khóa hoặc thay email tài khoản quản trị tại đây.")
    if email != row.email and is_admin_email(email):
        raise Conflict("Không thể chuyển tài khoản người dùng sang email được dành cho quản trị viên.")
    changed_email = email != row.email
    try:
        if data.full_name is not None:
            row.full_name = data.full_name
        row.email, row.is_active = email, active
        if not active or changed_email:
            revoke_credentials(db, row.id)
            db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == row.id))
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise Conflict("Email đã được sử dụng bởi tài khoản khác.") from error
    return {"user": user_json(row)}
