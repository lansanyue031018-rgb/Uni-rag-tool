import { defineConfig, loadEnv } from "vite";
import vue from "@vitejs/plugin-vue";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const proxyTarget =
    process.env.VITE_API_PROXY_TARGET?.trim() ||
    env.VITE_API_PROXY_TARGET?.trim() ||
    "http://127.0.0.1:8765";

  return {
    base: "./",
    plugins: [vue()],
    build: {
      rollupOptions: {
        onwarn(warning, defaultHandler) {
          const warningFile = String(warning.loc?.file ?? warning.id ?? "");
          if (
            warning.code === "INVALID_ANNOTATION" &&
            warningFile.includes("@vueuse/core")
          ) {
            return;
          }
          defaultHandler(warning);
        },
      },
    },
    server: {
      host: "127.0.0.1",
      port: 5173,
      proxy: {
        "/api": proxyTarget,
        "/health": proxyTarget,
      },
    },
    preview: {
      host: "127.0.0.1",
      port: 4173,
      proxy: {
        "/api": proxyTarget,
        "/health": proxyTarget,
      },
    },
    test: {
      environment: "jsdom",
      globals: true,
      setupFiles: ["./src/test/setup.ts"],
    },
  };
});
