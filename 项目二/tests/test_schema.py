"""数据库层测试：表结构、约束、索引、触发器与视图。

这些用例直接操作 PostgreSQL，验证“约束由数据库保证”，而不是只靠应用层判断。
"""

from __future__ import annotations

import psycopg2
import pytest


# ---------------------------------------------------------------------------
# 结构与索引
# ---------------------------------------------------------------------------
def test_all_expected_tables_exist(db):
    rows = db.query_all(
        """
        SELECT table_name FROM information_schema.tables
         WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
        """
    )
    tables = {r["table_name"] for r in rows}
    assert tables == {
        "users", "works", "tags", "work_tags", "reviews",
        "review_likes", "work_marks", "lists", "list_items", "follows",
    }


def test_views_exist(db):
    rows = db.query_all(
        "SELECT table_name FROM information_schema.views WHERE table_schema = 'public'"
    )
    assert {r["table_name"] for r in rows} >= {"v_rating_distribution", "v_work_ranking"}


def test_key_indexes_exist(db):
    rows = db.query_all("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'")
    names = {r["indexname"] for r in rows}
    expected = {
        "uk_users_username_lower",
        "idx_works_title",
        "idx_works_rating_rank",
        "idx_reviews_work_created",
        "idx_work_tags_tag",
        "idx_follows_followee",
        "idx_list_items_work",
    }
    assert expected <= names


def test_foreign_keys_declared(db):
    rows = db.query_all(
        """
        SELECT tc.constraint_name
          FROM information_schema.table_constraints tc
         WHERE tc.table_schema = 'public' AND tc.constraint_type = 'FOREIGN KEY'
        """
    )
    assert len(rows) >= 12


# ---------------------------------------------------------------------------
# 唯一约束
# ---------------------------------------------------------------------------
def test_username_unique_case_insensitive(direct_user, db):
    direct_user("Alice")
    with pytest.raises(psycopg2.IntegrityError):
        direct_user("alice")


def test_duplicate_review_rejected(direct_user, db, work):
    user_id = direct_user("dup_user")
    db.execute(
        "INSERT INTO reviews (user_id, work_id, score) VALUES (%s, %s, 5)", (user_id, work)
    )
    with pytest.raises(psycopg2.IntegrityError):
        db.execute(
            "INSERT INTO reviews (user_id, work_id, score) VALUES (%s, %s, 4)",
            (user_id, work),
        )


def test_duplicate_like_rejected(direct_user, db, work):
    author = direct_user("author")
    liker = direct_user("liker")
    review_id = db.insert_returning(
        "INSERT INTO reviews (user_id, work_id, score, content) VALUES (%s, %s, 5, %s) RETURNING review_id",
        (author, work, "写得很好的短评"),
    )
    db.execute("INSERT INTO review_likes (review_id, user_id) VALUES (%s, %s)", (review_id, liker))
    with pytest.raises(psycopg2.IntegrityError):
        db.execute(
            "INSERT INTO review_likes (review_id, user_id) VALUES (%s, %s)",
            (review_id, liker),
        )


def test_duplicate_follow_rejected(direct_user, db):
    a = direct_user("follow_a")
    b = direct_user("follow_b")
    db.execute("INSERT INTO follows (follower_id, followee_id) VALUES (%s, %s)", (a, b))
    with pytest.raises(psycopg2.IntegrityError):
        db.execute("INSERT INTO follows (follower_id, followee_id) VALUES (%s, %s)", (a, b))


def test_cannot_follow_self(direct_user, db):
    user_id = direct_user("self_follow")
    with pytest.raises(psycopg2.IntegrityError):
        db.execute(
            "INSERT INTO follows (follower_id, followee_id) VALUES (%s, %s)",
            (user_id, user_id),
        )


def test_list_name_unique_per_owner(direct_user, db):
    owner = direct_user("list_owner")
    db.execute("INSERT INTO lists (owner_id, name) VALUES (%s, %s)", (owner, "我的片单"))
    with pytest.raises(psycopg2.IntegrityError):
        db.execute("INSERT INTO lists (owner_id, name) VALUES (%s, %s)", (owner, "我的片单"))


