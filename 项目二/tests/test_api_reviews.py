"""评分与短评接口测试：发表、修改、删除、点赞。"""

from __future__ import annotations

import pytest


def test_create_review(client, auth, work):
    resp = client.post(
        "/api/reviews", json={"work_id": work, "score": 5, "content": "非常好看"}, headers=auth
    )
    body = resp.get_json()
    assert resp.status_code == 201
    assert body["code"] == 201
    assert body["data"]["score"] == 5
    assert body["data"]["content"] == "非常好看"


@pytest.mark.parametrize("score", [0, 6, -1, 4.5, "abc", None])
def test_create_review_invalid_score(client, auth, work, score):
    resp = client.post("/api/reviews", json={"work_id": work, "score": score}, headers=auth)
    assert resp.status_code == 422


def test_create_review_work_not_found(client, auth):
    resp = client.post("/api/reviews", json={"work_id": 999999, "score": 4}, headers=auth)
    assert resp.status_code == 404


def test_create_review_content_too_long(client, auth, work):
    resp = client.post(
        "/api/reviews", json={"work_id": work, "score": 4, "content": "长" * 2001}, headers=auth
    )
    assert resp.status_code == 422


def test_duplicate_review_rejected(client, auth, work):
    client.post("/api/reviews", json={"work_id": work, "score": 5}, headers=auth)
    resp = client.post("/api/reviews", json={"work_id": work, "score": 3}, headers=auth)
    assert resp.status_code == 409
    assert "已经评价过" in resp.get_json()["message"]


def test_rating_without_content_allowed(client, auth, work):
    resp = client.post("/api/reviews", json={"work_id": work, "score": 3}, headers=auth)
    assert resp.status_code == 201
    assert resp.get_json()["data"]["content"] is None


def test_update_own_review(client, auth, work):
    review_id = client.post(
        "/api/reviews", json={"work_id": work, "score": 3, "content": "一般"}, headers=auth
    ).get_json()["data"]["review_id"]

    resp = client.patch(
        f"/api/reviews/{review_id}", json={"score": 5, "content": "再看一遍改观了"}, headers=auth
    )
    assert resp.status_code == 200
    assert resp.get_json()["data"]["score"] == 5
    assert resp.get_json()["data"]["content"] == "再看一遍改观了"


def test_update_others_review_forbidden(client, auth, other_auth, work):
    review_id = client.post(
        "/api/reviews", json={"work_id": work, "score": 3}, headers=other_auth
    ).get_json()["data"]["review_id"]

    resp = client.patch(f"/api/reviews/{review_id}", json={"score": 1}, headers=auth)
    assert resp.status_code == 403


def test_delete_own_review(client, auth, work):
    review_id = client.post(
        "/api/reviews", json={"work_id": work, "score": 3}, headers=auth
    ).get_json()["data"]["review_id"]

    assert client.delete(f"/api/reviews/{review_id}", headers=auth).status_code == 200
    assert client.get(f"/api/works/{work}/reviews").get_json()["data"]["total"] == 0


def test_delete_others_review_forbidden(client, auth, other_auth, work):
    review_id = client.post(
        "/api/reviews", json={"work_id": work, "score": 3}, headers=other_auth
    ).get_json()["data"]["review_id"]
    resp = client.delete(f"/api/reviews/{review_id}", headers=auth)
    assert resp.status_code == 403


def test_list_reviews_sorted_by_useful(client, auth, other_auth, make_user, work):
    third = make_user("third_user")
    third_auth = {"Authorization": f"Bearer {third['token']}"}

    r1 = client.post(
        "/api/reviews", json={"work_id": work, "score": 4, "content": "第一条"}, headers=auth
    ).get_json()["data"]["review_id"]
    client.post(
        "/api/reviews", json={"work_id": work, "score": 3, "content": "第二条"}, headers=other_auth
    )

    client.post(f"/api/reviews/{r1}/like", headers=other_auth)
    client.post(f"/api/reviews/{r1}/like", headers=third_auth)

    body = client.get(f"/api/works/{work}/reviews?sort=useful").get_json()["data"]
    assert body["total"] == 2
    assert body["items"][0]["review_id"] == r1
    assert body["items"][0]["like_count"] == 2


def test_review_list_marks_own_like(client, auth, other_auth, work):
    review_id = client.post(
        "/api/reviews", json={"work_id": work, "score": 4}, headers=other_auth
    ).get_json()["data"]["review_id"]
    client.post(f"/api/reviews/{review_id}/like", headers=auth)

    body = client.get(f"/api/works/{work}/reviews", headers=auth).get_json()["data"]
    assert body["items"][0]["liked_by_me"] is True
    assert body["items"][0]["like_count"] == 1


def test_like_twice_rejected(client, auth, other_auth, work):
    review_id = client.post(
        "/api/reviews", json={"work_id": work, "score": 4}, headers=other_auth
    ).get_json()["data"]["review_id"]
    own_review_id = client.post(
        "/api/reviews", json={"work_id": work, "score": 5}, headers=auth
    ).get_json()["data"]["review_id"]
    assert client.post(f"/api/reviews/{own_review_id}/like", headers=auth).status_code == 403

    assert client.post(f"/api/reviews/{review_id}/like", headers=auth).status_code == 200
    resp = client.post(f"/api/reviews/{review_id}/like", headers=auth)
    assert resp.status_code == 409


def test_unlike_review(client, auth, other_auth, work):
    review_id = client.post(
        "/api/reviews", json={"work_id": work, "score": 4}, headers=other_auth
    ).get_json()["data"]["review_id"]
    client.post(f"/api/reviews/{review_id}/like", headers=auth)

    resp = client.delete(f"/api/reviews/{review_id}/like", headers=auth)
    assert resp.status_code == 200
    assert resp.get_json()["data"]["like_count"] == 0


def test_unlike_without_like_returns_404(client, auth, other_auth, work):
    review_id = client.post(
        "/api/reviews", json={"work_id": work, "score": 4}, headers=other_auth
    ).get_json()["data"]["review_id"]
    resp = client.delete(f"/api/reviews/{review_id}/like", headers=auth)
    assert resp.status_code == 404


def test_like_requires_login(client, work):
    resp = client.post("/api/reviews/1/like")
    assert resp.status_code == 401


def test_review_appears_in_work_detail(client, auth, work):
    client.post(
        "/api/reviews", json={"work_id": work, "score": 5, "content": "好看"}, headers=auth
    )
    detail = client.get(f"/api/works/{work}", headers=auth).get_json()["data"]
    assert detail["my_review"]["score"] == 5
    assert detail["rating_count"] == 1
