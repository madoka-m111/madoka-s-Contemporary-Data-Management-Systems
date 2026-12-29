"""生成《大作业二实验报告.docx》（精简版，约 10 页）。

结构：封面、摘要、八个章节，无附录。
第三项（PostgreSQL 设计）与第五项（AI 使用过程）为重点，其余章节只做概括。
数字来自 scripts/collect_stats.py 与真实执行结果。

用法：
    python scripts/build_report.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from report_kits import Report  # noqa: E402

FIG_DIR = ROOT / "docs" / "figures"
OUTPUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "大作业二实验报告.docx"
REPO_URL = "https://github.com/madoka-m111/ECNU-PostgreSQL-Douban"
DATE = "2026 年 12 月"


def cover(r: Report) -> None:
    for _ in range(3):
        r.para("", indent=False, space_after=8)
    r.subtitle("《当代数据管理系统》课程项目报告", size=13)
    r.title("基于 PostgreSQL 的「新豆瓣」系统开发", size=20, space_before=8, space_after=4)
    r.subtitle("——影音书评分与社区系统（大作业二）", size=12)

    r.table(
        ["项目", "内容"],
        [
            ["姓　　名", "马健原"],
            ["学　　号", "10245501449"],
            ["课程名称", "当代数据管理系统"],
            ["数据库", "PostgreSQL 14（唯一数据存储）"],
            ["技术栈", "Python 3.13 + Flask 3.0 + psycopg2 + 原生 HTML/JavaScript"],
            ["仓库地址", REPO_URL],
            ["完成日期", DATE],
        ],
        widths=[3.2, 10.6],
        font_size=10,
        first_col_bold=True,
        center_cols=(0,),
    )
    r.page_break()


def abstract(r: Report) -> None:
    r.h1("摘　要")
    r.para(
        "本项目实现了一个简化版的类「豆瓣」影音书评分与社区系统：从豆瓣公开页面采集作品数据，清洗后导入 "
        "PostgreSQL，支持注册登录、作品浏览与检索、1~5 星评分与短评、状态标记、星级分布与高分榜、片单管理、"
        "短评点赞、用户关注与关注动态，并提供 8 个演示页面。"
    )
    r.para(
        "工作重点在关系型数据库设计。系统拆成 10 张表，用 13 个外键、6 个唯一约束、15 个 CHECK、47 个非空列"
        "把业务规则下沉到数据库；用 17 个二级索引支撑检索与榜单；用受控冗余字段配合触发器保证统计一致；"
        "用两个视图固定星级分布与榜单口径。开发全程使用 AI 辅助，按「我提约束 → AI 出初稿 → 我执行验证 → "
        "记录修正」推进，共记录 65 步；验收阶段在真实 PostgreSQL 上跑通 122 个自动化测试、25 项冒烟检查，"
        "全部通过。"
    )
    r.para("关键词：PostgreSQL；数据库设计；约束与索引；触发器；Flask；AI 辅助编程", indent=False)


def section_overview(r: Report) -> None:
    r.h1("一、项目概述")

    r.h2("1.1 项目目标")
    r.para(
        "作业要求实现影音书评分与社区系统的本地原型，评分权重为「PostgreSQL 设计与文档 55 分、后端 20 分、"
        "AI 使用说明 15 分、测试与报告 10 分」。据此确定四条目标：拆出职责清晰的关系表并表达好一对多与多对多；"
        "用数据库约束而非仅靠后端判断来保证数据合法性；让平均分、人数、星级分布在任何写入路径下都一致；"
        "所有功能能一条命令启动、一条命令测试。"
    )

    r.h2("1.2 功能完成情况")
    r.para("作业「初始用户需求」的六个部分均已实现：")
    r.table(
        ["需求部分", "实现情况"],
        [
            ["一、示例数据", "84 部作品（60 电影 + 24 图书）、23 个标签清洗后入库；100 条真实公开短评来自豆瓣图书，互动数据由脚本生成"],
            ["二、用户账号", "注册、登录（JWT）、退出、资料修改、个人记录（评分 / 标记 / 片单）"],
            ["三、浏览检索", "关键词匹配标题与导演作者、标签与类别筛选、排序分页；详情页含平均分与全部短评"],
            ["四、评分评论", "1~5 星 + 短评增删改，一人一评；状态标记三态；短评点赞与取消"],
            ["五、统计榜单", "平均分、评分人数、1~5 星分布、高分榜（含名次）、全站总览"],
            ["六、社区互动", "片单增删改与推荐语、关注与粉丝列表、关注动态"],
        ],
        widths=[3.6, 12.0],
        font_size=8.0,
        center_cols=(0,),
        caption="功能需求与实现对应关系",
    )

    r.h2("1.3 技术选型与规模")
    r.para(
        "数据库用 PostgreSQL 14（窗口函数、视图、触发器、复合主键、CHECK 约束都能直接用到）；后端用 Flask 3.0 + "
        "psycopg2 原生 SQL，不引入 ORM，让表设计与索引的作用可被直接检验；认证用 Flask-JWT-Extended，前端为原生 "
        "HTML/JavaScript（作业不考察界面），测试用 pytest 连接真实 PostgreSQL（约束与触发器无法在 mock 上验证）。"
    )
    r.para(
        "系统规模：10 张表（71 个字段）、2 个视图、5 个触发器、33 个索引；后端 36 个接口（含健康检查）、8 个页面；"
        "代码约 7 300 行（含测试）；122 个自动化测试全部通过。示例数据 84 部作品、12 个账号、100 条真实公开短评、"
        "162 条点赞、106 条标记、40 条关注、6 个片单。"
    )


def section_design(r: Report) -> None:
    r.h1("二、系统设计")

    r.h2("2.1 总体架构")
    r.para(
        "系统采用「前端页面—路由层—服务层—数据访问层—数据库」的分层结构。分层的目的不是形式，"
        "而是让数据库相关的判断集中在一处：路由层只取参数、验身份、包响应；服务层写业务规则与全部 SQL；"
        "数据访问层管连接池与事务；约束、索引与统计同步交给 PostgreSQL。"
    )
    r.figure(FIG_DIR / "architecture.png", 10.4, "系统总体架构")

    r.h2("2.2 接口与安全")
    r.para(
        "36 个接口按领域分六组：认证 5 个（注册、登录、当前用户、改资料、退出）、作品与标签 6 个、评分与短评 6 个"
        "（含点赞）、统计 2 个（榜单、总览）、片单 7 个、社区 9 个（主页、记录、关注、粉丝、动态），另有 1 个健康检查。"
        "响应统一为 {code, message, data}，创建类接口的 code 与 HTTP 状态码一致（201），错误时返回对应的 4xx/5xx。"
    )
    r.code(
        """
{ "code": 200, "message": "success", "data": { } }
{ "code": 409, "message": "你已经评价过该作品，请修改原评价", "data": null }
        """
    )
    r.bullets([
        "密码只存 pbkdf2 哈希；写操作先取 JWT 用户，再在服务层校验归属（只能改删自己的短评与片单）。",
        "数据库再兜一层：一人一评、一人一赞、一人一关注由唯一约束与复合主键保证，绕过接口也无法重复操作。",
        "应用角色只有 DML 权限，DDL 由管理员执行；搜索参数全部参数化，排序字段走白名单。",
    ])


def section_database(r: Report) -> None:
    r.h1("三、PostgreSQL 数据库设计")

    r.h2("3.1 设计原则")
    r.numbered([
        "按领域拆表。账号、内容、行为、组织四类信息读写频率与生命周期不同，混在一张表里会导致改字段锁全表、"
        "统计扫全表。",
        "行为表用复合主键表达唯一性。「谁对什么做了什么」天然是唯一键，用主键而不是应用层查询来保证。",
        "业务规则下沉为约束。评分范围、状态枚举、年份范围、片单重名、不能关注自己，都由 CHECK / UNIQUE 表达。",
        "受控冗余 + 触发器。榜单需要按平均分排序，实时 AVG() 无法走索引，因此统计值存成冗余字段，但只允许触发器写。",
    ])

    r.h2("3.2 概念模型与实体关系")
    r.para(
        "十个实体分四组：账号（users）、内容（works、tags、work_tags）、行为（reviews、review_likes、"
        "work_marks、follows）、组织（lists、list_items）。箭头由子表指向被引用的父表。"
    )
    r.figure(FIG_DIR / "er_diagram.png", 12.0, "新豆瓣系统 ER 图")
    r.numbered([
        "users 对 reviews / work_marks / lists / follows 均为 1 : N；works 对 reviews / work_marks / "
        "list_items 均为 1 : N。",
        "works 与 tags 通过 work_tags 实现 N : M，关联表只有两个外键列并组成复合主键，既表达多对多，"
        "又防止同一作品重复挂同一标签。",
        "reviews 同时引用 users 与 works，叠加起来形成「一个用户对一部作品只有一条评价」，由 "
        "UNIQUE(user_id, work_id) 落实。",
        "review_likes 与 follows 都是「人 × 对象」的多对多：前者复合主键消灭重复点赞，后者复合主键防重复关注、"
        "外加 CHECK 防关注自己。",
        "lists 1 : N list_items、list_items N : 1 works；复合主键保证同一作品在一份片单里只出现一次，"
        "position 控制顺序、recommend_text 存推荐语。",
    ])

    r.h2("3.3 表结构")
    r.para("十张表的职责与规模如表 2，随后给出 reviews 表的字段级说明。")
    r.table(
        ["表名", "职责", "主键 / 唯一", "行数"],
        [
            ["users", "账号与资料", "user_id；username 唯一（忽略大小写）", "12"],
            ["works", "作品（电影 / 图书）", "work_id；(category, title, year) 唯一", "84"],
            ["tags", "标签字典", "tag_id；name 唯一", "23"],
            ["work_tags", "作品-标签多对多", "(work_id, tag_id)", "178"],
            ["reviews", "评分与短评", "review_id；(user_id, work_id) 唯一", "100"],
            ["review_likes", "短评点赞", "(review_id, user_id)", "162"],
            ["work_marks", "想看 / 在看 / 看过", "(user_id, work_id)", "106"],
            ["lists", "片单 / 书单", "list_id；(owner_id, name) 唯一", "6"],
            ["list_items", "片单条目", "(list_id, work_id)", "18"],
            ["follows", "关注关系", "(follower_id, followee_id)", "40"],
        ],
        widths=[2.6, 4.2, 6.6, 1.8],
        font_size=8.0,
        center_cols=(0, 3),
        caption="十张表的职责与规模",
    )

    r.para("works 表（作品主数据）：", indent=True, space_after=2)
    r.para(
        "字段包括 work_id、category（CHECK 只允许 movie/book）、title、original_title、year（CHECK 1888~2100 或 NULL）、"
        "creator、country、summary、cover_url，以及三个由触发器维护的统计字段 avg_rating（NUMERIC(3,2)，CHECK 0~5）、"
        "rating_count、review_count（均 CHECK ≥ 0）；另有 UNIQUE(category, title, year) 防止重复导入。"
    )

    r.para("reviews 表（评分与短评合并，本项目最关键的取舍）：", indent=True, space_after=2)
    r.table(
        ["字段", "类型", "约束", "说明"],
        [
            ["review_id", "BIGINT", "PK，IDENTITY", "评价主键"],
            ["user_id", "BIGINT", "NOT NULL，FK → users，级联删除", "评价人"],
            ["work_id", "BIGINT", "NOT NULL，FK → works，级联删除", "被评价作品"],
            ["score", "SMALLINT", "NOT NULL，CHECK 1~5", "星级"],
            ["content", "VARCHAR(2000)", "可空，≤ 2000 字", "短评，允许只打分"],
            ["like_count", "INTEGER", "NOT NULL 默认 0，CHECK ≥ 0", "有用数，触发器维护"],
        ],
        widths=[3.4, 3.2, 6.2, 4.4],
        font_size=8.0,
        caption="reviews 表字段",
    )
    r.para(
        "把「评分」与「短评」合并而不是拆成两张表，是这里最关键的决定：两者是一对一关系，拆开要多一张从表、"
        "并用事务保证同步；合并后一条 UNIQUE(user_id, work_id) 同时表达「不能重复打分」与「一条评价一条短评」，"
        "统计口径也只有一个来源。代价是「只打分不写短评」也占一行，因此用 review_count 的过滤条件把口径分开。"
    )

    r.h2("3.4 约束设计")
    r.para("约束是投入最多的地方，每一类都对应明确的业务问题：")
    r.table(
        ["类型", "数量", "典型约束", "解决的问题"],
        [
            ["PRIMARY KEY", "10", "review_likes(review_id,user_id)、follows(follower_id,followee_id)",
             "实体标识；复合主键同时表达行为唯一性"],
            ["FOREIGN KEY", "13", "reviews.user_id → users、list_items.work_id → works",
             "引用完整性；配合级联删除不留孤儿行"],
            ["UNIQUE", "6", "reviews(user_id,work_id)、lists(owner_id,name)、works(category,title,year)",
             "一人一评、片单不重名、作品不重复导入"],
            ["CHECK（取值）", "15", "score BETWEEN 1 AND 5、status IN ('wish','doing','done')",
             "任何写入路径都绕不过的范围与枚举校验"],
            ["CHECK（关系）", "—", "follows.follower_id <> followee_id", "跨列规则，应用层容易漏判"],
            ["NOT NULL", "47", "username、score、title 等", "必填语义显式化，避免统计口径歧义"],
        ],
        widths=[2.8, 1.4, 6.4, 5.0],
        font_size=8.0,
        center_cols=(0, 1),
        caption="约束设计与解决的问题",
    )
    r.para(
        "唯一性与范围校验「数据库必须做、应用层再补一层友好提示」。原因是应用层校验只覆盖经过接口的请求，"
        "脚本导入、手工维护、后续新增接口都可能绕过；代价是违反约束时抛 IntegrityError，需要在统一错误处理里"
        "翻译成 409。"
    )

    r.h2("3.5 索引设计")
    r.para("索引对着查询写，系统里反复出现的查询有四类：作品名搜索、按标签筛作品、榜单排序、按用户查个人记录。")
    r.table(
        ["索引", "字段", "支撑的查询"],
        [
            ["idx_works_title_lower_like / title_trgm", "lower(title)、GIN(title gin_trgm_ops)", "前缀搜索与 ILIKE 模糊检索"],
            ["idx_works_rating_rank", "works(avg_rating DESC, rating_count DESC)", "高分榜，避免额外排序"],
            ["idx_work_tags_tag", "work_tags(tag_id, work_id)", "按标签反查作品"],
            ["idx_reviews_work_created / user_created", "reviews(work_id, created_at DESC) 等", "详情页最新短评、个人记录"],
            ["idx_work_marks_user_status", "work_marks(user_id, status, updated_at DESC)", "按状态筛选标记"],
            ["idx_list_items_work、idx_follows_followee", "list_items(work_id)、follows(followee_id)", "作品被收录、粉丝列表"],
            ["uk_users_username_lower", "UNIQUE lower(username)", "登录名忽略大小写唯一 + 登录查询"],
        ],
        widths=[5.6, 6.2, 3.8],
        font_size=8.0,
        caption="主要索引与用途",
    )
    r.para(
        "pg_trgm 的 GIN 索引是可选项：schema.sql 里用 DO 块先检查扩展是否可用，角色没有权限则跳过并给出 NOTICE，"
        "模糊检索退化为顺序扫描。84 行数据下差别不大，但这个设计说明了「索引跟查询走、并允许在受限环境下降级」。"
    )

    r.h2("3.6 受控冗余与触发器")
    r.para(
        "作业要求「若使用冗余字段（平均分、评分人数、点赞数）必须保证同步一致」。本项目的做法是：这四个字段"
        "允许冗余，但只允许数据库写，应用层一律不写。reviews 上的行级触发器在增删改后重算该作品的统计："
    )
    r.code(
        """
