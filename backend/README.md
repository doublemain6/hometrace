# HomeTrace · 后端骨架（组员 B 模块）

组员 B 负责的 **搜索 / 位置推测 / 搬家 / AI 用量记录** 四个模块的可运行后端骨架。
组长 A 负责的对象（家庭、成员、空间、物品、照片）以最小桩实现存在，待 A 正式实现后替换。

> ⚠️ 本骨架未在真实数据库上运行验证（写代码的机器没有 PostgreSQL）。按下面步骤在你自己电脑上跑通。

## 目录

```
hometrace/
├── docker-compose.yml        # 可选：以后部署到 Linux 服务器时用
├── DECISIONS.md              # 指向统一方案
├── docs/统一方案.md          # 团队的单一开发基准（发给 A 的那份）
└── backend/
    ├── requirements.txt
    ├── .env.example
    └── app/
        ├── main.py           # 入口
        ├── config.py         # 环境变量配置
        ├── deps.py           # 认证桩（A 换真实登录）
        ├── constants.py      # 演示用固定 ID
        ├── seed.py           # 演示数据
        ├── utils.py          # 位置路径拼接
        ├── models/           # core.py(A) + search_move.py(B)
        ├── schemas/          # Pydantic 请求/响应
        ├── services/         # ai / search / suggestion / move / usage / item_service
        └── routers/          # search / suggestions / moves / ai_usage
```

## 运行步骤（数据库已装好，用便携版 PostgreSQL）

**数据库**（已装好，位于 `D:\pgsql`，便携版免安装、无系统服务、不影响 eNSP）：
- 启动：双击 `db-start.bat`
- 停止：双击 `db-stop.bat`
- 连接信息：`localhost:5432`，用户 `postgres`，密码 `hometrace`，库 `hometrace`

**后端**：
1. 装 Python 依赖（只需第一次）：
   ```bash
   cd backend
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. 配置：`.env` 已生成好（指向本机 `postgres:hometrace`），一般不用改
3. 启动（首次启动自动建表 + 灌演示数据）：
   ```bash
   uvicorn app.main:app --reload
   ```
4. 打开接口文档：http://127.0.0.1:8000/docs

## 怎么调接口（都在 /docs 里点也行）

所有接口都要带请求头：`Authorization: Bearer dev-token-123`

演示数据（一个家庭「我的家」）：

| 空间 | 物品 |
| --- | --- |
| 书房 / 书桌 / 左侧抽屉 | 黑色转接头、胶带、剪刀、回形针 |
| 书房 / 书桌 | 充电器 |
| 客厅 / 电视柜 | 红色圆形盒子 |

可试的请求：

```bash
# 颜色+形状搜索
curl -X POST http://127.0.0.1:8000/api/v1/search \
  -H "Authorization: Bearer dev-token-123" -H "Content-Type: application/json" \
  -d '{"colors":["black"],"shape":"细长"}'

# 自然语言搜索（走向量检索）
curl -X POST http://127.0.0.1:8000/api/v1/search \
  -H "Authorization: Bearer dev-token-123" -H "Content-Type: application/json" \
  -d '{"q":"黑色细长的转接头"}'

# 位置推测
curl -X POST http://127.0.0.1:8000/api/v1/location-suggestions \
  -H "Authorization: Bearer dev-token-123" -H "Content-Type: application/json" \
  -d '{"q":"订书机"}'

# 创建搬家任务
curl -X POST http://127.0.0.1:8000/api/v1/moves \
  -H "Authorization: Bearer dev-token-123" -H "Content-Type: application/json" \
  -d '{"name":"搬到新家"}'
```

## 什么是真的、什么是桩（stub）

| 部分 | 状态 |
| --- | --- |
| 数据模型、接口契约、确定性检索（名称/颜色/形状/类别/标签过滤） | ✅ 真实 |
| 语义检索（embedding 存 JSON，Python 算余弦相似度） | ✅ 管道真实，但 embedding 是 mock 伪向量 |
| AI：结构化解析、解释生成、识图、搬家匹配 | ⚠️ mock，接真实模型只改 `services/ai.py` |
| 认证 | ⚠️ dev token 桩，A 换真实登录 |
| 物品/空间/家庭/照片 | ⚠️ A 的最小桩，待 A 正式实现 |
| 搬家幂等（idempotency_key）落表 | ❌ 尚未实现，第 2 周加 |
| 数据库迁移（Alembic） | ❌ 当前用 create_all 起步，第 2 周引入 |

## 可选：以后部署到服务器

`docker-compose.yml` 保留，等部署到 Linux 服务器时用 `docker compose up -d` 一键起数据库和对象存储。本地开发不需要它。
