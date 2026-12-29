"""低频抓取豆瓣图书公开短评页，保存原始 JSON（不保存用户名/头像/主页）。

说明：
- 只抓取 data/works.json 中图书的公开短评页；
- 单线程、每次请求间隔 3 秒，不登录、不批量翻页；
- 每个作品只取前 5 条带星级的短评，作为课程项目的少量示例数据；
- 原始文件写入 data/raw/douban_book_comments_raw.json，再由 clean_comments.py 清洗。

用法：
    python scrapers/douban_comments.py
    python scrapers/douban_comments.py --per-work 5 --sleep 3
"""

from __future__ import annotations

import argparse
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
WORKS_FILE = ROOT / "data" / "works.json"
RAW_DIR = ROOT / "data" / "raw"
RAW_FILE = RAW_DIR / "douban_book_comments_raw.json"

BASE_URL = "https://book.douban.com"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9",
}


def fetch(session: requests.Session, url: str, retries: int = 2) -> str | None:
    for attempt in range(retries + 1):
        try:
            resp = session.get(url, timeout=15)
            if resp.status_code == 200 and "sec.douban.com" not in resp.url:
                return resp.text
            print(f"[warn] {url} 返回 {resp.status_code} -> {resp.url}")
        except requests.RequestException as exc:
            print(f"[warn] 第 {attempt + 1} 次请求失败：{exc}")
        if attempt < retries:
            time.sleep(3)
    return None


def parse_rating(node) -> int | None:
    classes = node.get("class", []) if node else []
    match = re.search(r"allstar(\d{2})", " ".join(classes))
    if not match:
        return None
    value = int(match.group(1)) / 10
    score = int(round(value))
    return score if 1 <= score <= 5 else None


def parse_comment_page(html: str, work: dict, limit: int) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    page_url = work["douban_url"].rstrip("/") + "/comments/"
    items: list[dict] = []
    for li in soup.select("li.comment-item"):
        content_node = li.select_one("p.comment-content span.short")
        star_node = li.select_one("span.user-stars")
        if not content_node or not star_node:
            continue
        score = parse_rating(star_node)
        content = re.sub(r"\s+", " ", content_node.get_text(" ", strip=True)).strip()
        if not score or len(content) < 4:
            continue
        time_node = li.select_one("a.comment-time")
        vote_node = li.select_one("span.vote-count")
        vote_text = vote_node.get_text(strip=True) if vote_node else "0"
        useful = int(vote_text) if vote_text.isdigit() else 0
        items.append(
            {
                "work_key": work["work_key"],
                "title": work["title"],
                "category": work["category"],
                "comment_id": li.get("data-cid"),
                "score": score,
                "content": content,
                "commented_at": time_node.get_text(strip=True) if time_node else None,
                "useful_count": useful,
                "source_url": page_url,
            }
        )
        if len(items) >= limit:
            break
    return items


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--per-work", type=int, default=5, help="每个作品取的短评数")
    parser.add_argument("--sleep", type=float, default=3.0, help="每次请求后的间隔秒数")
    args = parser.parse_args()

    works = json.loads(WORKS_FILE.read_text(encoding="utf-8"))["works"]
    books = [w for w in works if w["category"] == "book" and w.get("douban_url")]
    if not books:
        raise SystemExit("data/works.json 中没有可抓取的图书 URL")

    session = requests.Session()
    session.headers.update(HEADERS)
    raw_items: list[dict] = []
    failed: list[dict] = []

    for index, work in enumerate(books, start=1):
        url = work["douban_url"].rstrip("/") + "/comments/"
        print(f"[fetch {index}/{len(books)}] {work['title']} {url}")
        html = fetch(session, url)
        if html:
            parsed = parse_comment_page(html, work, args.per_work)
            raw_items.extend(parsed)
            print(f"  -> {len(parsed)} 条带星级短评")
        else:
            failed.append({"work_key": work["work_key"], "title": work["title"]})
        if index < len(books):
            time.sleep(args.sleep)

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "source": "豆瓣图书公开短评页（低频抓取，未保存用户名/头像/主页）",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "per_work_limit": args.per_work,
        "items": raw_items,
        "failed": failed,
    }
    RAW_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[done] 原始短评 {len(raw_items)} 条 -> {RAW_FILE}，失败作品 {len(failed)} 个")
    return 0 if raw_items else 1


if __name__ == "__main__":
    raise SystemExit(main())
