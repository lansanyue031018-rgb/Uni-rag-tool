const { app, BrowserWindow, shell } = require("electron");
const path = require("node:path");

const { createBackendManager } = require("./backend-manager.cjs");

const isDev = process.env.VITE_DEV_SERVER_URL || process.env.UNIRAG_DEV_SERVER_URL;
let backendManager;

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function backendErrorHtml(error) {
  const message = escapeHtml(error?.message || error || "Unknown backend error");
  return `<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="utf-8" />
    <title>UniRAG backend failed</title>
    <style>
      body {
        margin: 0;
        font-family: "Segoe UI", Arial, sans-serif;
        background: #111827;
        color: #e5e7eb;
      }
      main {
        max-width: 820px;
        margin: 72px auto;
        padding: 32px;
        background: #1f2937;
        border: 1px solid #374151;
        border-radius: 16px;
      }
      code, pre {
        color: #bfdbfe;
        white-space: pre-wrap;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>UniRAG 后端启动失败</h1>
      <p>Electron 已启动，但本�?FastAPI 后端没有就绪�?/p>
      <pre>${message}</pre>
      <p>可先在项目根目录手动验证�?/p>
      <code>python -m uvicorn veccore.console_api.app:app --host 127.0.0.1 --port 8765</code>
      <p>后端日志位于 Electron userData 目录下的 <code>logs/backend.log</code>�?/p>
    </main>
  </body>
</html>`;
}

function createWindow(backendResult) {
  const win = new BrowserWindow({
    width: 1280,
    height: 860,
    minWidth: 1100,
    minHeight: 720,
    title: "UniRAG Local Tool",
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      additionalArguments: [
        `--unirag-api-base-url=${backendResult.baseUrl}`,
        `--unirag-backend-mode=${backendResult.mode}`,
      ],
      nodeIntegration: false,
      contextIsolation: true,
      sandbox: true,
    },
  });

  win.webContents.setWindowOpenHandler(({ url }) => {
    void shell.openExternal(url);
    return { action: "deny" };
  });

  if (isDev) {
    void win.loadURL(String(isDev));
  } else {
    void win.loadFile(path.join(__dirname, "..", "dist", "index.html"));
  }
}

function createErrorWindow(error) {
  const win = new BrowserWindow({
    width: 960,
    height: 680,
    title: "UniRAG Backend Error",
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      sandbox: true,
    },
  });
  void win.loadURL(
    `data:text/html;charset=utf-8,${encodeURIComponent(backendErrorHtml(error))}`,
  );
}

app.whenReady().then(async () => {
  const userDataDir = process.env.UNIRAG_USER_DATA_DIR || app.getPath("userData");
  backendManager = createBackendManager({
    electronDir: __dirname,
    env: process.env,
    isPackaged: app.isPackaged,
    logDir: path.join(userDataDir, "logs"),
    resourcesPath: process.resourcesPath,
    userDataDir,
  });
  try {
    const backendResult = await backendManager.ensureStarted();
    process.env.UNIRAG_API_BASE_URL = backendResult.baseUrl;
    createWindow(backendResult);
  } catch (error) {
    createErrorWindow(error);
  }

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      const baseUrl = process.env.UNIRAG_API_BASE_URL || "http://127.0.0.1:8765";
      createWindow({ baseUrl, mode: "reused" });
    }
  });
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") {
    app.quit();
  }
});

app.on("before-quit", async (event) => {
  if (!backendManager) {
    return;
  }
  event.preventDefault();
  const manager = backendManager;
  backendManager = undefined;
  await manager.stop();
  app.quit();
});
