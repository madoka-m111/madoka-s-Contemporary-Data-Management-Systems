"""评分与短评服务，包含短评点赞。"""

from __future__ import annotations

from psycopg2 import errors as pg_errors

from ..db import Database
from ..errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)

REVIEW_SORT = {
    "useful": "r.like_count DESC, r.created_at DESC, r.review_id DESC",
    "newest": "r.created_at DESC, r.review_id DESC",
    "high": "r.score DESC, r.created_at DESC, r.review_id DESC",
    "low": "r.score ASC, r.created_at DESC, r.review_id DESC",
}


def _normalize_score(score) -> int:
    try:
        score_int = int(score)
    except (TypeError, ValueError):
        raise ValidationError("评分必须是 1~5 的整数")
    if score_int != float(score):
        raise ValidationError("评分必须是 1~5 的整数")
    if not 1 <= score_int <= 5:
        raise ValidationError("评分必须在 1~5 之间")
    return score_int


def _normalize_content(content) -> str | None:
    if content is None:
        return None
    content = str(content).strip()
    if content == "":
        return None
    if len(content) > 2000:
        raise ValidationError("短评不能超过 2000 字")
    return content


class ReviewService:
    def __init__(self, db: Database):
        self.db = db

    # -- 查询 ---------------------------------------------------------------
    def get(self, review_id: int) -> dict:
        row = self.db.query_one(
            """
            SELECT r.review_id, r.user_id, r.work_id, r.score, r.content,
                   r.like_count, r.created_at, r.updated_at
              FROM reviews r WHERE r.review_id = %s
            """,
            (review_id,),
        )
        if not row:
            raise NotFoundError("短评不存在")
        return row

    def list_for_work(
        self,
        work_id: int,
        sort: str = "useful",
        page: int = 1,
        page_size: int = 20,
        current_user_id: int | None = None,
    ) -> dict:
        if sort not in REVIEW_SORT:
            raise ValidationError(f"sort 只能是 {', '.join(REVIEW_SORT)} 之一")
        page = max(1, int(page or 1))
        page_size = min(50, max(1, int(page_size or 20)))
        total = self.db.query_scalar(
            "SELECT COUNT(*) FROM reviews WHERE work_id = %s", (work_id,)
        )
        rows = self.db.query_all(
            f"""
            SELECT r.review_id, r.user_id, r.score, r.content, r.like_count,
                   r.created_at, r.updated_at,
                   u.username, u.nickname,
                   EXISTS (
                       SELECT 1 FROM review_likes l
                        WHERE l.review_id = r.review_id AND l.user_id = %(uid)s
                   ) AS liked_by_me
              FROM reviews r
              JOIN users u ON u.user_id = r.user_id
             WHERE r.work_id = %(work_id)s
             ORDER BY {REVIEW_SORT[sort]}
             LIMIT %(limit)s OFFSET %(offset)s
            """,
            {
                "work_id": work_id,
                "uid": current_user_id or 0,
                "limit": page_size,
                "offset": (page - 1) * page_size,
            },
        )
        return {"items": rows, "total": total, "page": page, "page_size": page_size}

    def list_by_user(self, user_id: int, limit: int = 50) -> list[dict]:
        return self.db.query_all(
            """
            SELECT r.review_id, r.work_id, r.score, r.content, r.like_count,
                   r.created_at, w.title, w.category, w.avg_rating
              FROM reviews r
              JOIN works w ON w.work_id = r.work_id
             WHERE r.user_id = %s
             ORDER BY r.created_at DESC
             LIMIT %s
            """,
            (user_id, min(200, max(1, limit))),
        )

    # -- 写入 ---------------------------------------------------------------
    def create(self, user_id: int, work_id: int, score, content=None) -> dict:
        score_int = _normalize_score(score)
        content = _normalize_content(content)
        if not self.db.query_scalar("SELECT 1 FROM works WHERE work_id = %s", (work_id,)):
            raise NotFoundError("作品不存在")
        try:
            review_id = self.db.insert_returning(
                """
                INSERT INTO reviews (user_id, work_id, score, content)
                VALUES (%s, %s, %s, %s)
                RETURNING review_id
                """,
                (user_id, work_id, score_int, content),
            )
        except pg_errors.UniqueViolation as exc:
            raise ConflictError("你已经评价过该作品，请修改原评价") from exc
        return self.get(review_id)

    def update(self, user_id: int, review_id: int, score=None, content=None) -> dict:
        review = self.get(review_id)
        if int(review["user_id"]) != int(user_id):
            raise ForbiddenError("只能修改自己发表的短评")
        fields, params = [], []
        if score is not None:
            fields.append("score = %s")
            params.append(_normalize_score(score))
        if content is not None:
            fields.append("content = %s")
            params.append(_normalize_content(content))
        if not fields:
            raise ValidationError("没有需要修改的字段")
        params.extend([review_id])
        self.db.execute(
            f"UPDATE reviews SET {', '.join(fields)} WHERE review_id = %s", tuple(params)
        )
        return self.get(review_id)

    def delete(self, user_id: int, review_id: int) -> int:
        review = self.get(review_id)
        if int(review["user_id"]) != int(user_id):
            raise ForbiddenError("只能删除自己发表的短评")
        return self.db.execute("DELETE FROM reviews WHERE review_id = %s", (review_id,))

    # -- 点赞 ---------------------------------------------------------------
    def like(self, user_id: int, review_id: int) -> dict:
        review = self.get(review_id)
        if int(review["user_id"]) == int(user_id):
            raise ForbiddenError("不能给自己的短评点赞")
        inserted = self.db.query_scalar(
            """
            INSERT INTO review_likes (review_id, user_id)
            VALUES (%s, %s)
            ON CONFLICT (review_id, user_id) DO NOTHING
            RETURNING 1
            """,
            (review_id, user_id),
        )
        if not inserted:
            raise ConflictError("你已经点过赞了")
        return {"review_id": review_id, "liked": True,
                "like_count": self._like_count(review_id)}

    def unlike(self, user_id: int, review_id: int) -> dict:
        self.get(review_id)
        removed = self.db.execute(
            "DELETE FROM review_likes WHERE review_id = %s AND user_id = %s",
            (review_id, user_id),
        )
        if removed == 0:
            raise NotFoundError("你还没有点赞这条短评")
        return {"review_id": review_id, "liked": False,
                "like_count": self._like_count(review_id)}

    def _like_count(self, review_id: int) -> int:
        return int(
            self.db.query_scalar("SELECT like_count FROM reviews WHERE review_id = %s",
                                 (review_id,))
            or 0
        )
