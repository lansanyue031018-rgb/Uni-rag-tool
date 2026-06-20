const assert = require("node:assert/strict");
const path = require("node:path");

const {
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
      export VECMEM_CHUNK_SIZE=1200
      VECMEM_EMBEDDING_MODEL="Qwen/Qwen3-Embedding-8B"
      INVALID LINE
    `),
    {
      VECMEM_CHUNK_SIZE: "1200",
      VECMEM_EMBEDDING_MODEL: "Qwen/Qwen3-Embedding-8B",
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

test("resolveConfig normalizes local data paths", () => {
  const electronDir = path.join(__dirname);
  const config = resolveConfig({
    electronDir,
    env: {
      VECMEM_RAG_DB_PATH: "data/sqlite/test.db",
      VECMEM_RAW_MD_DIR: "data/raw-md",
    },
    isPackaged: false,
    resourcesPath: "unused",
  });
  assert.equal(config.baseUrl, "http://127.0.0.1:8765");
  assert.equal(path.isAbsolute(config.env.VECMEM_RAG_DB_PATH), true);
  assert.equal(path.isAbsolute(config.env.VECMEM_RAW_MD_DIR), true);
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
