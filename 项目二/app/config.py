"""应用配置：从环境变量或 .env 读取，不引入额外依赖。"""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """极简 .env 解析：KEY=VALUE，# 开头为注释。已存在的环境变量优先。"""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


_load_dotenv(BASE_DIR / ".env")


def _get(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


class Config:
    """默认配置（开发环境）。测试会用 TestConfig 覆盖数据库名与密钥。"""

    DB_HOST = _get("DB_HOST", "127.0.0.1")
    DB_PORT = int(_get("DB_PORT", "5432"))
    DB_NAME = _get("DB_NAME", "douban_dev")
    DB_USER = _get("DB_USER", "douban_app")
    DB_PASSWORD = _get("DB_PASSWORD", "")
    DB_POOL_MIN = int(_get("DB_POOL_MIN", "1"))
    DB_POOL_MAX = int(_get("DB_POOL_MAX", "8"))
    DB_CONNECT_TIMEOUT = int(_get("DB_CONNECT_TIMEOUT", "5"))

    JWT_SECRET_KEY = _get("JWT_SECRET", "dev-only-secret-key-please-change-in-env-file")
    JWT_ACCESS_TOKEN_EXPIRES_HOURS = int(_get("JWT_EXPIRES_HOURS", "12"))

    JSON_AS_ASCII = False
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024

    @classmethod
    def as_db_kwargs(cls) -> dict:
        return {
            "host": cls.DB_HOST,
            "port": cls.DB_PORT,
            "dbname": cls.DB_NAME,
            "user": cls.DB_USER,
            "password": cls.DB_PASSWORD,
            "connect_timeout": cls.DB_CONNECT_TIMEOUT,
        }


class TestConfig(Config):
    """测试配置：独立测试库，避免污染开发数据。"""

    DB_NAME = _get("TEST_DB_NAME", "douban_test")
    JWT_SECRET_KEY = "test-only-secret-key-0123456789abcdef0123456789"
    DB_POOL_MIN = 1
    DB_POOL_MAX = 4
