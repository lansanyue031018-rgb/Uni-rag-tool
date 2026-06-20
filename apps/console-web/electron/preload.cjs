const { contextBridge } = require("electron");

function readArgument(name) {
  const prefix = `--${name}=`;
  const value = process.argv.find((arg) => arg.startsWith(prefix));
  return value ? value.slice(prefix.length) : undefined;
}

function normalizePlatform(platform) {
  if (platform === "win32") {
    return "windows";
  }
  if (platform === "darwin") {
    return "macos";
  }
  return "linux";
}

contextBridge.exposeInMainWorld("uniragDesktop", {
  apiBaseUrl:
    readArgument("unirag-api-base-url") ||
    process.env.UNIRAG_API_BASE_URL ||
    "http://127.0.0.1:8765",
  backendMode: readArgument("unirag-backend-mode") || "unknown",
  platform: normalizePlatform(process.platform),
});
