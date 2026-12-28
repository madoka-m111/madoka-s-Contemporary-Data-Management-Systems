"""社区功能接口测试：关注、粉丝、动态与个人主页。"""

from __future__ import annotations


def test_follow_user(client, auth, other_user):
    resp = client.post(f"/api/users/{other_user['user']['username']}/follow", headers=auth)
    body = resp.get_json()["data"]
    assert resp.status_code == 200
    assert body["following"] is True
    assert body["follower_count"] == 1


def test_follow_self_rejected(client, auth, user):
    resp = client.post(f"/api/users/{user['user']['username']}/follow", headers=auth)
    assert resp.status_code == 422
    assert "不能关注自己" in resp.get_json()["message"]


def test_follow_twice_rejected(client, auth, other_user):
    username = other_user["user"]["username"]
    client.post(f"/api/users/{username}/follow", headers=auth)
    resp = client.post(f"/api/users/{username}/follow", headers=auth)
    assert resp.status_code == 409


def test_follow_unknown_user(client, auth):
    resp = client.post("/api/users/ghost/follow", headers=auth)
    assert resp.status_code == 404


def test_unfollow(client, auth, other_user):
    username = other_user["user"]["username"]
    client.post(f"/api/users/{username}/follow", headers=auth)
    resp = client.delete(f"/api/users/{username}/follow", headers=auth)
    assert resp.status_code == 200
    assert resp.get_json()["data"]["follower_count"] == 0


def test_unfollow_without_follow_returns_404(client, auth, other_user):
    resp = client.delete(f"/api/users/{other_user['user']['username']}/follow", headers=auth)
    assert resp.status_code == 404


def test_followers_and_following_lists(client, auth, other_auth, other_user, user):
    client.post(f"/api/users/{other_user['user']['username']}/follow", headers=auth)

    followers = client.get(f"/api/users/{other_user['user']['username']}/followers").get_json()["data"]
    assert [u["username"] for u in followers] == ["tester"]

    following = client.get("/api/users/tester/following").get_json()["data"]
    assert [u["username"] for u in following] == ["other"]


def test_feed_contains_followed_user_reviews(client, auth, other_auth, other_user, work):
    client.post(f"/api/users/{other_user['user']['username']}/follow", headers=auth)
    client.post(
        "/api/reviews",
        json={"work_id": work, "score": 5, "content": "被关注者的短评"},
        headers=other_auth,
    )

    feed = client.get("/api/users/feed", headers=auth).get_json()["data"]
    assert len(feed) == 1
    assert feed[0]["content"] == "被关注者的短评"
    assert feed[0]["title"] == "测试电影"


def test_feed_excludes_unfollowed_users(client, auth, other_auth, work):
    client.post(
        "/api/reviews", json={"work_id": work, "score": 4, "content": "陌生人短评"}, headers=other_auth
    )
    feed = client.get("/api/users/feed", headers=auth).get_json()["data"]
    assert feed == []


def test_feed_requires_login(client):
    assert client.get("/api/users/feed").status_code == 401


def test_profile_counts(client, auth, other_auth, other_user, work):
    username = other_user["user"]["username"]
    client.post(f"/api/users/{username}/follow", headers=auth)
    client.post("/api/reviews", json={"work_id": work, "score": 5}, headers=other_auth)
    client.post("/api/works/%s/mark" % work, json={"status": "done"}, headers=other_auth)
    client.post("/api/lists", json={"name": "他的片单"}, headers=other_auth)

    profile = client.get(f"/api/users/{username}", headers=auth).get_json()["data"]
    assert profile["review_count"] == 1
    assert profile["mark_count"] == 1
    assert profile["list_count"] == 1
    assert profile["follower_count"] == 1
    assert profile["is_following"] is True
    assert profile["is_self"] is False


def test_profile_unknown_user(client):
    assert client.get("/api/users/ghost").status_code == 404


def test_user_reviews_marks_lists_endpoints(client, auth, other_auth, other_user, work):
    username = other_user["user"]["username"]
    client.post("/api/reviews", json={"work_id": work, "score": 4, "content": "好看"}, headers=other_auth)
    client.post(f"/api/works/{work}/mark", json={"status": "doing"}, headers=other_auth)
    client.post("/api/lists", json={"name": "动画片"}, headers=other_auth)

    reviews = client.get(f"/api/users/{username}/reviews").get_json()["data"]
    marks = client.get(f"/api/users/{username}/marks").get_json()["data"]
    lists = client.get(f"/api/users/{username}/lists").get_json()["data"]
    assert len(reviews) == 1 and reviews[0]["title"] == "测试电影"
    assert marks[0]["status"] == "doing"
    assert lists[0]["name"] == "动画片"


def test_marks_filter_by_status(client, auth, other_auth, other_user, make_work_fixture):
    w1 = make_work_fixture(title="想看作品")
    w2 = make_work_fixture(title="看过作品")
    username = other_user["user"]["username"]
    client.post(f"/api/works/{w1}/mark", json={"status": "wish"}, headers=other_auth)
    client.post(f"/api/works/{w2}/mark", json={"status": "done"}, headers=other_auth)

    marks = client.get(f"/api/users/{username}/marks?status=done").get_json()["data"]
    assert [m["title"] for m in marks] == ["看过作品"]
