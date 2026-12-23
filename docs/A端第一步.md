# A 端第一步：真实物品与空间接入 B 的搜索、搬家

> 第二轮已接入真实账号与 Web 页面，最新操作见 [A 端第二步](A端第二步.md)。下方保留物品/空间接口的第一轮说明，当前认证应使用注册或登录返回的真实 JWT。

## 为什么先做这一块

B 已有搜索、位置推测、搬家和用量接口，但此前 Item / Space 仅为数据库桩，没有登记、编辑入口。先完成这些 API，就能用用户新建的数据验证整条链路。之后 App 和 Web 可以并行调用稳定接口。

本轮不需要 Docker 或 pgvector，不安装虚拟机平台。沿用 PostgreSQL 和 Python 余弦相似度。AI 仍为已有 Mock，哈希向量只能验证管道，不能当作真实语义效果。

## 本轮接口

均以 `/api/v1` 为前缀，通过 `Authorization: Bearer <access_token>` 调用。

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| POST / GET | /spaces | 建立空间 / 分页列出空间 |
| GET | /spaces/tree | 家庭空间树，给家具地图准备数据 |
| GET / PATCH / DELETE | /spaces/{id} | 详情、改名或调整层级、删除空空间 |
| POST / GET | /items | 手动登记 / 分页查询，可按 space_id、q 过滤 |
| GET / PATCH / DELETE | /items/{id} | 物品详情、编辑、删除 |
| POST | /items/{id}/move | 移动位置，支持幂等重试 |
| GET | /items/{id}/history | 查看登记与位置确认历史，limit/offset 分页 |

`Space.kind` 支持 home / room / furniture / container / drawer / shelf。home 只能位于顶层；兼容 B 原先没有 home 的演示空间。

`item_count` 为直接放在该空间的物品档案数，不包含子空间，不是数量 quantity 的合计。地图布局字段、家具图片和拖动保存将在后续实现。

## 在 Swagger 中试用

启动后打开 `http://127.0.0.1:8000/docs`，先调用 `/auth/register` 或 `/auth/login`，再点 Authorize 输入返回的 access_token（不重复输入 Bearer）。旧开发 Token 默认关闭。

### 1. 创建空间

调用 `POST /spaces`：

```json
{"name":"我的家","kind":"home","parent_id":null}
```

复制返回的 id 作为后续 parent_id，依次建立书房、书桌、左侧抽屉。API 输入的 ID 应替换成真实返回值。

### 2. 手动登记物品

调用 `POST /items`：

```json
{
  "idempotency_key":"177cc28d-ded9-451e-bf21-3aa34862c80b",
  "name":"红色圆形收纳盒",
  "category":"收纳",
  "colors":["red"],
  "shape":"圆形",
  "tags":["文具"],
  "quantity":1,
  "unit":"个",
  "current_space_id":"替换为抽屉ID"
}
```

新登记操作生成一个新 UUID 幂等键；同一次请求超时重试沿用原键和原请求体。相同键的不同内容返回 409。位置和数量更新使用返回的 `version`。

常用中文颜色会归一为英文，例如红色 → red。B 的结构化颜色搜索目前使用英文值，前端应提交物品响应中的标准值。

### 3. 调用 B 的搜索

`POST /search`：

```json
{"colors":["red"],"shape":"圆形","name":"收纳盒"}
```

应返回新物品的 item_id、space_id、location_path。`POST /search` 的 q 搜索目前用 Mock 向量，仅验证可检索，不用于判断语义命中质量。

### 4. 验证编辑和位置历史

`PATCH /items/{id}`：

```json
{"expected_version":0,"quantity":2}
```

成功后 version 增加；重复使用旧版本返回 409，要求刷新数据。

`POST /items/{id}/move`：提交新空间 UUID、最新 expected_version、新 idempotency_key 和可选 evidence；再调用 `GET /items/{id}/history` 检查新旧路径。历史保存当时的路径，不随空间后来改名变化。

### 5. 与搬家联调

1. 新建物品后，调用 B 的 `POST /moves` 创建清单快照。
2. `GET /moves/{id}` 取得对应 move_item_id。
3. 新建“新家”及其房间、家具等空间。
4. 调用 `POST /moves/{id}/confirmations`：result=found、new_space_id 为真实目标、expected_version 为 Item.version。
5. 确认后物品位置、历史与搬家状态一起提交，重复同键请求返回原结果。
6. result=not_found 仍为 unverified，不自动判为丢失。

## A/B 对接变更

- 新增 `search_index.reindex(db, item_id, household_id)` 适配器，使用 B 现有 AI 和索引表。登记、编辑、位置变更和空间路径变化会维护索引；删除会删除索引。
- `move_item` 保留原四个位置参数，并增加必须传递的身份上下文：`household_id`，以及可选 `member_id`、`evidence`。本轮已同步调整 B 的唯一调用点。
- B 的确认批次与 A 的位置、历史、幂等记录在同一事务提交。expected_version 明确指 Item.version。
- 同家庭写操作使用家庭行锁串行化，这是小规模 v1 的一致性取舍，后续有并发需求时再细化锁粒度。
- 有搬家快照引用的物品暂不允许删除，返回 409，避免破坏清单。归档功能后续单独设计。
- 错误响应统一为 `{error:{code,message,details}}`，参数错误返回 400。客户端不再从 `detail` 字段读取业务错误。
- 新增两张表 position_histories、idempotency_records，原有表不删除、不改列；启动 create_all 创建新表。已有表后续改列仍需要正式迁移。

## 测试

测试使用真实 PostgreSQL，在随机 `hometrace_test_<uuid>` schema 建表，测试结束只删除该测试 schema；不重建业务数据库。

```powershell
cd backend
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:TEST_DATABASE_URL='postgresql+psycopg2://用户名:密码@127.0.0.1:5432/数据库名'
.venv\Scripts\python.exe -m pytest -q
```

测试账号需要有 CREATE SCHEMA 权限。测试强制 MOCK_AI=true，不产生云端模型费用。

## 下一步顺序

1. 已补充账号与 JWT、Web 请求封装，见第二步。
2. 已补充 Web 物品列表、登记和空间树；Android App 仍待实现。
3. A：照片上传、裁剪、识图候选与用户确认，再对接 B 的搬家照片匹配。
4. A：家具素材、地图布局与搜索定位跳转。
5. B：接入真实 BGE-M3/DeepSeek、效果评估和搬家视觉匹配。不要把当前 Mock 当成已完成的 AI 能力。

双方可以同时开发，公共契约变化通过 PR 同步。当前功能分支审查合并后，再基于新 main 开下一项任务。
