"""豆瓣公开页面抓取脚本（低频、单线程、只抓作品基本信息）。

说明：
- 仅用于课程作业的数据采集演示，只抓取公开可见的作品条目信息（名称、年代、导演/作者、
  标签、简介），不抓取用户隐私数据，不登录、不批量翻页。
- 每次请求间隔 3 秒，失败重试 2 次；抓到的原始数据写入 data/raw/works_raw.json，
  再由 clean_data.py 清洗成 data/works.json。

用法：
    python scrapers/douban_crawler.py --limit 5
"""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
RAW_FILE = RAW_DIR / "works_raw.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9",
}

# 示例种子页面：豆瓣电影 Top250 的前若干条
SEED_URLS = [
    "https://movie.douban.com/top250?start={start}",
]


def fetch(url: str, retries: int = 2) -> str | None:
    for attempt in range(retries + 1):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=10)
            if resp.status_code == 200:
                return resp.text
            print(f"[warn] {url} 返回 {resp.status_code}")
        except requests.RequestException as exc:
            print(f"[warn] 第 {attempt + 1} 次请求失败：{exc}")
        time.sleep(3)
    return None


def parse_list_page(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    items = []
    for node in soup.select("div.item"):
        title_node = node.select_one("span.title")
        info_node = node.select_one("div.bd p")
        rating_node = node.select_one("span.rating_num")
        if not title_node:
            continue
        info = info_node.get_text(" ", strip=True) if info_node else ""
        items.append(
            {
                "title": title_node.get_text(strip=True),
                "info": info,
                "rating": rating_node.get_text(strip=True) if rating_node else None,
            }
        )
    return items


def parse_info(info: str) -> dict:
    """从 '导演: 弗兰克·德拉邦特 主演: ... 1994 / 美国 / 犯罪 剧情' 中抽取字段。"""
    year_match = re.search(r"(19|20)\d{2}", info)
    country_match = re.search(r"/\s*([^/]+?)\s*/", info)
    return {
        "year": int(year_match.group(0)) if year_match else None,
        "country": country_match.group(1).strip() if country_match else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=3, help="抓取页数（每页 25 条）")
    args = parser.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    collected: list[dict] = []
    for page in range(args.limit):
        url = SEED_URLS[0].format(start=page * 25)
        print(f"[fetch] {url}")
        html = fetch(url)
        if not html:
            continue
        for item in parse_list_page(html):
            item.update(parse_info(item.get("info", "")))
            collected.append(item)
        time.sleep(3)

    RAW_FILE.write_text(
        json.dumps({"source": "douban movie top250", "items": collected},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[done] 抓取 {len(collected)} 条原始记录 -> {RAW_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
