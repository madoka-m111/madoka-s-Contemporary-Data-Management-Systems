"""统计与榜单服务。"""

from __future__ import annotations

from ..db import Database
from ..errors import NotFoundError, ValidationError

CATEGORIES = ("movie", "book")


class StatsService:
    def __init__(self, db: Database):
        self.db = db

    def work_stats(self, work_id: int) -> dict:
        work = self.db.query_one(
            """
            SELECT work_id, title, category, avg_rating, rating_count, review_count
              FROM works WHERE work_id = %s
            """,
            (work_id,),
        )
        if not work:
            raise NotFoundError("作品不存在")

        rows = self.db.query_all(
            """
            SELECT score, user_count
              FROM v_rating_distribution
             WHERE work_id = %s
             ORDER BY score
            """,
            (work_id,),
        )
        distribution = {int(r["score"]): int(r["user_count"]) for r in rows}
        distribution = {star: distribution.get(star, 0) for star in range(1, 6)}
        total = sum(distribution.values())
        work["distribution"] = [
            {
                "score": star,
                "user_count": count,
                "percent": round(count * 100.0 / total, 2) if total else 0.0,
            }
            for star, count in distribution.items()
        ]
        # 一等奖与一致性校验字段：明细聚合值，便于测试与报告核对
        detail = self.db.query_one(
            """
            SELECT COUNT(*) AS detail_count,
                   COALESCE(ROUND(AVG(score)::numeric, 2), 0) AS detail_avg
              FROM reviews WHERE work_id = %s
            """,
            (work_id,),
        )
        work["detail_count"] = int(detail["detail_count"])
        work["detail_avg"] = float(detail["detail_avg"])
        work["consistent"] = (
            work["detail_count"] == work["rating_count"]
            and abs(work["detail_avg"] - float(work["avg_rating"])) < 0.005
        )
        return work

    def ranking(self, category: str | None = None, limit: int = 20) -> list[dict]:
        if category and category not in CATEGORIES:
            raise ValidationError("category 只能是 movie 或 book")
        limit = min(100, max(1, int(limit or 20)))
        return self.db.query_all(
            """
            SELECT r.rank_no, r.work_id, r.category, r.title, r.year,
                   r.avg_rating, r.rating_count, r.review_count,
                   ARRAY(
                       SELECT t.name
                         FROM work_tags wt
                         JOIN tags t ON t.tag_id = wt.tag_id
                        WHERE wt.work_id = r.work_id
                        ORDER BY t.name
                   ) AS tags
              FROM v_work_ranking r
             WHERE (%(category)s IS NULL OR r.category = %(category)s)
             ORDER BY r.rank_no
             LIMIT %(limit)s
            """,
            {"category": category, "limit": limit},
        )

    def overview(self) -> dict:
        row = self.db.query_one(
            """
            SELECT (SELECT COUNT(*) FROM works)    AS work_total,
                   (SELECT COUNT(*) FROM works WHERE category = 'movie') AS movie_total,
                   (SELECT COUNT(*) FROM works WHERE category = 'book')  AS book_total,
                   (SELECT COUNT(*) FROM users)    AS user_total,
                   (SELECT COUNT(*) FROM reviews)  AS review_total,
                   (SELECT COUNT(*) FROM tags)     AS tag_total,
                   (SELECT COUNT(*) FROM lists)    AS list_total,
                   (SELECT COUNT(*) FROM follows)  AS follow_total,
                   (SELECT ROUND(AVG(score)::numeric, 2) FROM reviews) AS global_avg_score
            """
        )
        return row
