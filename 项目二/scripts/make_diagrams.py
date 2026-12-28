"""生成报告用插图：ER 图与系统架构图（matplotlib，输出 PNG）。

排版原则：图会以约 15cm 的宽度放进 A4 报告，因此画布按 9.4 英寸设计、字号按"放到纸上还剩 6~7pt"
反推（约等于画布字号的 0.63 倍），字段文字一律精简，保证缩印后仍可读。

用法：
    python scripts/make_diagrams.py
输出：
    docs/figures/er_diagram.png
    docs/figures/architecture.png
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "docs" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun"]
plt.rcParams["axes.unicode_minus"] = False

GREEN = "#1f7a4d"
GREEN_FILL = "#eef6f1"
ORANGE = "#b86a1a"
ORANGE_FILL = "#fbeee1"
BLUE = "#2b5c8a"
BLUE_FILL = "#e9f0f8"
GREY = "#4d565e"


class Box:
    """实体卡片：标题栏 + 字段列表。"""

    WIDTH = 21.0
    HEADER = 3.4
    LINE = 2.35
    PAD = 1.2

    def __init__(self, ax, x, top, title, fields, color, fill):
        self.ax = ax
        self.x = x
        self.top = top
        self.w = self.WIDTH
        self.h = self.HEADER + len(fields) * self.LINE + self.PAD
        self.y = top - self.h
        self.color = color

        body = FancyBboxPatch(
            (self.x, self.y), self.w, self.h,
            boxstyle="round,pad=0,rounding_size=0.7",
            linewidth=1.4, edgecolor=color, facecolor="white", zorder=3,
        )
        ax.add_patch(body)
        header = mpatches.Rectangle(
            (self.x, top - self.HEADER), self.w, self.HEADER,
            facecolor=fill, edgecolor=color, linewidth=1.4, zorder=4,
        )
        ax.add_patch(header)
        ax.text(self.x + self.w / 2, top - self.HEADER / 2, title, ha="center",
                va="center", fontsize=11.5, fontweight="bold", color=color, zorder=5)
        for i, field in enumerate(fields):
            ax.text(self.x + 0.9, top - self.HEADER - 1.5 - i * self.LINE, field,
                    ha="left", va="center", fontsize=9.6, color="#333b42", zorder=5)

    def pt(self, side, offset=0.5):
        if side == "top":
            return (self.x + self.w * offset, self.top)
        if side == "bottom":
            return (self.x + self.w * offset, self.y)
        if side == "left":
            return (self.x, self.y + self.h * offset)
        if side == "right":
            return (self.x + self.w, self.y + self.h * offset)
        raise ValueError(side)


def orth(ax, points, color=GREY, lw=1.3):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    ax.plot(xs, ys, color=color, linewidth=lw, solid_capstyle="round", zorder=2)
    head = FancyArrowPatch(points[-2], points[-1], arrowstyle="-|>", mutation_scale=11,
                           color=color, linewidth=lw, shrinkA=0, shrinkB=0, zorder=2.5)
    ax.add_patch(head)


def draw_er():
    fig, ax = plt.subplots(figsize=(9.4, 9.2))
    ax.set_xlim(0, 104)
    ax.set_ylim(8, 106)
    ax.axis("off")

    TOP1, TOP2, TOP3 = 92.0, 56.0, 37.0
    C1, C2, C3, C4 = 1.5, 27.0, 52.5, 78.0

    users = Box(ax, C1, TOP1, "users 用户",
                ["PK user_id", "username UNIQUE", "password_hash", "nickname"], GREEN, GREEN_FILL)
    works = Box(ax, C2, TOP1, "works 作品",
                ["PK work_id", "category", "title / year", "avg_rating 冗余"], ORANGE, ORANGE_FILL)
    reviews = Box(ax, C3, TOP1, "reviews 评分短评",
                  ["PK review_id", "FK user_id", "FK work_id", "UNIQUE(u, w)"], BLUE, BLUE_FILL)
    review_likes = Box(ax, C4, TOP1, "review_likes 点赞",
                       ["PK review_id", "PK user_id"], BLUE, BLUE_FILL)

    follows = Box(ax, C1, TOP2, "follows 关注",
                  ["PK follower_id", "PK followee_id", "CHECK 不能自关注"], GREEN, GREEN_FILL)
    work_marks = Box(ax, C2, TOP2, "work_marks 状态",
                     ["PK user_id", "PK work_id", "status 三态"], GREEN, GREEN_FILL)
    list_items = Box(ax, C3, TOP2, "list_items 条目",
                     ["PK list_id", "PK work_id", "recommend_text"], ORANGE, ORANGE_FILL)
    work_tags = Box(ax, C4, TOP2, "work_tags 关联",
                    ["PK work_id", "PK tag_id"], ORANGE, ORANGE_FILL)

    lists = Box(ax, C2, TOP3, "lists 片单",
                ["PK list_id", "FK owner_id", "name / is_public"], GREEN, GREEN_FILL)
    tags = Box(ax, C3, TOP3, "tags 标签",
               ["PK tag_id", "name UNIQUE"], BLUE, BLUE_FILL)

    # 连线：箭头由子表指向被引用的父表
    orth(ax, [users.pt("bottom", 0.5), follows.pt("top", 0.5)], GREEN)
    orth(ax, [users.pt("right", 0.8), (25.4, users.pt("right", 0.8)[1]),
              (25.4, work_marks.pt("left", 0.35)[1]), work_marks.pt("left", 0.35)], GREEN)
    orth(ax, [lists.pt("left", 0.4), (23.0, lists.pt("left", 0.4)[1]),
              (23.0, 72.0), (users.pt("bottom", 0.5)[0], 72.0), users.pt("bottom", 0.5)], GREEN)

    orth(ax, [reviews.pt("left", 0.32), works.pt("right", 0.55)], BLUE)
    orth(ax, [reviews.pt("top", 0.55), (reviews.pt("top", 0.55)[0], 100.5),
              (users.pt("top", 0.5)[0], 100.5), users.pt("top", 0.5)], BLUE)

    orth(ax, [review_likes.pt("left", 0.5), reviews.pt("right", 0.8)], BLUE)
    orth(ax, [review_likes.pt("top", 0.25), (review_likes.pt("top", 0.25)[0], 103.5),
              (users.pt("top", 0.85)[0], 103.5), users.pt("top", 0.85)], BLUE)

    orth(ax, [works.pt("bottom", 0.5), work_marks.pt("top", 0.6)], ORANGE)
    orth(ax, [list_items.pt("top", 0.28), (list_items.pt("top", 0.28)[0], 65.0),
              (works.pt("bottom", 0.9)[0], 65.0), works.pt("bottom", 0.9)], ORANGE)
    orth(ax, [work_tags.pt("top", 0.5), (work_tags.pt("top", 0.5)[0], 63.0),
              (works.pt("bottom", 0.99)[0], 63.0), works.pt("bottom", 0.99)], ORANGE)

    orth(ax, [lists.pt("right", 0.3), (49.8, lists.pt("right", 0.3)[1]),
              (49.8, list_items.pt("left", 0.8)[1]), list_items.pt("left", 0.8)], ORANGE)
    orth(ax, [tags.pt("right", 0.55), (75.3, tags.pt("right", 0.55)[1]),
              (75.3, work_tags.pt("left", 0.6)[1]), work_tags.pt("left", 0.6)], BLUE)

    ax.text(52, 104.6, "新豆瓣系统 ER 图（10 张表 / 2 个视图）", ha="center", va="center",
            fontsize=14.5, fontweight="bold", color="#1b1b1b")
    ax.text(52, 20.5,
            "箭头由子表指向被引用的父表（父表 1 ─→ 子表 N）。绿色：账号与社交；"
            "橙色：作品与片单；蓝色：评分与标签。",
            ha="center", va="center", fontsize=9.2, color=GREY)
    ax.text(52, 16.0,
            "works 的 avg_rating / rating_count / review_count 与 reviews.like_count 为受控冗余字段，"
            "由触发器维护。",
            ha="center", va="center", fontsize=9.2, color=GREY)
    ax.text(52, 11.5,
            "完整字段与约束见 docs/数据库设计文档.md 与 schema.sql。",
            ha="center", va="center", fontsize=9.2, color=GREY)

    fig.tight_layout()
    out = FIG_DIR / "er_diagram.png"
    fig.savefig(out, dpi=260, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"[ok] {out}")


def draw_architecture():
    fig, ax = plt.subplots(figsize=(9.4, 6.0))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    layers = [
        ("前端页面层　app/templates · app/static",
         "列表 · 详情 · 登录注册 · 高分榜 · 片单 · 个人主页 · 动态（8 个页面）", "#e9f0f8", BLUE),
        ("路由层　app/routes",
         "auth · works · reviews · stats · lists · social · pages（36 个接口）", GREEN_FILL, GREEN),
        ("服务层　app/services",
         "Auth · Work · Review · Stats · List · Social · Tag（业务规则与 SQL）", ORANGE_FILL, ORANGE),
        ("数据访问层　app/db.py",
         "连接池 · 参数化 SQL · 事务上下文 · RealDictCursor", "#f2f2f2", GREY),
        ("PostgreSQL 14（唯一数据存储）",
         "10 表 · 2 视图 · 5 触发器 · 33 索引 · 主外键与约束", "#e6efe9", GREEN),
    ]

    y = 84
    for index, (title, detail, fill, color) in enumerate(layers):
        box = FancyBboxPatch((5, y), 90, 12, boxstyle="round,pad=0.2,rounding_size=0.9",
                             linewidth=1.4, edgecolor=color, facecolor=fill, zorder=3)
        ax.add_patch(box)
        ax.text(50, y + 8.1, title, ha="center", va="center", fontsize=12.5,
                fontweight="bold", color=color, zorder=4)
        ax.text(50, y + 3.5, detail, ha="center", va="center", fontsize=10.2,
                color="#3b444b", zorder=4)
        if index < len(layers) - 1:
            ax.annotate("", xy=(50, y - 1.2), xytext=(50, y + 12.2),
                        arrowprops=dict(arrowstyle="-|>", color=GREY, lw=1.6))
        y -= 15.6

    ax.add_patch(FancyBboxPatch((5, 3), 90, 12, boxstyle="round,pad=0.2,rounding_size=0.9",
                                linewidth=1.3, edgecolor="#8a5c2b", facecolor="#faf5ef",
                                linestyle="--", zorder=3))
    ax.text(50, 11.6, "数据准备链路（离线执行一次）", ha="center", va="center",
            fontsize=11.5, fontweight="bold", color="#8a5c2b", zorder=4)
    ax.text(50, 6.8,
            "douban_crawler.py 抓取 → clean_data.py 清洗 → data/works.json → import_data.py 导入",
            ha="center", va="center", fontsize=9.8, color="#3b444b", zorder=4)

    ax.text(50, 98.5, "新豆瓣系统总体架构", ha="center", va="center",
            fontsize=14.5, fontweight="bold", color="#1b1b1b")
    fig.tight_layout()
    out = FIG_DIR / "architecture.png"
    fig.savefig(out, dpi=260, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"[ok] {out}")


if __name__ == "__main__":
    draw_er()
    draw_architecture()
