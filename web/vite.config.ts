import vue from "@vitejs/plugin-vue";
import tailwindcss from "@tailwindcss/vite";
import { fileURLToPath } from "node:url";
import { existsSync, readFileSync } from "node:fs";
import { defineConfig, lazyPlugins } from "vite-plus";
import type { Plugin } from "vite";

// Absolute path to the shared metrics file produced by core/verify.py --record.
const METRICS = fileURLToPath(new URL("../metrics/runs.json", import.meta.url));
const EMPTY = JSON.stringify({ schema_version: 1, runs: [] });
// Warm N-digit sweep produced by core/sweep.py --record (per-language, per-digit-bucket timings).
const SWEEP = fileURLToPath(new URL("../metrics/sweep.json", import.meta.url));
// Quick bench (core/sweep.py --quick --record): sparse anchor digits x rotated seeds; empty until recorded.
const SWEEP_QUICK = fileURLToPath(new URL("../metrics/sweep-quick.json", import.meta.url));
const EMPTY_SWEEP = JSON.stringify({ schema_version: 1, languages: {}, vectors: [] });
// Real-implementation traces produced by core/trace.py (replayed by the Algorithm page).
const TRACES = fileURLToPath(new URL("../metrics/traces.json", import.meta.url));
const EMPTY_TRACES = JSON.stringify({ schema_version: 1, spec_version: 1, traces: [] });
// Hand-maintained algorithm/language changelog (core/log_entry.py), shown on the Log tab.
const CHANGELOG = fileURLToPath(new URL("../metrics/changelog.json", import.meta.url));
const EMPTY_CHANGELOG = JSON.stringify({ schema_version: 1, entries: [] });

function readMetrics(): string {
  return existsSync(METRICS) ? readFileSync(METRICS, "utf8") : EMPTY;
}
function readSweep(): string {
  return existsSync(SWEEP) ? readFileSync(SWEEP, "utf8") : EMPTY_SWEEP;
}
function readSweepQuick(): string {
  return existsSync(SWEEP_QUICK) ? readFileSync(SWEEP_QUICK, "utf8") : EMPTY_SWEEP;
}
function readTraces(): string {
  return existsSync(TRACES) ? readFileSync(TRACES, "utf8") : EMPTY_TRACES;
}
function readChangelog(): string {
  return existsSync(CHANGELOG) ? readFileSync(CHANGELOG, "utf8") : EMPTY_CHANGELOG;
}

const DATA: Record<string, () => string> = {
  "/data/runs.json": readMetrics,
  "/data/sweep.json": readSweep,
  "/data/sweep-quick.json": readSweepQuick,
  "/data/traces.json": readTraces,
  "/data/changelog.json": readChangelog,
};

/**
 * Serves metrics/{runs,traces,changelog}.json at /data/*.json during dev (live, no cache) and
 * emits it into dist/data/runs.json at build time, so the Vue app reads the shared
 * metrics with zero manual copying. Recording a new run (core/verify.py --record)
 * shows up on the next page load of the dev server.
 */
function qspMetrics(): Plugin {
  return {
    name: "qsp-metrics",
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const path = req.url?.split("?")[0] ?? "";
        const read = DATA[path];
        if (!read) return next();
        res.setHeader("Content-Type", "application/json");
        res.setHeader("Cache-Control", "no-store");
        res.end(read());
      });
    },
    generateBundle() {
      for (const [path, read] of Object.entries(DATA)) {
        this.emitFile({ type: "asset", fileName: path.slice(1), source: read() });
      }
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
  plugins: lazyPlugins(() => [vue(), tailwindcss(), qspMetrics()]),
});
