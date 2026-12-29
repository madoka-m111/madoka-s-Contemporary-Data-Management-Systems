"""清洗豆瓣公开短评原始数据，生成 data/comments.json。

规则：
- 只保留带 1~5 星评分、正文非空且长度合理的短评；
- 规范化空白、去重，时间统一为 ISO 8601；
- 有短评的图书先各取 4 条"有用数"较高的短评，再轮流从各作品补足 100 条；
- 不保留用户名、头像或用户主页，避免把公开短评变成用户画像。

用法：
    python scrapers/clean_comments.py
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKS_FILE = ROOT / "data" / "works.json"
RAW_FILE = ROOT / "data" / "raw" / "douban_book_comments_raw.json"
OUT_FILE = ROOT / "data" / "comments.json"
TARGET = 100
BASE_PER_WORK = 4


def normalize_text(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def parse_time(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d %H:%M:%S").isoformat()
    except ValueError:
        return None


def main() -> int:
    works = json.loads(WORKS_FILE.read_text(encoding="utf-8"))["works"]
    work_order = {w["work_key"]: i for i, w in enumerate(works)}
    raw = json.loads(RAW_FILE.read_text(encoding="utf-8"))
    items = raw.get("items", [])

    cleaned: list[dict] = []
    seen_ids: set[tuple[str, str]] = set()
    seen_text: set[tuple[str, str]] = set()
    for item in items:
        work_key = item.get("work_key")
        content = normalize_text(item.get("content"))
        score = item.get("score")
        commented_at = parse_time(item.get("commented_at"))
        comment_id = str(item.get("comment_id") or "").strip()
        if work_key not in work_order or not commented_at:
            continue
        if not isinstance(score, int) or not 1 <= score <= 5:
            continue
        if not 4 <= len(content) <= 2000:
            continue
        if not re.search(r"[\u4e00-\u9fffA-Za-z0-9]", content):
            continue
        key_id = (work_key, comment_id)
        key_text = (work_key, content)
        if (comment_id and key_id in seen_ids) or key_text in seen_text:
            continue
        if comment_id:
            seen_ids.add(key_id)
        seen_text.add(key_text)
        cleaned.append(
            {
                "work_key": work_key,
                "score": score,
                "content": content,
                "commented_at": commented_at,
                "useful_count": int(item.get("useful_count") or 0),
                "source_url": item.get("source_url"),
                "comment_id": comment_id or None,
            }
        )

    groups: dict[str, list[dict]] = {w["work_key"]: [] for w in works}
    for item in cleaned:
        groups[item["work_key"]].append(item)
    for group in groups.values():
        group.sort(key=lambda x: (x["useful_count"], x["commented_at"]), reverse=True)

    selected: list[dict] = []
    used: dict[str, int] = {}
    for work in works:
        group = groups[work["work_key"]]
        take = min(BASE_PER_WORK, len(group))
        selected.extend(group[:take])
        used[work["work_key"]] = take

    # 第一轮先保证每个有数据的作品至少 4 条，之后按作品轮流补，避免少量热门书占满 100 条。
    while len(selected) < TARGET:
        added = False
        for work in works:
            group = groups[work["work_key"]]
            index = used[work["work_key"]]
            if index >= len(group):
                continue
            selected.append(group[index])
            used[work["work_key"]] = index + 1
            added = True
            if len(selected) >= TARGET:
                break
        if not added:
            break

    selected = selected[:TARGET]
    selected.sort(key=lambda x: (work_order[x["work_key"]], -x["useful_count"], x["commented_at"]))

    if len(selected) < TARGET:
        raise SystemExit(
            f"有效短评不足 {TARGET} 条（当前 {len(selected)} 条），请增加原始抓取量"
        )

    output = {
        "source": "豆瓣图书公开短评页（正文/星级/时间/有用数来自公开页面，未保存用户名）",
        "selection": f"每部图书优先取 {BASE_PER_WORK} 条热门短评，再按作品轮流补足 {TARGET} 条",
        "total": len(selected),
        "items": selected,
    }
    OUT_FILE.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")

    counts: dict[str, int] = {}
    for item in selected:
        counts[item["work_key"]] = counts.get(item["work_key"], 0) + 1
    print(f"[clean] {len(cleaned)} 条有效 -> 选出 {len(selected)} 条 -> {OUT_FILE}")
    print(f"[works] 覆盖 {len(counts)} 部图书：" + "，".join(f"{k}={v}" for k, v in counts.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
