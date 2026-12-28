"""统计仓库与数据库规模，供报告中的数字引用（避免人工数错）。"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import psycopg2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import Config  # noqa: E402


def db_stats() -> dict:
    conn = psycopg2.connect(**Config.as_db_kwargs())
    cur = conn.cursor()
    stats = {}

    def one(sql):
        cur.execute(sql)
        return cur.fetchone()[0]

    stats["tables"] = one(
        "SELECT COUNT(*) FROM information_schema.tables "
        "WHERE table_schema='public' AND table_type='BASE TABLE'"
    )
    stats["views"] = one(
        "SELECT COUNT(*) FROM information_schema.views WHERE table_schema='public'"
    )
    stats["columns"] = one(
        "SELECT COUNT(*) FROM information_schema.columns WHERE table_schema='public'"
    )
    stats["foreign_keys"] = one(
        "SELECT COUNT(*) FROM information_schema.table_constraints "
        "WHERE table_schema='public' AND constraint_type='FOREIGN KEY'"
    )
    stats["primary_keys"] = one(
        "SELECT COUNT(*) FROM information_schema.table_constraints "
        "WHERE table_schema='public' AND constraint_type='PRIMARY KEY'"
    )
    stats["unique_constraints"] = one(
        "SELECT COUNT(*) FROM information_schema.table_constraints "
        "WHERE table_schema='public' AND constraint_type='UNIQUE'"
    )
    stats["check_constraints"] = one(
        "SELECT COUNT(*) FROM information_schema.table_constraints "
        "WHERE table_schema='public' AND constraint_type='CHECK'"
    )
    stats["not_null_columns"] = one(
        "SELECT COUNT(*) FROM information_schema.columns "
        "WHERE table_schema='public' AND is_nullable='NO'"
    )
    stats["indexes"] = one("SELECT COUNT(*) FROM pg_indexes WHERE schemaname='public'")
    stats["non_pk_indexes"] = one(
        "SELECT COUNT(*) FROM pg_indexes WHERE schemaname='public' "
        "AND indexname NOT LIKE '%_pkey'"
    )
    stats["triggers"] = one(
        "SELECT COUNT(DISTINCT trigger_name) FROM information_schema.triggers "
        "WHERE trigger_schema='public'"
    )
    stats["functions"] = one(
        "SELECT COUNT(*) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
        "WHERE n.nspname='public'"
    )
    stats["extensions"] = [
        r[0] for r in (cur.execute("SELECT extname FROM pg_extension") or cur.fetchall())
    ]

    rows = {}
    for table in (
        "users", "works", "tags", "work_tags", "reviews",
        "review_likes", "work_marks", "lists", "list_items", "follows",
    ):
        rows[table] = one(f"SELECT COUNT(*) FROM {table}")
    stats["rows"] = rows

    cur.execute("SELECT indexname FROM pg_indexes WHERE schemaname='public' ORDER BY indexname")
    stats["index_names"] = [r[0] for r in cur.fetchall()]

    cur.close()
    conn.close()
    return stats


def code_stats() -> dict:
    groups = {
        "schema.sql": ["schema.sql"],
        "后端 app/": sorted(str(p.relative_to(ROOT)) for p in (ROOT / "app").rglob("*.py")),
        "前端 templates/static": sorted(
            str(p.relative_to(ROOT))
            for p in list((ROOT / "app" / "templates").rglob("*.html"))
            + list((ROOT / "app" / "static").rglob("*.js"))
            + list((ROOT / "app" / "static").rglob("*.css"))
        ),
        "scripts/": sorted(str(p.relative_to(ROOT)) for p in (ROOT / "scripts").rglob("*.py") if "tools" not in str(p)),
        "scrapers/": sorted(str(p.relative_to(ROOT)) for p in (ROOT / "scrapers").rglob("*.py")),
        "tests/": sorted(str(p.relative_to(ROOT)) for p in (ROOT / "tests").rglob("*.py")),
    }
    result = {}
    for name, files in groups.items():
        lines = 0
        count = 0
        for rel in files:
            path = ROOT / rel
            if path.exists():
                count += 1
                lines += len(path.read_text(encoding="utf-8").splitlines())
        result[name] = {"files": count, "lines": lines}
    return result


def test_counts() -> dict:
    out = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/", "--collect-only", "-q",
         "-p", "no:cacheprovider"],
        cwd=ROOT, capture_output=True, text=True,
    )
    counts = {}
    for line in out.stdout.splitlines():
        if "::" in line:
            file = line.split("::")[0]
            counts[file] = counts.get(file, 0) + 1
    counts["_total"] = sum(counts.values())
    return counts


def main() -> int:
    report = {
        "database": db_stats(),
        "code": code_stats(),
        "tests": test_counts(),
    }
    out = ROOT / "tools" / "stats.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
