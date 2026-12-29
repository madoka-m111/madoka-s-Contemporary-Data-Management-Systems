"""作品（电影/图书）服务：列表、搜索、标签筛选、详情。"""

from __future__ import annotations

from ..db import Database
from ..errors import NotFoundError, ValidationError

CATEGORIES = ("movie", "book")

SORT_MAP = {
    "rating": "w.avg_rating DESC, w.rating_count DESC, w.work_id ASC",
    "hot": "w.rating_count DESC, w.avg_rating DESC, w.work_id ASC",
    "newest": "w.year DESC NULLS LAST, w.work_id DESC",
    "title": "w.title ASC",
}

WORK_LIST_FIELDS = """
    w.work_id, w.category, w.title, w.original_title, w.year, w.creator,
    w.country, w.avg_rating, w.rating_count, w.review_count
"""

TAG_ARRAY = """
    ARRAY(
        SELECT t.name
          FROM work_tags wt
          JOIN tags t ON t.tag_id = wt.tag_id
         WHERE wt.work_id = w.work_id
         ORDER BY t.name
    ) AS tags
"""


def _escape_like(keyword: str) -> str:
    """把用户输入中的 LIKE 通配符转义，避免 % 和 _ 被当成通配符。"""
    return keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class WorkService:
    def __init__(self, db: Database):
        self.db = db

    # -- 列表 / 搜索 / 筛选 -------------------------------------------------
    def list_works(
        self,
        keyword: str | None = None,
        category: str | None = None,
        tag: str | None = None,
        sort: str = "hot",
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        if category and category not in CATEGORIES:
            raise ValidationError("category 只能是 movie 或 book")
        if sort not in SORT_MAP:
            raise ValidationError(f"sort 只能是 {', '.join(SORT_MAP)} 之一")
        page = max(1, int(page or 1))
        page_size = min(50, max(1, int(page_size or 20)))

        keyword = (keyword or "").strip() or None
        tag = (tag or "").strip() or None
        params = {
            "category": category,
            "tag": tag,
            "pattern": f"%{_escape_like(keyword)}%" if keyword else None,
            "limit": page_size,
            "offset": (page - 1) * page_size,
        }
        where = """
            WHERE (%(category)s IS NULL OR w.category = %(category)s)
              AND (
                    %(pattern)s IS NULL
                 OR w.title ILIKE %(pattern)s ESCAPE '\\'
                 OR COALESCE(w.original_title, '') ILIKE %(pattern)s ESCAPE '\\'
                 OR COALESCE(w.creator, '') ILIKE %(pattern)s ESCAPE '\\'
              )
              AND (
                    %(tag)s IS NULL
                 OR EXISTS (
                        SELECT 1
                          FROM work_tags wt2
                          JOIN tags t2 ON t2.tag_id = wt2.tag_id
                         WHERE wt2.work_id = w.work_id AND t2.name = %(tag)s
                    )
              )
        """
        total = self.db.query_scalar(f"SELECT COUNT(*) FROM works w {where}", params)
        items = self.db.query_all(
            f"""
            SELECT {WORK_LIST_FIELDS}, {TAG_ARRAY}
              FROM works w
              {where}
             ORDER BY {SORT_MAP[sort]}
             LIMIT %(limit)s OFFSET %(offset)s
            """,
            params,
        )
        return {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "pages": (total + page_size - 1) // page_size if total else 0,
        }

    # -- 详情 ---------------------------------------------------------------
    def get_work(self, work_id: int, current_user_id: int | None = None) -> dict:
        row = self.db.query_one(
            f"""
            SELECT w.work_id, w.category, w.title, w.original_title, w.year, w.creator,
                   w.country, w.summary, w.cover_url, w.avg_rating, w.rating_count,
                   w.review_count, w.created_at, w.updated_at,
                   {TAG_ARRAY},
                   (SELECT COUNT(*) FROM work_marks m WHERE m.work_id = w.work_id) AS mark_count
              FROM works w
             WHERE w.work_id = %s
            """,
            (work_id,),
        )
        if not row:
            raise NotFoundError("作品不存在")

        _uid = current_user_id or 0
        row["my_review"] = self.db.query_one(
            """
            SELECT review_id, score, content, like_count, created_at
              FROM reviews WHERE work_id = %s AND user_id = %s
            """,
            (work_id, _uid),
        ) if current_user_id else None
        row["my_mark"] = self.db.query_scalar(
            "SELECT status FROM work_marks WHERE work_id = %s AND user_id = %s",
            (work_id, _uid),
        ) if current_user_id else None
        return row

    def exists(self, work_id: int) -> bool:
        return bool(self.db.query_scalar("SELECT 1 FROM works WHERE work_id = %s", (work_id,)))

    def assert_exists(self, work_id: int) -> None:
        if not self.exists(work_id):
            raise NotFoundError("作品不存在")

    # -- 作品状态标记 -------------------------------------------------------
    def mark_work(self, user_id: int, work_id: int, status: str) -> dict:
        if status not in ("wish", "doing", "done"):
            raise ValidationError("status 只能是 wish / doing / done")
        self.assert_exists(work_id)
        self.db.execute(
            """
            INSERT INTO work_marks (user_id, work_id, status)
            VALUES (%s, %s, %s)
            ON CONFLICT (user_id, work_id)
            DO UPDATE SET status = EXCLUDED.status, updated_at = now()
            """,
            (user_id, work_id, status),
        )
        return {"work_id": work_id, "status": status}

    def unmark_work(self, user_id: int, work_id: int) -> int:
        return self.db.execute(
            "DELETE FROM work_marks WHERE user_id = %s AND work_id = %s", (user_id, work_id)
        )

    def list_marks(self, user_id: int, status: str | None = None) -> list[dict]:
        if status and status not in ("wish", "doing", "done"):
            raise ValidationError("status 只能是 wish / doing / done")
        return self.db.query_all(
            f"""
            SELECT m.status, m.created_at, m.updated_at, {WORK_LIST_FIELDS}, {TAG_ARRAY}
              FROM work_marks m
              JOIN works w ON w.work_id = m.work_id
             WHERE m.user_id = %(user_id)s
               AND (%(status)s IS NULL OR m.status = %(status)s)
             ORDER BY m.updated_at DESC
            """,
            {"user_id": user_id, "status": status},
        )
