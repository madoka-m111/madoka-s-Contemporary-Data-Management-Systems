"""社区路由：用户主页、关注、粉丝、动态。"""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..deps import auth_service, list_service, review_service, social_service, work_service
from ..errors import ok
from ..security import current_user_id
from .common import int_arg

social_bp = Blueprint("social", __name__, url_prefix="/api/users")


@social_bp.get("/feed")
def feed():
    uid = current_user_id()
    return jsonify(ok(social_service().feed(uid, int_arg("limit", 30, 1, 100))))


@social_bp.get("/<username>")
def profile(username: str):
    viewer = current_user_id(required=False)
    user = auth_service().get_by_username(username)
    return jsonify(ok(social_service().profile(user["user_id"], viewer)))


@social_bp.get("/<username>/reviews")
def user_reviews(username: str):
    user = auth_service().get_by_username(username)
    return jsonify(ok(review_service().list_by_user(user["user_id"])))


@social_bp.get("/<username>/marks")
def user_marks(username: str):
    user = auth_service().get_by_username(username)
    return jsonify(ok(work_service().list_marks(user["user_id"], request.args.get("status"))))


@social_bp.get("/<username>/lists")
def user_lists(username: str):
    viewer = current_user_id(required=False)
    user = auth_service().get_by_username(username)
    return jsonify(ok(list_service().list_by_owner(user["user_id"], viewer)))


@social_bp.get("/<username>/followers")
def followers(username: str):
    user = auth_service().get_by_username(username)
    return jsonify(ok(social_service().followers(user["user_id"])))


@social_bp.get("/<username>/following")
def following(username: str):
    user = auth_service().get_by_username(username)
    return jsonify(ok(social_service().following(user["user_id"])))


@social_bp.post("/<username>/follow")
def follow(username: str):
    target = auth_service().get_by_username(username)
    return jsonify(
        ok(social_service().follow(current_user_id(), target["user_id"]), "关注成功")
    )


@social_bp.delete("/<username>/follow")
def unfollow(username: str):
    target = auth_service().get_by_username(username)
    return jsonify(
        ok(social_service().unfollow(current_user_id(), target["user_id"]), "已取消关注")
    )
