# A 端第九步：0.1.3 Android 测试版与密钥配置

用户在 AI 与搬家开发完成后要求新版安装包，本轮恢复 Android 云打包。版本为 0.1.3 / 103，沿用原 AppID、包名和云端签名证书。

本版包含家具地图、智能找物、位置推测、搬家照片核验和用量页面。后端依旧运行在组长电脑，手机需能访问该电脑；当前为局域网测试版，尚未部署公网服务。

## 连接 DeepSeek

在组长电脑的 PowerShell 执行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\Codex\HomeTrace\outputs\hometrace\backend\scripts\configure-deepseek.ps1"
```

该命令只对本次 PowerShell 进程放行，不修改持久执行策略。脚本使用带 BOM 的 UTF-8，已通过 Windows PowerShell 5.1 语法检查，避免旧版 PowerShell 把中文误读而报解析错误。

按提示粘贴 Key（隐藏输入）。脚本将文字与图片服务写入 Git 忽略的 backend/.env，不发起请求。费用由该 Key 所属 DeepSeek 账号承担。然后重启后端，使新配置生效。手机仍连接同一个后端地址，不需要填写模型密钥。

当前适配 deepseek-flash。模型与价格按 [DeepSeek 官方文档](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/) 核对；[图像理解文档](https://api-docs.deepseek.com/zh-cn/guides/vision/)说明图片输入方式。后端统一限制每日云端调用次数并记录实际用量。没有配置密钥时，人工登记和本地 BGE-M3 检索仍可使用。

## 构建与验证

版本调整不改变业务逻辑；上一轮 67 项后端测试、12 项 Node 测试及手机/Web 主要流程已通过。本轮重新编译 App 资源并完成云构建。最终 APK 为 19,584,577 字节，SHA-256：c7371db16496b87199bd67d0147eb4212c6ef87be1284e9b89c8742efd895e58。

apksigner 验证 v1/v2 签名通过，签名证书 SHA-256 与 0.1.1 一致。原生包名、版本 0.1.3 / 103、内嵌 AppID、uni-v3 资源、arm64 库和测试后端地址均已检查；APK 中 app-service.js 与本轮编译产物逐字节一致，六张家具素材一致，AI 与搬家页面均已包含。没有修改或重新签名云端 APK。

用户已在本机隐藏输入密钥，后端 8002 / 8004 已重启并通过健康检查。真实文字解析成功（171 Token，配置单价估算 0.000582 元）；真实图片候选提取成功（517 Token，估算 0.002018 元）。图片为本机程序生成的红色杯子与蓝色矩形示意图，返回两项候选并通过现有候选结构校验，没有上传私人家庭照片。两次合计估算 0.0026 元，最终以供应商账单为准。

Android 真机安装、系统权限、实际拍照与真实家庭场景下的识图效果仍需另行验收，不能由浏览器或示意图测试替代。

安装包和二维码放在仓库外的 outputs/安卓安装包，不提交密钥、APK、私人照片或数据库。覆盖安装前应确认签名一致；无需卸载旧版，后端已有物品和位置数据继续保留。
