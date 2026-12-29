"""冒烟测试：对正在运行的服务发真实 HTTP 请求，验证页面与核心接口连通。"""

from __future__ import annotations

import json
import sys

import requests

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5055"
ok_count = 0
fail_count = 0


def check(name: str, condition: bool, extra: str = "") -> None:
    global ok_count, fail_count
    if condition:
        ok_count += 1
        print(f"[PASS] {name} {extra}")
    else:
        fail_count += 1
        print(f"[FAIL] {name} {extra}")


def main() -> int:
    # 1. 页面
    for path in ("/", "/login", "/ranking", "/lists", "/feed"):
        resp = requests.get(BASE + path, timeout=10)
        check(f"GET {path}", resp.status_code == 200 and "新豆瓣" in resp.text)

    # 2. 健康检查
    resp = requests.get(BASE + "/api/health", timeout=10)
    check("GET /api/health", resp.json()["data"]["db"] is True)

    # 3. 作品列表与搜索
    resp = requests.get(BASE + "/api/works?page_size=3", timeout=10)
    body = resp.json()["data"]
    check("GET /api/works", body["total"] >= 84, f"total={body['total']}")
    first = body["items"][0]
    first_work_id = first["work_id"]
    check("列表含标签与评分", bool(first["tags"]) and "avg_rating" in first)

    resp = requests.get(BASE + f"/work/{first_work_id}", timeout=10)
    check(f"GET /work/{first_work_id}", resp.status_code == 200 and "新豆瓣" in resp.text)

    resp = requests.get(BASE + "/api/works?keyword=霸王", timeout=10)
    check("关键词搜索", resp.json()["data"]["total"] >= 1,
          f"hits={resp.json()['data']['total']}")

    resp = requests.get(BASE + "/api/works?tag=剧情&category=movie&sort=rating", timeout=10)
    check("标签+类别+排序", resp.status_code == 200, f"total={resp.json()['data']['total']}")

    # 4. 详情与统计
    resp = requests.get(BASE + f"/api/works/{first_work_id}", timeout=10)
    detail = resp.json()["data"]
    check("作品详情", detail["title"] and detail["rating_count"] >= 0)

    resp = requests.get(BASE + f"/api/works/{first_work_id}/stats", timeout=10)
    stats = resp.json()["data"]
    check("评分统计", len(stats["distribution"]) == 5 and stats["consistent"] is True,
          f"avg={stats['avg_rating']} count={stats['rating_count']}")

    resp = requests.get(BASE + "/api/stats/ranking?limit=3", timeout=10)
    check("高分榜", len(resp.json()["data"]) == 3)

    resp = requests.get(BASE + "/api/tags", timeout=10)
    check("标签列表", len(resp.json()["data"]) >= 20)

    # 5. 登录 + 鉴权
    resp = requests.post(BASE + "/api/auth/login",
                         json={"username": "demo", "password": "demo1234"}, timeout=10)
    check("演示账号登录", resp.status_code == 200, resp.json()["message"])
    token = resp.json()["data"]["token"]
    headers = {"Authorization": "Bearer " + token}

    resp = requests.get(BASE + "/api/auth/me", headers=headers, timeout=10)
    check("JWT 鉴权", resp.json()["data"]["username"] == "demo")

    resp = requests.get(BASE + "/api/auth/me", timeout=10)
    check("未登录被拦截", resp.status_code == 401)

    # 6. 写接口：选一部还没评分的作品，避免覆盖真实短评；验证后删除临时评价
    resp = requests.get(BASE + "/api/works?page_size=50&sort=hot", timeout=10)
    items = resp.json()["data"]["items"]
    target_item = next((w for w in items if w["rating_count"] == 0), None)
    if target_item is None:
        raise RuntimeError("没有找到未评分的作品，无法安全执行冒烟写接口")
    target = target_item["work_id"]
    resp = requests.post(BASE + "/api/reviews",
                         json={"work_id": target, "score": 4, "content": "冒烟测试短评"},
                         headers=headers, timeout=10)
    check("发表评分", resp.status_code == 201)
    review_id = resp.json()["data"]["review_id"] if resp.status_code == 201 else None

    resp = requests.get(BASE + f"/api/works/{target}/stats", timeout=10)
    check("评分后统计同步", resp.json()["data"]["rating_count"] >= 1,
          f"count={resp.json()['data']['rating_count']}")

    if review_id:
        requests.delete(BASE + f"/api/reviews/{review_id}", headers=headers, timeout=10)

    # 7. 片单与关注
    resp = requests.post(BASE + "/api/lists",
                         json={"name": f"冒烟片单-{target}", "description": "临时"},
                         headers=headers, timeout=10)
    list_ok = resp.status_code == 201
    list_id = resp.json()["data"]["list_id"] if list_ok else None
    check("创建片单", list_ok)

    if list_id:
        resp = requests.post(BASE + f"/api/lists/{list_id}/items",
                             json={"work_id": target, "recommend_text": "测试推荐"},
                             headers=headers, timeout=10)
        check("加入片单", resp.status_code == 200 and resp.json()["data"]["item_count"] == 1)
        resp = requests.delete(BASE + f"/api/lists/{list_id}", headers=headers, timeout=10)
        check("删除片单", resp.status_code == 200)

    resp = requests.get(BASE + "/api/users/feed", headers=headers, timeout=10)
    check("关注动态", resp.status_code == 200, f"items={len(resp.json()['data'])}")

    resp = requests.get(BASE + "/api/users/demo", headers=headers, timeout=10)
    check("个人主页统计", resp.json()["data"]["user_id"] > 0)

    print(f"\n结果：{ok_count} 项通过，{fail_count} 项失败")
    return 0 if fail_count == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
