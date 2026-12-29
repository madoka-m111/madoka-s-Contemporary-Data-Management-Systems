"""社区互动服务：关注关系与关注动态。"""

from __future__ import annotations

from ..db import Database
from ..errors import ConflictError, NotFoundError, ValidationError


class SocialService:
    def __init__(self, db: Database):
        self.db = db

    # -- 关注 ---------------------------------------------------------------
    def follow(self, follower_id: int, followee_id: int) -> dict:
        if int(follower_id) == int(followee_id):
            raise ValidationError("不能关注自己")
        if not self.db.query_scalar(
            "SELECT 1 FROM users WHERE user_id = %s", (followee_id,)
        ):
            raise NotFoundError("要关注的用户不存在")
        inserted = self.db.query_scalar(
            """
            INSERT INTO follows (follower_id, followee_id)
            VALUES (%s, %s)
            ON CONFLICT (follower_id, followee_id) DO NOTHING
            RETURNING 1
            """,
            (follower_id, followee_id),
        )
        if not inserted:
            raise ConflictError("已经关注过该用户")
        return {
            "followee_id": followee_id,
            "following": True,
            "follower_count": self.follower_count(followee_id),
            "following_count": self.following_count(follower_id),
        }

    def unfollow(self, follower_id: int, followee_id: int) -> dict:
        removed = self.db.execute(
            "DELETE FROM follows WHERE follower_id = %s AND followee_id = %s",
            (follower_id, followee_id),
        )
        if removed == 0:
            raise NotFoundError("尚未关注该用户")
        return {
            "followee_id": followee_id,
            "following": False,
            "follower_count": self.follower_count(followee_id),
            "following_count": self.following_count(follower_id),
        }

    def follower_count(self, user_id: int) -> int:
        return int(
            self.db.query_scalar("SELECT COUNT(*) FROM follows WHERE followee_id = %s",
                                 (user_id,))
            or 0
        )

    def following_count(self, user_id: int) -> int:
        return int(
            self.db.query_scalar("SELECT COUNT(*) FROM follows WHERE follower_id = %s",
                                 (user_id,))
            or 0
        )

    def followers(self, user_id: int) -> list[dict]:
        return self.db.query_all(
            """
            SELECT u.user_id, u.username, u.nickname, u.bio, f.created_at AS followed_at
              FROM follows f
              JOIN users u ON u.user_id = f.follower_id
             WHERE f.followee_id = %s
             ORDER BY f.created_at DESC
            """,
            (user_id,),
        )

    def following(self, user_id: int) -> list[dict]:
        return self.db.query_all(
            """
            SELECT u.user_id, u.username, u.nickname, u.bio, f.created_at AS followed_at
              FROM follows f
              JOIN users u ON u.user_id = f.followee_id
             WHERE f.follower_id = %s
             ORDER BY f.created_at DESC
            """,
            (user_id,),
        )

    def is_following(self, follower_id: int | None, followee_id: int) -> bool:
        if not follower_id:
            return False
        return bool(
            self.db.query_scalar(
                "SELECT 1 FROM follows WHERE follower_id = %s AND followee_id = %s",
                (follower_id, followee_id),
            )
        )

    # -- 动态与个人主页 -----------------------------------------------------
    def feed(self, user_id: int, limit: int = 30) -> list[dict]:
        limit = min(100, max(1, int(limit or 30)))
        return self.db.query_all(
            """
            SELECT r.review_id, r.score, r.content, r.like_count, r.created_at,
                   w.work_id, w.title, w.category,
                   u.user_id, u.username, u.nickname
              FROM follows f
              JOIN reviews r ON r.user_id = f.followee_id
              JOIN works w   ON w.work_id = r.work_id
              JOIN users u   ON u.user_id = r.user_id
             WHERE f.follower_id = %s
             ORDER BY r.created_at DESC, r.review_id DESC
             LIMIT %s
            """,
            (user_id, limit),
        )

    def profile(self, user_id: int, viewer_id: int | None = None) -> dict:
        user = self.db.query_one(
            """
            SELECT user_id, username, nickname, bio, created_at
              FROM users WHERE user_id = %s
            """,
            (user_id,),
        )
        if not user:
            raise NotFoundError("用户不存在")
        counts = self.db.query_one(
            """
            SELECT (SELECT COUNT(*) FROM reviews     WHERE user_id = %(uid)s) AS review_count,
                   (SELECT COUNT(*) FROM work_marks  WHERE user_id = %(uid)s) AS mark_count,
                   (SELECT COUNT(*) FROM lists       WHERE owner_id = %(uid)s) AS list_count,
                   (SELECT COUNT(*) FROM follows     WHERE followee_id = %(uid)s) AS follower_count,
                   (SELECT COUNT(*) FROM follows     WHERE follower_id = %(uid)s) AS following_count
            """,
            {"uid": user_id},
        )
        user.update(counts)
        user["is_self"] = int(viewer_id or 0) == int(user_id)
        user["is_following"] = self.is_following(viewer_id, user_id)
        return user
