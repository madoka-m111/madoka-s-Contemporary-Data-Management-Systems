"""前端脚本语法检查：对 app/static/*.js 与模板内联 <script> 执行 node --check。

项目没有构建链，前端错误只能在浏览器里暴露；用 node 解析一遍可以提前发现语法问题，
这也是报告"前端检查"一节的依据。
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_RE = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.S | re.I)
JINJA_RE = re.compile(r"\{\{.*?\}\}", re.S)


def strip_jinja(code: str) -> str:
    """模板内联脚本含 Jinja 占位符（{{ work_id }}），替换成同类型字面量后再做语法检查。"""

    def repl(match: re.Match) -> str:
        expr = match.group(0)
        if "tojson" in expr:
            return '""'
        return "0"

    return JINJA_RE.sub(repl, code)


def check_js(code: str, label: str) -> bool:
    # 临时文件放在项目内，避免系统临时目录的权限限制
    tmp = ROOT / "tools" / "frontend_check"
    tmp.mkdir(parents=True, exist_ok=True)
    path = tmp / "check.js"
    path.write_text(code, encoding="utf-8")
    result = subprocess.run(
        ["node", "--check", str(path)], capture_output=True, text=True
    )
    if result.returncode == 0:
        print(f"[PASS] {label}")
        return True
    print(f"[FAIL] {label}\n{result.stderr}")
    return False


def main() -> int:
    if not shutil.which("node"):
        print("未找到 node，跳过前端检查", file=sys.stderr)
        return 1

    failures = 0
    static_js = sorted((ROOT / "app" / "static").glob("*.js"))
    for js in static_js:
        failures += 0 if check_js(js.read_text(encoding="utf-8"), f"static/{js.name}") else 1

    templates = sorted((ROOT / "app" / "templates").glob("*.html"))
    total_inline = 0
    for tpl in templates:
        blocks = SCRIPT_RE.findall(tpl.read_text(encoding="utf-8"))
        for index, block in enumerate(blocks, start=1):
            if not block.strip():
                continue
            total_inline += 1
            failures += 0 if check_js(strip_jinja(block), f"templates/{tpl.name} 内联脚本 #{index}") else 1

    print(f"\n共检查 {len(static_js)} 个静态脚本、{total_inline} 段内联脚本，失败 {failures} 个")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