CREATE OR REPLACE FUNCTION refresh_work_stats(p_work_id BIGINT)
RETURNS VOID LANGUAGE sql AS $$
    UPDATE works w
       SET avg_rating   = COALESCE((SELECT ROUND(AVG(r.score)::numeric, 2)
                                      FROM reviews r WHERE r.work_id = w.work_id), 0),
           rating_count = (SELECT COUNT(*) FROM reviews r WHERE r.work_id = w.work_id),
           review_count = (SELECT COUNT(*) FROM reviews r
                            WHERE r.work_id = w.work_id
                              AND r.content IS NOT NULL AND btrim(r.content) <> ''),
           updated_at   = now()
     WHERE w.work_id = p_work_id;
$$;

CREATE TRIGGER trg_reviews_after_change
    AFTER INSERT OR UPDATE OR DELETE ON reviews
    FOR EACH ROW EXECUTE FUNCTION trg_reviews_sync_work_stats();
        """
    )
    r.para(
        "触发函数里 UPDATE 分支要特别处理：一条评价被改到另一部作品时，必须同时刷新新旧两部作品，否则旧作品的"
        "统计会残留（这是开发中真实出现的缺陷）。点赞数同理，review_likes 的增删触发 trg_review_likes_sync_count() "
        "重算 reviews.like_count；reviews / lists / work_marks 的 updated_at 另有三个 BEFORE UPDATE 触发器维护。"
    )
    r.para(
        "好处是无论从接口、导入脚本还是 psql 改明细，统计都不会漏更新；代价是每次写入评价多一次聚合，"
        "高频写入时是瓶颈，可改为「轻量标记 + 定时重算」。"
    )

    r.h2("3.7 视图设计")
    r.para(
        "两个视图固定两个口径。v_rating_distribution 解决「0 人的星级不出现」：先与 generate_series(1,5) 做 "
        "CROSS JOIN 再 LEFT JOIN reviews，保证每部作品恒有 1~5 星五行，前端画分布图不会缺档。"
        "v_work_ranking 用窗口函数 RANK() 按平均分与人数排名，同分同名次。"
    )
    r.code(
        """