def test_duplicate_list_item_rejected(direct_user, db, work):
    owner = direct_user("item_owner")
    list_id = db.insert_returning(
        "INSERT INTO lists (owner_id, name) VALUES (%s, %s) RETURNING list_id",
        (owner, "片单A"),
    )
    db.execute("INSERT INTO list_items (list_id, work_id) VALUES (%s, %s)", (list_id, work))
    with pytest.raises(psycopg2.IntegrityError):
        db.execute("INSERT INTO list_items (list_id, work_id) VALUES (%s, %s)", (list_id, work))


# ---------------------------------------------------------------------------
# 取值范围与合法性
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("score", [0, 6, -1, 10])
def test_review_score_range_enforced(db, direct_user, work, score):
    user_id = direct_user(f"score_{score}")
    with pytest.raises(psycopg2.IntegrityError):
        db.execute(
            "INSERT INTO reviews (user_id, work_id, score) VALUES (%s, %s, %s)",
            (user_id, work, score),
        )


def test_work_category_check(db):
    with pytest.raises(psycopg2.IntegrityError):
        db.execute(
            "INSERT INTO works (category, title, year) VALUES ('music', '不存在的类别', 2020)"
        )


def test_work_year_range_check(db):
    with pytest.raises(psycopg2.IntegrityError):
        db.execute(
            "INSERT INTO works (category, title, year) VALUES ('movie', '未来电影', 1800)"
        )


def test_work_status_check(db, direct_user, work):
    user_id = direct_user("mark_user")
    with pytest.raises(psycopg2.IntegrityError):
        db.execute(
            "INSERT INTO work_marks (user_id, work_id, status) VALUES (%s, %s, 'watched')",
            (user_id, work),
        )


def test_not_null_on_required_columns(db):
    with pytest.raises(psycopg2.IntegrityError):
        db.execute("INSERT INTO works (category, year) VALUES ('movie', 2020)")


# ---------------------------------------------------------------------------
# 级联删除
# ---------------------------------------------------------------------------
def test_delete_work_cascades_reviews_and_items(direct_user, db, work):
    owner = direct_user("cascade_owner")
    db.execute(
        "INSERT INTO reviews (user_id, work_id, score) VALUES (%s, %s, 4)", (owner, work)
    )
    list_id = db.insert_returning(
        "INSERT INTO lists (owner_id, name) VALUES (%s, %s) RETURNING list_id",
        (owner, "级联片单"),
    )
    db.execute("INSERT INTO list_items (list_id, work_id) VALUES (%s, %s)", (list_id, work))

    db.execute("DELETE FROM works WHERE work_id = %s", (work,))

    assert db.query_scalar("SELECT COUNT(*) FROM reviews WHERE work_id = %s", (work,)) == 0
    assert db.query_scalar("SELECT COUNT(*) FROM list_items WHERE work_id = %s", (work,)) == 0
    assert db.query_scalar("SELECT COUNT(*) FROM lists WHERE list_id = %s", (list_id,)) == 1


# ---------------------------------------------------------------------------
# 触发器：统计字段一致性
# ---------------------------------------------------------------------------
def test_insert_review_updates_work_stats(db, direct_user, work):
    a = direct_user("stats_a")
    b = direct_user("stats_b")
    db.execute("INSERT INTO reviews (user_id, work_id, score, content) VALUES (%s, %s, 5, '很好')", (a, work))
    db.execute("INSERT INTO reviews (user_id, work_id, score) VALUES (%s, %s, 3)", (b, work))

    row = db.query_one(
        "SELECT avg_rating, rating_count, review_count FROM works WHERE work_id = %s", (work,)
    )
    assert float(row["avg_rating"]) == 4.0
    assert row["rating_count"] == 2
    # review_count 只统计有内容的短评
    assert row["review_count"] == 1


