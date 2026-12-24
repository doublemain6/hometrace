# HomeTrace Web

Vue 3 + Vite，连接真实 FastAPI。提供登录、物品/空间管理，以及照片上传、框选头像、候选编辑/合并和确认入库。页面适配手机宽度；Android APK 后续由 uni-app 实现。最新说明见 [A 端第三步](../docs/A端第三步.md)。

## 本地运行

使用 Node.js 22.12+（本轮测试为 Node 24），先按 backend/README.md 启动 PostgreSQL 与后端，然后：

```powershell
cd web
npm ci
npm run dev
```

打开 `http://127.0.0.1:5173`。首次使用自行注册，不提供内置默认账号。注册时创建独立家庭与住宅，没有别人的演示物品是正常现象。

默认 `/api` 代理到 `http://127.0.0.1:8000`，可在启动前设置 `HOMETRACE_API_TARGET` 改变目标。`VITE_API_BASE_URL` 默认 `/api/v1`，跨域直连部署时需自行匹配后端 CORS。

```powershell
npm run build
npm run preview
```

构建输出为 dist，生产托管时需要配置 API 反向代理及 history 路由回退。preview 仅用于看构建产物，不附带开发 API 代理；完整联调使用 dev 或正确的反向代理配置。

## 目录

- src/lib/api.js：API、错误/超时处理、空间展开与显示工具。
- src/lib/session.js：当前标签页 Token 与用户状态。
- src/router.js：路由与真实登录检查。
- src/views/AuthView.vue：注册与登录。
- src/views/ItemsView.vue：物品清单、名称查询、位置筛选与历史。
- src/views/SpacesView.vue：空间树、创建/编辑/删除、跳转位置筛选。
- src/components/ItemEditor.vue：登记和编辑。
- src/views/RegistrationView.vue：多图上传、任务恢复、候选审核与确认。
- src/components/CropSelector.vue：鼠标/触摸框选及数值调整。
- src/components/ProtectedImage.vue：通过 Bearer 获取私有照片，使用 Blob URL 显示，离开页面释放 URL。

此处名称查询使用 A 的 GET /items；B 的语义查询、颜色形状筛选和搬家界面可以独立添加，复用 request 与真实登录状态。

## 浏览器测试

需要 backend/.venv 已安装 requirements-dev.txt，并准备单独的测试数据库。安装本机 Google Chrome，或将 Playwright 配置的 channel 换为已安装的测试浏览器。

```powershell
$env:E2E_DATABASE_URL='postgresql+psycopg2://用户名:密码@127.0.0.1:5432/专用测试数据库'
npm run test:e2e
```

测试自动运行后端 8001 和 Vite 5174，禁止复用已有同端口服务；没有 E2E_DATABASE_URL 会失败，不会默默使用开发数据库。测试产生合成账号、家庭和物品，应使用专用数据库。

默认 Python 位置为 backend/.venv，可用 HOMETRACE_PYTHON 指定绝对路径。结果与截图保存在被 Git 忽略的 test-results；测试不调用真实 AI。

## 当前边界

照片上传、裁剪头像、候选合并、人工确认与入库已实现。视觉模型适配器需配置实际服务，默认手动模式不产生识别候选；B 的向量/语言能力仍为 Mock。家具地图、家庭邀请、语义搜索和搬家 Web 页面尚待实现。所有界面清单来自实际 API。

本轮 8 项桌面/手机浏览器测试通过，新增多图上传、真实框选、任务恢复、候选合并、确认后头像显示；对应测试图片为合成色块，不上传真实家庭照片到公开仓库。
