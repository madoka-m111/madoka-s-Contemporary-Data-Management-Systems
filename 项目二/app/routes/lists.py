"""片单 / 书单路由。"""

from __future__ import annotations

from flask import Blueprint, jsonify

from ..deps import list_service
from ..errors import ok
from ..security import current_user_id
from .common import payload

lists_bp = Blueprint("lists", __name__, url_prefix="/api/lists")


@lists_bp.post("")
def create_list():
    data = payload()
    result = list_service().create(
        current_user_id(),
        data.get("name"),
        data.get("description"),
        data.get("is_public", True),
    )
    return jsonify(ok(result, "片单已创建", 201)), 201


@lists_bp.get("/mine")
def my_lists():
    return jsonify(ok(list_service().list_by_owner(current_user_id())))


@lists_bp.get("/<int:list_id>")
def list_detail(list_id: int):
    viewer = current_user_id(required=False)
    data = list_service().get(list_id, viewer)
    data["can_edit"] = int(data["owner_id"]) == int(viewer or 0)
    return jsonify(ok(data))


@lists_bp.patch("/<int:list_id>")
def update_list(list_id: int):
    data = payload()
    result = list_service().update(
        current_user_id(),
        list_id,
        data.get("name"),
        data.get("description"),
        data.get("is_public"),
    )
    return jsonify(ok(result, "片单已更新"))


@lists_bp.delete("/<int:list_id>")
def delete_list(list_id: int):
    removed = list_service().delete(current_user_id(), list_id)
    return jsonify(ok({"removed": removed}, "片单已删除"))


@lists_bp.post("/<int:list_id>/items")
def add_item(list_id: int):
    data = payload()
    result = list_service().add_item(
        current_user_id(),
        list_id,
        data.get("work_id"),
        data.get("recommend_text"),
        data.get("position", 0),
    )
    return jsonify(ok(result, "已加入片单"))


@lists_bp.delete("/<int:list_id>/items/<int:work_id>")
def remove_item(list_id: int, work_id: int):
    removed = list_service().remove_item(current_user_id(), list_id, work_id)
    return jsonify(ok({"removed": removed}, "已移出片单"))
