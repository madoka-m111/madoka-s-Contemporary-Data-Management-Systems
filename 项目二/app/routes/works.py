"""作品路由：列表、搜索、标签筛选、详情、状态标记。"""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..deps import list_service, stats_service, tag_service, work_service
from ..errors import ok
from ..security import current_user_id
from .common import int_arg, payload

works_bp = Blueprint("works", __name__, url_prefix="/api")


@works_bp.get("/works")
def list_works():
    result = work_service().list_works(
        keyword=request.args.get("keyword"),
        category=request.args.get("category"),
        tag=request.args.get("tag"),
        sort=request.args.get("sort", "hot"),
        page=int_arg("page", 1, 1, 10000),
        page_size=int_arg("page_size", 20, 1, 50),
    )
    return jsonify(ok(result))


@works_bp.get("/works/<int:work_id>")
def work_detail(work_id: int):
    viewer = current_user_id(required=False)
    work = work_service().get_work(work_id, viewer)
    work["public_lists"] = list_service().lists_containing_work(work_id)
    return jsonify(ok(work))


@works_bp.get("/works/<int:work_id>/stats")
def work_stats(work_id: int):
    return jsonify(ok(stats_service().work_stats(work_id)))


@works_bp.post("/works/<int:work_id>/mark")
def mark_work(work_id: int):
    data = payload()
    result = work_service().mark_work(current_user_id(), work_id, data.get("status"))
    return jsonify(ok(result, "标记成功"))


@works_bp.delete("/works/<int:work_id>/mark")
def unmark_work(work_id: int):
    removed = work_service().unmark_work(current_user_id(), work_id)
    return jsonify(ok({"removed": removed}, "已取消标记"))


@works_bp.get("/tags")
def list_tags():
    return jsonify(ok(tag_service().list_tags(group=request.args.get("group"))))
