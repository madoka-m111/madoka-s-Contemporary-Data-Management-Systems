"""作品浏览、搜索、标签筛选与状态标记接口测试。"""

from __future__ import annotations


def test_empty_list(client):
    body = client.get("/api/works").get_json()["data"]
    assert body["total"] == 0 and body["items"] == []


def test_list_returns_works(client, make_work_fixture):
    make_work_fixture(title="电影甲")
    make_work_fixture(title="电影乙")
    body = client.get("/api/works").get_json()["data"]
    assert body["total"] == 2
    assert {w["title"] for w in body["items"]} == {"电影甲", "电影乙"}
    assert body["items"][0]["tags"]


def test_keyword_search(client, make_work_fixture):
    make_work_fixture(title="星际穿越", creator="导演：诺兰")
    make_work_fixture(title="霸王别姬", creator="导演：陈凯歌")
    body = client.get("/api/works?keyword=星际").get_json()["data"]
    assert body["total"] == 1
    assert body["items"][0]["title"] == "星际穿越"


def test_keyword_search_matches_creator(client, make_work_fixture):
    make_work_fixture(title="作品一", creator="导演：王家卫")
    body = client.get("/api/works?keyword=王家卫").get_json()["data"]
    assert body["total"] == 1


def test_keyword_with_wildcard_is_literal(client, make_work_fixture):
    make_work_fixture(title="正常标题")
    body = client.get("/api/works?keyword=%25").get_json()["data"]
    assert body["total"] == 0


def test_keyword_no_match(client, make_work_fixture):
    make_work_fixture(title="正常标题")
    body = client.get("/api/works?keyword=绝对不存在").get_json()["data"]
    assert body["total"] == 0


def test_filter_by_tag(client, make_work_fixture):
    make_work_fixture(title="科幻片", tags=("科幻",))
    make_work_fixture(title="爱情片", tags=("爱情",))
    body = client.get("/api/works?tag=科幻").get_json()["data"]
    assert body["total"] == 1
    assert body["items"][0]["title"] == "科幻片"


def test_filter_by_category(client, make_work_fixture):
    make_work_fixture(title="电影X", category="movie")
    make_work_fixture(title="图书Y", category="book")
    body = client.get("/api/works?category=book").get_json()["data"]
    assert body["total"] == 1
    assert body["items"][0]["category"] == "book"


def test_invalid_category(client):
    resp = client.get("/api/works?category=music")
    assert resp.status_code == 422


def test_invalid_sort(client):
    resp = client.get("/api/works?sort=random")
    assert resp.status_code == 422


def test_sort_by_rating(client, db, direct_user, make_work_fixture):
    high = make_work_fixture(title="高分")
    low = make_work_fixture(title="低分")
    u1 = direct_user("sorter1")
    u2 = direct_user("sorter2")
    db.execute("INSERT INTO reviews (user_id, work_id, score) VALUES (%s, %s, 5)", (u1, high))
    db.execute("INSERT INTO reviews (user_id, work_id, score) VALUES (%s, %s, 2)", (u2, low))

    body = client.get("/api/works?sort=rating").get_json()["data"]
    assert [w["title"] for w in body["items"]] == ["高分", "低分"]


def test_pagination(client, make_work_fixture):
    for i in range(5):
        make_work_fixture(title=f"作品{i}")
    body = client.get("/api/works?page=2&page_size=2").get_json()["data"]
    assert body["total"] == 5
    assert body["pages"] == 3
    assert len(body["items"]) == 2


def test_work_detail(client, make_work_fixture):
    work_id = make_work_fixture(title="详情页作品", tags=("剧情", "悬疑"))
    body = client.get(f"/api/works/{work_id}").get_json()["data"]
    assert body["title"] == "详情页作品"
    assert set(body["tags"]) == {"剧情", "悬疑"}
    assert body["avg_rating"] == 0
    assert body["my_review"] is None


def test_work_detail_not_found(client):
    resp = client.get("/api/works/999999")
    assert resp.status_code == 404


def test_tags_endpoint_with_counts(client, make_work_fixture):
    make_work_fixture(title="标签作品一", tags=("剧情",))
    client.get("/api/works")
    tags = client.get("/api/tags").get_json()["data"]
    assert any(t["name"] == "剧情" and t["work_count"] == 1 for t in tags)


def test_mark_work_and_unmark(client, auth, work):
    resp = client.post(f"/api/works/{work}/mark", json={"status": "wish"}, headers=auth)
    assert resp.status_code == 200
    detail = client.get(f"/api/works/{work}", headers=auth).get_json()["data"]
    assert detail["my_mark"] == "wish"

    resp = client.delete(f"/api/works/{work}/mark", headers=auth)
    assert resp.status_code == 200
    detail = client.get(f"/api/works/{work}", headers=auth).get_json()["data"]
    assert detail["my_mark"] is None


def test_mark_invalid_status(client, auth, work):
    resp = client.post(f"/api/works/{work}/mark", json={"status": "watched"}, headers=auth)
    assert resp.status_code == 422


def test_mark_requires_login(client, work):
    resp = client.post(f"/api/works/{work}/mark", json={"status": "wish"})
    assert resp.status_code == 401
