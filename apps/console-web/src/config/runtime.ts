interface ApiBaseUrlSources {
  desktopApiBaseUrl?: string;
  envApiBaseUrl?: string;
}

function normalizeBaseUrl(value?: string): string {
  return value?.trim().replace(/\/+$/, "") ?? "";
}

export function resolveApiBaseUrl(sources: ApiBaseUrlSources): string {
  return normalizeBaseUrl(
    sources.desktopApiBaseUrl || sources.envApiBaseUrl,
  );
}

export const runtimeConfig = {
  apiBaseUrl: resolveApiBaseUrl({
    desktopApiBaseUrl: window.uniragDesktop?.apiBaseUrl,
    envApiBaseUrl: import.meta.env.VITE_API_BASE_URL,
  }),
  backendMode: window.uniragDesktop?.backendMode ?? "unknown",
  runtime: window.uniragDesktop ? "electron" : "browser",
} as const;
