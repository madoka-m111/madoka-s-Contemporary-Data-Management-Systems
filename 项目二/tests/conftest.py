"""pytest 夹具：真实 PostgreSQL 测试库 + 每个用例前清空业务数据。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from app.config import TestConfig  # noqa: E402
from app.security import hash_password  # noqa: E402

CLEAN_ORDER = (
    "review_likes",
    "list_items",
    "lists",
    "follows",
    "work_marks",
    "reviews",
    "work_tags",
    "tags",
    "works",
    "users",
)


@pytest.fixture(scope="session")
def app():
    application = create_app(TestConfig)
    yield application
    application.extensions["db"].close_all()


@pytest.fixture(scope="function", autouse=True)
def clean_tables(app):
    db = app.extensions["db"]
    with db.connection() as conn:
        with conn.cursor() as cur:
            for table in CLEAN_ORDER:
                cur.execute(f"DELETE FROM {table}")
    yield


@pytest.fixture()
def db(app):
    return app.extensions["db"]


@pytest.fixture()
def client(app):
    return app.test_client()


# ---------------------------------------------------------------------------
# 业务夹具
# ---------------------------------------------------------------------------
def _register(client, username: str, password: str = "pass1234", nickname: str | None = None):
    resp = client.post(
        "/api/auth/register",
        json={"username": username, "password": password, "nickname": nickname or username},
    )
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["data"]


@pytest.fixture()
def user(client):
    return _register(client, "tester", nickname="测试用户")


@pytest.fixture()
def other_user(client):
    return _register(client, "other", nickname="另一个用户")


@pytest.fixture()
def make_user(client):
    def _make(username: str, password: str = "pass1234"):
        return _register(client, username, password=password, nickname=username)

    return _make


def make_work(db, title="测试电影", category="movie", year=2020, creator="导演：测试",
              country="中国大陆", summary="用于测试的作品简介。", tags=("剧情", "悬疑")):
    work_id = db.insert_returning(
        """
        INSERT INTO works (category, title, year, creator, country, summary)
        VALUES (%s, %s, %s, %s, %s, %s) RETURNING work_id
        """,
        (category, title, year, creator, country, summary),
    )
    for tag in tags:
        db.execute("INSERT INTO tags (name) VALUES (%s) ON CONFLICT DO NOTHING", (tag,))
        db.execute(
            """
            INSERT INTO work_tags (work_id, tag_id)
            SELECT %s, tag_id FROM tags WHERE name = %s
            ON CONFLICT DO NOTHING
            """,
            (work_id, tag),
        )
    return int(work_id)


@pytest.fixture()
def work(db):
    return make_work(db)


@pytest.fixture()
def make_work_fixture(db):
    def _make(**kwargs):
        return make_work(db, **kwargs)

    return _make


@pytest.fixture()
def auth(user):
    return {"Authorization": f"Bearer {user['token']}"}


@pytest.fixture()
def other_auth(other_user):
    return {"Authorization": f"Bearer {other_user['token']}"}


@pytest.fixture()
def direct_user(db):
    """直接用 SQL 建用户，用于数据库约束测试。"""

    def _create(username="direct", password="pass1234"):
        return int(
            db.insert_returning(
                "INSERT INTO users (username, password_hash, nickname) VALUES (%s, %s, %s) RETURNING user_id",
                (username, hash_password(password), username),
            )
        )

    return _create
