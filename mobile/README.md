# HomeTrace 手机客户端

uni-app + Vue 3，面向 Android App。项目没有小程序配置。H5 目标仅用于开发预览和自动化页面测试；Web 管理端仍位于独立的 `web/` 目录。

本版提供真实账号登录/注册、空间增改删、物品手动登记/编辑/删除、位置历史、拍照候选编辑与确认，以及家具地图、BGE-M3 本地语义检索、位置推测、搬家核验和 AI 用量页面。手机与 Web 共用 FastAPI 后端，接口与迁移见 [第八步](../docs/A端第八步.md)。

当前源码版本为 0.1.4 / 104；空间管理已合并进家庭地图，支持双击进入、照片查看、长按拖动与跨层级移动确认。物品列表支持批量修改地点；智能找物识别地点范围。最新记录见 [第十步](../docs/A端第十步.md)。DeepSeek 密钥只配置在后端，修改密钥后重启后端即可，无需重新安装手机 App。未配置云端时仍可手动登记、搬家核验和使用本地语义检索。

## 开发环境

- Node.js >= 22.12，先按 backend/README.md 启动 PostgreSQL 与后端。
- DCloud 编译器及 App/H5 运行时统一固定为 3.0.0-5030920261208003。
- 为避免模板旧依赖中的已知问题，固定 Vue 3.5.48、vue-i18n 11.6.0、Vite 7.3.8，并在 overrides 中统一 Vite、Vue 服务端渲染器与 Intlify 版本。不要直接运行 npm audit fix --force 降级 DCloud 包。依赖升级后必须同时验证 H5、App 资源编译和页面流程。
- package-lock.json 与源码一起提交；node_modules、dist、测试图片和报告不提交。
- 本轮更新后 npm audit 报告为 0 项已知漏洞；这只描述检查当时的依赖公告，后续更新仍需重新检查。
- npm 可能提示 DCloud 插件原有 Vite peer 版本与 overrides 不同，这是显式升级产生的提示；本轮已通过 npm ci、H5/App 编译与页面流程验证。它不替代 Android 真机兼容性验证。

```powershell
cd mobile
npm ci
npm run dev:h5 -- --port 5180 --strictPort
```

H5 默认 `/api/v1`，Vite 将请求代理到 `http://127.0.0.1:8002`。后端端口不同时，在启动前设置：

```powershell
$env:HOMETRACE_API_TARGET='http://127.0.0.1:8000'
npm run dev:h5 -- --port 5180 --strictPort
```

编译：

```powershell
npm run build:h5
npm run build:app
```

产物分别在 dist/build/h5 与 dist/build/app。后者是 App 运行资源，不是 APK，不能直接改后缀安装。

Android 包可通过 mobile/.env 中的 VITE_APP_API_BASE_URL 预填测试后端地址，示例见 .env.example；此值会进入客户端，仅能填写可公开的 API 地址，模型密钥始终放后端。留空时首次在连接设置填写，H5 不受该变量影响。本机测试包的地址可以在 App 设置中修改。

## Android 真机与 APK

1. 安装支持 Vue 3 的新版 HBuilderX，将整个 mobile 目录作为 CLI 项目导入，先 npm ci。不要仅把 src 当成独立项目导入。
2. 打开 src/manifest.json，确认使用团队账号拥有或获授权的真实 AppID。本机已通过组长账号获取 AppID；队友云打包需先获得相应应用授权，或使用自己创建的应用，不共用账号密码。
3. 连接 Android 手机，开启 USB 调试，在 HBuilderX 中选择“运行 → 运行到手机或模拟器”。检查拍照/相册权限提示，分别验证授权、拒绝和取消。
4. 在 App 的“连接设置”填写后端完整地址。账号与 Web 共用；公网服务使用 HTTPS。
5. 真机联调完成后，通过“发行 → 原生 App 云打包”选择 Android，配置应用包名、图标、隐私信息和签名。测试包与正式签名按控制台选项处理，最终证书与密码由组长妥善保管，不进 Git。
6. 下载 APK 后实际安装，验证登录、拍照、头像裁剪、空间选择、重新启动、退出和断网重试。首次发行需完成 DCloud 控制台要求的账号/应用资料；云打包和分发费用以官方当时规则为准。本机已通过组长账号取得 AppID 并提交 Android 云构建，手机号绑定和登录由账号本人完成；实际产物与验收状态以最新打包记录为准。

### 使用已编译资源打包

本机 HBuilderX 对源 CLI 工程出现过“依赖插件还未加载”，已通过先使用项目锁定的 npm 编译器生成 App 资源，再将该资源工程交给 HBuilderX 打包的方式提交构建。保持 src 为唯一源码，不手工修改 dist 中的生成文件。

```powershell
npm run build:app
npm run prepare:android
```

