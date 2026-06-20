/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string;
  readonly VITE_API_PROXY_TARGET?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

interface UniRagDesktopBridge {
  apiBaseUrl?: string;
  backendMode?: "reused" | "started" | "unknown";
  platform?: "windows" | "macos" | "linux";
}

interface Window {
  uniragDesktop?: UniRagDesktopBridge;
}