def test_update_review_recalculates_avg(db, direct_user, work):
    user_id = direct_user("update_stats")
    db.execute("INSERT INTO reviews (user_id, work_id, score) VALUES (%s, %s, 2)", (user_id, work))
    assert float(db.query_scalar("SELECT avg_rating FROM works WHERE work_id = %s", (work,))) == 2.0

    db.execute(
        "UPDATE reviews SET score = 5 WHERE user_id = %s AND work_id = %s", (user_id, work)
    )
    assert float(db.query_scalar("SELECT avg_rating FROM works WHERE work_id = %s", (work,))) == 5.0


def test_delete_review_resets_avg_to_zero(db, direct_user, work):
    user_id = direct_user("delete_stats")
    db.execute("INSERT INTO reviews (user_id, work_id, score) VALUES (%s, %s, 4)", (user_id, work))
    db.execute("DELETE FROM reviews WHERE user_id = %s AND work_id = %s", (user_id, work))

    row = db.query_one(
        "SELECT avg_rating, rating_count FROM works WHERE work_id = %s", (work,)
    )
    assert float(row["avg_rating"]) == 0.0
    assert row["rating_count"] == 0


def test_like_count_trigger(db, direct_user, work):
    author = direct_user("like_author")
    likers = [direct_user(f"like_{i}") for i in range(3)]
    review_id = db.insert_returning(
        "INSERT INTO reviews (user_id, work_id, score, content) VALUES (%s, %s, 5, '内容') RETURNING review_id",
        (author, work),
    )

    for liker in likers[:2]:
        db.execute(
            "INSERT INTO review_likes (review_id, user_id) VALUES (%s, %s)", (review_id, liker)
        )
    assert db.query_scalar("SELECT like_count FROM reviews WHERE review_id = %s", (review_id,)) == 2

    db.execute(
        "DELETE FROM review_likes WHERE review_id = %s AND user_id = %s",
        (review_id, likers[0]),
    )
    assert db.query_scalar("SELECT like_count FROM reviews WHERE review_id = %s", (review_id,)) == 1


def test_touch_trigger_updates_updated_at(db, direct_user, work):
    user_id = direct_user("touch_user")
    review_id = db.insert_returning(
        "INSERT INTO reviews (user_id, work_id, score, content) VALUES (%s, %s, 4, 'x') RETURNING review_id",
        (user_id, work),
    )
    before = db.query_scalar("SELECT updated_at FROM reviews WHERE review_id = %s", (review_id,))
    db.execute("UPDATE reviews SET score = 3 WHERE review_id = %s", (review_id,))
    after = db.query_scalar("SELECT updated_at FROM reviews WHERE review_id = %s", (review_id,))
    assert after >= before


# ---------------------------------------------------------------------------
# 视图
# ---------------------------------------------------------------------------
def test_rating_distribution_view_has_five_stars(db, direct_user, work):
    user_id = direct_user("view_user")
    db.execute("INSERT INTO reviews (user_id, work_id, score) VALUES (%s, %s, 5)", (user_id, work))

    rows = db.query_all(
        "SELECT score, user_count FROM v_rating_distribution WHERE work_id = %s ORDER BY score",
        (work,),
    )
    assert [r["score"] for r in rows] == [1, 2, 3, 4, 5]
    assert rows[-1]["user_count"] == 1
    assert rows[0]["user_count"] == 0


def test_ranking_view_orders_by_avg(db, direct_user, make_work_fixture):
    high = make_work_fixture(title="高分作品", tags=("剧情",))
    low = make_work_fixture(title="低分作品", tags=("剧情",))
    a = direct_user("rank_a")
    b = direct_user("rank_b")
    db.execute("INSERT INTO reviews (user_id, work_id, score) VALUES (%s, %s, 5)", (a, high))
    db.execute("INSERT INTO reviews (user_id, work_id, score) VALUES (%s, %s, 2)", (b, low))

    rows = db.query_all(
        "SELECT work_id, avg_rating, rank_no FROM v_work_ranking ORDER BY rank_no"
    )
    assert [r["work_id"] for r in rows][:2] == [high, low]
    assert float(rows[0]["avg_rating"]) == 5.0


def test_works_without_reviews_excluded_from_ranking(db, work):
    assert db.query_scalar("SELECT COUNT(*) FROM v_work_ranking WHERE work_id = %s", (work,)) == 0
