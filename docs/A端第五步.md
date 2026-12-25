# A 端第五步：Android 测试安装包

已通过组长自己的 DCloud 账号取得真实 AppID，完成 HBuilderX Android 云构建。账号注册、登录和手机号绑定由本人操作，不保存账号密码、验证码或登录令牌到仓库。

## 本轮产物

| 项目 | 实际结果 |
| --- | --- |
| 应用 | 寻家 HomeTrace 0.1.0，versionCode 100 |
| Android 包名 | com.doublemain.hometrace |
| DCloud AppID | __UNI__8BA4664 |
| 架构 | arm64-v8a，64 位 Android 测试包 |
| 大小 | 14,979,743 字节，约 14.3 MiB |
| SHA-256 | 46aaddb6c9d89625cae506c779489c5338c571447efab95ae847d57d974fab10 |
| 签名 | DCloud 云端证书；apksigner 验证成功，v1/v2 均通过 |
| 资源 | APK 包含本项目 AppID 下的 manifest.json、app-service.js，控制器为 uni-v3 |

APK、临时下载二维码和 package-check.json 位于本机项目目录外的 outputs/安卓安装包。临时云下载地址通过本次交付提供，不提交到公开仓库；长期分发仍需正式发布渠道。没有将 APK、密钥或证书放入 Git。

## 手机使用

1. 用 64 位 Android 手机打开本次交付的临时下载链接，或扫描二维码，下载并按系统提示安装。
2. 手机与运行测试后端的电脑连接同一 Wi-Fi，电脑保持运行。此包预填的是本机本次联调地址，电脑 IP 改变时在 App“连接设置”中调整。
3. 使用 Web 端的寻家账号登录，或在 App 内注册新家庭。DCloud 账号仅用于开发打包。
4. 验证手动登记、空间选择、相册/相机权限、候选调整、合并入库和跨端数据一致性。当前没有连接真实视觉模型，手动流程可用。

当前后端为本机测试服务，并未部署到公网；离开同一网络或关闭电脑后，App 不能连接这台测试后端。公网交付需部署 FastAPI、PostgreSQL 与私有图片目录，再改用可信 HTTPS 地址重打包或在设置中修改。

## 可复用打包流程

HBuilderX 标准版 5.39；已准备 launcher、app-safe-pack、amazon-corretto 等打包插件。项目 npm 依赖与编译器仍以 mobile/package-lock.json 为准，未更改后端技术栈或要求 Docker。

```powershell
cd mobile
npm ci
# 可选：在本地 .env 配置 VITE_APP_API_BASE_URL，预填测试 API 地址
npm run build:app
npm run prepare:android
```

prepare:android 会校验真实 AppID 与 uni-v3 资源，并生成忽略目录 local-data/android-pack.json。将 dist/build/app 整个编译资源工程导入 HBuilderX 后，用其 CLI 运行：

```powershell
.\cli.exe project open --path '替换为 mobile/dist/build/app 的绝对路径'
.\cli.exe pack --config '替换为 mobile/local-data/android-pack.json 的绝对路径'
```

配置使用 Android、云端证书、传统云打包，不启用广告、调试基座或多渠道包。云打包登录账号须拥有应用权限并绑定手机号。不要重复提交仍在排队的任务；费用及额度以平台当前显示为准，本轮没有确认付费交易。

## 已验证与边界

- 本轮 9 项 Node 测试、H5 与 App 资源编译通过；上一轮 3 项真实后端浏览器流程结果仍有效，不声称已代替真机验收。
- 使用 apksigner 校验最终 APK；提取检查了内嵌 AppID、uni-v3 控制器、实际后端地址及 native arm64 库，原始 APK 未被修改或重新签名。
- 解码核对原生包名、版本和 SDK 信息：minSdk 23、targetSdk 28。当前使用 DCloud SDK 默认附加权限，仍含部分设备信息、安装应用等声明；正式分发前需收紧不使用的原生权限、升级目标 SDK，并补齐对应说明和平台验收。
- 尚未完成 Android 设备实际安装、相机/相册拒绝权限场景、局域网跨设备连通测试或应用商店上架。没有自动修改 Windows 防火墙或手机安全设置。

后续以真机发现的问题为准修复；家具地图、B 的真实搜索/推测/搬家模块继续按统一分工推进。
