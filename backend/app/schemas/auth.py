import re
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value):
        if not isinstance(value, str):
            raise ValueError("用户名必须是文字")
        value = value.strip().lower()
        if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,31}", value):
            raise ValueError("用户名须为 3～32 位字母、数字、点、下划线或短横线，并以字母或数字开头")
        return value


class RegisterRequest(LoginRequest):
    display_name: str | None = Field(default=None, max_length=100)
    household_name: str = Field(default="我的家", min_length=1, max_length=100)

    @field_validator("display_name", "household_name")
    @classmethod
    def clean_label(cls, value):
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("名称不能为空")
        return value


class UserOut(BaseModel):
    account_id: uuid.UUID | None = None
    username: str | None = None
    member_id: uuid.UUID
    display_name: str
    household_id: uuid.UUID
    household_name: str
    is_owner: bool
    auth_mode: str = "jwt"


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut
