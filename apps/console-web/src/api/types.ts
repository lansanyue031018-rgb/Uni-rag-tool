export type ModuleStatus =
  | "stable"
  | "experimental"
  | "coming_soon"
  | "disabled";

export interface ModuleInfo {
  id: string;
  name: string;
  category: string;
  status: ModuleStatus;
  description: string;
  config_schema: Record<string, unknown>;
  capabilities: string[];
}

export interface RegistryHealth {
  status: string;
  registry: {
    count: number;
    categories: string[];
  };
  active_modules: Record<string, string>;
}

export interface ModulesResponse {
  ok: boolean;
  category: string | null;
  categories: string[];
  modules: ModuleInfo[];
  count: number;
  active_modules: Record<string, string>;
}
