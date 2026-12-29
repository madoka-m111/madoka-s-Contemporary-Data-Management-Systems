# 新豆瓣 · 基于 PostgreSQL 的影音书评分与社区系统

课程项目「当代数据管理系统 · 大作业二」的实现仓库。系统以豆瓣为原型做简化，核心目标是练习
**关系型数据库设计**：合理拆表、用主外键表达一对多/多对多、用约束保证数据合法性、用索引支撑查询、
用触发器保证统计字段与明细一致。

- 后端：Python 3.13 + Flask 3.0 + psycopg2（原生 SQL，不使用 ORM）
- 数据库：PostgreSQL 14（**唯一数据存储**，无 MySQL / SQLite / MongoDB）
- 前端：原生 HTML/CSS/JavaScript（极简页面，仅用于演示接口）
- 测试：pytest，连接真实 PostgreSQL 测试库

## 一、功能范围

| 模块 | 已实现能力 |
| --- | --- |
| 示例数据 | 84 部作品（60 电影 + 24 图书）、23 个标签、12 个演示账号、100 条真实豆瓣公开短评、162 条点赞、106 条状态标记、40 条关注、6 个片单 |
| 账号 | 注册、登录（JWT）、退出、查看/修改个人资料（昵称、简介）、个人记录（标记、短评、片单） |
| 作品浏览 | 列表、按名称/导演/作者关键词搜索、按标签筛选、按类别筛选、排序、分页、详情页；筛选状态写入 URL，刷新或分享链接可复现 |
| 评分评论 | 1~5 星评分 + 短评、修改、删除、按有用数/时间/评分排序、短评点赞与取消（不能给自己的短评点赞）；未登录也显示"写评价"入口，点击先提示登录再回到原作品；提交后局部刷新 |
| 统计榜单 | 平均分、评分人数、短评数、1~5 星分布、高分榜（含全站名次）、全站总览 |
| 社区互动 | 片单创建/改名/删除、加入作品并写推荐语、移出作品、私有片单、作品详情页直接加入片单、关注/取关、关注与粉丝列表、关注动态 |

## 二、目录结构

```
大作业二/
├─ schema.sql                 # 建表脚本：10 张表、2 个视图、触发器、索引
├─ data/
│  ├─ works.json              # 清洗后的作品基本信息（豆瓣公开页面整理）
│  ├─ comments.json           # 清洗后的 100 条真实公开短评（不含用户名）
│  └─ raw/
│     └─ douban_book_comments_raw.json  # 原始公开短评抓取结果
├─ scrapers/
│  ├─ douban_crawler.py       # 抓取作品基本信息（低频、仅公开页面）
│  ├─ douban_comments.py      # 抓取豆瓣图书公开短评（低频、不登录、不存用户名）
│  ├─ clean_comments.py       # 清洗真实短评、去重并选出 100 条
│  └─ clean_data.py           # 清洗作品数据：去重、字段规范化、标签归一
├─ scripts/
│  ├─ init_db.py              # 建角色/建库/执行 schema.sql/授权
│  └─ import_data.py          # 导入作品、真实短评与演示互动数据（幂等）
├─ app/
│  ├─ __init__.py             # 应用工厂、统一响应、错误处理、JWT
│  ├─ config.py               # 配置（.env）
│  ├─ db.py                   # 连接池与查询辅助
│  ├─ security.py             # 密码哈希、JWT 身份读取、字段校验
│  ├─ errors.py               # ApiError 与统一响应体
│  ├─ deps.py                 # 服务装配
│  ├─ services/               # 业务逻辑（SQL 写在这一层）
│  ├─ routes/                 # 蓝图：auth / works / reviews / stats / lists / social / pages
│  ├─ templates/              # 8 个演示页面
│  └─ static/                 # app.js、style.css
├─ tests/                     # 122 个自动化测试（约束 + API）
├─ docs/
│  ├─ 数据库设计文档.md
│  └─ 测试用例.md
├─ AI使用日志.md
├─ AI使用说明.md
└─ run.py                     # 本地启动
```

## 三、本地运行

