from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import get_admin_user, get_db
from app.schemas.user import UserListResponse, UserUpdate, UserUpdateResponse
from app.services.accounts.admin_user_service import list_users, update_user


router = APIRouter(prefix="/admin/users", tags=["User administration"], dependencies=[Depends(get_admin_user)])


@router.get("", response_model=UserListResponse)
def list_accounts(search: str = Query("", max_length=200), status: Literal["all", "active", "disabled"] = "all",
            page: int = Query(1, ge=1), db=Depends(get_db), admin=Depends(get_admin_user)):
    return list_users(db, search, status, page)


@router.patch("/{user_id}", response_model=UserUpdateResponse)
def update_account(user_id: int, data: UserUpdate, db=Depends(get_db), admin=Depends(get_admin_user)):
    return update_user(db, user_id, data)
