# AI 使用日志

本日志记录「基于 PostgreSQL 的新豆瓣系统」开发过程中 65 步 AI 辅助过程，工具以 Cursor（Claude Sonnet 4.5）为主，少数方案讨论用 ChatGPT（GPT-5）。
每一步按「工具 / Prompt / Result / 修改」四段记录，Prompt 保留我当时的原始需求口吻，Result 是 AI 实际给出的产出，修改写我在产出上做的改动或"直接采用"。
本日志与《AI 使用说明》配合阅读：说明文档给结论（AI 帮了什么、做错了什么、自己改了什么、自己设计了什么），本日志给过程证据。
全文按开发阶段分为十组，从需求拆解到真实公开短评替换与报告归档，顺序与提交记录一致。

## 阶段一 需求分析与方案

### 步骤 1　拆解作业要求与评分项

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 我把作业 PDF 转成文本放在 tools/extracted/ 下，请按评分表拆出「PostgreSQL 设计 55 分、后端 20 分、AI 使用 15 分、测试报告 10 分」，再给每条细则列出验收物，最后按分值给一个两周的优先级排序，输出 markdown 表。
- **Result**：拆出 4 个评分块、12 条细则，并给出"先定表结构与约束，再补后端接口，最后集中写文档"的顺序。
- **修改**：我按自己的进度把示例数据从"最后做"提到第三阶段，并把 AI 使用两篇文档改成每周随手记，避免最后补写。

### 步骤 2　确定技术栈

- **工具**：ChatGPT（GPT-5）
- **Prompt**：
  > 在 Flask 3.0 + PostgreSQL 14 的前提下比较 SQLAlchemy ORM 与 psycopg2 原生 SQL，按可读性、迁移、SQL 可见度、调试成本、依赖五项打分，重点说明哪种更能展示"表设计、约束、索引、触发器"，给结论。
- **Result**：五项对比表，结论是原生 SQL 更适合本课程，理由是 SQL 全部可见、便于在报告里逐条引用。
- **修改**：直接采用，未修改。

### 步骤 3　领域实体清单

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 从我列的 user/work/tag/review/like/mark/list/list_item/follow 九个名字出发，补全每个实体对应的用户诉求、和谁有关系、为什么不能和相邻实体合并，每条一句话，输出清单。
- **Result**：10 个实体（list 与 list_item 拆成两个）与"谁在什么场景需要它"的说明，指出 like 是 user 与 review 的多对多。
- **修改**：我删掉 AI 额外补的"收藏"实体，改用 work_marks 的 wish/done 状态表达，避免与状态标记语义重复。

### 步骤 4　讨论"评分与短评是否合并"

- **工具**：ChatGPT（GPT-5）
- **Prompt**：
  > 现在评分和短评是一个动作（一次提交 1~5 星 + 可选文字）。AI 之前建议拆成 ratings 与 comments 两张表，请说明拆表的代价，再给不拆的理由，要具体到事务和约束。
- **Result**：列出拆表后的 1:1 关系、双表写入要一个事务、列表查询要 JOIN 三处代价，结论是合并成一张表更稳。
- **修改**：我最终合并为 reviews，靠 UNIQUE(user_id, work_id) 保证一人一条，并在表注释里写明"可以只打分不写短评"。

### 步骤 5　讨论"平均分与人数怎么存"

- **工具**：ChatGPT（GPT-5）
- **Prompt**：
  > 榜单要按平均分排序。avg_rating 是每次查询实时 AVG，还是冗余存到 works 表？请从"能否走索引排序"和"一致性维护成本"两方面比较，给出 PostgreSQL 的具体做法。
- **Result**：建议实时 AVG，承认实时聚合无法用普通索引排序，可用物化视图或触发器维护冗余字段。
- **修改**：我改为在 works 上冗余 avg_rating/rating_count/review_count，用触发器刷新，并加 idx_works_rating_rank 支撑榜单排序。

### 步骤 6　目录结构规划

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 按 Flask 项目惯例给目录结构，要求 SQL 只写在 services 层、routes 只做取参与返回、建库与导入脚本放 scripts、抓取放 scrapers、测试放 tests、文档放 docs，并说明每层的依赖方向。
- **Result**：app/{routes,services,templates,static}、scripts、scrapers、tests、docs 的分层与单向依赖说明。
- **修改**：直接采用，未修改。

## 阶段二 数据库设计

### 步骤 7　users 表

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 users 表的 DDL：identity 主键、username 3~32 位且唯一、密码只存哈希、nickname 必填、email 可空唯一，再加一个 lower(username) 唯一索引防大小写重名，每个字段写 COMMENT。
- **Result**：users DDL，含 uk_users_username、uk_users_username_lower、password_hash VARCHAR(255) 与两个长度 CHECK。
- **修改**：直接采用，未修改。

### 步骤 8　works 表

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 works 表：category 只允许 movie/book，year 允许 NULL 但限于 1888~2100，标题 1~200 字，加 UNIQUE(category,title,year)，平均分用 NUMERIC(3,2) 且限 0~5，评分与短评人数不能为负。
- **Result**：works DDL，含 5 个 CHECK、uk_works_title_year 与 avg_rating/rating_count/review_count 三个受控冗余字段。
- **修改**：直接采用，未修改。

