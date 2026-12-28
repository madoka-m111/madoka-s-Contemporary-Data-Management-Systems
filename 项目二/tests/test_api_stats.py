"""统计与榜单接口测试：平均分、评分人数、星级分布、榜单与总览。"""

from __future__ import annotations


def _review(client, headers, work_id, score, content=None):
    resp = client.post(
        "/api/reviews",
        json={"work_id": work_id, "score": score, "content": content},
        headers=headers,
    )
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["data"]["review_id"]


def test_work_stats_after_reviews(client, auth, other_auth, make_user, work):
    third = make_user("stats_third")
    third_auth = {"Authorization": f"Bearer {third['token']}"}
    _review(client, auth, work, 5, "很好")
    _review(client, other_auth, work, 3)
    _review(client, third_auth, work, 4, "还不错")

    stats = client.get(f"/api/works/{work}/stats").get_json()["data"]
    assert stats["rating_count"] == 3
    assert float(stats["avg_rating"]) == 4.0
    assert stats["detail_count"] == 3
    assert stats["consistent"] is True


def test_star_distribution(client, auth, other_auth, make_user, work):
    third = make_user("dist_third")
    third_auth = {"Authorization": f"Bearer {third['token']}"}
    _review(client, auth, work, 5)
    _review(client, other_auth, work, 5)
    _review(client, third_auth, work, 2)

    stats = client.get(f"/api/works/{work}/stats").get_json()["data"]
    dist = {row["score"]: row["user_count"] for row in stats["distribution"]}
    assert dist == {1: 0, 2: 1, 3: 0, 4: 0, 5: 2}
    assert sum(row["percent"] for row in stats["distribution"]) == 100.0


def test_stats_update_after_edit(client, auth, work):
    review_id = _review(client, auth, work, 1, "先给一星")
    client.patch(f"/api/reviews/{review_id}", json={"score": 5}, headers=auth)

    stats = client.get(f"/api/works/{work}/stats").get_json()["data"]
    assert float(stats["avg_rating"]) == 5.0
    assert stats["rating_count"] == 1


def test_stats_update_after_delete(client, auth, work):
    _review(client, auth, work, 1)
    detail_before = client.get(f"/api/works/{work}").get_json()["data"]
    assert detail_before["rating_count"] == 1

    review_id = client.get(f"/api/works/{work}/reviews").get_json()["data"]["items"][0]["review_id"]
    client.delete(f"/api/reviews/{review_id}", headers=auth)

    stats = client.get(f"/api/works/{work}/stats").get_json()["data"]
    assert stats["rating_count"] == 0
    assert float(stats["avg_rating"]) == 0.0


def test_stats_not_found(client):
    assert client.get("/api/works/999999/stats").status_code == 404


def test_ranking_order_and_content(client, db, direct_user, make_work_fixture):
    best = make_work_fixture(title="榜首作品", tags=("剧情",))
    second = make_work_fixture(title="第二名作品", tags=("剧情",))
    u1 = direct_user("rank_u1")
    u2 = direct_user("rank_u2")
    u3 = direct_user("rank_u3")
    db.execute("INSERT INTO reviews (user_id, work_id, score) VALUES (%s, %s, 5)", (u1, best))
    db.execute("INSERT INTO reviews (user_id, work_id, score) VALUES (%s, %s, 4)", (u2, best))
    db.execute("INSERT INTO reviews (user_id, work_id, score) VALUES (%s, %s, 4)", (u3, second))

    rows = client.get("/api/stats/ranking").get_json()["data"]
    assert [r["title"] for r in rows] == ["榜首作品", "第二名作品"]
    assert rows[0]["rank_no"] == 1
    assert float(rows[0]["avg_rating"]) == 4.5
    assert rows[0]["tags"] == ["剧情"]


def test_ranking_category_filter(client, db, direct_user, make_work_fixture):
    movie = make_work_fixture(title="电影榜", category="movie")
    book = make_work_fixture(title="图书榜", category="book")
    u1 = direct_user("cat_u1")
    u2 = direct_user("cat_u2")
    db.execute("INSERT INTO reviews (user_id, work_id, score) VALUES (%s, %s, 5)", (u1, movie))
    db.execute("INSERT INTO reviews (user_id, work_id, score) VALUES (%s, %s, 5)", (u2, book))

    rows = client.get("/api/stats/ranking?category=book").get_json()["data"]
    assert [r["title"] for r in rows] == ["图书榜"]


def test_ranking_invalid_category(client):
    assert client.get("/api/stats/ranking?category=music").status_code == 422


def test_ranking_limit(client, db, direct_user, make_work_fixture):
    user_id = direct_user("limit_user")
    for i in range(5):
        wid = make_work_fixture(title=f"榜单作品{i}")
        db.execute(
            "INSERT INTO reviews (user_id, work_id, score) VALUES (%s, %s, %s)",
            (user_id, wid, 3 + i % 3),
        )
    rows = client.get("/api/stats/ranking?limit=2").get_json()["data"]
    assert len(rows) == 2


def test_overview_counts(client, auth, work, make_user):
    other = make_user("overview_user")
    client.post("/api/reviews", json={"work_id": work, "score": 5}, headers=auth)
    client.post(
        "/api/reviews",
        json={"work_id": work, "score": 3},
        headers={"Authorization": f"Bearer {other['token']}"},
    )
    data = client.get("/api/stats/overview").get_json()["data"]
    assert data["work_total"] == 1
    assert data["user_total"] == 2
    assert data["review_total"] == 2
    assert float(data["global_avg_score"]) == 4.0
