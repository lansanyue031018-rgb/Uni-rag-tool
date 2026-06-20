const fs = require("node:fs");
const path = require("node:path");

const root = path.resolve(__dirname, "..");
const pkg = JSON.parse(fs.readFileSync(path.join(root, "package.json"), "utf8"));

const required = [
  ["main", "electron/main.cjs"],
  ["author", "lansanyue"],
  ["build.appId", "com.lansanyue.unirag"],
  ["build.productName", "UniRAG Local Tool"],
  ["build.icon", "build/icon.png"],
  ["build.win.icon", "build/icon.ico"],
  ["build.nsis.installerIcon", "build/icon.ico"],
  ["build.nsis.uninstallerIcon", "build/icon.ico"],
];

function get(obj, dotted) {
  return dotted.split(".").reduce((value, key) => value && value[key], obj);
}

const failures = [];
for (const [key, expected] of required) {
  const actual = get(pkg, key);
  if (actual !== expected) {
    failures.push(`${key}: expected ${expected}, got ${actual}`);
  }
}

for (const relativePath of [
  "electron/main.cjs",
  "electron/preload.cjs",
  "electron/backend-manager.cjs",
  "build/icon.png",
  "build/icon.ico",
]) {
  if (!fs.existsSync(path.join(root, relativePath))) {
    failures.push(`missing ${relativePath}`);
  }
}

if (!pkg.devDependencies?.electron || !pkg.devDependencies?.["electron-builder"]) {
  failures.push("electron and electron-builder must be devDependencies");
}

const resources = pkg.build?.extraResources || [];
const requiredResources = [
  "../../veccore",
  "../../database/migrations",
  "../../.env.example",
  "../../scripts",
];
for (const from of requiredResources) {
  if (!resources.some((resource) => resource.from === from)) {
    failures.push(`missing extraResources entry: ${from}`);
  }
}

const scriptsResource = resources.find((resource) => resource.from === "../../scripts");
for (const scriptName of ["load-env.ps1", "run-mcp-server.ps1"]) {
  if (!scriptsResource?.filter?.includes(scriptName)) {
    failures.push(`missing packaged MCP script: ${scriptName}`);
  }
}

if (pkg.build?.nsis?.oneClick !== false) {
  failures.push("build.nsis.oneClick must be false for installer directory selection");
}
if (pkg.build?.nsis?.allowToChangeInstallationDirectory !== true) {
  failures.push("build.nsis.allowToChangeInstallationDirectory must be true");
}

if (failures.length > 0) {
  console.error("Electron packaging config check failed:");
  for (const failure of failures) {
    console.error(`- ${failure}`);
  }
  process.exit(1);
}

console.log("Electron packaging config is ready for unsigned local builds.");
