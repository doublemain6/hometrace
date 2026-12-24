# HomeTrace · 后端开发

组员 B 负责的 **搜索 / 位置推测 / 搬家 / AI 用量记录** 四个模块的可运行后端骨架。
已补充空间树、物品管理、位置历史、真实账号，以及私有照片上传、真实裁剪、候选编辑/合并与确认入库。最新流程见 [A 端第三步](../docs/A端第三步.md)，登录见 [第二步](../docs/A端第二步.md)。视觉适配器默认关闭，B 的真实语义模型仍待接入。

> 开发期只需直装或便携 PostgreSQL，不需要 Docker、虚拟机平台或 pgvector。测试方法见 [A 端第一步](../docs/A端第一步.md#测试)。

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

**数据库**：先准备本机 PostgreSQL，并创建开发用数据库。`db-start.bat` / `db-stop.bat` 是 B 电脑 `D:\pgsql` 的示例；其他电脑应改为自己的路径，不代表仓库附带数据库。
- 本地已有数据库时直接使用，不需要重新初始化。
- 默认示例连接为 localhost:5432、用户 postgres、库 hometrace；用户名、密码、端口按实际填写。

**后端**：
1. 装 Python 依赖（只需第一次）：
   ```bash
   cd backend
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. 配置：将 `.env.example` 复制为本地 `.env`，设置实际 `DATABASE_URL`；`.env` 不提交到 Git。调试保留 `MOCK_AI=true`。
3. 启动（首次启动自动建表 + 灌演示数据）：
   ```bash
   uvicorn app.main:app --reload
   ```
4. 打开接口文档：http://127.0.0.1:8000/docs

## 怎么调接口（都在 /docs 里点也行）

物品、空间、搜索、搬家等接口使用 `Authorization: Bearer <access_token>`。先调用 `POST /api/v1/auth/register` 注册或 `/auth/login` 登录；请求体示例：

```json
{"username":"your_account","password":"替换为你自己的至少8位密码"}
```

注册默认创建独立家庭与住宅，不自动授予演示家庭数据访问权。Swagger 的 Authorize 填返回的 access_token，不重复添加 Bearer。注册时可附加 household_name、display_name。

`POST /auth/logout` 撤销当前登录，`GET /auth/me` 返回当前用户。Token 默认 30 分钟有效；网页在当前标签页保存 Token，不保存密码。

旧 dev-token-123 默认拒绝。只有本机兼容调试明确设置 `ALLOW_DEV_TOKEN=true` 时才能访问下面的演示家庭。正常 App/Web 和测试均使用真实 JWT。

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
  -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" \
  -d '{"colors":["black"],"shape":"细长"}'

# 自然语言搜索（走向量检索）
curl -X POST http://127.0.0.1:8000/api/v1/search \
  -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" \
  -d '{"q":"黑色细长的转接头"}'

# 位置推测
curl -X POST http://127.0.0.1:8000/api/v1/location-suggestions \
  -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" \
  -d '{"q":"订书机"}'

# 创建搬家任务
curl -X POST http://127.0.0.1:8000/api/v1/moves \
  -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" \
  -d '{"name":"搬到新家"}'
```

## 什么是真的、什么是桩（stub）

| 部分 | 状态 |
| --- | --- |
| 数据模型、接口契约、确定性检索（名称/颜色/形状/类别/标签过滤） | ✅ 真实 |
| 语义检索（embedding 存 JSON，Python 算余弦相似度） | ✅ 管道真实，但 embedding 是 mock 伪向量 |
| AI：结构化解析、解释生成、识图、搬家匹配 | ⚠️ mock，接真实模型只改 `services/ai.py` |
| 认证 | 注册、Argon2 密码哈希、JWT、会话过期与退出撤销已实现；旧 token 默认关闭 |
| 物品/空间/位置历史 | 已有真实 API；空间树、登记、编辑、移动与索引同步 |
| 家庭/照片 | 注册创建独立家庭；私有照片与裁剪已实现，家庭邀请未实现 |
| 登记、移动、搬家确认幂等 | 已有数据库记录，相同键同请求返回首次结果 |
| 数据库迁移（Alembic） | ❌ 当前用 create_all 起步，第 2 周引入 |

## 可选：以后部署到服务器

`docker-compose.yml` 保留，等部署到 Linux 服务器时用 `docker compose up -d` 一键起数据库和对象存储。本地开发不需要它。

## JWT 配置与测试

首次本地运行自动生成 `local-data/jwt-secret`，重启继续使用该文件；此路径已被 Git 忽略。部署多个实例时设置共同的至少 32 字节 `JWT_SECRET_KEY`，不可使用示例口令。不需要修改旧表：启动补建 accounts 与 auth_sessions。

安装 `requirements-dev.txt` 后，配置独立的 `TEST_DATABASE_URL`，执行 `python -m pytest -q`。测试使用随机 schema，当前 33 项 PostgreSQL 集成测试通过；既有物品测试也改为真实 JWT。

## 照片登记

第三轮增加照片相关表，原有表不改列；启动时 create_all 补建。当前共 53 项 PostgreSQL 测试通过。详细接口、存储及视觉服务配置见 [A 端第三步](../docs/A端第三步.md)。

默认 PHOTO_DIRECTORY=local-data/photos，保存标准化 JPEG 与裁剪结果，不作为公开静态目录。上传最多 10 MiB、2000 万像素，自动校正 EXIF 旋转、移除元数据、长边缩至最多 2048。JPEG/PNG/WebP 可用，HEIC 需先转换。

VISION_PROVIDER=manual 时仅人工框选，不产生模型请求。显式设置 openai-compatible 和可用视觉模型配置后，任务通过后台处理并轮询；用户确认前不写 Item。MOCK_AI 仍控制 B 的原向量/文本桩，不控制独立的 VISION_PROVIDER。