### 1. 准备环境

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
```

需要本机已安装并启动 PostgreSQL 14，且知道管理员账号密码。

### 2. 配置连接信息

```bash
copy .env.example .env
```

编辑 `.env`，至少要改这几项：

```ini
DB_USER=douban_app            # 应用角色（只读/写数据，不建表）
DB_PASSWORD=你设置的密码
DB_ADMIN_USER=postgres        # 初始化脚本用的管理员
DB_ADMIN_PASSWORD=你的管理员密码
JWT_SECRET=换成一串随机字符
```

### 3. 建库、建表、授权

```bash
python scripts/init_db.py
```

脚本会创建应用角色 `douban_app`、开发库 `douban_dev` 与测试库 `douban_test`，
执行 `schema.sql`，并把 DML 权限授予应用角色。**注意：`schema.sql` 会先 DROP 再 CREATE，
重复执行会清空数据。**

### 4. 导入示例数据

```bash
python scripts/import_data.py --reset
```

导入完成后会打印作品数、评分数与平均分核对结果。演示账号统一密码 `test1234`，
其中 `demo / demo1234` 为常用演示账号。

### 5. 启动服务

```bash
python run.py
```

浏览器打开 <http://127.0.0.1:5000/>，接口前缀为 `/api`。

### 6. 运行测试

```bash
python -m pytest tests/ -q
```

测试连接 `douban_test`，每个用例前清空业务表，因此可以反复执行。

## 四、核心接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/auth/register` | 注册，返回 JWT |
| POST | `/api/auth/login` | 登录 |
| GET | `/api/auth/me` | 当前用户 |
| GET | `/api/works` | 作品列表（keyword / category / tag / sort / page） |
| GET | `/api/works/<id>` | 作品详情（含标签、平均分、我的评分与标记） |
| GET | `/api/works/<id>/stats` | 平均分、评分人数、星级分布、明细一致性 |
| POST | `/api/reviews` | 发表评分与短评 |
| PATCH | `/api/reviews/<id>` | 修改自己的短评 |
| DELETE | `/api/reviews/<id>` | 删除自己的短评 |
| POST | `/api/reviews/<id>/like` | 短评点赞 |
| DELETE | `/api/reviews/<id>/like` | 取消点赞 |
| POST | `/api/works/<id>/mark` | 标记想看 / 在看 / 看过 |
| GET | `/api/stats/ranking` | 高分榜 |
| GET | `/api/stats/overview` | 全站总览 |
| POST | `/api/lists` | 创建片单 |
| POST | `/api/lists/<id>/items` | 向片单加入作品 |
| DELETE | `/api/lists/<id>/items/<work_id>` | 移出作品 |
| POST | `/api/users/<username>/follow` | 关注 |
| GET | `/api/users/feed` | 关注动态 |
| GET | `/api/users/<username>/followers` | 粉丝列表 |
| GET | `/api/users/<username>/following` | 关注列表 |

响应统一为 `{"code": 200, "message": "success", "data": ...}`；错误时 `code` 与 HTTP 状态码一致，
`message` 给出可读原因。

## 五、示例数据来源

### 作品基本信息

`data/works.json` 收录电影与图书的基本信息（名称、年代、导演/作者、国家地区、标签、简介），
字段来自豆瓣公开作品页面的可见信息，简介为自行组织的概括文字、不含原文摘录。
`scrapers/douban_crawler.py` 保留了作品基本信息的抓取脚本（单线程、请求间隔 3 秒、只抓公开页面、
不登录不翻页），用于说明字段如何对应。

### 真实公开短评

`data/comments.json` 收录 100 条从豆瓣图书公开短评页采集并清洗的短评：

- `scrapers/douban_comments.py` 对 24 部图书逐部抓取公开短评页，每个作品最多取 20 条，单线程、
  每次请求间隔 3 秒、不登录、不翻页；只保存评论 ID、正文、星级、时间、有用数和来源页，
  **不保存用户名、头像或用户主页**。
- 原始数据保存在 `data/raw/douban_book_comments_raw.json`。
- `scrapers/clean_comments.py` 过滤无星级/空正文，规范化时间与空白后，从 13 部有公开短评的图书中
  选出 100 条（每部优先取 4 条，再按作品轮流补足）。
- 为保护隐私，导入数据库时不使用豆瓣用户名，而是匿名映射到 12 个演示账号；因此这些短评的正文、
  星级、时间、有用数来自公开页面，所属账号是课程演示账号。
- 豆瓣电影评论页当前会触发安全验证，所以真实短评样本集中在图书；电影条目仍保留基本信息。
- 162 条点赞、106 条状态标记、40 条关注和 6 个片单是导入脚本用固定随机种子生成的演示互动数据，
  不是豆瓣真实互动。

复现真实短评导入时，依次执行：

```bash
python scrapers/douban_comments.py
python scrapers/clean_comments.py
python scripts/import_data.py --reset
```

仓库已提供 `data/comments.json` 与原始抓取文件，直接运行 `import_data.py --reset` 即可复现
100 条真实短评的初始数据集。

## 六、常见问题

1. **`python scripts/init_db.py` 报 `password authentication failed`**
   `.env` 中的 `DB_ADMIN_PASSWORD` 与本机 postgres 密码不一致，或 PostgreSQL 服务未启动。
2. **接口返回 500，日志显示 `permission denied for table xxx`**
   没有执行授权步骤，重新运行 `python scripts/init_db.py` 即可。
3. **`pytest` 报连接 `douban_test` 失败**
   测试库未创建，执行 `python scripts/init_db.py`（不要加 `--skip-test`）。
4. **页面打开空白、控制台提示 401**
   先用演示账号在 `/login` 登录，登录态保存在浏览器 localStorage。
5. **想重置所有数据**
   依次执行 `python scripts/init_db.py` 与 `python scripts/import_data.py --reset`。

## 七、提交物

- 代码：`app/`、`scripts/`、`scrapers/`、`tests/`、`run.py`
- 数据库：`schema.sql`、`data/works.json`、`data/comments.json`、`data/raw/`
- 文档：`README.md`、`docs/数据库设计文档.md`、`docs/测试用例.md`
- 报告：`2026_autumn_ECNU_PJ2_10245501449_马健原.pdf`
- AI 使用记录：`AI使用日志.md`、`AI使用说明.md`
