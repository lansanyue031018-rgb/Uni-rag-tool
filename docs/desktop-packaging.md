# UniRAG Electron 打包准备说明

当前阶段支持 unsigned 本地打包验证，并已让 Electron 主进程托管本地 Python FastAPI 后端。真实代码签名、macOS notarization 和最终安装包分发仍放到后续发布阶段。

## 当前配置

位置：`apps/console-web/package.json`

- `productName`: `UniRAG Local Tool`
- `appId`: `com.lansanyue.unirag`
- `author`: `lansanyue`
- `copyright`: `Copyright (c) 2026 lansanyue`
- Electron 主进程：`apps/console-web/electron/main.cjs`
- Electron preload：`apps/console-web/electron/preload.cjs`
- Electron 后端管理器：`apps/console-web/electron/backend-manager.cjs`
- 默认 API：`http://127.0.0.1:8765`
- 打包资源：`vecmem/`、`migrations/`、`.env.example`

安全默认值：

- `nodeIntegration=false`
- `contextIsolation=true`
- `sandbox=true`
- 外部链接使用系统浏览器打开

## Electron 后端托管

启动桌面端时，Electron 会先处理本地后端：

1. 打包态优先读取用户数据目录下的 `config/runtime.env`；首次运行会从打包资源里的 `.env.example` 生成该文件。
2. 检查 `http://127.0.0.1:8765/health`。
3. 如果已有健康的 UniRAG 后端，则复用该进程。
4. 如果端口被其他服务占用，则显示错误页，不误杀进程。
5. 如果端口空闲，则启动：

```powershell
python -m uvicorn vecmem.console_api.app:app --host 127.0.0.1 --port 8765
```

6. 等待 `/health` ready 后加载 Vue Console。
7. 退出 Electron 时，只关闭 Electron 自己启动的 Python 后端。

后端日志写入 Electron `userData/logs/backend.log`。如果 `python` 不在 PATH，可在 `.env` 中设置：

```dotenv
UNIRAG_PYTHON_EXECUTABLE=C:\Path\To\python.exe
```

## 安装目录与用户数据目录

安装目录只放程序和只读系统资源：

```txt
<install-dir>/
  UniRAG Local Tool.exe
  resources/
    app.asar
    backend/
      vecmem/
      migrations/
      .env.example
```

运行时配置、数据库、Markdown 和日志放在用户数据目录。Windows 默认：

```txt
%APPDATA%\UniRAG Local Tool\
  config/
    runtime.env
  data/
    sqlite/rag-demo.db
    raw-md/YYYY-MM-DD.md
  logs/
    backend.log
```

如果需要自定义用户数据根目录，可以设置：

```dotenv
UNIRAG_USER_DATA_DIR=D:\UniRAGData
```

此时结构变为：

```txt
D:\UniRAGData\
  config/runtime.env
  data/sqlite/rag-demo.db
  data/raw-md/
  logs/backend.log
```

`runtime.env` 用于保存 embedding API base、key、model、chunk 参数和数据目录。敏感 key 不进入 exe、asar、zip 或 installer。

## 检查命令

```powershell
cd apps/console-web
npm run desktop:check
```

这个命令会检查 Electron 配置、后端资源配置和后端管理器单元测试，不打包。

## unsigned 目录打包

```powershell
cd apps/console-web
npm run desktop:pack
```

成功后会生成：

```txt
apps/console-web/release/win-unpacked/
```

该目录是本机 unsigned 验证产物，不是最终分发包。可以直接启动 `win-unpacked/UniRAG Local Tool.exe` 验证是否自动拉起后端。

## 正式 Windows 发布还需要

- Windows 代码签名证书。
- electron-builder 的 `win.certificateFile` 或 CI 签名配置。
- 决定产物类型：NSIS 安装包、portable、MSI。
- 验证 SmartScreen、杀毒软件误报和安装目录权限。
- 若要脱离本机 Python 环境，需要后续把 FastAPI 后端做成 PyInstaller 可执行文件或 portable Python bundle。
- Windows 签名流程可后续参考 `E:\Codexprogram\workspace5-APG`。

## 正式 macOS 发布还需要

- Apple Developer ID Application 证书。
- `CSC_LINK` / `CSC_KEY_PASSWORD` 或本机 Keychain 签名配置。
- notarization：Apple ID、app-specific password 或 App Store Connect API key。
- staple 验证。
- arm64/x64/universal 架构策略。
- 若走 Mac App Store，需要 sandbox、entitlements 和 App Store Connect 审核流程。

## 当前边界

- Electron 已能启动/复用/关闭本地 FastAPI 后端。
- 当前仍依赖用户电脑已有 Python 和项目 Python 依赖。
- 当前没有真实签名证书、notarization、自动更新和正式图标。
- 当前不做认证/授权/rate limit，仍建议只绑定 `127.0.0.1` 个人使用。
