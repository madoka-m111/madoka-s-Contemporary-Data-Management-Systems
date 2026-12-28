"""评分与短评路由，含短评点赞。"""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..deps import review_service
from ..errors import ok
from ..security import current_user_id
from .common import int_arg, payload

reviews_bp = Blueprint("reviews", __name__, url_prefix="/api")


@reviews_bp.get("/works/<int:work_id>/reviews")
def list_reviews(work_id: int):
    viewer = current_user_id(required=False)
    result = review_service().list_for_work(
        work_id,
        sort=request.args.get("sort", "useful"),
        page=int_arg("page", 1, 1, 10000),
        page_size=int_arg("page_size", 20, 1, 50),
        current_user_id=viewer,
    )
    return jsonify(ok(result))


@reviews_bp.post("/reviews")
def create_review():
    data = payload()
    review = review_service().create(
        current_user_id(),
        data.get("work_id"),
        data.get("score"),
        data.get("content"),
    )
    return jsonify(ok(review, "评价已发布", 201)), 201


@reviews_bp.patch("/reviews/<int:review_id>")
def update_review(review_id: int):
    data = payload()
    review = review_service().update(
        current_user_id(), review_id, data.get("score"), data.get("content")
    )
    return jsonify(ok(review, "评价已更新"))


@reviews_bp.delete("/reviews/<int:review_id>")
def delete_review(review_id: int):
    removed = review_service().delete(current_user_id(), review_id)
    return jsonify(ok({"removed": removed}, "评价已删除"))


@reviews_bp.post("/reviews/<int:review_id>/like")
def like_review(review_id: int):
    return jsonify(ok(review_service().like(current_user_id(), review_id), "点赞成功"))


@reviews_bp.delete("/reviews/<int:review_id>/like")
def unlike_review(review_id: int):
    return jsonify(ok(review_service().unlike(current_user_id(), review_id), "已取消点赞"))
