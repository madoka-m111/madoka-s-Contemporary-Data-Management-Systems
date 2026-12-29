"""认证与密码工具。"""

from __future__ import annotations

import re

from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from werkzeug.security import check_password_hash, generate_password_hash

from .errors import ApiError

USERNAME_RE = re.compile(r"^[A-Za-z0-9_\u4e00-\u9fa5]{3,32}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


def hash_password(raw: str) -> str:
    return generate_password_hash(raw, method="pbkdf2:sha256")


def verify_password(stored_hash: str, raw: str) -> bool:
    try:
        return check_password_hash(stored_hash, raw)
    except ValueError:  # 旧格式或损坏的哈希
        return False


def current_user_id(required: bool = True) -> int | None:
    """从 JWT 读取当前用户 ID；required=False 时匿名请求返回 None。"""
    verify_jwt_in_request(optional=not required)
    identity = get_jwt_identity()
    if identity is None:
        if required:
            raise ApiError("请先登录", 401)
        return None
    return int(identity)


def validate_username(username: str) -> str:
    username = (username or "").strip()
    if not USERNAME_RE.match(username):
        raise ApiError("用户名需为 3~32 位中文、字母、数字或下划线", 422)
    return username


def validate_password(password: str) -> str:
    password = password or ""
    if len(password) < 8:
        raise ApiError("密码长度至少 8 位", 422)
    if len(password) > 64:
        raise ApiError("密码长度不能超过 64 位", 422)
    return password


def validate_email(email: str | None) -> str | None:
    if email in (None, ""):
        return None
    email = email.strip()
    if not EMAIL_RE.match(email):
        raise ApiError("邮箱格式不正确", 422)
    return email
