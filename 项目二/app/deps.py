"""依赖注入：按请求构造服务对象，路由层只依赖此模块。"""

from __future__ import annotations

from flask import current_app

from .services.auth_service import AuthService
from .services.list_service import ListService
from .services.review_service import ReviewService
from .services.social_service import SocialService
from .services.stats_service import StatsService
from .services.tag_service import TagService
from .services.work_service import WorkService


def get_db():
    return current_app.extensions["db"]


def auth_service() -> AuthService:
    return AuthService(get_db())


def work_service() -> WorkService:
    return WorkService(get_db())


def tag_service() -> TagService:
    return TagService(get_db())


def review_service() -> ReviewService:
    return ReviewService(get_db())


def stats_service() -> StatsService:
    return StatsService(get_db())


def list_service() -> ListService:
    return ListService(get_db())


def social_service() -> SocialService:
    return SocialService(get_db())
