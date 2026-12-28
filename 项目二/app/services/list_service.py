"""片单 / 书单服务。"""

from __future__ import annotations

from psycopg2 import errors as pg_errors

from ..db import Database
from ..errors import ConflictError, ForbiddenError, NotFoundError, ValidationError

LIST_FIELDS = "list_id, owner_id, name, description, is_public, created_at, updated_at"


class ListService:
    def __init__(self, db: Database):
        self.db = db

    def create(self, owner_id: int, name: str, description: str | None = None,
               is_public: bool = True) -> dict:
        name = (name or "").strip()
        if not 1 <= len(name) <= 64:
            raise ValidationError("片单名称长度需为 1~64 位")
        if description and len(description) > 500:
            raise ValidationError("片单简介不能超过 500 字")
        try:
            list_id = self.db.insert_returning(
                """
                INSERT INTO lists (owner_id, name, description, is_public)
                VALUES (%s, %s, %s, %s) RETURNING list_id
                """,
                (owner_id, name, description, bool(is_public)),
            )
        except pg_errors.UniqueViolation as exc:
            raise ConflictError("你已经创建过同名片单") from exc
        return self.get(list_id, owner_id)

    def get(self, list_id: int, viewer_id: int | None = None) -> dict:
        row = self.db.query_one(
            f"""
            SELECT l.{LIST_FIELDS.replace(', ', ', l.')}, u.username, u.nickname,
                   (SELECT COUNT(*) FROM list_items i WHERE i.list_id = l.list_id) AS item_count
              FROM lists l
              JOIN users u ON u.user_id = l.owner_id
             WHERE l.list_id = %s
            """,
            (list_id,),
        )
        if not row:
            raise NotFoundError("片单不存在")
        if not row["is_public"] and int(row["owner_id"]) != int(viewer_id or 0):
            raise ForbiddenError("这是一个私有片单")
        row["items"] = self.db.query_all(
            """
            SELECT i.work_id, i.recommend_text, i.position, i.added_at,
                   w.title, w.year, w.category, w.creator,
                   w.avg_rating, w.rating_count,
                   ARRAY(
                       SELECT t.name
                         FROM work_tags wt JOIN tags t ON t.tag_id = wt.tag_id
                        WHERE wt.work_id = w.work_id
                        ORDER BY t.name
                   ) AS tags
              FROM list_items i
              JOIN works w ON w.work_id = i.work_id
             WHERE i.list_id = %s
             ORDER BY i.position ASC, i.added_at ASC
            """,
            (list_id,),
        )
        return row

    def list_by_owner(self, owner_id: int, viewer_id: int | None = None) -> list[dict]:
        return self.db.query_all(
            """
            SELECT l.list_id, l.owner_id, l.name, l.description, l.is_public,
                   l.created_at, l.updated_at,
                   (SELECT COUNT(*) FROM list_items i WHERE i.list_id = l.list_id) AS item_count
              FROM lists l
             WHERE l.owner_id = %(owner_id)s
               AND (l.is_public OR l.owner_id = %(viewer)s)
             ORDER BY l.created_at DESC
            """,
            {"owner_id": owner_id, "viewer": viewer_id or 0},
        )

    def _assert_owner(self, list_id: int, user_id: int) -> dict:
        row = self.db.query_one(
            f"SELECT {LIST_FIELDS} FROM lists WHERE list_id = %s", (list_id,)
        )
        if not row:
            raise NotFoundError("片单不存在")
        if int(row["owner_id"]) != int(user_id):
            raise ForbiddenError("只能操作自己创建的片单")
        return row

    def update(self, user_id: int, list_id: int, name: str | None = None,
               description: str | None = None, is_public: bool | None = None) -> dict:
        self._assert_owner(list_id, user_id)
        fields, params = [], []
        if name is not None:
            name = name.strip()
            if not 1 <= len(name) <= 64:
                raise ValidationError("片单名称长度需为 1~64 位")
            fields.append("name = %s")
            params.append(name)
        if description is not None:
            if len(description) > 500:
                raise ValidationError("片单简介不能超过 500 字")
            fields.append("description = %s")
            params.append(description)
        if is_public is not None:
            fields.append("is_public = %s")
            params.append(bool(is_public))
        if not fields:
            raise ValidationError("没有需要修改的字段")
        params.append(list_id)
        try:
            self.db.execute(
                f"UPDATE lists SET {', '.join(fields)} WHERE list_id = %s", tuple(params)
            )
        except pg_errors.UniqueViolation as exc:
            raise ConflictError("你已经创建过同名片单") from exc
        return self.get(list_id, user_id)

    def delete(self, user_id: int, list_id: int) -> int:
        self._assert_owner(list_id, user_id)
        return self.db.execute("DELETE FROM lists WHERE list_id = %s", (list_id,))

    def add_item(self, user_id: int, list_id: int, work_id: int,
                 recommend_text: str | None = None, position: int = 0) -> dict:
        self._assert_owner(list_id, user_id)
        if not self.db.query_scalar("SELECT 1 FROM works WHERE work_id = %s", (work_id,)):
            raise NotFoundError("作品不存在")
        if recommend_text and len(recommend_text) > 500:
            raise ValidationError("推荐语不能超过 500 字")
        if position in (None, ""):
            position = 0
        if isinstance(position, bool):
            raise ValidationError("position 必须是非负整数")
        if isinstance(position, float):
            if not position.is_integer():
                raise ValidationError("position 必须是非负整数")
            position = int(position)
        elif isinstance(position, str):
            if not position.strip().isdigit():
                raise ValidationError("position 必须是非负整数")
            position = int(position.strip())
        elif not isinstance(position, int):
            raise ValidationError("position 必须是非负整数")
        if position < 0:
            raise ValidationError("position 必须是非负整数")
        self.db.execute(
            """
            INSERT INTO list_items (list_id, work_id, recommend_text, position)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (list_id, work_id)
            DO UPDATE SET recommend_text = EXCLUDED.recommend_text,
                          position = EXCLUDED.position
            """,
            (list_id, work_id, recommend_text, position),
        )
        return self.get(list_id, user_id)

    def remove_item(self, user_id: int, list_id: int, work_id: int) -> int:
        self._assert_owner(list_id, user_id)
        removed = self.db.execute(
            "DELETE FROM list_items WHERE list_id = %s AND work_id = %s", (list_id, work_id)
        )
        if removed == 0:
            raise NotFoundError("该作品不在片单中")
        return removed

    def lists_containing_work(self, work_id: int) -> list[dict]:
        return self.db.query_all(
            """
            SELECT l.list_id, l.name, l.owner_id, u.nickname
              FROM list_items i
              JOIN lists l ON l.list_id = i.list_id
              JOIN users u ON u.user_id = l.owner_id
             WHERE i.work_id = %s AND l.is_public
             ORDER BY l.created_at DESC
             LIMIT 20
            """,
            (work_id,),
        )
