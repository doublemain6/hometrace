# A 端第四步：uni-app 手机客户端

分支 feat/a-mobile-app，基于第三轮 feat/a-photo-registration。现有 PR 未合并时按依赖顺序审查，不直接覆盖 main，不重复实现队友的后端模块。

## 本轮完成

- 新建 mobile/，uni-app + Vue 3，面向 Android App；没有小程序目标、账号体系或独立数据副本。
- 使用 uni.request、uni.chooseImage、uni.uploadFile、uni.downloadFile，保留 App 平台的相机/相册入口。H5 用于快速预览与触屏尺寸流程测试，不代替 APK 交付。
- 注册/登录、服务器地址设置、退出、登录过期处理。密码/JWT 不持久化，仅服务器地址保存在 uni 存储中，冷启动需重新登录。
- 空间新增/修改/删除、类型与上级选择、按空间查看直接放置物品。从该空间新建物品时预填位置。
- 物品增改删、名称查询、调用 B 的属性搜索按颜色筛选、最近 20 条位置历史。编辑位置沿用原有版本与历史契约。
- 拍照/相册逐张上传，最多 8 张，单图限制来自服务器。建立/恢复登记任务，滑块或百分比调整四边头像范围，候选编辑/删除/多角度合并，选中确认后正式入库。
- AI 能力开关来自后端；未配置则禁用 AI 按钮，人工框选不依赖密钥。AI 发送前确认照片上传至服务及可能产生的用量；任务失败可切换同组照片的手动任务。
- 私有图片 Bearer 下载到运行平台临时路径；不把令牌放 URL，不向外部头像地址发送认证。会话/服务器切换后丢弃旧请求结果和缓存映射。

本轮没有改变后端字段、表结构或 B 的公共接口。

## 运行与手机连接

详见 [mobile/README.md](../mobile/README.md)。本地后端默认代理端口为 8002，手机预览端口建议 5180，Web 管理端仍为 5173，互不覆盖。

```powershell
cd mobile
npm ci
npm run dev:h5 -- --port 5180 --strictPort
```

真机 App 在设置中填写电脑实际局域网地址，如 http://192.168.1.8:8002/api/v1；手机和电脑同一 Wi-Fi，后端监听 0.0.0.0。手机的 localhost 不能用于访问电脑。公网正式服务使用可信 HTTPS。

```powershell
npm run build:h5
npm run build:app
```

App 编译资源位于 mobile/dist/build/app。src/manifest.json 的 AppID 留空，需团队在 HBuilderX 中用自己的 DCloud 账号填写，不使用伪造 AppID。导入 mobile 整个 CLI 项目，通过运行菜单真机验证，再通过原生 App 云打包完成 Android 包名、图标、隐私资料与签名配置。

**当前产物不是可安装 APK，也没有完成系统相机/相册权限和真机网络的验收。**HBuilderX 账号申请、云构建、正式签名和公开分发未执行。本轮保持在源码、编译资源和浏览器验证阶段，后续需要补足 APK 交付。

## 给 B 的对接入口

| 位置 | 用途 |
| --- | --- |
| mobile/src/lib/client.js | request、mediaPath、requireSession、session、keyFor 等公共能力 |
| mobile/src/lib/policies.js | 位置层级、颜色常量、字段规范与输入校验 |
| mobile/src/pages.json | 注册手机页面 |
| mobile/src/components/MobileNav.vue | 公共底部导航，需要双方协调修改 |
| mobile/src/pages/registration/index.vue | 识图任务、候选与确认；候选确认仅用于新建物品 |
| mobile/src/pages/candidate/index.vue | 候选属性与照片范围编辑 |

B 可以同时建立 pages/search、pages/suggestions、pages/moves。调用同一 request，不另外存密码或 JWT。新增页面在 onShow 调 requireSession；私有照片通过 PhotoImage/mediaPath 读取。搬家仍将候选匹配到既有清单，调用 B 搬家确认接口，不能用登记 confirm 替代，否则会新建物品。

本轮只展示已可用的名称/颜色检索。B 的自然语言检索与推测仍是模拟模型，不把伪向量相似度标成位置概率，也没有在手机页面宣称真实语义能力已完成。

## 版本、验证与剩余事项

DCloud 运行时与编译器统一固定版本。为修复模板旧依赖的已知问题，覆盖 Vite/Vue/Intlify 及部分传递依赖版本，锁定 package-lock；变更后同时检查 H5 与 App 编译和真实后端流程。不要单独降级某个 @dcloudio 包，不使用 npm audit fix --force 自动改整棵依赖。

Node 测试覆盖服务器地址校验、跨会话迟到响应、401、上传 multipart、图片鉴权、幂等和实际裁剪坐标校验。浏览器流程使用独立 PostgreSQL 测试库、随机账号和合成图片，不上传家庭照片，不调用收费模型。

本轮实际结果：npm ci 成功，9 项 Node 测试和 3 项浏览器完整流程通过，H5/App 资源编译通过，npm audit 为 0 项已知漏洞。两张照片的重复候选合并后只入库一个 Item，私有头像实际宽度为所选 150 像素，重开已确认任务不再出现确认按钮；390px 与 320px 页面未横向溢出。已检查裁剪与清单截图。后端与 Web 本轮未改动，既有 53/8 项验证记录见第三轮，不冒充本轮重新执行结果。

后续：Android 真机验收与 APK、家具插画地图、B 的搜索/推测/搬家页面、真实 BGE-M3/文本模型及配置后的视觉效果测试、家庭成员邀请、照片保留策略与部署。
