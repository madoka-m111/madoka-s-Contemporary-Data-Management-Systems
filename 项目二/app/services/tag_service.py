"""标签服务。"""

from __future__ import annotations

from ..db import Database
from ..errors import NotFoundError


class TagService:
    def __init__(self, db: Database):
        self.db = db

    def list_tags(self, with_count: bool = True, group: str | None = None) -> list[dict]:
        if with_count:
            sql = """
                SELECT t.tag_id, t.name, t.tag_group,
                       COUNT(wt.work_id) AS work_count
                  FROM tags t
                  LEFT JOIN work_tags wt ON wt.tag_id = t.tag_id
                 WHERE (%(group)s IS NULL OR t.tag_group = %(group)s)
                 GROUP BY t.tag_id
                 ORDER BY work_count DESC, t.name
            """
        else:
            sql = """
                SELECT t.tag_id, t.name, t.tag_group
                  FROM tags t
                 WHERE (%(group)s IS NULL OR t.tag_group = %(group)s)
                 ORDER BY t.name
            """
        return self.db.query_all(sql, {"group": group})

    def get_by_name(self, name: str) -> dict:
        row = self.db.query_one("SELECT tag_id, name, tag_group FROM tags WHERE name = %s", (name,))
        if not row:
            raise NotFoundError("标签不存在")
        return row

    def get_or_create(self, name: str, tag_group: str | None = None) -> int:
        name = (name or "").strip()
        tag_id = self.db.query_scalar("SELECT tag_id FROM tags WHERE name = %s", (name,))
        if tag_id:
            return int(tag_id)
        return int(
            self.db.insert_returning(
                "INSERT INTO tags (name, tag_group) VALUES (%s, %s) RETURNING tag_id",
                (name, tag_group),
            )
        )
