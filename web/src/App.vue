<script setup lang="ts">
import { useRoute, useRouter } from 'vue-router';
import { FULL_DATASET_URL, useMetrics } from '@/useData';
import { setDetailedMode, useDetailedMode } from '@/useDetailedMode';
import { useTheme } from '@/useTheme';

const PAGES = [
  { path: '/', label: 'Home' },
  { path: '/variants', label: 'Variants' },
  { path: '/algorithm', label: 'Algorithm' },
  { path: '/white-paper', label: 'White Paper' },
] as const;
type PagePath = (typeof PAGES)[number]['path'];

const route = useRoute();
const router = useRouter();
const { theme, toggle } = useTheme();
const { loadMetrics } = useMetrics();
const { detailed } = useDetailedMode();

/**
 * Re-validates the data bundle (runs, sweep and quick bench) against the server; the current
 * results stay on screen and only change if the bundle did.
 */
async function refresh() {
  await loadMetrics(true);
}

/**
 * Switches page (pushes a history entry); the target page starts with a clean query.
 */
function go(path: PagePath) {
  if (route.name !== path) router.push(path);
}
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <div class="brand">
        <span class="brand-mark"></span>
        <span class="brand-name">QSP</span>
      </div>
      <nav class="pages" aria-label="Top-level pages">
        <button
          v-for="p in PAGES"
          :key="p.path"
          :class="{ active: route.name === p.path }"
          @click="go(p.path)"
        >
          {{ p.label }}
        </button>
      </nav>
      <div class="spacer"></div>
      <button
        v-if="route.name === '/'"
        class="refresh-btn"
        :class="{ hidden: !detailed }"
        :aria-hidden="!detailed || undefined"
        :tabindex="detailed ? 0 : -1"
        title="Check for newly recorded runs, sweep and quick-bench results"
        @click="refresh"
      >
        ↻ Refresh
      </button>
      <button
        v-if="route.name === '/' || route.name === '/variants' || route.name === '/algorithm'"
        class="detailed-toggle"
        :class="{ active: detailed }"
        :aria-pressed="detailed"
        title="Detailed mode: show the extra filters, engineering notes and testing detail on Home and Variants, and the full explanations and callouts on Algorithm"
        @click="setDetailedMode(!detailed)"
      >
        <span class="detailed-dot" aria-hidden="true">{{ detailed ? '◉' : '○' }}</span>
        Detailed
      </button>
      <button
        :title="'Switch to ' + (theme === 'dark' ? 'light' : 'dark') + ' theme'"
        @click="toggle"
      >
        {{ theme === 'dark' ? '☀' : '☾' }} {{ theme === 'dark' ? 'Light' : 'Dark' }}
      </button>
    </header>

    <RouterView />

    <footer v-if="route.name === '/' && detailed" class="foot">
      Data: <code>metrics/runs.json</code> (<code>core/verify.py --record</code>) ·
      <code>metrics/sweep.json</code> (<code>core/sweep.py --record</code>) ·
      <code>metrics/sweep-quick.json</code> (<code>core/sweep.py --quick --record</code>) · built
      with Vite+ &amp; Vue 3 ·
      <a :href="FULL_DATASET_URL" download="qsp-dataset-full.json" rel="noopener"
        >Download full dataset</a
      >
    </footer>
    <footer v-else-if="route.name === '/'" class="foot">
      QSP — Quadratic Sieve Portable · one Quadratic Sieve algorithm, ported across many language
      runtimes · built with Vite+ &amp; Vue 3 ·
      <a :href="FULL_DATASET_URL" download="qsp-dataset-full.json" rel="noopener"
        >Download full dataset</a
      >
    </footer>
    <footer v-else-if="route.name === '/algorithm'" class="foot">
      Data: <code>metrics/traces.json</code> · regenerate with <code>core/trace.py</code> (real
      <code>langs/python</code> runs) · built with Vite+ &amp; Vue 3
    </footer>
    <footer v-else-if="route.name === '/variants'" class="foot">
      Data: <code>metrics/runs.json</code> · <code>metrics/sweep.json</code> · tree from
      <code>core/langs.json</code> and <code>langs/*/build.sh</code> · built with Vite+ &amp; Vue 3
    </footer>
    <footer v-else-if="route.name === '/white-paper'" class="foot">
      QSP — Quadratic Sieve Portable · draft white-paper outline · built with Vite+ &amp; Vue 3
    </footer>
    <footer v-else class="foot">
      Data: <code>metrics/changelog.json</code> · append with <code>core/log_entry.py</code> · built
      with Vite+ &amp; Vue 3
    </footer>
  </div>
</template>

<style scoped>
.refresh-btn.hidden {
  visibility: hidden;
  pointer-events: none;
}
/* Same width for ○ and ◉ so the toggle does not shift when Detailed is switched. */
.detailed-dot {
  display: inline-block;
  width: 1.1em;
  text-align: center;
}
.detailed-toggle.active {
  background: var(--accent-soft);
  border-color: var(--accent);
  color: var(--accent);
}
.topbar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 20px 0 18px;
}
.brand {
  display: flex;
  align-items: baseline;
  gap: 8px;
}
.brand-mark {
  width: 14px;
  height: 14px;
  border-radius: 4px;
  background: var(--accent);
  align-self: center;
}
.brand-name {
  font-size: 18px;
  font-weight: 750;
  letter-spacing: -0.02em;
}
.pages {
  display: inline-flex;
  gap: 4px;
  margin-left: 18px;
  padding: 3px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--bg-elev);
}
.pages button {
  border: none;
  background: transparent;
  padding: 5px 16px;
  font-weight: 600;
}
.pages button.active {
  background: var(--accent-soft);
  color: var(--accent);
}
/* Five nav items no longer fit on one row beside the brand and theme button on phones: on narrow
   screens the nav moves to its own second row, and the fixed top-bar height grows to match. */
@media (max-width: 600px) {
  :global(:root) {
    --nav-h: 96px;
  }
  .topbar {
    flex-wrap: wrap;
    align-content: center;
    row-gap: 6px;
  }
  .refresh-btn.hidden {
    display: none;
  }
  .pages {
    order: 10;
    flex: 1 0 100%;
    justify-content: space-between;
    gap: 2px;
    margin-left: 0;
    overflow-x: auto;
    scrollbar-width: none;
  }
  .pages button {
    padding: 5px 8px;
    font-size: 13px;
    white-space: nowrap;
  }
}
@media (max-width: 340px) {
  /* Use part of the shell's side padding so all five nav items fit. */
  .pages {
    margin-left: -12px;
    margin-right: -12px;
  }
}
@media (max-width: 380px) {
  .pages button {
    padding: 5px 4px;
    font-size: 12px;
  }
}
.foot {
  color: var(--text-faint);
  font-size: 12px;
  text-align: center;
  margin-top: 40px;
}
.foot a {
  color: inherit;
  text-decoration: underline;
  text-underline-offset: 2px;
}
.foot a:hover {
  color: var(--text-dim);
}
.foot code {
  color: var(--text-dim);
}
</style>
