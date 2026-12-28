"""片单 / 书单接口测试：建单、加作品、移出、删除与权限。"""

from __future__ import annotations


def _create_list(client, headers, name="我的片单", description="简介", is_public=True):
    resp = client.post(
        "/api/lists",
        json={"name": name, "description": description, "is_public": is_public},
        headers=headers,
    )
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["data"]


def test_create_list(client, auth):
    data = _create_list(client, auth, name="周末片单")
    assert data["name"] == "周末片单"
    assert data["item_count"] == 0
    assert data["is_public"] is True


def test_create_list_requires_login(client):
    resp = client.post("/api/lists", json={"name": "未登录片单"})
    assert resp.status_code == 401


def test_create_list_duplicate_name(client, auth):
    _create_list(client, auth, name="重名片单")
    resp = client.post("/api/lists", json={"name": "重名片单"}, headers=auth)
    assert resp.status_code == 409


def test_create_list_empty_name(client, auth):
    resp = client.post("/api/lists", json={"name": "  "}, headers=auth)
    assert resp.status_code == 422


def test_add_item_to_list(client, auth, work):
    lst = _create_list(client, auth)
    resp = client.post(
        f"/api/lists/{lst['list_id']}/items",
        json={"work_id": work, "recommend_text": "强烈推荐", "position": 1},
        headers=auth,
    )
    body = resp.get_json()["data"]
    assert resp.status_code == 200
    assert body["item_count"] == 1
    assert body["items"][0]["recommend_text"] == "强烈推荐"
    assert body["items"][0]["title"] == "测试电影"

    for bad_value in ("abc", 1.5, -1):
        bad_position = client.post(
            f"/api/lists/{lst['list_id']}/items",
            json={"work_id": work, "position": bad_value},
            headers=auth,
        )
        assert bad_position.status_code == 422


def test_add_item_twice_updates_recommend_text(client, auth, work):
    lst = _create_list(client, auth)
    client.post(f"/api/lists/{lst['list_id']}/items", json={"work_id": work, "recommend_text": "第一版"}, headers=auth)
    resp = client.post(
        f"/api/lists/{lst['list_id']}/items", json={"work_id": work, "recommend_text": "改过的推荐语"}, headers=auth
    )
    body = resp.get_json()["data"]
    assert body["item_count"] == 1
    assert body["items"][0]["recommend_text"] == "改过的推荐语"


def test_add_item_unknown_work(client, auth):
    lst = _create_list(client, auth)
    resp = client.post(f"/api/lists/{lst['list_id']}/items", json={"work_id": 999999}, headers=auth)
    assert resp.status_code == 404


def test_remove_item(client, auth, work):
    lst = _create_list(client, auth)
    client.post(f"/api/lists/{lst['list_id']}/items", json={"work_id": work}, headers=auth)

    resp = client.delete(f"/api/lists/{lst['list_id']}/items/{work}", headers=auth)
    assert resp.status_code == 200
    body = client.get(f"/api/lists/{lst['list_id']}", headers=auth).get_json()["data"]
    assert body["item_count"] == 0


def test_remove_item_not_in_list(client, auth, work):
    lst = _create_list(client, auth)
    resp = client.delete(f"/api/lists/{lst['list_id']}/items/{work}", headers=auth)
    assert resp.status_code == 404


def test_delete_list(client, auth, work):
    lst = _create_list(client, auth)
    client.post(f"/api/lists/{lst['list_id']}/items", json={"work_id": work}, headers=auth)

    assert client.delete(f"/api/lists/{lst['list_id']}", headers=auth).status_code == 200
    assert client.get(f"/api/lists/{lst['list_id']}", headers=auth).status_code == 404


def test_other_user_cannot_modify_list(client, auth, other_auth):
    lst = _create_list(client, auth, name="别人的片单")
    resp = client.patch(f"/api/lists/{lst['list_id']}", json={"name": "改名"}, headers=other_auth)
    assert resp.status_code == 403
    assert client.delete(f"/api/lists/{lst['list_id']}", headers=other_auth).status_code == 403

    too_long = client.patch(
        f"/api/lists/{lst['list_id']}", json={"description": "长" * 501}, headers=auth
    )
    assert too_long.status_code == 422


def test_private_list_hidden_from_others(client, auth, other_auth):
    lst = _create_list(client, auth, name="私有片单", is_public=False)
    assert client.get(f"/api/lists/{lst['list_id']}").status_code == 403
    assert client.get(f"/api/lists/{lst['list_id']}", headers=other_auth).status_code == 403
    assert client.get(f"/api/lists/{lst['list_id']}", headers=auth).status_code == 200


def test_public_list_visible_to_others(client, auth, other_auth):
    lst = _create_list(client, auth, name="公开片单")
    body = client.get(f"/api/lists/{lst['list_id']}", headers=other_auth).get_json()["data"]
    assert body["name"] == "公开片单"
    assert body["can_edit"] is False


def test_work_detail_shows_public_lists(client, auth, work):
    lst = _create_list(client, auth, name="关联片单")
    client.post(f"/api/lists/{lst['list_id']}/items", json={"work_id": work}, headers=auth)

    detail = client.get(f"/api/works/{work}", headers=auth).get_json()["data"]
    assert [row["name"] for row in detail["public_lists"]] == ["关联片单"]


def test_my_lists_only_returns_own(client, auth, other_auth):
    _create_list(client, auth, name="我的")
    _create_list(client, other_auth, name="别人的")
    rows = client.get("/api/lists/mine", headers=auth).get_json()["data"]
    assert [r["name"] for r in rows] == ["我的"]
