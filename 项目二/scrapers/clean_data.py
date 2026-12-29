"""数据清洗脚本：把抓取到的原始记录整理成可直接入库的 works.json。

清洗规则：
1. 去掉标题与简介的首尾空白、全角括号统一为半角；
2. 缺失年份的记录丢弃（入库表对 year 有范围约束，且榜单需要年份）；
3. 按 (category, title, year) 去重；
4. 标签去重、去空、最多保留 4 个；简介超长截断到 200 字；
5. 评分从 10 分制换算成 5 分制提示值，供导入脚本生成示例评分。

用法：
    python scrapers/clean_data.py                     # 默认读 data/raw/works_raw.json
    python scrapers/clean_data.py --output data/works_clean.json
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "raw" / "works_raw.json"
DEFAULT_OUTPUT = ROOT / "data" / "works_clean.json"


def normalize_text(text: str | None) -> str:
    if not text:
        return ""
    text = text.replace("（", "(").replace("）", ")").replace("\u3000", " ")
    return re.sub(r"\s+", " ", text).strip()


def split_tags(raw: str | None) -> list[str]:
    if not raw:
        return []
    parts = re.split(r"[/、,，|]", raw)
    tags = []
    for part in parts:
        name = normalize_text(part)
        if name and name not in tags:
            tags.append(name)
    return tags[:4]


def clean_items(items: list[dict], category: str = "movie") -> list[dict]:
    seen = set()
    cleaned = []
    for index, item in enumerate(items, start=1):
        title = normalize_text(item.get("title"))
        year = item.get("year")
        if not title or not year:
            continue
        key = (category, title, int(year))
        if key in seen:
            continue
        seen.add(key)
        rating = item.get("rating")
        hint = None
        try:
            if rating:
                hint = round(float(rating) * 5 / 10, 1)
        except (TypeError, ValueError):
            hint = None
        cleaned.append(
            {
                "work_key": f"{category}_{index:03d}",
                "category": category,
                "title": title,
                "original_title": normalize_text(item.get("original_title")) or None,
                "year": int(year),
                "creator": normalize_text(item.get("creator")) or None,
                "country": normalize_text(item.get("country")) or None,
                "tags": split_tags(item.get("tags_text")),
                "summary": normalize_text(item.get("summary"))[:200],
                "douban_rating_hint": hint,
                "douban_url": item.get("douban_url"),
            }
        )
    return cleaned


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=str(DEFAULT_INPUT))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--category", default="movie", choices=["movie", "book"])
    args = parser.parse_args()

    src = Path(args.input)
    if not src.exists():
        raise SystemExit(f"输入文件不存在：{src}（先运行 douban_crawler.py）")

    payload = json.loads(src.read_text(encoding="utf-8"))
    items = payload.get("items", payload if isinstance(payload, list) else [])
    cleaned = clean_items(items, args.category)

    dst = Path(args.output)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(
        json.dumps({"works": cleaned}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"[clean] 原始 {len(items)} 条 -> 清洗后 {len(cleaned)} 条 -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