CREATE VIEW v_rating_distribution AS
SELECT w.work_id, w.title, s.score, COUNT(r.review_id) AS user_count
  FROM works w
  CROSS JOIN (SELECT generate_series(1, 5) AS score) s
  LEFT JOIN reviews r ON r.work_id = w.work_id AND r.score = s.score
 GROUP BY w.work_id, w.title, s.score;
        """
    )

    r.h2("3.8 为什么这样拆表")
    r.numbered([
        "账号与内容分开：users 的写操作是注册改资料，works 只有导入，两者没有事务耦合，合表只会让登录查询带上作品字段。",
        "内容与行为分开：works 描述「东西是什么」，reviews / work_marks 描述「人对东西做了什么」；行为表增长快、"
        "按用户与时间查，内容表增长慢、按名称与标签查，索引策略完全不同。",
        "标签用独立字典 + 关联表：若存成逗号分隔字符串，筛选只能 LIKE，既慢又无法建索引；独立成表才能按标签"
        "反查作品、统计标签下的作品数。",
        "片单与片单条目分开：条目有自己的推荐语与顺序，不能塞进片单的数组；关注关系单独成表，才能用两列外键"
        "加 CHECK 表达「不能关注自己」。",
    ])
    r.para(
        "一句话概括：每张表对应一个「有明确主键、有独立生命周期、有唯一读写模式」的概念；"
        "凡是两个概念的唯一性规则不同，就拆成两张表。"
    )


def section_data(r: Report) -> None:
    r.h1("四、示例数据采集与导入")
    r.para(
        "作品基本信息取自豆瓣电影与图书的公开作品页面，只取作品本身信息（标题、原文名、年代、导演作者、国家地区、"
        "标签、简介）。抓取脚本单线程、请求间隔 3 秒、只抓公开页面；清洗脚本去空白与全角括号、丢弃缺年份记录、"
        "按 (category, title, year) 去重、标签最多保留 4 个、10 分制评分换算成 5 分制提示值。仓库直接提供清洗后的 "
        "data/works.json，复现时不需要重新抓取。"
    )
    r.para(
        "初始短评的采集是本项目后期的重要返工。早期版本用 COMMENT_POOL 随机生成 460 条评分短评，虽然页面演示完整，"
        "但不符合作业“从豆瓣爬取少量公开数据、部分短评”的来源要求。最终删除了生成分支，改用两个脚本："
    )
    r.bullets([
        "scrapers/douban_comments.py：对 24 部图书逐部访问公开短评页，单线程、间隔 3 秒、不登录、不批量翻页；"
        "每部最多取 20 条，抓取 152 条原始短评（13 部图书有公开短评），1 部页面 404；不保存用户名、头像和主页；",
        "scrapers/clean_comments.py：过滤无星级、空正文和过短记录，按评论 ID 与正文去重，时间统一为 ISO 8601；"
        "每部先取 4 条，再按作品轮流补足，最终从 151 条有效记录中选出 100 条进入 data/comments.json。",
    ])
    r.para(
        "为保护隐私，数据库不保存豆瓣用户名，导入时把 100 条真实短评的正文、星级和时间匿名映射到 12 个演示账号；"
        "豆瓣电影评论页会触发安全验证，没有绕过验证，因此真实样本集中在图书。点赞、标记、关注和片单仍是"
        "固定随机种子生成的演示互动数据。"
    )
    r.para(
        "导入脚本重点保证幂等（先查后插 + ON CONFLICT DO NOTHING，重复执行不产生重复数据）。真实短评来自 "
        "data/comments.json；点赞/标记/关注/片单的随机种子固定为 20261210，因此任何机器导入都得到同样的 "
        "100 条短评、162 条点赞、106 条标记、40 条关注。统计字段不参与导入，只写明细、由触发器算。"
        "导入后核对：13 部图书有真实短评，整体评分均值 4.22，每部作品的 rating_count 与明细 COUNT(*) 一致。"
    )


def section_ai(r: Report) -> None:
    r.h1("五、AI 使用过程")
    r.para(
        "本章对应作业第五部分。完整过程记录在 AI使用日志.md（65 步，每步含工具、Prompt、Result、修改），"
        "总结记录在 AI使用说明.md，此处归纳结论。"
    )

    r.h2("5.1 使用方式")
    r.para(
        "AI 定位为「结对编程助手」而非替代设计者：我先定需求与约束（表怎么拆、约束放哪、接口长什么样），"
        "再让 AI 按约束生成初稿（建表语句、服务函数、页面骨架、测试清单），然后在真实 PostgreSQL 上执行、跑 pytest、"
        "启动服务走流程，发现问题时定位是约束、列名、参数还是状态码，做局部修正并补测试。65 步按阶段分布如下。"
    )
    r.table(
        ["阶段", "步数", "主要产出"],
        [
            ["一、需求分析与方案", "6", "评分项拆解、技术栈对比、实体清单、评分与短评是否合并、统计字段方案、目录结构"],
            ["二、数据库设计", "12", "十张表 DDL、索引、触发器、视图与权限设计"],
            ["三、示例数据", "6", "抓取与清洗脚本、84 部作品整理、幂等导入、演示账号与短评生成"],
            ["四、后端实现", "9", "应用工厂、JWT、连接池、作品与评分服务、统计、片单、社区"],
            ["五、前端", "5", "公共脚本、列表页、详情页、片单与个人主页、语法检查"],
            ["六、测试", "8", "夹具、结构与约束测试、触发器测试、四个接口测试文件、缺陷定位"],
            ["七、文档与图", "3", "数据库设计文档、测试用例文档、ER 图与架构图"],
            ["八、验收与报告", "3", "报告结构、25 项冒烟检查、排版与数字自查"],
            ["九、全站复查与收尾", "10", "页面巡检、筛选与会话修复、缺失入口补齐、未登录评价入口、规则收口、回归与文档同步"],
            ["十、真实公开短评替换", "3", "豆瓣图书短评低频采集、清洗选出 100 条、替换导入与文档同步"],
        ],
        widths=[3.6, 1.4, 10.6],
        font_size=8.0,
        center_cols=(0, 1),
        caption="65 步 AI 日志的阶段分布",
    )

    r.h2("5.2 AI 帮了什么")
    r.bullets([
        "样板代码一次成型：应用工厂、JWT 初始化、统一响应与错误映射、连接池封装。",
        "建表脚本初稿：十个实体、复合主键、命名规范（uk_/ck_/idx_/fk_）与注释，省下反复查 DDL 语法的时间。",
        "PostgreSQL 特有写法：触发器时机、CROSS JOIN generate_series 补齐 0 人星级、窗口函数 RANK()、pg_trgm 索引。",
        "七个服务类的 CRUD、分页边界、ILIKE 转义等重复代码，以及前端公共脚本与 8 个页面的骨架。",
        "测试用例清单（按「每个约束至少一条」列出重复打分、重复点赞、关注自己等场景）、报错排查方向与三份文档初稿。",
        "真实数据链路：豆瓣图书公开短评页的低频采集、清洗去重、匿名映射和导入脚本，最终补齐 100 条真实短评。",
    ])

    r.h2("5.3 AI 做错了什么")
    r.para("AI 的初稿并非一次正确。以下十处都在运行、测试或数据核对时暴露：")
    r.table(
        ["问题", "AI 初稿的做法", "后果"],
        [
            ["误用管理员语句", "导入脚本用 TRUNCATE ... RESTART IDENTITY", "应用角色无此权限，脚本第一步失败"],
            ["跨文件列名不一致", "统计片单数写成 WHERE user_id = ...", "lists 的列名是 owner_id，接口 500"],
            ["参数漏传", "路由层没把 status 传给服务层", "按状态筛选标记全部失效"],
            ["状态码不一致", "创建接口 HTTP 201，响应体 code 仍 200", "违反统一响应约定"],
            ["触发器分支不全", "UPDATE 时只刷新 NEW.work_id", "评价换作品后旧作品统计残留"],
            ["统计口径混淆", "rating_count 与 review_count 用同一条件", "只打分不写短评被算进短评数"],
            ["约束前提想当然", "假设 year 非空，用三元组唯一去重", "年份为 NULL 时约束失效，重复导入"],
            ["短评来源造假", "用 COMMENT_POOL 随机生成 460 条评分短评", "不符合 PPT 的公开数据采集要求，无法体现真实采集与清洗"],
            ["冒烟测试污染数据", "硬编码 /work/1；目标已有 demo 评价时直接 PATCH", "自增后 ID 失效使测试失败；还可能覆盖真实公开短评"],
            ["随机流互相依赖", "点赞/标记/关注/片单共用一个随机数生成器", "增量导入时短评无新增，后续抽样变化，重复执行仍追加标记和关注"],
        ],
        widths=[3.2, 7.0, 5.4],
        font_size=8.0,
        caption="AI 初稿的典型问题",
    )
    r.para(
        "共同点是：AI 很擅长生成「看起来完整」的代码，但对跨文件契约（列名、参数、状态码）与数据库运行期的"
        "权限、约束边界不敏感。后期还暴露出数据来源和测试隔离问题：短评可以用随机数凑到 460 条，冒烟测试也可能"
        "覆盖真实数据。凡是涉及「数据从哪来、谁能做、什么情况下不允许、字段叫什么」，初稿都需要人工复核。"
    )

    r.h2("5.4 自己改了什么")
    r.numbered([
        "把 TRUNCATE 改为按外键依赖顺序 DELETE，保留「应用角色不给 TRUNCATE」的最小权限设计。",
        "修正 lists.user_id → owner_id，并补测试断言 list_count，让同类错误下次直接暴露。",
        "补 status 参数透传与对应用例；统一响应的 ok() 增加 code 参数，三处创建接口改为 201。",
        "触发器 UPDATE 分支补 OLD.work_id 刷新；拆开 rating_count 与 review_count 口径。",
        "导入脚本改为「先按三元组查询、命中则复用」，清洗阶段丢弃缺年份记录。",
        "分页参数加上限（page_size ≤ 50、榜单 limit ≤ 100）；前端检查脚本先替换 Jinja 占位符再跑 node --check。",
        "重画两张图：ER 图改为行间通道 + 正交折线，架构图重排层间距，字号按缩印后可读反推。",
        "最终巡检后补上 URL 筛选状态、登录回跳白名单与 401 统一处理、关注/粉丝和资料编辑入口、"
        "作品加入片单与公开片单反链、片单编辑、自赞与参数校验、未登录也保留写评价入口，并把 122 个用例、"
        "9 个前端脚本和 25 项冒烟重新跑通。",
        "删除 COMMENT_POOL 和生成短评分支，改为抓取豆瓣图书公开短评 152 条、清洗选出 100 条（13 部图书），"
        "匿名映射到 12 个演示账号；初始评论与计数统一为 100 条短评、162 条点赞、106 条标记、40 条关注。",
        "冒烟测试改用动态作品 ID、只选未评分作品，并在验证后删除临时评价，避免重建后 ID 自增导致失败或覆盖真实短评。",
        "把点赞、标记、关注、片单拆成独立随机流，二次执行 import_data.py 各阶段新增数均为 0，恢复真正幂等。",
    ])

    r.h2("5.5 自己设计了什么")
    r.numbered([
        "十张表的边界：按账号 / 内容 / 行为 / 组织四类拆，行为表统一用复合主键表达「谁对什么做了什么」。",
        "评分与短评合并为 reviews，用一条 UNIQUE(user_id, work_id) 同时表达两个业务规则。",
        "受控冗余 + 触发器：四个冗余字段只允许数据库写，应用层一律不写，任何写入路径都安全。",
        "星级分布视图用 CROSS JOIN generate_series 补齐 0 人星级；榜单用窗口函数排名，口径只定义一次。",
        "约束矩阵：13 外键、6 唯一、15 CHECK、47 非空列，把业务规则尽量下沉到数据库。",
        "权限分离（DDL 与 DML 分离）、lower(username) 唯一索引、幂等且确定性的导入脚本。",
        "自检型统计接口：返回明细聚合值与 consistent 标志，把「冗余是否一致」变成可观察的输出。",
        "以 URL 作为筛选状态源；登录态由「回跳白名单 + 401 单点处理」两道闸门负责；标记/加片单只刷新"
        "数据块，不重建编辑区；榜单名次只保留视图这一套全站口径。",
        "真实数据采集采用「匿名 + 可追溯」：只保留评论 ID、正文、星级、时间、有用数和来源页，不存用户名；"
        "每部先取 4 条再轮流补足，避免少数热门书占满样本。",
    ])

    r.h2("5.6 反思")
    r.para(
        "几点体会：AI 最容易错的是跨文件一致性，而不是算法或语法，因此测试要断言列名、参数、状态码这类细节；"
        "提问质量决定初稿质量，「建三张表」与「建三张表且同一用户只能打分一次、分数 1~5、标题支持模糊搜索」"
        "得到的代码差距很大；设计的责任不能外包，拆几张表、哪些字段冗余、约束放在数据库还是应用层，"
        "这些都影响系统可维护性，AI 只能给选项。最终验收还要按真实路径走页面：接口返回 200 之后，"
        "筛选状态、过期会话、缺失入口和未提交输入被刷新掉，都仍然可能让用户觉得系统「没有做完」。"
        "数据来源同样不能用“生成得像”替代“真的采集”：数量可以靠随机数凑齐，但作业要的是公开数据的采集与清洗，"
        "被发现后只能回到原始页面重新抓取。"
    )


def section_tests(r: Report) -> None:
    r.h1("六、测试结果")
    r.para(
        "测试分两层：数据库层验证「约束、触发器、视图是否真的按设计工作」，接口层验证业务语义。"
        "测试连接真实 PostgreSQL 的 douban_test 库（不用 mock 或 SQLite），每个用例执行前清空业务表。"
        "环境为 Windows 11、Python 3.13.2、PostgreSQL 14.24、Flask 3.0.0、pytest 8.2.0。"
    )
    r.code(
        """
