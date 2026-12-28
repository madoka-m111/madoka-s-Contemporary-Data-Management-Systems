"""把清洗后的示例数据（data/works.json）与演示用户/短评/点赞/关注/片单导入 PostgreSQL。

设计原则：
1. 幂等：重复执行不会产生重复的作者、作品、评分（唯一约束 + ON CONFLICT）。
2. 确定性：随机数使用固定种子，任何机器上导入结果一致，便于测试与报告核对。
3. 统计字段不手工写入，全部交给数据库触发器计算，保证与明细一致。

用法：
    python scripts/import_data.py            # 增量导入（已存在的数据跳过）
    python scripts/import_data.py --reset    # 先清空业务数据再导入
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

import psycopg2
from psycopg2 import extras

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import Config  # noqa: E402
from app.security import hash_password  # noqa: E402

WORKS_FILE = ROOT / "data" / "works.json"
RNG_SEED = 20261210
DEFAULT_PASSWORD = "test1234"

# 演示账号：username, nickname, bio
USERS = [
    ("demo", "影迷小马", "数据管理课代表，随手记录看过的电影。"),
    ("alice", "Alice", "欧美电影与科幻小说爱好者。"),
    ("bob", "老鲍", "只看经典，不看新片。"),
    ("carol", "Carol", "日本电影、推理小说。"),
    ("dave", "大伟", "每周一部电影，一年一本名著。"),
    ("erin", "小林", "纪录片与社科书重度读者。"),
    ("frank", "Frank", "类型片爱好者，港片迷。"),
    ("grace", "阿青", "文学专业，偏爱当代小说。"),
    ("heidi", "Heidi", "科幻、悬疑、黑色电影。"),
    ("ivan", "伊万", "欧洲艺术电影与哲学。"),
    ("judy", "Judy", "动画与儿童文学。"),
    ("ken", "老肯", "历史与传记。"),
]

COMMENT_POOL = {
    "movie": {
        5: [
            "看完很久说不出话，镜头和表演都太克制了。",
            "每隔几年重看一次，每次都能看到新的东西。",
            "剧本、摄影、配乐都在线，几乎挑不出毛病。",
            "把复杂的人性讲得很轻，但后劲很足。",
            "结尾那一段值得反复看，情绪铺得非常稳。",
            "这是我心里这一类型的天花板。",
        ],
        4: [
            "整体很好，个别段落稍显拖沓，但不影响观感。",
            "表演很有说服力，故事推进也干净。",
            "风格鲜明，喜欢的人会很喜欢。",
            "有一点小瑕疵，仍然值得一看。",
            "氛围营造得不错，节奏稍慢。",
        ],
        3: [
            "中规中矩，看完没太多记忆点。",
            "想法不错，执行一般。",
            "适合周末随便看看，不必太较真。",
            "有几场戏很好，整体偏平。",
        ],
        2: [
            "概念挺有意思，但讲故事的方式太散了。",
            "期待很高，实际观感一般。",
            "拖得有点久，中途好几次想快进。",
        ],
        1: [
            "不太能接受这个处理方式，看完比较失望。",
            "全程没找到代入点。",
        ],
    },
    "book": {
        5: [
            "读完之后很长一段时间都在想书里的人物。",
            "文字克制但有力量，值得慢慢读。",
            "结构很精巧，重读一次才发现前面埋的线。",
            "把一个大问题讲得清楚又不失温度。",
            "这几年读到最好的书之一。",
        ],
        4: [
            "内容扎实，个别章节略啰嗦。",
            "观点有启发，论证也算清楚。",
            "翻译不错，读起来很顺。",
            "适合入门，深度也够。",
        ],
        3: [
            "能读完，但没有想象中惊艳。",
            "材料很有趣，组织方式一般。",
            "当资料书翻翻可以。",
        ],
        2: [
            "篇幅太长，核心观点其实不多。",
            "叙述方式不太适应，读得比较吃力。",
        ],
        1: [
            "和预期差距较大，没能读完。",
        ],
    },
}

LIST_PRESETS = [
    ("周末一口气看完", "节奏紧凑、适合连看的片子。", "movie",
     ["肖申克的救赎", "盗梦空间", "让子弹飞", "无间道", "疯狂的石头"]),
    ("值得重看的老片", "隔几年再看会有新感受。", "movie",
     ["教父", "霸王别姬", "花样年华", "东京物语", "四百击"]),
    ("科幻入门", "从这些开始读/看不会太难。", "book",
     ["三体", "银河系漫游指南", "沙丘", "基地", "仿生人会梦见电子羊吗"]),
    ("文学课书单", "课程讨论用书，读完再聊。", "book",
     ["活着", "百年孤独", "围城", "局外人", "呼兰河传"]),
    ("港片记忆", "小时候在电视上反复看的那些。", "movie",
     ["无间道", "重庆森林", "英雄本色", "枪火", "甜蜜蜜"]),
    ("社科慢慢读", "需要一点耐心，但值得。", "book",
     ["乡土中国", "人类简史", "枪炮、病菌与钢铁", "娱乐至死", "规训与惩罚"]),
]

RECOMMEND_POOL = [
    "看完想立刻找人聊一聊。",
    "适合安静的时候一个人看。",
    "信息密度很高，建议做笔记。",
    "情绪价值拉满，慎入。",
    "结构漂亮，值得二刷。",
    "不完美，但很有诚意。",
]


def load_works() -> list[dict]:
    payload = json.loads(WORKS_FILE.read_text(encoding="utf-8"))
    works = payload["works"]
    if not works:
        raise SystemExit(f"{WORKS_FILE} 中没有作品数据")
    return works


def clamp(value: float, low: int = 1, high: int = 5) -> int:
    return int(max(low, min(high, round(value))))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="先清空业务表再导入")
    args = parser.parse_args()

    rng = random.Random(RNG_SEED)
    works = load_works()

    conn = psycopg2.connect(**Config.as_db_kwargs())
    conn.autocommit = False
    cur = conn.cursor()

    try:
        if args.reset:
            # 用 DELETE 而非 TRUNCATE：应用角色只有 DML 权限，没有 TRUNCATE 权限
            for table in (
                "review_likes", "list_items", "lists", "follows",
                "work_marks", "reviews", "work_tags", "tags", "works", "users",
            ):
                cur.execute(f"DELETE FROM {table}")
            print("[reset] 已清空业务表")

        # 1. 用户
        user_ids: dict[str, int] = {}
        for username, nickname, bio in USERS:
            password = "demo1234" if username == "demo" else DEFAULT_PASSWORD
            cur.execute(
                """
                INSERT INTO users (username, password_hash, nickname, bio)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (username) DO NOTHING
                RETURNING user_id
                """,
                (username, hash_password(password), nickname, bio),
            )
            row = cur.fetchone()
            if row is None:
                cur.execute("SELECT user_id FROM users WHERE username = %s", (username,))
                row = cur.fetchone()
            user_ids[username] = row[0]
        print(f"[users] {len(user_ids)} 个演示账号就绪（统一密码 {DEFAULT_PASSWORD}，demo 为 demo1234）")

        # 2. 标签
        tag_names = sorted({tag for work in works for tag in work.get("tags", [])})
        tag_ids: dict[str, int] = {}
        for name in tag_names:
            cur.execute(
                """
                INSERT INTO tags (name, tag_group) VALUES (%s, %s)
                ON CONFLICT (name) DO NOTHING RETURNING tag_id
                """,
                (name, "genre"),
            )
            row = cur.fetchone()
            if row is None:
                cur.execute("SELECT tag_id FROM tags WHERE name = %s", (name,))
                row = cur.fetchone()
            tag_ids[name] = row[0]
        print(f"[tags] {len(tag_ids)} 个标签")

        # 3. 作品
        work_ids: dict[str, int] = {}
        for item in works:
            cur.execute(
                """
                SELECT work_id FROM works
                 WHERE category = %s AND title = %s
                   AND year IS NOT DISTINCT FROM %s
                """,
                (item["category"], item["title"], item.get("year")),
            )
            row = cur.fetchone()
            if row:
                work_ids[item["work_key"]] = row[0]
                continue
            cur.execute(
                """
                INSERT INTO works (category, title, original_title, year, creator,
                                   country, summary, cover_url)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING work_id
                """,
                (
                    item["category"],
                    item["title"],
                    item.get("original_title"),
                    item.get("year"),
                    item.get("creator"),
                    item.get("country"),
                    item.get("summary"),
                    item.get("cover_url"),
                ),
            )
            work_id = cur.fetchone()[0]
            work_ids[item["work_key"]] = work_id
            for tag in dict.fromkeys(item.get("tags", [])):
                cur.execute(
                    """
                    INSERT INTO work_tags (work_id, tag_id) VALUES (%s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    (work_id, tag_ids[tag]),
                )
        print(f"[works] {len(work_ids)} 部作品（{sum(1 for w in works if w['category'] == 'movie')} 电影 / "
              f"{sum(1 for w in works if w['category'] == 'book')} 图书）")

        # 4. 评分与短评
        usernames = list(user_ids)
        review_rows: list[tuple[int, int]] = []  # (review_id, 是否有内容)
        for index, item in enumerate(works):
            work_id = work_ids[item["work_key"]]
            hint = float(item.get("douban_rating_hint") or 8.0) * 5 / 10
            k = rng.randint(3, min(8, len(usernames)))
            chosen = rng.sample(usernames, k)
            if index % 7 == 0 and "demo" not in chosen:
                chosen[0] = "demo"
            for username in chosen:
                user_id = user_ids[username]
                score = clamp(hint + rng.gauss(0, 0.8))
                has_content = rng.random() < 0.85
                content = None
                if has_content:
                    pool = COMMENT_POOL[item["category"]].get(score) or COMMENT_POOL[item["category"]][3]
                    content = rng.choice(pool)
                cur.execute(
                    """
                    INSERT INTO reviews (user_id, work_id, score, content)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (user_id, work_id) DO NOTHING
                    RETURNING review_id
                    """,
                    (user_id, work_id, score, content),
                )
                row = cur.fetchone()
                if row:
                    review_rows.append((row[0], 1 if content else 0))
        print(f"[reviews] 新增 {len(review_rows)} 条评分/短评")

        # 5. 短评点赞
        like_count = 0
        for review_id, has_content in review_rows:
            if not has_content:
                continue
            likers = rng.sample(usernames, rng.choice([0, 0, 1, 1, 2, 3, 4]))
            for username in likers:
                cur.execute(
                    "SELECT user_id FROM reviews WHERE review_id = %s", (review_id,)
                )
                author_id = cur.fetchone()[0]
                if user_ids[username] == author_id:
                    continue
                cur.execute(
                    """
                    INSERT INTO review_likes (review_id, user_id) VALUES (%s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    (review_id, user_ids[username]),
                )
                if cur.rowcount:
                    like_count += 1
        print(f"[likes] {like_count} 条短评点赞")

        # 6. 状态标记
        mark_total = 0
        statuses = ["wish", "doing", "done"]
        for username in usernames:
            picks = rng.sample(works, rng.randint(4, 12))
            for item in picks:
                status = rng.choices(statuses, weights=[3, 1, 6])[0]
                cur.execute(
                    """
                    INSERT INTO work_marks (user_id, work_id, status)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (user_id, work_id) DO NOTHING
                    """,
                    (user_ids[username], work_ids[item["work_key"]], status),
                )
                if cur.rowcount:
                    mark_total += 1
        print(f"[marks] {mark_total} 条状态标记")

        # 7. 关注关系
        follow_total = 0
        for username in usernames:
            targets = rng.sample([u for u in usernames if u != username], rng.randint(2, 5))
            for target in targets:
                cur.execute(
                    """
                    INSERT INTO follows (follower_id, followee_id) VALUES (%s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    (user_ids[username], user_ids[target]),
                )
                if cur.rowcount:
                    follow_total += 1
        print(f"[follows] {follow_total} 条关注关系")

        # 8. 片单
        title_to_work = {w["title"]: work_ids[w["work_key"]] for w in works}
        list_total = 0
        item_total = 0
        for owner_index, (name, description, _cat, titles) in enumerate(LIST_PRESETS):
            owner = usernames[owner_index % len(usernames)]
            cur.execute(
                """
                INSERT INTO lists (owner_id, name, description, is_public)
                VALUES (%s, %s, %s, TRUE)
                ON CONFLICT (owner_id, name) DO NOTHING
                RETURNING list_id
                """,
                (user_ids[owner], name, description),
            )
            row = cur.fetchone()
            if row is None:
                continue
            list_id = row[0]
            list_total += 1
            position = 0
            for title in titles:
                work_id = title_to_work.get(title)
                if not work_id:
                    continue
                cur.execute(
                    """
                    INSERT INTO list_items (list_id, work_id, recommend_text, position)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    (list_id, work_id, rng.choice(RECOMMEND_POOL), position),
                )
                position += 1
                item_total += 1
        print(f"[lists] {list_total} 个片单，{item_total} 个条目")

        conn.commit()

        # 9. 数据核对
        cur.execute("SELECT COUNT(*) FROM works WHERE rating_count > 0")
        rated = cur.fetchone()[0]
        cur.execute("SELECT ROUND(AVG(avg_rating)::numeric, 2) FROM works WHERE rating_count > 0")
        avg = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM reviews")
        reviews_total = cur.fetchone()[0]
        print(
            f"\n[check] {rated} 部作品已有评分，平均分均值 {avg}，评分总数 {reviews_total}"
        )
        print("[done] 导入完成")
        return 0
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
