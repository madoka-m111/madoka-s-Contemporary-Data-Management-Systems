"""数据库访问层：连接池 + 查询辅助函数。

所有 SQL 都通过参数化方式执行，禁止字符串拼接，避免 SQL 注入。
"""

from __future__ import annotations

import logging
from contextlib import contextmanager

import psycopg2
from psycopg2 import extras, pool

logger = logging.getLogger(__name__)


class Database:
    """封装 psycopg2 连接池，提供查询与事务上下文。"""

    def __init__(self, db_kwargs: dict, minconn: int = 1, maxconn: int = 8):
        self._db_kwargs = dict(db_kwargs)
        self._minconn = minconn
        self._maxconn = maxconn
        self._pool: pool.ThreadedConnectionPool | None = None

    # -- 连接管理 ---------------------------------------------------------
    def _ensure_pool(self) -> pool.ThreadedConnectionPool:
        if self._pool is None:
            self._pool = pool.ThreadedConnectionPool(
                self._minconn, self._maxconn, **self._db_kwargs
            )
        return self._pool

    def close_all(self) -> None:
        if self._pool is not None:
            self._pool.closeall()
            self._pool = None

    @contextmanager
    def connection(self):
        """从池中取一个连接，退出时归还；异常时回滚。"""
        p = self._ensure_pool()
        conn = p.getconn()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            p.putconn(conn)

    # -- 查询 -------------------------------------------------------------
    def query_all(self, sql: str, params: tuple | list = ()) -> list[dict]:
        with self.connection() as conn:
            with conn.cursor(cursor_factory=extras.RealDictCursor) as cur:
                cur.execute(sql, params)
                if cur.description is None:
                    return []
                return [dict(row) for row in cur.fetchall()]

    def query_one(self, sql: str, params: tuple | list = ()) -> dict | None:
        rows = self.query_all(sql, params)
        return rows[0] if rows else None

    def query_scalar(self, sql: str, params: tuple | list = ()):
        row = self.query_one(sql, params)
        if not row:
            return None
        return next(iter(row.values()))

    # -- 写入 -------------------------------------------------------------
    def execute(self, sql: str, params: tuple | list = ()) -> int:
        """执行写操作，返回受影响行数。"""
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                return cur.rowcount

    def insert_returning(self, sql: str, params: tuple | list = (), column: str = "id"):
        """执行 INSERT ... RETURNING，返回单列值。"""
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                row = cur.fetchone()
                return None if row is None else row[0]

    def insert_many(self, sql: str, rows: list[tuple]) -> int:
        if not rows:
            return 0
        with self.connection() as conn:
            with conn.cursor() as cur:
                extras.execute_batch(cur, sql, rows, page_size=200)
                return cur.rowcount

    def ping(self) -> bool:
        try:
            return self.query_scalar("SELECT 1") == 1
        except Exception as exc:  # pragma: no cover - 仅在连接失败时触发
            logger.warning("数据库连接失败: %s", exc)
            return False