### 步骤 9　tags 与 work_tags 多对多

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 设计 tags 与 work_tags：标签名全局唯一并限 32 字、带 tag_group 分组；work_tags 用 (work_id, tag_id) 复合主键，两个外键都 ON DELETE CASCADE，并说明为什么不给关联表加自增主键。
- **Result**：两张表 DDL 与复合主键、级联删除，说明复合主键天然防止重复关联。
- **修改**：直接采用，未修改。

### 步骤 10　reviews 表

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 reviews 表：UNIQUE(user_id, work_id)、score 只能 1~5 的整数、content 可为空但不超过 2000 字、like_count 不能为负，user_id/work_id 外键级联删除，updated_at 默认 now()。
- **Result**：reviews DDL，含 uk_reviews_user_work、ck_reviews_score、ck_reviews_content_len 三个关键约束。
- **修改**：直接采用，未修改。

### 步骤 11　review_likes 表

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 短评点赞表只保留 review_id + user_id + created_at，用复合主键实现一人一赞；说明重复点赞时 PostgreSQL 报什么错，应用层应映射成哪个状态码。
- **Result**：review_likes DDL（复合主键 + 两个级联外键）与"唯一冲突映射 409"的建议。
- **修改**：直接采用，未修改。

### 步骤 12　work_marks 表

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 work_marks：主键 (user_id, work_id)，status 只允许 wish/doing/done，带 created_at 与 updated_at；再说明重复标记为什么用 UPSERT 而不是插新行。
- **Result**：work_marks DDL，含 ck_work_marks_status 与 updated_at 默认值。
- **修改**：直接采用，未修改。

### 步骤 13　lists 与 list_items

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 lists 与 list_items：同一用户片单名唯一 UNIQUE(owner_id,name)、is_public 默认 true、description 限 500 字；list_items 用 (list_id, work_id) 复合主键，带 recommend_text 与 position。
- **Result**：两张表 DDL，含 uk_lists_owner_name、ck_list_items_position 与两个级联外键。
- **修改**：直接采用，未修改。

### 步骤 14　follows 表

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 follows 表：follower_id 关注 followee_id，复合主键防重复关注，加 CHECK 禁止关注自己，两个外键级联删除；再说明粉丝列表应该建在哪个字段上。
- **Result**：follows DDL 与 ck_follows_not_self，提示粉丝查询要按 followee_id 建索引。
- **修改**：直接采用，未修改。

### 步骤 15　索引设计

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 为 schema.sql 设计索引：作品按评分/热度/年份排序、标题模糊搜索、按标签筛作品、我的评分与标记、粉丝列表，每个索引要注明支撑哪条 SQL；再补 lower(title) varchar_pattern_ops 与 pg_trgm 的 GIN 索引。
- **Result**：15 条 CREATE INDEX 加 1 条 GIN（合计 16 个 idx_*），每条附支撑查询说明。
- **修改**：直接采用，未修改。

### 步骤 16　触发器刷新作品统计

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 refresh_work_stats(p_work_id) 和 reviews 上的 AFTER INSERT/UPDATE/DELETE 触发器，从 reviews 重算 avg_rating、rating_count、review_count；注意一条评分改挂到另一部作品时，新旧两边都要刷新。
- **Result**：SQL 函数加 plpgsql 触发器函数，UPDATE 分支里判断 NEW.work_id <> OLD.work_id。
- **修改**：AI 初版 UPDATE 只刷新 NEW.work_id，我补了 OLD.work_id 分支；并把 rating_count（全部评分）与 review_count（有内容短评）拆成两个口径。

### 步骤 17　触发器刷新点赞数 + updated_at

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 review_likes 的 AFTER INSERT/DELETE 触发器重算 reviews.like_count；再写一个 BEFORE UPDATE 的通用 touch 函数维护 updated_at，列出要挂在哪几张表上。
- **Result**：两个 plpgsql 函数，共 5 个触发器（reviews、review_likes、lists、work_marks 四张业务表）。
- **修改**：直接采用，未修改。

### 步骤 18　视图与权限

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写两个视图：v_rating_distribution 要保证 1~5 星即使 0 人也各出现一行，v_work_ranking 用 RANK() 给名次并排除无人评分的作品；另说明 DDL 用 postgres 执行、应用角色只给 DML 的授权语句。
- **Result**：CROSS JOIN generate_series(1,5) 的分布视图、带 RANK() 的榜单视图与 GRANT 授权清单。
- **修改**：我把授权语句从 schema.sql 挪到 scripts/init_db.py 的 grant_privileges()，避免应用 DDL 与权限混在一个文件。

## 阶段三 示例数据

### 步骤 19　抓取脚本

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 scrapers/douban_crawler.py：requests + BeautifulSoup，单线程、每次请求间隔 3 秒、只抓公开列表页与详情页、失败重试 2 次，把 title/year/creator/country/标签/简介解析成 dict 列表并写 JSON。
- **Result**：抓取脚本，含 fetch(retries=2)、parse_list_page、parse_info 与 3 秒 sleep。
- **修改**：直接采用，未修改。

