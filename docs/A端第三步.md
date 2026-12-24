# A 端第三步：照片、头像与确认登记

本轮 `feat/a-photo-registration` 基于 `feat/a-auth-web`，依赖第二轮账号与 Web；按 PR 依赖顺序审查合并。

## 可直接体验的流程

1. 登录 Web，进入“拍照登记”。
2. 上传 JPEG/PNG/WebP，一次最多 8 张；支持手机文件选择器的拍照入口，具体取决于手机浏览器。
3. 选择这组物品的默认位置，点击“开始手动框选”。
4. 在照片上拖动圈出物品，或输入左/上/右/下百分比；填写名称、颜色、形状、数量与位置，保存候选。
5. 继续框选其他物品。对多角度拍摄的同一物品，勾选候选后合并，保留第一个候选的信息和头像范围，保留各角度证据。
6. 修改、移除不正确候选。候选不会出现在正式物品清单。
7. 勾选需要登记的候选并确认入库，头像使用框选区域的真实像素生成，同时维护位置历史、搜索索引与照片证据。
8. 可以从“最近登记”恢复任务；已确认任务不能再次新增物品，同一个确认请求重试返回原结果。

人工合并不承诺自动区分两个长得一样的物品。合并错误可在确认前移除并重新框选；确认后通过物品编辑调整档案。第一版没有自动拆分已合并候选的独立接口。

## 图片存储和权限

- 本地开发直接保存到 PHOTO_DIRECTORY（默认 backend/local-data/photos），不要求 MinIO、Docker 或虚拟机。MinIO 可后续通过存储适配替换。
- 图片不是公开静态资源。原图与头像内容接口都检查 JWT 和家庭权限，客户端使用 Bearer 获取 Blob，不把 Token 塞进图片 URL。
- 上传校验实际图片内容，默认最多 10 MiB、2000 万像素；校正 EXIF 旋转，去除 EXIF/GPS 等元数据，转为长边最多 2048 的 JPEG；头像长边最多 512。
- 坐标基于上传后标准化照片，bbox=[left,top,right,bottom]，范围 0～1。框选必须有正面积。
- 本轮无照片删除和自动清理策略；未确认的照片仍在私有目录保留。删除物品保留既有历史证据，不自动删除原照片。
- 应备份数据库和私有图片目录。不要提交真实家庭图片、密钥或数据库到公开仓库。

## 视觉模型如何接入

默认 VISION_PROVIDER=manual，此时 AI 按钮不可用，手动候选从空列表开始，不伪造识别结果。

准备自己的 OpenAI Chat Completions 兼容视觉服务，在本地 .env 配置：

```dotenv
VISION_PROVIDER=openai-compatible
VISION_BASE_URL=替换为实际服务的v1基础地址
VISION_MODEL=替换为已部署或开通的视觉模型名称
VISION_API_KEY=替换为你自己的密钥
```

基础地址后会追加 /chat/completions。仅 localhost/127.0.0.1/::1 的显式本地服务可不填密钥；其他服务需要配置密钥。示例不是可直接使用的真实配置。不要把密钥发到聊天或提交仓库。

MOCK_AI 仅控制 B 原有向量/语言服务桩，视觉使用单独的 VISION_PROVIDER。配置真实服务后，用户主动点击 AI 识别才会把选择的照片发送给该服务；GET 任务或恢复页面不会再次调用。

任务状态 queued → processing → ready / failed → 用户确认后 confirmed。后台进程中断或超过十分钟未更新的任务，在读取时标记失败；不自动重试收费请求。失败后可用同组照片新建手动任务。

适配器要求模型提供名称、属性与归一化 bbox；校验失败不会写入正式物品。HTTP/格式错误返回通用提示，不把原始供应商错误或密钥暴露给客户端。实际模型质量和兼容性仍需使用配置后的真实服务评估，本轮未调用真实云模型。

## Token 和费用

记录供应商返回的输入/输出 Token、耗时、模型与调用状态；即使结果格式无效，已返回的用量也保留。

VISION_INPUT_PRICE / VISION_OUTPUT_PRICE 为同一币种的每百万 Token 单价。未配置时 status=unpriced，estimated_cost=0 是占位，不表示免费；/ai-usage 的 unpriced_calls、cost_is_complete 会标明估算不完整。失败请求的未知用量同样可能导致费用不完整。当前估算不处理缓存折扣，最终以供应商账单核对。

## A/B 接口对接

| 方法 | 路径（统一 /api/v1 前缀） | 用途 |
| --- | --- | --- |
| GET | /registration-capabilities | 是否配置视觉服务、上传限制 |
| POST | /photos | multipart 的 file 字段上传一张照片 |
| GET | /photos/{id} | 标准化尺寸与私有内容 URL |
| GET | /photos/{id}/content | JWT 保护的原图内容 |
| POST | /photos/{id}/crops | bbox、idempotency_key，生成头像 |
| GET | /photo-crops/{id}/content | JWT 保护的头像 |
| POST / GET | /registration-jobs | 建立/分页列出任务 |
| GET | /registration-jobs/{id} | 状态、照片与候选 |
| POST | /registration-jobs/{id}/candidates | 增加人工候选 |
| PUT / DELETE | /registration-jobs/{id}/candidates/{cid} | 替换候选/移除候选 |
| POST | /registration-jobs/{id}/merge | 合并同一物品的多角度候选 |
| POST | /registration-jobs/{id}/confirm | 勾选候选正式入库 |

任务创建传 idempotency_key、photo_ids、可选 current_space_id、mode(manual/ai)。候选写操作传任务 expected_version，响应 version 更新，旧版本冲突 409。候选属性在 fields 中，外层含 id、photo_id、bbox、source、regions。

确认传 idempotency_key、任务 expected_version、candidate_ids。一次确认只创建勾选的候选，随后任务整体标记 confirmed；未勾选的候选不入库，若仍需登记可新建任务。数据库、头像文件、证据和索引失败时回滚并清理本次生成的头像。

B 的搬家匹配可复用候选和 photo_id/bbox/regions，不应调用 confirm 来盘点旧物品，因为 confirm 会新建 Item。B 仍须将候选匹配到旧清单，再调用原位置更新接口。此处尚未替换 B 的搬家视觉匹配 Mock。

新增 photo_files、photo_crops、registration_jobs、observations 表，保留原 Photo 字段，原有表不改列。Observation 和 PositionHistory 作为历史证据保留；候选以版本化 JSON 存在登记任务中。

## 验证与后续

53 项真实 PostgreSQL 测试通过，包含图片方向/元数据、非法文件和范围、真实裁剪像素、候选不提前入库、重复确认、跨家庭权限、多角度证据、失败回滚、后台任务和用量记录。8 项桌面/手机浏览器流程测试通过，已检查头像和候选预览截图。

待完成：配置实际视觉模型并测效果、家具插画地图、Android 客户端、MinIO 适配、照片保留/清理策略，以及 B 的真实语义检索和搬家照片匹配。
