<script setup lang="ts">
import { useRoute } from 'vue-router';
import SiteFooter from '@/components/SiteFooter.vue';
import { useMetrics } from '@/useData';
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
 * Switches page (pushes a history entry); the target page starts with a clean query. Clicking the
 * current page's link does nothing; modified clicks (new tab, new window) are left to the browser.
 */
function go(e: MouseEvent, navigate: (e?: MouseEvent) => Promise<unknown>, path: PagePath) {
  if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0) return;
  if (route.name === path) {
    e.preventDefault();
    return;
  }
  navigate(e);
}
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <div class="brand">
        <span class="brand-name">QSP</span>
        <span class="brand-full">Quadratic Sieve Portable</span>
      </div>
      <nav class="pages" aria-label="Top-level pages">
        <RouterLink
          v-for="p in PAGES"
          :key="p.path"
          :to="p.path"
          custom
          v-slot="{ href, navigate }"
        >
          <a
            :href="href"
            :class="{ active: route.name === p.path }"
            :aria-current="route.name === p.path ? 'page' : undefined"
            @click="go($event, navigate, p.path)"
            >{{ p.label }}</a
          >
        </RouterLink>
      </nav>
      <div class="spacer"></div>
      <button
        v-if="route.name === '/'"
        class="refresh-btn"
        :class="{ 'is-hidden': !detailed }"
        :aria-hidden="!detailed || undefined"
        :tabindex="detailed ? 0 : -1"
        title="Check for newly recorded runs, sweep and quick-bench results"
        @click="refresh"
      >
        Refresh
      </button>
      <button
        v-if="route.name === '/' || route.name === '/variants' || route.name === '/algorithm'"
        class="detailed-toggle"
        :class="{ active: detailed }"
        :aria-pressed="detailed"
        title="Detailed mode: show the extra filters, engineering notes and testing detail on Home and Variants, and the full explanations and callouts on Algorithm"
        @click="setDetailedMode(!detailed)"
      >
        <span class="detailed-dot" aria-hidden="true"></span>
        Detailed
      </button>
      <button
        class="theme-toggle"
        :title="'Switch to ' + (theme === 'dark' ? 'light' : 'dark') + ' theme'"
        @click="toggle"
      >
        {{ theme === 'dark' ? 'Light' : 'Dark' }}
      </button>
    </header>

    <RouterView />

    <SiteFooter />
  </div>
</template>

<style scoped>
.refresh-btn.is-hidden {
  visibility: hidden;
  pointer-events: none;
}
/* Fixed-size mark so the toggle does not shift when Detailed is switched. */
.detailed-dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  margin-right: 6px;
  border: 1.5px solid currentColor;
  border-radius: var(--radius-pill);
  vertical-align: baseline;
}
.detailed-toggle.active .detailed-dot {
  background: currentColor;
}
.theme-toggle {
  min-width: 58px;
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
  gap: 10px;
  white-space: nowrap;
}
.brand-name {
  font-size: var(--fs-18);
  font-weight: 700;
  letter-spacing: 0.02em;
}
.brand-full {
  color: var(--text-dim);
  font-size: var(--fs-13);
}
.pages {
  display: flex;
  align-self: stretch;
  gap: 22px;
  margin-left: 24px;
}
.pages a {
  display: flex;
  align-items: center;
  border-top: 2px solid transparent;
  border-bottom: 2px solid transparent;
  color: var(--text-dim);
  font-size: var(--fs-14);
  font-weight: 600;
  white-space: nowrap;
}
.pages a:hover {
  color: var(--text);
}
.pages a.active {
  color: var(--text);
  border-bottom-color: var(--accent);
}
@media (max-width: 900px) {
  .brand-full {
    display: none;
  }
  .pages {
    gap: 16px;
    margin-left: 12px;
  }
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
  .refresh-btn.is-hidden {
    display: none;
  }
  .pages {
    order: 10;
    flex: 1 0 100%;
    align-self: auto;
    justify-content: space-between;
    gap: 2px;
    margin-left: 0;
    overflow-x: auto;
    scrollbar-width: none;
  }
  .pages a {
    padding: 4px 8px;
    font-size: var(--fs-13);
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
  .pages a {
    padding: 4px;
    font-size: var(--fs-12);
  }
}
</style>
