"""认证路由：注册、登录、当前用户。"""

from __future__ import annotations

from flask import Blueprint, jsonify
from flask_jwt_extended import create_access_token

from ..deps import auth_service
from ..errors import ok
from ..security import current_user_id
from .common import payload

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _issue_token(user: dict) -> str:
    return create_access_token(identity=str(user["user_id"]))


@auth_bp.post("/register")
def register():
    data = payload()
    user = auth_service().register(
        username=data.get("username"),
        password=data.get("password"),
        nickname=data.get("nickname"),
        email=data.get("email"),
    )
    return jsonify(ok({"user": user, "token": _issue_token(user)}, "注册成功", 201)), 201


@auth_bp.post("/login")
def login():
    data = payload()
    user = auth_service().authenticate(data.get("username"), data.get("password"))
    return jsonify(ok({"user": user, "token": _issue_token(user)}, "登录成功"))


@auth_bp.get("/me")
def me():
    user = auth_service().get(current_user_id())
    return jsonify(ok(user))


@auth_bp.patch("/me")
def update_me():
    data = payload()
    user = auth_service().update_profile(
        current_user_id(), data.get("nickname"), data.get("bio")
    )
    return jsonify(ok(user, "资料已更新"))


@auth_bp.post("/logout")
def logout():
    # JWT 无状态，退出登录由客户端丢弃 token 完成；接口保留用于前端统一调用
    return jsonify(ok(None, "已退出登录"))
