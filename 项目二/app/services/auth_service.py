"""用户与认证服务。"""

from __future__ import annotations

from psycopg2 import errors as pg_errors

from ..db import Database
from ..errors import ApiError, ConflictError, NotFoundError, ValidationError
from ..security import (
    hash_password,
    validate_email,
    validate_password,
    validate_username,
    verify_password,
)

USER_FIELDS = "user_id, username, nickname, email, bio, is_active, created_at"


class AuthService:
    def __init__(self, db: Database):
        self.db = db

    def register(
        self,
        username: str,
        password: str,
        nickname: str | None = None,
        email: str | None = None,
    ) -> dict:
        username = validate_username(username)
        password = validate_password(password)
        email = validate_email(email)
        nickname = (nickname or username).strip()
        if not 1 <= len(nickname) <= 64:
            raise ValidationError("昵称长度需为 1~64 位")

        duplicated = self.db.query_one(
            "SELECT 1 AS hit FROM users WHERE lower(username) = lower(%s)", (username,)
        )
        if duplicated:
            raise ConflictError("用户名已被占用")

        try:
            user_id = self.db.insert_returning(
                """
                INSERT INTO users (username, password_hash, nickname, email)
                VALUES (%s, %s, %s, %s)
                RETURNING user_id
                """,
                (username, hash_password(password), nickname, email),
            )
        except pg_errors.UniqueViolation as exc:
            raise ConflictError(
                "用户名或邮箱已被占用", data={"detail": str(exc).splitlines()[0]}
            ) from exc
        return self.get(user_id)

    def authenticate(self, username: str, password: str) -> dict:
        row = self.db.query_one(
            f"SELECT {USER_FIELDS}, password_hash FROM users WHERE lower(username) = lower(%s)",
            ((username or "").strip(),),
        )
        if not row or not verify_password(row["password_hash"], password or ""):
            raise ApiError("用户名或密码错误", 401)
        if not row["is_active"]:
            raise ApiError("账号已被禁用", 403)
        row.pop("password_hash", None)
        return row

    def get(self, user_id: int) -> dict:
        row = self.db.query_one(
            f"SELECT {USER_FIELDS} FROM users WHERE user_id = %s", (user_id,)
        )
        if not row:
            raise NotFoundError("用户不存在")
        return row

    def get_by_username(self, username: str) -> dict:
        row = self.db.query_one(
            f"SELECT {USER_FIELDS} FROM users WHERE lower(username) = lower(%s)",
            (username,),
        )
        if not row:
            raise NotFoundError("用户不存在")
        return row

    def update_profile(self, user_id: int, nickname: str | None, bio: str | None) -> dict:
        if nickname is not None:
            nickname = nickname.strip()
            if not 1 <= len(nickname) <= 64:
                raise ValidationError("昵称长度需为 1~64 位")
        if bio is not None and len(bio) > 200:
            raise ValidationError("个人简介不能超过 200 字")
        self.db.execute(
            """
            UPDATE users
               SET nickname = COALESCE(%s, nickname),
                   bio      = COALESCE(%s, bio)
             WHERE user_id = %s
            """,
            (nickname, bio, user_id),
        )
        return self.get(user_id)