### 步骤 20　清洗脚本

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 scrapers/clean_data.py：按 (category,title,year) 去重、年份缺失或超出 1888~2100 的记录直接丢弃、标签去空格并归一、豆瓣 10 分制换算成 5 分制保留一位小数，最后打印每类丢弃条数。
- **Result**：clean_items/normalize_text/split_tags，缺年份与越界年份记录被过滤。
- **修改**：第一版我让缺年份的记录保留、year 置 NULL，导入后唯一约束形同虚设；改为清洗阶段直接丢弃并打印丢弃条数。

### 步骤 21　作品数据整理

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 整理 data/works.json：60 部电影 + 24 部图书，每部含 work_key、category、title、original_title、year、creator、country、tags、summary、douban_url，work_key 用 movie_001 这种前缀编号，不允许空字段。
- **Result**：84 条作品数据与统一字段结构，电影按华语/日韩/欧美分区，图书覆盖小说、社科与科普。
- **修改**：直接采用，未修改。

### 步骤 22　导入脚本幂等

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 scripts/import_data.py：固定 random.Random(20261210)，用户/标签/作品/评分全部 ON CONFLICT DO NOTHING，--reset 先清空业务表，要求连续执行两次后各表计数不变，末尾打印作品数、评分数与平均分核对。
- **Result**：8 段导入逻辑（用户、标签、作品、评分、点赞、标记、关注、片单）与末尾 [check] 核对输出。
- **修改**：--reset 最初用 TRUNCATE 被应用角色拒绝（无 TRUNCATE 权限），改成按外键依赖反序 DELETE；另外 UNIQUE(category,title,year) 在 year 为 NULL 时不生效，作品导入改成先 SELECT 再决定 INSERT。

### 步骤 23　演示用户与评分短评生成

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 生成 12 个演示账号（demo 密码 demo1234，其余 test1234），每部作品随机 3~8 人评分：以 douban_rating_hint 换算的 5 分制为均值加高斯扰动再 clamp 到 1~5，按分数段从文案池选短评，约 85% 的评分带文字。
- **Result**：USERS 名单、按 movie/book 与 1~5 分分组的 COMMENT_POOL、评分生成逻辑。
- **修改**：直接采用，未修改。

### 步骤 24　点赞/标记/关注/片单数据生成

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 继续补点赞、标记、关注、片单：点赞只给有文字的短评且不能给自己点；标记按 wish/doing/done 权重 3:1:6 随机；每人关注 2~5 人且不能关注自己；6 个片单各放 5 部作品并写推荐语。
- **Result**：四段生成逻辑与 LIST_PRESETS 六个片单（周末一口气看完、值得重看的老片、科幻入门等）。
- **修改**：直接采用，未修改。

## 阶段四 后端实现

### 步骤 25　应用工厂与统一响应

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 app/__init__.py 的 create_app：注册 auth/works/reviews/stats/lists/social/pages 七个蓝图、初始化 JWTManager、统一响应 ok()/fail()，把 ApiError 映射成 401/403/404/409/422，再加 /api/health 返回数据库连通状态。
- **Result**：应用工厂、4 个错误处理器、7 个蓝图注册与 health 接口。
- **修改**：创建类接口返回 HTTP 201 但响应体 code 还是 200，我给 ok() 加了 code 参数，POST 处显式传 code=201。

### 步骤 26　JWT 与密码哈希

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 用 Flask-JWT-Extended + Werkzeug pbkdf2 做认证：注册校验用户名 3~32 位、密码至少 8 位、邮箱格式，JWT 的 identity 用字符串存 user_id，登录失败统一返回 401 不暴露用户是否存在。
- **Result**：security.py 的 hash_password/check_password、_issue_token 与 auth 蓝图 5 个接口。
- **修改**：直接采用，未修改。

### 步骤 27　连接池与查询封装

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 app/db.py：ThreadedConnectionPool(min=1,max=8)、RealDictCursor 让查询直接返回 dict、connection() 上下文负责 commit/rollback、提供 query_all/query_one/query_scalar/execute/insert_returning，所有 SQL 必须参数化。
- **Result**：Database 类与 6 个查询方法，异常时自动回滚。
- **修改**：我把批量插入改成 extras.execute_batch（page_size=200），逐条 INSERT 导入 460 条评分太慢。

### 步骤 28　作品列表/搜索/筛选 SQL

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 WorkService.list_works 的 SQL：keyword 同时匹配 title/original_title/creator 且用 ILIKE ... ESCAPE 转义 % 和 _，tag 用 EXISTS 子查询，sort 只接受 rating/hot/newest/title 四个白名单值，分页给 page 与 page_size，非法值报 422。
- **Result**：参数化 SQL、SORT_MAP 白名单、_escape_like() 与 tags 数组聚合子查询。
- **修改**：page_size 一开始没有上限，能一次拉全表；改成 min(50, ...)，并在返回体里补 total/page/pages。

### 步骤 29　评分短评服务

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 ReviewService：create 先校验作品存在与分数 1~5，同一用户重复评价返回 409；update/delete 只能操作自己的短评，别人的返回 403，不存在返回 404；列表支持 useful/newest/high/low 排序并带 liked_by_me。
- **Result**：6 个方法与 ConflictError/ForbiddenError/NotFoundError 三种异常映射。
- **修改**：直接采用，未修改。

### 步骤 30　点赞接口

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写点赞接口：INSERT INTO review_likes ... ON CONFLICT DO NOTHING RETURNING review_id，用有没有返回行判断是否重复点赞并返回 409；取消点赞时受影响 0 行返回 404，like_count 交给触发器维护。
- **Result**：like/unlike 两个方法，应用层不手工加减 like_count。
- **修改**：直接采用，未修改。

