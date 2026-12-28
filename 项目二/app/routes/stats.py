"""统计与榜单路由。"""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..deps import stats_service
from ..errors import ok
from .common import int_arg

stats_bp = Blueprint("stats", __name__, url_prefix="/api/stats")


@stats_bp.get("/ranking")
def ranking():
    return jsonify(
        ok(
            stats_service().ranking(
                category=request.args.get("category"),
                limit=int_arg("limit", 20, 1, 100),
            )
        )
    )


@stats_bp.get("/overview")
def overview():
    return jsonify(ok(stats_service().overview()))
