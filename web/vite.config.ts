import vue from "@vitejs/plugin-vue";
import { fileURLToPath } from "node:url";
import { existsSync, readFileSync } from "node:fs";
import { defineConfig, lazyPlugins } from "vite-plus";
import type { Plugin } from "vite";

// Absolute path to the shared metrics file produced by core/verify.py --record.
const METRICS = fileURLToPath(new URL("../metrics/runs.json", import.meta.url));
const EMPTY = JSON.stringify({ schema_version: 1, runs: [] });

function readMetrics(): string {
  return existsSync(METRICS) ? readFileSync(METRICS, "utf8") : EMPTY;
}

/**
 * Serves ../metrics/runs.json at /data/runs.json during dev (live, no cache) and
 * emits it into dist/data/runs.json at build time, so the Vue app reads the shared
 * metrics with zero manual copying. Recording a new run (core/verify.py --record)
 * shows up on the next page load of the dev server.
 */
function qspMetrics(): Plugin {
  return {
    name: "qsp-metrics",
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        if (!req.url || req.url.split("?")[0] !== "/data/runs.json") return next();
        res.setHeader("Content-Type", "application/json");
        res.setHeader("Cache-Control", "no-store");
        res.end(readMetrics());
      });
    },
    generateBundle() {
      this.emitFile({ type: "asset", fileName: "data/runs.json", source: readMetrics() });
    },
  };
}

// https://vite.dev/config/
export default defineConfig({
  fmt: {},
  lint: {
    jsPlugins: [{ name: "vite-plus", specifier: "vite-plus/oxlint-plugin" }],
    rules: { "vite-plus/prefer-vite-plus-imports": "error" },
    options: { typeAware: true, typeCheck: true },
  },
  plugins: lazyPlugins(() => [vue(), qspMetrics()]),
});
