# UniRAG Electron 打包准备说明

当前阶段只做打包准备和 unsigned dry run，不做真实代码签名、不生成最终发布安装包。

## 当前配置

位置：`apps/console-web/package.json`

- `productName`: `UniRAG Local Tool`
- `appId`: `com.lansanyue.unirag`
- `author`: `lansanyue`
- `copyright`: `Copyright © 2026 lansanyue`
- Electron 主进程：`apps/console-web/electron/main.cjs`
- Electron preload：`apps/console-web/electron/preload.cjs`
- 默认 API：`http://127.0.0.1:8765`

安全默认值：

- `nodeIntegration=false`
- `contextIsolation=true`
- `sandbox=true`
- 外部链接使用系统浏览器打开

## 检查命令

```powershell
cd apps/console-web
npm run desktop:check
```

这个命令只检查配置和关键文件，不打包。

## unsigned 目录打包

```powershell
cd apps/console-web
npm run desktop:pack
```

成功后会生成：

```txt
apps/console-web/release/win-unpacked/
```

该目录是本机 unsigned 验证产物，不是最终分发包。

## 正式 Windows 发布还需要

- Windows 代码签名证书。
- electron-builder 的 `win.certificateFile` 或 CI 签名配置。
- 决定产物类型：NSIS 安装包、portable、MSI。
- 验证 SmartScreen、杀毒软件误报和安装目录权限。
- 如果要把 Python FastAPI 后端一起打包，需要另行设计后端可执行文件、启动/停止、日志和数据目录。

## 正式 macOS 发布还需要

- Apple Developer ID Application 证书。
- `CSC_LINK` / `CSC_KEY_PASSWORD` 或本机 Keychain 签名配置。
- notarization：Apple ID、app-specific password 或 App Store Connect API key。
- staple 验证。
- arm64/x64/universal 架构策略。
- 若走 Mac App Store，需要 sandbox、entitlements 和 App Store Connect 审核流程。

## 当前边界

当前 Electron 壳只负责打开 Vue 控制台。FastAPI 后端仍按本地工具方式独立启动：

```powershell
.\scripts\run-local-tool.ps1
```

后续如果要做真正桌面一体化，需要让 Electron 主进程托管后端启动、健康检查、关闭、日志目录和数据目录迁移。
