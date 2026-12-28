<script setup lang="ts">
import { useRoute } from 'vue-router';
import SiteFooter from '@/components/SiteFooter.vue';
import { useMode } from '@/useModes';

const PAGES = [
  { path: '/', label: 'Home', section: '/' },
  { path: '/variants', label: 'Variants', section: '/variants' },
  { path: '/algorithm/119', label: 'Algorithm', section: '/algorithm' },
  { path: '/white-paper', label: 'White Paper', section: '/white-paper' },
] as const;
type PagePath = (typeof PAGES)[number]['path'];

const route = useRoute();

/**
 * Whether the current route is the top-level page `path` or one of its nested pages (e.g.
 * /variants/langs under /variants).
 */
function onPage(path: string) {
  const name = String(route.name);
  return name === path || (path !== '/' && name.startsWith(path + '/'));
}
const dark = useMode('dark');
const detailed = useMode('detailed');

/**
 * Refresh re-validates the data bundle on the current site. The data layer is not ported to _web
 * yet, so the button is kept as shell chrome and does nothing until it is.
 */
function refresh() {}

/**
 * Switches page (pushes a history entry); the target page starts with a clean query. Clicking the
 * current page's link does nothing; modified clicks (new tab, new window) are left to the browser.
 */
function go(e: MouseEvent, navigate: (e?: MouseEvent) => Promise<unknown>, path: PagePath) {
  if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0) return;
  if (route.path.replace(/\/+$/, '') === path.replace(/\/+$/, '')) {
    e.preventDefault();
    return;
  }
  navigate(e);
}
</script>

<template>
  <div class="mx-auto max-w-[1400px] px-24 pb-72">
    <header
      class="bg-bg nav-backdrop sticky top-0 z-40 flex h-(--nav-h) items-center gap-10 max-[600px]:flex-wrap max-[600px]:content-center max-[600px]:gap-y-6"
    >
      <div class="flex items-baseline gap-10 whitespace-nowrap">
        <span class="text-18 font-bold tracking-[0.02em]">QSP</span>
      </div>
      <nav
        class="ml-24 flex gap-22 self-stretch max-[900px]:ml-12 max-[900px]:gap-16 max-[600px]:order-10 max-[600px]:ml-0 max-[600px]:flex-[1_0_100%] max-[600px]:[scrollbar-width:none] max-[600px]:justify-between max-[600px]:gap-2 max-[600px]:self-auto max-[600px]:overflow-x-auto max-[340px]:-mx-12"
        aria-label="Top-level pages"
      >
        <RouterLink
          v-for="p in PAGES"
          :key="p.path"
          :to="p.path"
          custom
          v-slot="{ href, navigate }"
        >
          <a
            :href="href"
            class="text-14 text-dim hover:text-fg max-[600px]:text-13 max-[380px]:text-12 flex items-center border-y-2 border-transparent font-semibold whitespace-nowrap max-[600px]:px-8 max-[600px]:py-4 max-[380px]:p-4"
            :class="onPage(p.section) ? 'border-b-accent text-fg' : ''"
            :aria-current="onPage(p.section) ? 'page' : undefined"
            @click="go($event, navigate, p.path)"
            >{{ p.label }}</a
          >
        </RouterLink>
      </nav>
      <div class="flex-auto"></div>
      <button
        v-if="route.name === '/'"
        class="btn detail:pointer-events-auto detail:visible max-[600px]:detail:inline-block pointer-events-none invisible max-[600px]:hidden"
        title="Check for newly recorded runs, sweep and quick-bench results"
        @click="refresh"
      >
        Refresh
      </button>
      <button
        v-if="String(route.name) === '/' || onPage('/variants') || onPage('/algorithm')"
        class="btn"
        :class="{ 'btn-active': detailed.active }"
        :aria-pressed="detailed.active"
        title="Detailed mode: show the extra filters, engineering notes and testing detail on Home and Variants, and the full explanations and callouts on Algorithm"
        @click="detailed.toggle()"
      >
        <!-- Fixed-size mark so the toggle does not shift when Detailed is switched. -->
        <span
          class="rounded-pill mr-6 inline-block size-8 border-[1.5px] border-current align-baseline"
          :class="{ 'bg-current': detailed.active }"
          aria-hidden="true"
        ></span>
        Detailed
      </button>
      <button
        class="btn min-w-58"
        :title="'Switch to ' + (dark.active ? 'light' : 'dark') + ' theme'"
        @click="dark.toggle()"
      >
        {{ dark.active ? 'Light' : 'Dark' }}
      </button>
    </header>

    <RouterView />

    <SiteFooter v-if="!onPage('/algorithm')" />
  </div>
</template>
