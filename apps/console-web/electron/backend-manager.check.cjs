const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const {
  ensureRuntimeLayout,
  isUniRagHealthPayload,
  parseEnvContent,
  resolveBackendRoot,
  resolveConfig,
} = require("./backend-manager.cjs");

function test(name, fn) {
  try {
    fn();
    console.log(`ok - ${name}`);
  } catch (error) {
    console.error(`not ok - ${name}`);
    console.error(error);
    process.exitCode = 1;
  }
}

test("parseEnvContent handles comments, export, and quotes", () => {
  assert.deepEqual(
    parseEnvContent(`
      # comment
      export VECCORE_CHUNK_SIZE=1200
      VECCORE_EMBEDDING_MODEL="Qwen/Qwen3-Embedding-8B"
      INVALID LINE
    `),
    {
      VECCORE_CHUNK_SIZE: "1200",
      VECCORE_EMBEDDING_MODEL: "Qwen/Qwen3-Embedding-8B",
    },
  );
});

test("resolveBackendRoot uses source root during local development", () => {
  const electronDir = path.join("repo", "apps", "console-web", "electron");
  assert.equal(
    resolveBackendRoot({
      electronDir,
      isPackaged: false,
      resourcesPath: path.join("unused", "resources"),
    }),
    path.resolve("repo"),
  );
});

test("resolveBackendRoot uses packaged resources backend directory", () => {
  assert.equal(
    resolveBackendRoot({
      electronDir: "unused",
      isPackaged: true,
      resourcesPath: path.join("release", "resources"),
    }),
    path.join("release", "resources", "backend"),
  );
});

test("resolveConfig pins local development data paths to source data directory", () => {
  const electronDir = path.join(__dirname);
  const config = resolveConfig({
    electronDir,
    env: {
      VECCORE_RAG_DB_PATH: "data/sqlite/test.db",
      VECCORE_GRAPH_RAG_DB_PATH: "data/sqlite/test-graph.db",
      VECCORE_RAW_MD_DIR: "data/raw-md",
    },
    isPackaged: false,
    resourcesPath: "unused",
  });
  const sourceRoot = path.resolve(electronDir, "..", "..", "..");
  assert.equal(config.baseUrl, "http://127.0.0.1:8765");
  assert.equal(
    config.env.VECCORE_RAG_DB_PATH,
    path.join(sourceRoot, "data", "sqlite", "rag-demo.db"),
  );
  assert.equal(
    config.env.VECCORE_GRAPH_RAG_DB_PATH,
    path.join(sourceRoot, "data", "sqlite", "graph-rag.db"),
  );
  assert.equal(config.env.VECCORE_RAW_MD_DIR, path.join(sourceRoot, "data", "raw-md"));
});

test("resolveConfig ignores local .env during local development", () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "unirag-local-env-"));
  const electronDir = path.join(root, "apps", "console-web", "electron");
  fs.mkdirSync(electronDir, { recursive: true });
  fs.writeFileSync(
    path.join(root, ".env"),
    "VECCORE_RAG_DB_PATH=data/sqlite/from-env.db\nVECCORE_GRAPH_RAG_DB_PATH=data/sqlite/from-env-graph.db\nVECCORE_RAW_MD_DIR=data/from-env-raw-md\n",
    "utf8",
  );

  const config = resolveConfig({
    electronDir,
    env: {},
    isPackaged: false,
    resourcesPath: "unused",
  });

  assert.equal(
    config.env.VECCORE_RAG_DB_PATH,
    path.join(root, "data", "sqlite", "rag-demo.db"),
  );
  assert.equal(
    config.env.VECCORE_GRAPH_RAG_DB_PATH,
    path.join(root, "data", "sqlite", "graph-rag.db"),
  );
  assert.equal(config.env.VECCORE_RAW_MD_DIR, path.join(root, "data", "raw-md"));
});

test("ensureRuntimeLayout creates packaged user runtime env", () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "unirag-backend-"));
  const backendRoot = path.join(root, "backend");
  const userDataDir = path.join(root, "user-data");
  fs.mkdirSync(backendRoot, { recursive: true });
  fs.writeFileSync(
    path.join(backendRoot, ".env.example"),
    "VECCORE_RAG_DB_PATH=data/sqlite/rag-demo.db\nVECCORE_GRAPH_RAG_DB_PATH=data/sqlite/graph-rag.db\nVECCORE_RAW_MD_DIR=data/raw-md\n",
    "utf8",
  );

  const layout = ensureRuntimeLayout({ isPackaged: true, userDataDir }, backendRoot);

  assert.equal(fs.existsSync(layout.runtimeEnvPath), true);
  const content = fs.readFileSync(layout.runtimeEnvPath, "utf8");
  assert.match(content, /VECCORE_RAG_DB_PATH=.*rag-demo\.db/);
  assert.match(content, /VECCORE_GRAPH_RAG_DB_PATH=.*graph-rag\.db/);
  assert.match(content, /VECCORE_RAW_MD_DIR=.*raw-md/);
});

test("resolveConfig resolves packaged relative data paths under userData", () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "unirag-config-"));
  const backendRoot = path.join(root, "resources", "backend");
  const userDataDir = path.join(root, "user-data");
  fs.mkdirSync(backendRoot, { recursive: true });
  fs.mkdirSync(path.join(userDataDir, "config"), { recursive: true });
  fs.writeFileSync(
    path.join(userDataDir, "config", "runtime.env"),
    "VECCORE_RAG_DB_PATH=data/sqlite/custom.db\nVECCORE_GRAPH_RAG_DB_PATH=data/sqlite/custom-graph.db\nVECCORE_RAW_MD_DIR=data/raw-md\n",
    "utf8",
  );

  const config = resolveConfig({
    electronDir: "unused",
    env: {},
    isPackaged: true,
    resourcesPath: path.join(root, "resources"),
    userDataDir,
  });

  assert.equal(
    config.env.VECCORE_RAG_DB_PATH,
    path.join(userDataDir, "data", "sqlite", "custom.db"),
  );
  assert.equal(
    config.env.VECCORE_GRAPH_RAG_DB_PATH,
    path.join(userDataDir, "data", "sqlite", "custom-graph.db"),
  );
  assert.equal(config.env.VECCORE_RAW_MD_DIR, path.join(userDataDir, "data", "raw-md"));
});

test("resolveConfig supplies graph DB default for older packaged runtime env", () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "unirag-old-runtime-"));
  const backendRoot = path.join(root, "resources", "backend");
  const userDataDir = path.join(root, "user-data");
  fs.mkdirSync(backendRoot, { recursive: true });
  fs.mkdirSync(path.join(userDataDir, "config"), { recursive: true });
  fs.writeFileSync(
    path.join(userDataDir, "config", "runtime.env"),
    "VECCORE_RAG_DB_PATH=data/sqlite/custom.db\nVECCORE_RAW_MD_DIR=data/raw-md\n",
    "utf8",
  );

  const config = resolveConfig({
    electronDir: "unused",
    env: {},
    isPackaged: true,
    resourcesPath: path.join(root, "resources"),
    userDataDir,
  });

  assert.equal(
    config.env.VECCORE_GRAPH_RAG_DB_PATH,
    path.join(userDataDir, "data", "sqlite", "graph-rag.db"),
  );
});

test("isUniRagHealthPayload identifies console API health", () => {
  assert.equal(
    isUniRagHealthPayload({
      status: "ok",
      registry: { count: 1, categories: ["retrieval"] },
      active_modules: { retrieval: "semantic_search" },
    }),
    true,
  );
  assert.equal(isUniRagHealthPayload({ status: "ok" }), false);
});
