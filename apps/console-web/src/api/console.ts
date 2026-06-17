import type { ModulesResponse, RegistryHealth } from "./types";

function endpoint(baseUrl: string, path: string): string {
  return `${baseUrl}${path}`;
}

async function requestJson<T>(url: string): Promise<T> {
  const response = await fetch(url, {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new Error(`Console API request failed (${response.status})`);
  }
  return (await response.json()) as T;
}

export function fetchConsoleHealth(baseUrl: string): Promise<RegistryHealth> {
  return requestJson<RegistryHealth>(endpoint(baseUrl, "/health"));
}

export function fetchModules(baseUrl: string): Promise<ModulesResponse> {
  return requestJson<ModulesResponse>(endpoint(baseUrl, "/api/modules"));
}
