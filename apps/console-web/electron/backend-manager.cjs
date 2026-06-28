const fs = require("node:fs");
const http = require("node:http");
const https = require("node:https");
const path = require("node:path");
const { spawn } = require("node:child_process");

const DEFAULT_HOST = "127.0.0.1";
const DEFAULT_PORT = 8765;
const DEFAULT_HEALTH_TIMEOUT_SECONDS = 30;
const USER_RUNTIME_ENV_RELATIVE_PATH = path.join("config", "runtime.env");

function parseEnvContent(content) {
  const values = {};
  for (const rawLine of content.split(/\r?\n/)) {
    let line = rawLine.trim();
    if (!line || line.startsWith("#")) {
      continue;
    }
    if (line.startsWith("export ")) {
      line = line.slice(7).trim();
    }
    const separator = line.indexOf("=");
    if (separator <= 0) {
      continue;
    }
    const name = line.slice(0, separator).trim();
    let value = line.slice(separator + 1).trim();
    if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(name)) {
      continue;
    }
    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }
    values[name] = value;
  }
  return values;
}

function serializeEnv(values) {
  return `${Object.entries(values)
    .map(([name, value]) => `${name}=${String(value ?? "")}`)
    .join("\n")}\n`;
}

function readEnvFile(rootDir, runtimeEnvPath, options = {}) {
  const includeLocalEnv = options.includeLocalEnv !== false;
  const envPath = path.join(rootDir, ".env");
  const examplePath = path.join(rootDir, ".env.example");
  const selectedPath =
    runtimeEnvPath && fs.existsSync(runtimeEnvPath)
      ? runtimeEnvPath
      : includeLocalEnv && fs.existsSync(envPath)
        ? envPath
        : examplePath;
  if (!fs.existsSync(selectedPath)) {
    return { path: selectedPath, values: {} };
  }
  return {
    path: selectedPath,
    values: parseEnvContent(fs.readFileSync(selectedPath, "utf8")),
  };
}

function ensureRuntimeLayout(options, backendRoot) {
  const userDataDir = options.userDataDir || backendRoot;
  const configDir = path.join(userDataDir, "config");
  const dataDir = path.join(userDataDir, "data");
  const logDir = path.join(userDataDir, "logs");
  const runtimeEnvPath = path.join(userDataDir, USER_RUNTIME_ENV_RELATIVE_PATH);
  fs.mkdirSync(configDir, { recursive: true });
  fs.mkdirSync(path.join(dataDir, "sqlite"), { recursive: true });
  fs.mkdirSync(path.join(dataDir, "raw-md"), { recursive: true });
  fs.mkdirSync(logDir, { recursive: true });

  if (options.isPackaged && !fs.existsSync(runtimeEnvPath)) {
    const examplePath = path.join(backendRoot, ".env.example");
    const exampleValues = fs.existsSync(examplePath)
      ? parseEnvContent(fs.readFileSync(examplePath, "utf8"))
      : {};
    const defaults = {
      ...exampleValues,
      VECCORE_RAG_DB_PATH: path.join(dataDir, "sqlite", "rag-demo.db"),
      VECCORE_GRAPH_RAG_DB_PATH: path.join(dataDir, "sqlite", "graph-rag.db"),
      VECCORE_RAW_MD_DIR: path.join(dataDir, "raw-md"),
    };
    fs.writeFileSync(runtimeEnvPath, serializeEnv(defaults), "utf8");
  }

  return {
    configDir,
    dataDir,
    logDir,
    runtimeEnvPath: options.isPackaged ? runtimeEnvPath : undefined,
    userDataDir,
  };
}

function resolveBackendRoot(options) {
  if (options.isPackaged) {
    return path.join(options.resourcesPath, "backend");
  }
  return path.resolve(options.electronDir, "..", "..", "..");
}

