"""User input and safe public/account-administration responses."""
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    email: EmailStr | None = Field(default=None, max_length=320)
    is_active: bool | None = None

    @field_validator("full_name", "email", mode="before")
    @classmethod
    def strip_text(cls, value):
        return value.strip() if isinstance(value, str) else value


class PublicUserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    is_admin: bool


class ManagedUserResponse(PublicUserResponse):
    is_active: bool
    created_at: datetime


class ManagedUserListItem(ManagedUserResponse):
    product_count: int
    report_count: int


class UserSummaryResponse(BaseModel):
    total: int
    active: int
    disabled: int


class UserListResponse(BaseModel):
    users: list[ManagedUserListItem]
    total: int
    page: int
    total_pages: int
    summary: UserSummaryResponse


class UserUpdateResponse(BaseModel):
    user: ManagedUserResponse
