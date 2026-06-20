const { contextBridge } = require("electron");

contextBridge.exposeInMainWorld("uniragDesktop", {
  apiBaseUrl: process.env.UNIRAG_API_BASE_URL || "http://127.0.0.1:8765",
});