脚本校验真实 AppID 与 uni-v3 资源，生成忽略目录 local-data/android-pack.json，不在此步骤提交构建。登录 HBuilderX 后，用它安装目录中的 cli.exe 执行：

```powershell
.\cli.exe project open --path '替换为 mobile/dist/build/app 的绝对路径'
.\cli.exe pack --config '替换为 mobile/local-data/android-pack.json 的绝对路径'
```

配置选择 Android、云端证书与传统云打包，包名为 com.doublemain.hometrace，不包含后台 .env、原始照片或数据库。使用前确认账号已绑定手机号、拥有 AppID 权限及可用打包额度；若出现实际付费要求应先确认，不反复提交同一构建。

官方：[CLI 工程与资源编译](https://uniapp.dcloud.net.cn/quickstart-cli)、[运行与发行](https://uniapp.dcloud.net.cn/quickstart)。

## 服务器地址怎么填

- Android 真机和电脑在同一 Wi-Fi：例如 `http://192.168.1.8:8002/api/v1`，替换成电脑真实 IPv4。手机的 127.0.0.1 指手机自己。
- Android 官方模拟器访问电脑：`http://10.0.2.2:8002/api/v1`。
- 正式部署：`https://你的域名/api/v1`。后端地址可以只填域名/端口，客户端自动补上 /api/v1。公网 HTTP、带用户名密码、查询参数、片段的地址会被拒绝。
- H5 本地预览保留默认 `/api/v1`，通过开发代理避免跨域。若改成跨域完整地址，服务端需要另外配置可信 CORS；本轮未开放任意来源。

供局域网真机访问时，在 backend 目录启动：

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8002
```

该端口被占用时先停止旧后端，或选择新端口并同步 App 与预览代理配置。仅按学校/家庭网络条件允许 Python 的相应专用网络入站访问，不必公开数据库。Android 正式包若限制明文 HTTP，应改用可信 HTTPS 或按官方文档配置仅用于开发的网络规则；不关闭 TLS 证书校验。

## 账号、图片和确认边界

- 密码和 JWT 只保留在当前应用进程内存，重启 App/H5 刷新需重新登录；不写 localStorage/uni 存储。仅服务器地址持久保存。切换服务器先退出，重新登录不沿用上一家庭的页面数据或请求结果。
- 照片由 uni.chooseImage 获取，通过 uni.uploadFile 发送 multipart 的 file 字段；Token 通过 Bearer 头传递。原图和头像用 uni.downloadFile 鉴权下载到系统临时文件，不把 Token 拼到 URL，也不主动保存相册。退出时清空应用图片缓存映射；临时文件的物理清理由运行平台管理。
- 框选使用标准化原图，四边滑块/百分比调整，显示叠加范围，真实像素裁剪仍由后端执行。本版不提供任意手势拖拽矩形或前端图像重编码。
- AI 是否可用来自 /registration-capabilities；未配置时按钮关闭。用户选择 AI 会确认发送照片及可能产生的用量，API 密钥仅在后端配置。
- 同一件物品的多角度候选可勾选合并；一次确认结束整个任务，未勾选候选不入库，界面在确认前提示。已有搬家清单核验不能调用新物品确认接口。
- 创建物品/登记任务/确认请求的幂等键在当前会话保留，网络重试复用。同一任务/物品编辑带 expected_version，冲突时要求重新读取，不覆盖他人变更。

## 验证

```powershell
npm test
$env:E2E_DATABASE_URL='postgresql+psycopg2://postgres@127.0.0.1:55432/hometrace_web_e2e'
npm run test:e2e
```

E2E 请指定独立测试数据库，不使用自己的家庭数据。测试临时启动后端 8003、H5 5184，创建随机测试账号和合成图片；测试照片写入 backend/local-data/mobile-e2e-photos，默认视觉模式 manual，不调用外部模型。Node 测试覆盖请求隔离、私有图片鉴权、上传、幂等与输入校验；浏览器流程覆盖实际 API。浏览器触屏尺寸验证不能替代 Android 真机验收。

本轮验证：npm ci 成功；9 项 Node 测试、3 项浏览器完整流程通过，覆盖注册/冷启动登录/账号隔离、物品编辑与历史、空间编辑及位置预填、两张照片的候选合并、真实头像像素与已确认任务恢复；检查了 390px 和 320px 窄屏溢出。H5 与 App 资源生产编译均通过。

## A/B 分工

A 的页面在 src/pages/items、spaces、item-edit、registration、candidate；通用认证和客户端在 src/lib/client.js。B 后续将搜索/位置推测/搬家页放在各自 pages 子目录，并在 src/pages.json 注册，通过 request、mediaPath 和 requireSession 复用认证与私有图片。更改公共导航前在 PR 中说明，不另存另一份账号/Token，不把真实 AI 的模拟状态写成已完成。