function resolveConfig(options) {
  const backendRoot = resolveBackendRoot(options);
  const layout = ensureRuntimeLayout(options, backendRoot);
  const envFile = readEnvFile(backendRoot, layout.runtimeEnvPath, {
    includeLocalEnv: Boolean(options.isPackaged),
  });
  const inheritedEnv = options.env || process.env;
  const env = { ...inheritedEnv };

  for (const [name, value] of Object.entries(envFile.values)) {
    if (env[name] === undefined || env[name] === "") {
      env[name] = value;
    }
  }

  const host = env.UNIRAG_BACKEND_HOST || DEFAULT_HOST;
  const port = Number(env.UNIRAG_BACKEND_PORT || DEFAULT_PORT);
  const baseUrl = env.UNIRAG_API_BASE_URL || `http://${host}:${port}`;
  const healthUrl = `${baseUrl.replace(/\/+$/, "")}/health`;
  const pythonExecutable =
    env.UNIRAG_PYTHON_EXECUTABLE ||
    env.VECCORE_DESKTOP_PYTHON_EXECUTABLE ||
    "python";
  const healthTimeoutSeconds = Number(
    env.UNIRAG_BACKEND_HEALTH_TIMEOUT_SECONDS ||
      DEFAULT_HEALTH_TIMEOUT_SECONDS,
  );

  if (!options.isPackaged) {
    env.VECCORE_RAG_DB_PATH = path.join(backendRoot, "data", "sqlite", "rag-demo.db");
    env.VECCORE_GRAPH_RAG_DB_PATH = path.join(
      backendRoot,
      "data",
      "sqlite",
      "graph-rag.db",
    );
    env.VECCORE_RAW_MD_DIR = path.join(backendRoot, "data", "raw-md");
  } else {
    env.VECCORE_RAG_DB_PATH =
      env.VECCORE_RAG_DB_PATH || path.join(layout.dataDir, "sqlite", "rag-demo.db");
    env.VECCORE_GRAPH_RAG_DB_PATH =
      env.VECCORE_GRAPH_RAG_DB_PATH ||
      path.join(layout.dataDir, "sqlite", "graph-rag.db");
    env.VECCORE_RAW_MD_DIR =
      env.VECCORE_RAW_MD_DIR || path.join(layout.dataDir, "raw-md");
  }

  const runtimePathRoot = options.isPackaged ? layout.userDataDir : backendRoot;
  normalizeRelativePath(env, "VECCORE_RAG_DB_PATH", runtimePathRoot);
  normalizeRelativePath(env, "VECCORE_GRAPH_RAG_DB_PATH", runtimePathRoot);
  normalizeRelativePath(env, "VECCORE_RAW_MD_DIR", runtimePathRoot);
  if (layout.runtimeEnvPath) {
    env.VECCORE_RUNTIME_CONFIG_PATH = layout.runtimeEnvPath;
  }
  env.UNIRAG_USER_DATA_DIR = layout.userDataDir;
  env.UNIRAG_DATA_DIR = layout.dataDir;
  env.UNIRAG_LOG_DIR = layout.logDir;

  return {
    backendRoot,
    baseUrl: baseUrl.replace(/\/+$/, ""),
    env,
    envFilePath: envFile.path,
    healthTimeoutMs: Math.max(1, healthTimeoutSeconds) * 1000,
    healthUrl,
    host,
    layout,
    port,
    pythonExecutable,
  };
}

function normalizeRelativePath(env, name, rootDir) {
  const value = env[name];
  if (value && !path.isAbsolute(value)) {
    env[name] = path.join(rootDir, value);
  }
}

function isUniRagHealthPayload(payload) {
  return Boolean(
    payload &&
      payload.status === "ok" &&
      payload.registry &&
      typeof payload.registry === "object" &&
      payload.active_modules &&
      typeof payload.active_modules === "object",
  );
}

function requestJson(url, timeoutMs = 1000) {
  return new Promise((resolve) => {
    const client = url.startsWith("https:") ? https : http;
    const req = client.get(url, { timeout: timeoutMs }, (res) => {
      let body = "";
      res.setEncoding("utf8");
      res.on("data", (chunk) => {
        body += chunk;
      });
      res.on("end", () => {
        let payload = undefined;
        try {
          payload = body ? JSON.parse(body) : undefined;
        } catch {
          payload = undefined;
        }
        resolve({ ok: res.statusCode === 200, statusCode: res.statusCode, payload });
      });
    });
    req.on("timeout", () => {
      req.destroy(new Error("Health request timed out"));
    });
    req.on("error", (error) => {
      resolve({ ok: false, error });
    });
  });
}

