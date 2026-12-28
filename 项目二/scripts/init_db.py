"""初始化 PostgreSQL：创建应用角色、开发库与测试库，执行 schema.sql 并授权。

用法：
    python scripts/init_db.py             # 建角色 + 两个库 + 建表 + 授权
    python scripts/init_db.py --skip-test # 只处理开发库

注意：schema.sql 会先 DROP 再 CREATE，重复执行会清空业务数据（结构可重建）。
"""

from __future__ import annotations

import argparse
import os
import sys
from contextlib import closing
from pathlib import Path

import psycopg2
from psycopg2 import sql

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import Config, TestConfig  # noqa: E402

SCHEMA_FILE = ROOT / "schema.sql"
ADMIN_USER = os.environ.get("DB_ADMIN_USER", "postgres")
ADMIN_PASSWORD = os.environ.get("DB_ADMIN_PASSWORD", "")


def admin_conn(dbname: str = "postgres"):
    conn = psycopg2.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        dbname=dbname,
        user=ADMIN_USER,
        password=ADMIN_PASSWORD,
        connect_timeout=5,
    )
    conn.autocommit = True
    return conn


def ensure_role() -> None:
    with closing(admin_conn()) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (Config.DB_USER,))
        if cur.fetchone():
            cur.execute(
                sql.SQL("ALTER ROLE {} WITH LOGIN PASSWORD %s").format(
                    sql.Identifier(Config.DB_USER)
                ),
                (Config.DB_PASSWORD,),
            )
            print(f"[role] 已存在，重置密码：{Config.DB_USER}")
        else:
            cur.execute(
                sql.SQL("CREATE ROLE {} WITH LOGIN PASSWORD %s").format(
                    sql.Identifier(Config.DB_USER)
                ),
                (Config.DB_PASSWORD,),
            )
            print(f"[role] 已创建：{Config.DB_USER}")


def ensure_database(dbname: str) -> None:
    with closing(admin_conn()) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (dbname,))
        if cur.fetchone():
            print(f"[db] 已存在：{dbname}")
            return
        cur.execute(
            sql.SQL("CREATE DATABASE {} ENCODING 'UTF8'").format(sql.Identifier(dbname))
        )
        print(f"[db] 已创建：{dbname}")


def apply_schema(dbname: str) -> None:
    ddl = SCHEMA_FILE.read_text(encoding="utf-8")
    conn = admin_conn(dbname)
    try:
        with conn.cursor() as cur:
            cur.execute(ddl)
        print(f"[schema] 已应用到 {dbname}")
    finally:
        conn.close()


def grant_privileges(dbname: str) -> None:
    role = Config.DB_USER
    statements = [
        sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
            sql.Identifier(dbname), sql.Identifier(role)
        ),
        sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(role)),
        sql.SQL(
            "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}"
        ).format(sql.Identifier(role)),
        sql.SQL("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {}").format(
            sql.Identifier(role)
        ),
        sql.SQL(
            "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
            "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {}"
        ).format(sql.Identifier(role)),
        sql.SQL(
            "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
            "GRANT USAGE, SELECT ON SEQUENCES TO {}"
        ).format(sql.Identifier(role)),
    ]
    conn = admin_conn(dbname)
    try:
        with conn.cursor() as cur:
            for stmt in statements:
                cur.execute(stmt)
        print(f"[grant] 已授权给 {role}@{dbname}")
    finally:
        conn.close()


def verify(dbname: str) -> None:
    conn = psycopg2.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        dbname=dbname,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        connect_timeout=5,
    )
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
            )
            tables = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM information_schema.views "
                        "WHERE table_schema = 'public'")
            views = cur.fetchone()[0]
        print(f"[verify] 应用角色连接 {dbname} 成功：{tables} 张表，{views} 个视图")
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-test", action="store_true", help="不处理测试库")
    args = parser.parse_args()

    if not ADMIN_PASSWORD:
        print("请先在 .env 中设置 DB_ADMIN_PASSWORD（管理员密码）", file=sys.stderr)
        return 1

    ensure_role()
    databases = [Config.DB_NAME]
    if not args.skip_test:
        databases.append(TestConfig.DB_NAME)
    for dbname in databases:
        ensure_database(dbname)
        apply_schema(dbname)
        grant_privileges(dbname)
        verify(dbname)

    print("\n完成。下一步：python scripts/import_data.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