python -m pytest tests/ -q
122 passed in 122.26s
        """
    )
    r.table(
        ["测试文件", "用例数", "覆盖内容"],
        [
            ["tests/test_schema.py", "28", "表/视图/索引存在性、唯一与范围约束、级联删除、触发器、视图"],
            ["tests/test_api_auth.py", "15", "注册、重名（含大小写）、弱密码、登录、鉴权失效、资料修改"],
            ["tests/test_api_works.py", "18", "列表、搜索、通配符转义、标签与类别筛选、排序、分页、详情、标记"],
            ["tests/test_api_reviews.py", "22", "评分校验、重复评价、改删他人、排序、点赞与取消"],
            ["tests/test_api_stats.py", "10", "平均分与人数、星级分布、增删改后重算、榜单、总览"],
            ["tests/test_api_lists.py", "15", "建单、重名、加作品、改推荐语、移出、私有片单、越权"],
            ["tests/test_api_social.py", "14", "关注、关注自己、重复关注、粉丝与关注列表、动态、个人主页"],
        ],
        widths=[5.4, 1.8, 8.4],
        font_size=8.0,
        center_cols=(1,),
        caption="自动化测试分布（合计 122 个）",
    )
    r.bullets([
        "示例数据与查询：列表总数、关键词匹配标题与导演、标签筛选、类别筛选、分页边界。",
        "账号与评分：用户名重复（含大小写）、弱密码、错误密码、未带 token；score 越界、重复评价 409、改删他人 403。",
        "数据库约束：重复打分、非法分值、重复点赞、重复关注、关注自己、片单重名、条目重复、级联删除。",
        "统计与社区：增删改后的平均分与人数、星级分布含 0 人档、榜单名次、片单权限、点赞一人一次、动态聚合。",
    ])
    r.para(
        "另做了两层轻量检查：对 1 个静态脚本与 8 段页面内联脚本执行 node --check（先把 Jinja 占位符替换成同类型"
        "字面量），9 个脚本全部通过；启动真实服务后用 requests 跑 25 项冒烟检查，覆盖 6 个页面、登录鉴权、"
        "发表评分与统计同步、片单增删、关注动态，全部通过。"
    )
    r.para(
        "结论：122 个用例说明四类不变量成立——唯一性（一人一评/一赞/一关注、片单不重名）、取值范围、"
        "统计一致性（增删改后与明细一致）、权限边界（403/404/409/401）；测试也推动了 5.3 与 7.1 中的多处修正。"
        "局限是没有并发测试与端到端测试，前端只做了语法检查与手工验收。"
    )


def section_problems(r: Report) -> None:
    r.h1("七、遇到的问题与解决")
    r.para("开发中影响较大的问题按「现象—根因—解决」整理如下：")
    r.table(
        ["问题", "根因", "解决"],
        [
            ["导入脚本报 InsufficientPrivilege", "用了 TRUNCATE，应用角色只有 DML 权限", "改为按依赖顺序 DELETE"],
            ["个人主页 500", "统计片单数误用 lists.user_id", "改 owner_id，并补测试断言"],
            ["按状态筛选标记失效", "路由层没透传 status", "补参数透传与用例"],
            ["创建接口 code 与状态码不一致", "ok() 写死 200", "增加 code 参数，改 201"],
            ["换作品后旧作品统计不变", "触发器只刷新 NEW.work_id", "补 OLD.work_id 分支"],
            ["重复导入产生重复作品", "year 为 NULL 时唯一约束不生效", "先查后插 + 清洗丢缺年份记录"],
        ],
        widths=[4.6, 6.2, 4.8],
        font_size=8.0,
        caption="典型问题与解决",
    )


def section_summary(r: Report) -> None:
    r.h1("八、总结")
    r.para(
        "作业初始需求的六个部分全部实现：示例数据清洗入库、账号与鉴权、浏览检索、评分评论、统计榜单、社区互动；"
        "数据库按要求拆成 10 张表，用外键、唯一约束、CHECK 与非空约束保证合法性，用 17 个二级索引支撑检索与排序，"
        "用触发器保证统计一致；36 个接口与 8 个页面本地一条命令启动，122 个自动化测试全部通过。"
    )
    r.para(
        "最大的收获是理解了「约束是设计的一部分」：开始时我倾向于把校验都写在服务层，觉得提示更友好；"
        "做完后发现真正让系统可靠的是建表语句里的 UNIQUE、CHECK 与复合主键——它们不依赖任何代码路径，"
        "也不会因为新增接口而失效。触发器则体现了把一致性交给数据库的代价与收益：应用层变简单、任何写入路径都安全，"
        "但数据库里多了一层不显眼的逻辑，必须靠测试和文档把它固定下来。后续可改进的方向：统计改为「轻量标记 + "
        "定时重算」、搜索换全文检索、补并发与端到端测试。"
    )


def main() -> int:
    r = Report()
    r.header("《当代数据管理系统》课程项目 · 基于 PostgreSQL 的「新豆瓣」系统开发")
    r.footer_with_page()

    cover(r)
    abstract(r)
    section_overview(r)
    section_design(r)
    section_database(r)
    section_data(r)
    section_ai(r)
    section_tests(r)
    section_problems(r)
    section_summary(r)

    r.save(OUTPUT)
    print(f"[ok] 已生成 {OUTPUT}")
    print(f"[info] 图 {r.figure_no} 张，表 {r.table_no} 张")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