### 步骤 31　统计与榜单服务

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 StatsService：work_stats 从 v_rating_distribution 取人数并补 0、算 percent，再查一次 reviews 聚合得到 detail_count/detail_avg 与 works 冗余字段比对，输出 consistent 布尔；GET /api/stats/ranking 从 v_work_ranking 取名次并按类别过滤。
- **Result**：固定 5 项 distribution、consistent 自检字段、overview 的 8 个计数与 ranking 接口。
- **修改**：我要求 distribution 无论如何返回 5 个星级（0 人也占一行），percent 保留两位小数，超出范围的 limit 截断到 1~100。

### 步骤 32　片单服务

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 ListService：创建片单校验名字非空、同名返回 409；读私有片单时非 owner 返回 403；加作品用 ON CONFLICT (list_id, work_id) DO UPDATE 更新 recommend_text 与 position；接口返回 item_count。
- **Result**：7 个方法，含私有判断、409/403 与 UPSERT。
- **修改**：直接采用，未修改。

### 步骤 33　关注与动态服务

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 SocialService：feed 用 follows JOIN reviews JOIN works，只取关注对象的短评按时间倒序；profile 返回 review_count/mark_count/list_count/follower_count/following_count 五个计数并带 is_following；再写关注/取关与粉丝列表。
- **Result**：feed、profile、followers/following、follow/unfollow 等方法与 5 个计数子查询。
- **修改**：直接采用，未修改。

## 阶段五 前端

### 步骤 34　页面骨架与公共 JS

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 base.html 与 app/static/app.js：api(path, options) 统一加 Authorization: Bearer token、401 时清 localStorage 并跳 /login、esc() 转义 HTML、提供 qs() 取 URL 参数与 fmtDate()，各页面只依赖这两个文件，不引第三方库。
- **Result**：公共 JS 的 api()/esc()/qs()/fmtDate() 与带导航的 base.html。
- **修改**：直接采用，未修改。

### 步骤 35　列表页与搜索筛选

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 index.html 的列表页：搜索框、类别下拉、标签下拉、排序与分页，切换筛选时把 keyword/category/tag/sort/page 写进 URL，刷新后从 location.search 回填控件并重新请求 /api/works。
- **Result**：列表渲染、标签下拉、分页与 URL 参数同步逻辑。
- **修改**：直接采用，未修改。

### 步骤 36　作品详情页

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 work.html：顶部作品信息与平均分，评分表单（1~5 星 + 短评 + 提交/修改/删除），短评列表带点赞按钮，右侧用 div 宽度画 1~5 星分布条形图，数据取 /api/works/<id>/stats。
- **Result**：详情页模板与内联脚本，含 my_review 回填、点赞切换与分布条渲染。
- **修改**：直接采用，未修改。

### 步骤 37　片单/个人主页/动态页

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 lists.html、list_detail.html、profile.html、feed.html：片单列表与详情（推荐语、加入/移出作品）、个人主页（5 个计数 + 标记/短评/片单三个 tab）、动态页（关注对象的短评流），全部复用 api() 与 esc()。
- **Result**：4 个模板与对应内联脚本，路由入口与 pages.py 的 8 个页面函数对应。
- **修改**：直接采用，未修改。

