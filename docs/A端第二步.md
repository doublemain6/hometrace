# A 端第二步：真实账号与 Web 操作页面

本轮位于 `feat/a-auth-web`，基于 `feat/a-inventory-spaces`。第一轮 PR 合并后再合入本轮，避免漏掉物品与空间接口。

## 已完成

- 注册、登录、当前用户、退出登录 API；密码通过 pwdlib 的 Argon2 哈希存储，JWT 使用 PyJWT。
- 注册新建独立家庭、创建者与住宅顶层空间。账号、成员、家庭以数据库关系确认，不接受客户端自行指定所属家庭。
- 默认关闭原固定开发 Token；真实 Token 默认 30 分钟有效，退出会撤销当前会话，重新登录会建立新会话。
- Vue 3 + Vite Web 页面：登录/注册、空间目录与树、空间增改删、物品列表、位置筛选、名称查询、手动登记、编辑、删除和历史查看。
- 桌面和手机宽度适配；Token 仅保存在当前标签页 sessionStorage，不保存密码。刷新通过 `/auth/me` 恢复用户；过期回登录。
- 修复多账号联调中发现的位置推测引用/反馈家庭范围检查，并将候选 UUID 转成 JSON 可保存的形式。

## 启动并体验

1. 启动自己的 PostgreSQL。无需 Docker、虚拟机平台或 pgvector。
2. 在 backend 按 README 建立虚拟环境、安装 requirements.txt 并配置本地 .env。
3. 在 backend 启动 `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`。
4. 在 web 执行 `npm ci`、`npm run dev`，打开终端输出的网址，默认 `http://127.0.0.1:5173`。
5. 点“创建账号”，填写自己的用户名、密码与家庭名。注册后看到空清单，这是新家庭的数据。
6. 进入“空间管理”，在住宅下依次添加房间、家具、抽屉。
7. 返回“物品清单”登记名称、颜色、形状、数量、位置与备注。
8. 使用名称查询、位置筛选；编辑物品后查看位置历史。

默认家庭之间隔离。邀请他人加入同一家庭尚未实现，不能通过输入别人 household_id 加入；GitHub 协作者权限与 App 家庭成员权限是两件事。

## 后端接口

| 方法 | 路径 | 行为 |
| --- | --- | --- |
| POST | /api/v1/auth/register | username、password，可选 display_name、household_name；返回 Token 与用户 |
| POST | /api/v1/auth/login | username、password；返回 Token 与用户 |
| GET | /api/v1/auth/me | 返回当前账号、成员和家庭 |
| POST | /api/v1/auth/logout | 撤销当前 Token 对应会话，204 |

用户名归一为小写，3～32 位字母/数字/点/下划线/短横线，以字母或数字开头。密码 8～128 字符，不裁掉密码中的空格。密码和哈希均不出现在 API 用户响应中。

新增 accounts、auth_sessions 表，既有 Member 与业务表不改列。已存的演示数据继续保留；注册用户不自动加入演示家庭。日常调试保留 ALLOW_DEV_TOKEN=false。

本地未配置 JWT_SECRET_KEY 时，后端生成并持久化 local-data/jwt-secret；不要提交该文件。多实例部署需显式配置同一签名密钥并提供 HTTPS；本轮本地服务没有公网发布。

## 前后端对接

Web 的 src/lib/api.js 统一发送 Bearer、解析 error、处理超时和失效。Vite 开发代理将 /api 转发到后端，默认 8000；HOMETRACE_API_TARGET 可改变代理目标。生产环境需将 /api 反向代理到后端，页面路由回落到 index.html。

B 后续页面直接复用 request，不硬编码固定 Token 或 household_id。现有用户字典仍提供 household_id、member_id，原搜索/搬家调用方式保持一致。反馈接口内部补传 household_id，HTTP 请求格式不变。

## 验证

- PostgreSQL：33 项后端集成测试通过，包含原 21 项物品/空间测试。
- 浏览器：6 项 Playwright 测试通过（桌面和 390px 手机宽度各 3 项）。
- 真实流程：注册、刷新、退出、重新登录、建房间/家具、登记、编辑数量、历史、查询、空间定位筛选和账号隔离。
- 前端生产构建通过；已检查桌面和手机截图，无横向溢出。

测试方法与环境变量见 backend/README.md 和 web/README.md。Mock 依然不代表真实 AI 效果。

## 下一步

A：照片上传、头像裁剪、识图候选和用户确认，随后家具地图布局及 Android 页面。B：接入真实 BGE/DeepSeek、完善搜索/推测/搬家页面与照片匹配。统一接口变化通过 PR 审查。