function appendProcessOutput(stream, logStream) {
  stream.on("data", (chunk) => {
    logStream.write(chunk);
  });
}

function createBackendManager(options) {
  const config = resolveConfig(options);
  const logDir = options.logDir || config.layout.logDir;
  const logPath = path.join(logDir, "backend.log");
  let child = null;
  let startedByElectron = false;
  let stopping = false;

  async function ensureStarted() {
    fs.mkdirSync(logDir, { recursive: true });
    const existing = await requestJson(config.healthUrl, 1000);
    if (existing.ok && isUniRagHealthPayload(existing.payload)) {
      return {
        baseUrl: config.baseUrl,
        logPath,
        mode: "reused",
        pid: undefined,
      };
    }
    if (existing.ok) {
      throw new Error(
        `Port ${config.port} is already serving a non-UniRAG /health endpoint.`,
      );
    }
    if (existing.statusCode !== undefined) {
      throw new Error(
        `Port ${config.port} responded to /health with HTTP ${existing.statusCode}; it is not a healthy UniRAG backend.`,
      );
    }
    if (existing.error && existing.error.code !== "ECONNREFUSED") {
      throw new Error(
        `Port ${config.port} is not available for UniRAG backend startup: ${existing.error.message}`,
      );
    }

    if (!fs.existsSync(path.join(config.backendRoot, "veccore"))) {
      throw new Error(`Backend source not found: ${config.backendRoot}`);
    }

    const logStream = fs.createWriteStream(logPath, { flags: "a" });
    logStream.write(
      `\n[${new Date().toISOString()}] Starting UniRAG backend from ${config.backendRoot}\n`,
    );
    logStream.write(`[env] ${config.envFilePath}\n`);

    child = spawn(
      config.pythonExecutable,
      [
        "-m",
        "uvicorn",
        "veccore.console_api.app:app",
        "--host",
        config.host,
        "--port",
        String(config.port),
      ],
      {
        cwd: config.backendRoot,
        env: config.env,
        stdio: ["ignore", "pipe", "pipe"],
        windowsHide: true,
      },
    );
    startedByElectron = true;
    appendProcessOutput(child.stdout, logStream);
    appendProcessOutput(child.stderr, logStream);
    child.once("exit", (code, signal) => {
      logStream.write(
        `[${new Date().toISOString()}] Backend exited code=${code} signal=${signal}\n`,
      );
      logStream.end();
    });

    await waitForReady(config.healthUrl, config.healthTimeoutMs, () => child);
    return {
      baseUrl: config.baseUrl,
      logPath,
      mode: "started",
      pid: child.pid,
    };
  }

  async function stop() {
    if (!startedByElectron || !child || stopping || child.exitCode !== null) {
      return;
    }
    stopping = true;
    child.kill();
    await new Promise((resolve) => {
      const timer = setTimeout(resolve, 3000);
      child.once("exit", () => {
        clearTimeout(timer);
        resolve();
      });
    });
    if (child.exitCode === null) {
      child.kill("SIGKILL");
    }
  }

  return {
    config,
    ensureStarted,
    stop,
  };
}

async function waitForReady(healthUrl, timeoutMs, getChild) {
  const startedAt = Date.now();
  let lastError = "backend is not ready";
  while (Date.now() - startedAt < timeoutMs) {
    const child = getChild();
    if (child && child.exitCode !== null) {
      throw new Error(`Backend exited before becoming ready: ${child.exitCode}`);
    }
    const result = await requestJson(healthUrl, 1000);
    if (result.ok && isUniRagHealthPayload(result.payload)) {
      return;
    }
    if (result.ok) {
      lastError = "health endpoint did not return UniRAG payload";
    } else if (result.error) {
      lastError = result.error.message;
    }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error(`FastAPI did not become ready at ${healthUrl}: ${lastError}`);
}

module.exports = {
  createBackendManager,
  ensureRuntimeLayout,
  isUniRagHealthPayload,
  parseEnvContent,
  readEnvFile,
  resolveBackendRoot,
  resolveConfig,
};