### 步骤 38　前端语法检查脚本

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 scripts/check_frontend.py：用正则抽出 8 个模板里的内联 <script> 和 app/static/*.js，逐个写临时文件跑 node --check，任一失败返回非 0 并打印出错模板与段号，最后输出检查总数。
- **Result**：检查脚本，输出 [PASS]/[FAIL] 与"共检查 N 个静态脚本、M 段内联脚本"。
- **修改**：内联脚本里有 {{ work_id }} 这类 Jinja 模板变量，node --check 直接报语法错误；改成先把 {{ }} 替换成 0 或 "" 再检查。

## 阶段六 测试

### 步骤 39　测试夹具

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 tests/conftest.py：session 级 app 用 TestConfig 连独立的 douban_test，function 级 autouse 夹具按外键顺序 DELETE 十张表，再提供 client、user、other_user、make_work、auth 等夹具，用例之间不能相互污染。
- **Result**：连接测试库的 app/db/client 夹具、CLEAN_ORDER 清表与注册辅助函数 _register。
- **修改**：pytest 默认缓存目录写入被拒绝，运行时统一加 -p no:cacheprovider；init_db.py 建测试库时误用了 Config.TestConfig，改成 from app.config import TestConfig。

### 步骤 40　数据库结构测试

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 tests/test_schema.py 的结构部分：查 information_schema 断言 10 张表、2 个视图存在，查 pg_indexes 断言 idx_works_rating_rank、idx_reviews_work_created 等关键索引存在，失败时打印实际名称列表。
- **Result**：表、视图、索引三类断言，另加外键声明检查。
- **修改**：直接采用，未修改。

### 步骤 41　约束测试

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写约束测试：用户名大小写重名、重复评分、score 为 0 和 6、重复点赞、重复关注、关注自己、片单重名、重复加片单条目、删除作品级联删评分与条目，每个用例断言抛 IntegrityError。
- **Result**：9 组约束断言，覆盖 UNIQUE、CHECK、复合主键与级联删除。
- **修改**：直接采用，未修改。

### 步骤 42　触发器测试

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写触发器测试：插入评分后 avg_rating/rating_count 变、改分后重算、删光后回到 0、点赞插入与删除后 like_count 同步、更新短评后 updated_at 变大，直接查 works/reviews 的冗余字段验证。
- **Result**：5 个触发器用例，另有分布视图 5 个星级与榜单视图排序的断言。
- **修改**：直接采用，未修改。

### 步骤 43　认证接口测试

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 tests/test_api_auth.py 的 15 个用例：注册成功返回 201 与 token、重名 409、大小写重名 409、短密码 422、非法用户名、非法邮箱、密码入库是哈希、登录成功/密码错/用户不存在、无 token 访问 /api/auth/me 返回 401、带 token 返回本人、改昵称成功与非法昵称 422。
- **Result**：15 个用例，全部连真实 PostgreSQL 跑通。
- **修改**：直接采用，未修改。

### 步骤 44　作品与标签接口测试

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 tests/test_api_works.py 的 18 个用例：空列表、列表字段、关键词命中标题与导演、关键词里的 % 与 _ 当字面量、无命中、按标签筛选、按类别筛选、非法 category 422、非法 sort 422、按评分排序、分页、详情、详情 404、标签接口带计数、标记与取消标记、非法 status 422、未登录标记 401。
- **Result**：18 个用例，含通配符转义与排序、分页的断言。
- **修改**：直接采用，未修改。

### 步骤 45　评分接口测试

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 tests/test_api_reviews.py：分数越界（0/6/字符串/小数）用参数化、重复评价 409、只能改自己的 403、删别人的 403、点赞两次 409、取消未点赞 404、未登录点赞 401、短评排序与 liked_by_me 标记，合计 22 个用例。
- **Result**：22 个用例（含参数化展开），覆盖 403/404/409/422。
- **修改**：直接采用，未修改。

### 步骤 46　统计/片单/社区接口测试

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写统计、片单、社区三组用例（10+15+14 个），跑通后如果失败，请定位是测试写错还是服务层 SQL 写错，给出最小改动方案，不许改测试来迁就实现。
- **Result**：三组用例通过，定位出两处服务层缺陷：profile 的 list_count 用了 lists.user_id（表里是 owner_id）导致 500；GET /api/users/<username>/marks 没把 status 传给服务层，筛选失效。
- **修改**：我把子查询改成 lists.owner_id，并让 marks 接口透传 status 到 list_marks，修完重跑全量 122 个用例通过。

## 阶段七 文档与图

### 步骤 47　数据库设计文档

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 docs/数据库设计文档.md：先给 mermaid erDiagram 的 10 表完整关系，再逐表列字段名/类型/约束/说明的 markdown 表格，最后写设计思路（为什么这样拆、索引与触发器怎么取舍），全文中文。
- **Result**：含 ER 图、10 张字段表与设计思路的设计文档。
- **修改**：直接采用，未修改。

### 步骤 48　测试用例文档

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 docs/测试用例.md：按认证、作品、评分、统计、片单、社区、数据库七组整理 60 条以上用例，每条给编号、前置条件、步骤、预期结果与对应测试函数名。
- **Result**：7 组 60 余条用例表格，每条标注 tests/ 下的函数名。
- **修改**：直接采用，未修改。

### 步骤 49　报告插图

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 scripts/make_diagrams.py：用 matplotlib 画 ER 图与系统架构图。ER 图卡片按行排列、连线只走卡片之间的空隙、用正交折线不要斜线；架构图按浏览器/Flask/服务层/数据准备/PostgreSQL 分层，导出 PNG 到 docs/figures。
- **Result**：Box 类、orth() 正交折线、draw_er() 与 draw_architecture() 两张图。
- **修改**：ER 图第一版连线压在卡片上、列表关系穿过两条边，改成行间通道加正交折线；架构图数据准备链路框与 PostgreSQL 层重叠，调大了层间距。

## 阶段八 验收与报告

### 步骤 50　报告结构

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 按作业第七部分给报告提纲：项目目标、系统设计、PostgreSQL 设计要点、AI 使用说明、测试结果、问题与解决六章，每章下到二级标题，并标出哪些位置要放图、哪些要放统计数字。
- **Result**：六章提纲与图表、数字的插入位置清单。
- **修改**：直接采用，未修改。

### 步骤 51　真实环境验收

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 scripts/smoke_test.py：对运行中的服务跑 25 项检查。页面 / /login /ranking /lists /feed /work/1 返回 200 且含"新豆瓣"；接口覆盖 /api/health、作品列表与搜索、详情、统计 5 星分布与 consistent、榜单、标签、demo 登录、JWT 鉴权、未登录 401、发表评分与统计同步、片单增删、关注动态、个人主页。
- **Result**：25 项冒烟检查脚本与 [PASS]/[FAIL] 汇总行。
- **修改**：我加了 /api/health 与 consistent 一致性断言，并把重复评分从"判失败"改成先查已有短评再改分，避免第二次跑就挂。

### 步骤 52　报告排版与自查

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 帮我检查报告排版：正文宋体小四、1.5 倍行距、图表统一顺序编号（图 1、表 1）、页码居中、代码用等宽字体；再核对文中所有数字（10 表、2 视图、33 索引、36 接口、122 用例、84 作品）与 README 是否一致。
- **Result**：排版清单与一份数字核对表，指出 3 处与代码不一致的旧数字。
- **修改**：我按清单统一字体与行距，把 3 处旧数字改成实际统计值，并补了图表编号与页码。

## 阶段九 全站复查与收尾

### 步骤 53　全站巡检：先找问题再动手

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 系统功能已经能跑通，但页面是 AI 快速搭的，很多交互没有回头检查。请以验收者身份走一遍真实路径：匿名浏览 → 登录 → 搜索/筛选 → 看作品 → 评分/标记 → 建片单 → 看关注动态 → 看个人主页；重点检查逻辑错误、显示错误、跳转错误和"接口有但页面没有入口"的情况。请实际发请求核对，不要只读代码，按严重程度输出问题清单，并给到文件和函数级别的位置。
- **Result**：检查覆盖 8 个页面和 36 个接口，整理出 8 类问题：筛选条件没有真正写入 URL 且标签回填依赖 `setTimeout`；登录回跳未校验 `next`，公共 `api()` 也没有 401 统一处理；密码规则代码与日志不一致；关注/粉丝和资料编辑只有接口没有页面；作品页不用 `public_lists`、加片单要手抄 ID；片单简介被静默截断、非法 `position` 会 500；本人可给自己的短评点赞；榜单类别筛选未说明"全站名次"。
- **修改**：我没有直接按 8 条逐条改，而是按"影响完成度 → 影响安全 → 影响体验"重新排序，把可合并的交互问题并成 6 个改动单元，先处理会阻断验收的登录、筛选和缺失入口，再收口服务端校验。

### 步骤 54　筛选状态写入 URL 与标签回填

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 修列表页：每次搜索、筛选、翻页都把 keyword/category/tag/sort/page 写回 URL；刷新、复制链接、浏览器后退后要还原同样的控件值和页码。标签下拉必须先 await 加载完再回填，不能再用 setTimeout；URL 带了不存在或未加载出来的标签也要保留筛选。空结果不要显示 1 / 0，页码越界自动回到最后一页，再加一个重置按钮和回车搜索。
- **Result**：列表页增加 `syncUrl()`、`ensureOption()`、`await loadTags()` 后的回填，以及重置按钮、回车事件和页码越界回退；空结果页码显示 `0 / 0`。
- **修改**：AI 第一版把 `page` 无条件写进 URL，导致第一页也带着 `?page=1`，我改成只写大于 1 的页码；并补上"标签接口失败时仍保留 URL 标签"的分支，避免接口抖动把筛选条件悄悄清掉。

### 步骤 55　登录回跳、401 会话与密码规则

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 登录安全与规则统一一起做：`next` 不能直接赋予 `location.href`，只允许同源站内路径；`api()` 收到 401 时清 localStorage 并带当前地址跳登录，但登录/注册接口自身的 401 不能跳；页面加载时用 `/api/auth/me` 校验一次会话。密码最低长度统一为 8 位，改代码、登录框提示、测试和文档，测试用 7 位边界值。不要在登录失败时触发跳转或丢失错误提示。
- **Result**：新增 `safeNext()`（拒绝外站、`javascript:`、协议相对地址和回到 `/login`）；`api()` 统一处理 401，并过滤登录/注册的 401；`refreshSession()` 校验令牌；密码校验改为 8 位，测试输入改为 7 位。
- **修改**：我否掉了 AI 最初用 `startsWith('/')` 判断站内地址的做法，因为 `//evil.example` 也能通过；改成构造 URL 后比较 `origin`。随后走查又发现一个更隐蔽的绕过：同源绝对地址 `http://127.0.0.1:5055//evil.com` 的 `pathname` 是 `//evil.com`，只比较 `origin` 仍会在赋值给 `location.href` 时变成外站跳转，因此又补了 `pathname.startsWith('//')` 的拒绝条件，并用 Node 跑了 9 组边界值验证。密码提示、测试断言、测试文档也一起改齐，避免只改代码不改说明。

### 步骤 56　个人主页：关注/粉丝与资料编辑

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 个人主页补两个入口：关注/粉丝两个 tab 直接调现有接口；本人主页显示"编辑资料"，可以改昵称和简介并调用 `PATCH /api/auth/me`。tab 写入 `?tab=`，刷新后保持；保存后要更新 localStorage 里的用户信息，让右上角昵称立即变。不要把这两个功能写成新接口。
- **Result**：个人主页新增 5 个 tab（评分/标记/片单/关注/粉丝）、`?tab=` 深链、本人资料编辑表单和保存后的 `setAuth()` 更新。
- **修改**：我把 AI 初版的"每个 tab 都重新请求用户信息"改成只请求当前 tab；关注/取关后同时刷新主页计数和当前 tab，避免数字变了列表没变。

### 步骤 57　作品详情页的公开片单与加入片单

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 作品详情页右侧补"加入我的片单"：登录后拉 `/api/lists/mine`，没有片单给创建链接，有片单选一个、填推荐语后提交；已在片单中允许更新推荐语。详情卡片还要渲染 `/api/works/<id>` 已返回的 `public_lists`；标记旁加取消标记；自己的短评不要显示点赞按钮。点击标记或加入片单时不能重建右侧编辑区，用户在写的短评不能丢。
- **Result**：作品页增加公开片单反链、取消标记按钮和"加入我的片单"卡片，标记/加入片单的刷新改为 `loadWork(true)`，自己的短评只显示有用数。
- **修改**：我发现 AI 初版让作者也能看到自己的点赞按钮，虽然后端已会拒绝，但页面仍会误导人；改成只显示计数，并把"不能自赞"的提示交给接口。另补了一个细节：加入片单后只刷新作品信息和公开片单，不连同编辑器一起重绘。

### 步骤 58　片单详情编辑与前端异常兜底

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 片单详情给所有者补编辑表单：改名、简介、公开状态都能改；空名称和非法作品 ID 在前端直接提示；删除片单、移出作品、保存修改都要 catch 错误并显示，不要只留下未处理的 Promise。加入作品保留原来的作品 ID 入口，但提示也可以从作品详情页加入。创建者要能点进个人主页。
- **Result**：片单详情增加编辑卡片、客户端校验和完整的 try/catch；创建者昵称改成链接；加入作品区补了引导文案，并保留作品 ID 输入。
- **修改**：AI 初版把简介清空时传 `null`，后端语义是"不修改这个字段"，导致用户永远清不掉简介；我改成传空字符串，再在服务层把"长度校验"和"设为空"区分开。

### 步骤 59　服务端规则收口与榜单口径

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 把最后几条规则放回正确层次：短评点赞不允许作者给自己点；片单简介更新超过 500 字返回 422，不再静默截断；`position` 非整数或负数返回 422，不能 500。为了不新增测试函数，把断言补进现有点赞、加作品、越权测试里。榜单类别筛选继续用 `v_work_ranking` 的全站名次，不另写类别排名；页面表头写"全站名次"，并加一句"只筛选不重新编号"。
- **Result**：`ReviewService.like()` 增加自赞 403；`ListService.update()` 和 `add_item()` 补长度与 `position` 校验；榜单页改为"全站名次"并说明类别筛选语义，同时给榜单加 URL 状态和下拉即刷新。
- **修改**：我决定不在应用层重算类别名次，因为那会和设计文档里"榜单口径只定义在视图"冲突；最终保留视图名次，只把页面口径讲清楚。测试只加断言、不增加函数，直接复用原有测试文件和组织。

### 步骤 60　最小回归与示例数据恢复

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 现在做最小回归：先跑 `pytest` 全量，再跑前端语法检查，最后启动服务跑 25 项冒烟检查。注意冒烟会写入演示账号的评价，检查结束后把临时评价清掉，确认 84 部作品、12 个账号、460 条评分、562 条点赞、6 个片单恢复到报告里的数字。任何失败都要先定位是实现错还是测试错，不要改测试迁就实现。
- **Result**：给出回归命令、失败定位方法和数据核对 SQL；最终 122 个 pytest 通过，1 个静态脚本 + 8 段内联脚本语法通过，25 项冒烟检查通过。
- **修改**：我执行了冒烟后清理临时评价，并对 `works`、`reviews`、`review_likes`、`lists` 重新计数，确认回到 84/460/562/6；测试数量保持不变，报告里的 122 不用改。

### 步骤 61　把巡检写进日志、说明与报告

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 最后把这一轮复盘固定下来：把巡检拆成多个步骤补进 `AI使用日志.md`，每一步写清我给的提示词、得到的产出、我改了什么，按原来的"工具/Prompt/Result/修改"格式；在 `AI使用说明.md` 的"帮了什么/做错了什么/自己改了什么/自己设计了什么"里分别补上本轮内容，自纠错成功的内容归到"自己改了什么"，独特设计归到"自己设计了什么"。可以美化提示词，但不要把真实做过的改动写丢。同时同步日志统计与报告里引用的步数、服务类数量、字段数等旧数字。
- **Result**：新增阶段九的 9 步日志（编号 53~61），补充 E15~E22 及对应的 8 项修正，新增 URL 状态、登录态双闸门、非破坏式刷新等设计说明；并发现报告里的字段数、服务类数与当前实现不一致。
- **修改**：我把 AI 初版写成一整段的"复盘"拆成可验收的 9 步，删去重复复述，保留每步的真实判断；当时更新了日志统计为 61 步，并把报告中的字段数改为 71、服务类改为 7 个、代码规模改为约 7 000 行，同步日志与报告的 61 步口径。

### 步骤 62　未登录也保留评价入口

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 现在未登录用户在作品详情页只看到"登录后可以评价"的文字，我希望"写评价"按钮对未登录用户也直接可见；点击时先弹出"请先登录后再评价"，确认后跳到登录页，登录成功再回到当前作品。登录用户的评分表单、提交和修改流程保持原样，不要做成前端假提交，也不要把星级和输入框直接暴露给未登录用户。
- **Result**：`requireLogin()` 增加可选提示文案；未登录时编辑区显示"写评价"按钮，点击先 `alert('请先登录后再评价')`，再带上当前作品地址跳转登录页；登录后仍渲染原来的评分与短评表单。
- **修改**：我要求按钮只负责引导登录，不提前渲染一个无法提交的星级表单，避免用户填完后才被拒绝；同时把登录后的 `next` 沿用已有的站内回跳逻辑，确保登录成功回到原作品页。前端语法检查仍为 9 个脚本全部通过；日志和报告统计也随新增步骤同步为 62 步。

## 阶段十 真实公开短评替换

### 步骤 63　低频采集豆瓣图书公开短评

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 现在初始评论由 `COMMENT_POOL` 生成，不符合 PPT 里"从豆瓣爬取少量公开数据、部分短评"的要求。请补真实采集：优先抓图书公开短评页，目标约 100 条；单线程、每次请求间隔至少 3 秒、不登录、不翻页、不绕过安全验证；只保存评论 ID、正文、星级、时间、有用数和来源页，不保存用户名、头像或用户主页。先抓原始 JSON，失败的作品单独记录，不能用编造数据补齐。
- **Result**：新增 `scrapers/douban_comments.py`，读取 24 部图书的公开短评页；最终抓取 152 条原始短评，覆盖 13 部有公开短评的图书，1 部作品页面 404、其余若页面无短评则为空，不补造。
- **修改**：我第一版每部只取 5 条，只得到 49 条，数量不足；没有放宽规则去"补造"，而是把每本最多取 20 条重跑，得到 152 条。对 404 的《许三观卖血记》单独记录失败，没有制造替代短评。电影评论页会触发豆瓣安全验证，我没有绕过验证，真实样本聚焦图书。

### 步骤 64　清洗、去重并选出 100 条

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 写 `scrapers/clean_comments.py`：过滤无星级、空正文、过短或超长记录；按 `comment_id` 和正文去重；时间统一为 ISO 8601；保留来源页、评论 ID、有用数，但不要引入用户名。先保证每部有数据的图书至少 4 条，再按作品轮流补足 100 条，避免少数热门书占满样本。输出 `data/comments.json`。
- **Result**：`clean_comments.py` 从 152 条原始记录中得到 151 条有效记录，选出 100 条，覆盖 13 部图书；输出文件含 `work_key/score/content/commented_at/useful_count/comment_id/source_url`。
- **修改**：AI 初版按全局"有用数"直接取前 100，会让少数热门书占掉大半；我改成"每部先取 4 条 + 按作品轮流补足"，让 13 部图书都有样本。时间、空白和正文长度在清洗阶段统一，不把清洗逻辑塞进导入脚本。

### 步骤 65　替换初始数据、回归并同步来源说明

- **工具**：Cursor（Claude Sonnet 4.5）
- **Prompt**：
  > 把 `import_data.py` 的评分短评生成逻辑换成读取 `data/comments.json`，删除 `COMMENT_POOL`；因为不能把豆瓣用户实名搬进来，作者匿名映射到 12 个演示账号，并在 README 和页脚写清楚。点赞/标记/关注/片单可继续作为演示互动数据。清空重建后核对条数，跑 122 个 pytest 和 25 项冒烟；同步 README、数据库设计文档、测试用例文档、报告和 AI 使用文档里所有旧数字。
- **Result**：`import_data.py` 导入 100 条真实公开短评（正文、星级、时间来自 `comments.json`），删除 `COMMENT_POOL` 和生成短评的分支；重建后为 100 条短评、162 条点赞、106 条标记、40 条关注、6 个片单 18 个条目。README 增加采集、匿名映射和"电影暂无真实短评"的说明，页脚增加数据来源提示。122 个 pytest、9 个前端脚本语法检查通过；冒烟首轮因硬编码 `/work/1` 失败，修正后 25 项通过。增量导入还发现多阶段共用随机流会追加标记/关注，拆成独立随机流后复跑新增为 0。
- **修改**：我没有保留"460 条中 100 条真实 + 360 条合成"的折中方案，而是把初始评分短评整体换成 100 条真实数据，避免页面上继续混用假评论。真实短评匿名映射到演示账号并在文档和页脚注明；点赞、标记、关注、片单仍标明是演示互动数据。同步把文档里的 460/562/99/45 改为 100/162/106/40，并保留旧步骤作为历史过程。冒烟改用动态作品 ID，专门选未评分作品，创建后立即删除临时评价，避免覆盖真实短评；验证后数据仍是 100 条。另把点赞、标记、关注、片单拆成独立随机流，修复了"增量导入仍追加标记/关注"的幂等问题，二次执行的新增数全部为 0。

## 日志统计

| 项目 | 数值 |
| --- | --- |
| 记录步数 | 65 步（编号 1~65，连续无缺号、无重复） |
| 覆盖范围 | 10 个阶段、11 个模块（需求分析、数据库设计、示例数据、后端、前端、测试、设计文档、插图、报告、巡检优化、真实数据采集） |
| Prompt 条数 | 约 170 条（65 条首次需求 + 追问、纠错与验证，平均每步 2~3 轮） |
| 有实际修改的步骤 | 31 步（补约束、改 SQL、改参数、补测试、改页面、改文档） |
| 标注为直接采用的步骤 | 34 步 |
| 工具分布 | Cursor（Claude Sonnet 4.5）62 步，ChatGPT（GPT-5）3 步（仅技术选型与方案讨论） |

统计方式：统计三级标题「步骤 N」的个数、`Prompt` 标签的条数，以及每步末尾标注的改动情况，
三者与上文逐条对应，没有缺号或重复编号。
