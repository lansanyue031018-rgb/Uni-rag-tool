# UniRAG Electron 打包与安装说明

当前阶段支持 unsigned 本地打包验证，并让 Electron 主进程托管本地 Python FastAPI 后端。真实代码签名、macOS notarization、自动更新和内置 Python runtime 仍放到后续发布阶段。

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
- 打包资源：`vecmem/`、`migrations/`、`.env.example`、`scripts/load-env.ps1`、`scripts/run-mcp-server.ps1`

安全默认值：

- `nodeIntegration=false`
- `contextIsolation=true`
- `sandbox=true`
- 外部链接使用系统浏览器打开

## 桌面端后端托管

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

后端日志写入用户数据目录下的 `logs/backend.log`。如果 `python` 不在 PATH，可以设置：

```dotenv
UNIRAG_PYTHON_EXECUTABLE=C:\Path\To\python.exe
```

## 安装目录与用户数据目录

安装目录只放程序和只读系统资源。NSIS 安装器现在是非 one-click 安装，并允许选择安装目录。per-machine 安装默认通常是：

```txt
C:\Program Files\UniRAG Local Tool
```

安装目录结构：

```txt
<install-dir>/
  UniRAG Local Tool.exe
  resources/
    app.asar
    backend/
      vecmem/
      migrations/
      .env.example
      scripts/
        load-env.ps1
        run-mcp-server.ps1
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

如需自定义整个用户数据根目录，可以在启动桌面端或 MCP 脚本前设置：

```dotenv
UNIRAG_USER_DATA_DIR=D:\UniRAGData
```

结构会变为：

```txt
D:\UniRAGData\
  config/runtime.env
  data/sqlite/rag-demo.db
  data/raw-md/
  logs/backend.log
```

如果只想自定义向量库或 raw Markdown 位置，可以在控制台系统总览的模块配置弹窗中修改：

```dotenv
VECMEM_RAG_DB_PATH=D:\UniRAGData\data\sqlite\rag-demo.db
VECMEM_RAW_MD_DIR=D:\UniRAGData\data\raw-md
```

保存后需要重启桌面端后端或 MCP 子进程。敏感 key 不进入 exe、asar、zip 或 installer。

## MCP 脚本安装位置

安装包会把 MCP stdio 启动脚本放到应用安装目录：

```txt
<install-dir>\resources\backend\scripts\run-mcp-server.ps1
```

Agent 可以直接配置该脚本作为 stdio 子进程入口。脚本会自动读取或创建同一个用户运行时配置：

```txt
%APPDATA%\UniRAG Local Tool\config\runtime.env
```

因此 Electron 控制台、REST 后端和 MCP stdio 默认共用同一个 SQLite 数据库和 raw-md 目录。

## 常用命令

检查配置：

```powershell
cd apps/console-web
npm run desktop:check
```

Electron 开发模式：

```powershell
npm run dev
npm run desktop:dev
```

目录打包，生成 `release/win-unpacked/`：

```powershell
npm run desktop:pack
```

安装包打包，生成 NSIS installer 和 portable：

```powershell
npm run desktop:installer
```

`desktop:installer` 等价于 `desktop:dist`。

## 正式 Windows 发布仍需要

- Windows 代码签名证书。
- electron-builder 的 `win.certificateFile` 或 CI 签名配置。
- 最终决定产物类型：NSIS installer、portable、MSI。
- 验证 SmartScreen、杀毒软件误报和安装目录权限。
- 如需脱离本机 Python 环境，需要后续把 FastAPI 后端做成 PyInstaller 可执行文件或 portable Python bundle。
- Windows 签名流程可后续参考 `E:\Codexprogram\workspace5-APG`。

## 正式 macOS 发布仍需要

- Apple Developer ID Application 证书。
- `CSC_LINK` / `CSC_KEY_PASSWORD` 或本机 Keychain 签名配置。
- notarization：Apple ID、app-specific password 或 App Store Connect API key。
- staple 验证。
- arm64/x64/universal 架构策略。

## 当前边界

- Electron 已能启动、复用、关闭本地 FastAPI 后端。
- MCP 脚本已能安装到应用目录并复用同一用户数据。
- 当前仍依赖用户电脑已有 Python 和项目 Python 依赖。
- 当前没有真实签名证书、notarization、自动更新和正式图标。
- 当前不做认证/授权/rate limit，仍建议只绑定 `127.0.0.1` 个人使用。

