"""Flask 应用工厂。"""

from __future__ import annotations

import logging
from datetime import date, datetime
from decimal import Decimal

import psycopg2
from flask import Flask, jsonify, request
from flask.json.provider import DefaultJSONProvider
from flask_jwt_extended import JWTManager
from werkzeug.exceptions import HTTPException

from .config import Config
from .db import Database
from .errors import ApiError, fail, ok


class ApiJSONProvider(DefaultJSONProvider):
    """统一 JSON 序列化：Decimal → float，datetime → ISO 字符串。"""

    ensure_ascii = False

    @staticmethod
    def default(obj):
        if isinstance(obj, Decimal):
            return float(obj)
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        if isinstance(obj, memoryview):
            return obj.tobytes().decode("utf-8", "ignore")
        return DefaultJSONProvider.default(obj)


def create_app(config_object=Config, db_kwargs: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=False)
    app.config.from_object(config_object)
    app.json = ApiJSONProvider(app)
    app.json.sort_keys = False

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    # --- 数据库 ---
    kwargs = db_kwargs or config_object.as_db_kwargs()
    app.extensions["db"] = Database(
        kwargs,
        minconn=config_object.DB_POOL_MIN,
        maxconn=config_object.DB_POOL_MAX,
    )

    # --- JWT ---
    jwt = JWTManager(app)

    @jwt.expired_token_loader
    def _expired(jwt_header, jwt_payload):
        return jsonify(fail("登录已过期，请重新登录", 401)), 401

    @jwt.invalid_token_loader
    def _invalid(reason):
        return jsonify(fail(f"无效的登录凭证：{reason}", 401)), 401

    @jwt.unauthorized_loader
    def _missing(reason):
        return jsonify(fail("请先登录", 401)), 401

    # --- 蓝图 ---
    from .routes.auth import auth_bp
    from .routes.lists import lists_bp
    from .routes.pages import pages_bp
    from .routes.reviews import reviews_bp
    from .routes.social import social_bp
    from .routes.stats import stats_bp
    from .routes.works import works_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(works_bp)
    app.register_blueprint(reviews_bp)
    app.register_blueprint(stats_bp)
    app.register_blueprint(lists_bp)
    app.register_blueprint(social_bp)
    app.register_blueprint(pages_bp)

    # --- 错误处理 ---
    @app.errorhandler(ApiError)
    def _api_error(exc: ApiError):
        return jsonify(fail(exc.message, exc.status_code, exc.data)), exc.status_code

    @app.errorhandler(psycopg2.IntegrityError)
    def _integrity(exc: psycopg2.IntegrityError):
        detail = str(exc).splitlines()[0] if str(exc) else "违反数据库约束"
        logging.getLogger(__name__).warning("数据库约束冲突: %s", detail)
        return jsonify(fail("数据不符合数据库约束", 409, {"detail": detail})), 409

    @app.errorhandler(HTTPException)
    def _http_error(exc: HTTPException):
        if request.path.startswith("/api/"):
            return jsonify(fail(exc.description or exc.name, exc.code or 500)), exc.code or 500
        return exc

    @app.errorhandler(Exception)
    def _unhandled(exc: Exception):
        logging.getLogger(__name__).exception("未处理异常: %s", exc)
        if request.path.startswith("/api/"):
            return jsonify(fail("服务器内部错误", 500, {"detail": str(exc)})), 500
        raise exc

    @app.get("/api/health")
    def health():
        return jsonify(ok({"db": app.extensions["db"].ping(), "status": "ok"}))

    return app
