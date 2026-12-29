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
        class="ml-24 flex gap-22 self-stretch max-[900px]:ml-12 max-[900px]:gap-16 max-[600px]:order-10 max-[600px]:ml-0 max-[600px]:flex-[1_0_100%] max-[600px]:scrollbar-none max-[600px]:justify-between max-[600px]:gap-2 max-[600px]:self-auto max-[600px]:overflow-x-auto max-[340px]:-mx-12 min-[600px]:max-[640px]:ml-0 min-[600px]:max-[640px]:gap-10"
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
            class="text-14 hover:text-fg max-[600px]:text-13 max-[380px]:text-12 flex items-center border-y-2 border-transparent font-semibold whitespace-nowrap max-[600px]:px-8 max-[600px]:py-4 max-[380px]:p-4"
            :class="onPage(p.section) ? 'border-b-accent text-fg' : 'text-dim'"
            :aria-current="onPage(p.section) ? 'page' : undefined"
            @click="go($event, navigate, p.path)"
            >{{ p.label }}</a
          >
        </RouterLink>
      </nav>
      <div class="flex-auto"></div>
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
      <a
        href="https://github.com/b-meyer/quadratic-sieve"
        class="btn inline-flex size-30 shrink-0 items-center justify-center p-0 no-underline"
        target="_blank"
        rel="noopener"
        aria-label="GitHub repository"
        title="GitHub repository"
      >
        <svg class="size-18" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
          <path
            d="M6.766 11.328c-2.063-.25-3.516-1.734-3.516-3.656 0-.781.281-1.625.75-2.188-.203-.515-.172-1.609.063-2.062.625-.078 1.468.25 1.968.703.594-.187 1.219-.281 1.985-.281.765 0 1.39.094 1.953.265.484-.437 1.344-.765 1.969-.687.218.422.25 1.515.046 2.047.5.593.766 1.39.766 2.203 0 1.922-1.453 3.375-3.547 3.64.531.344.89 1.094.89 1.954v1.625c0 .468.391.734.86.547C13.781 14.359 16 11.53 16 8.03 16 3.61 12.406 0 7.984 0 3.563 0 0 3.61 0 8.031a7.88 7.88 0 0 0 5.172 7.422c.422.156.828-.125.828-.547v-1.25c-.219.094-.5.156-.75.156-1.031 0-1.64-.562-2.078-1.609-.172-.422-.36-.672-.719-.719-.187-.015-.25-.093-.25-.187 0-.188.313-.328.625-.328.453 0 .844.281 1.25.86.313.452.64.655 1.031.655s.641-.14 1-.5c.266-.265.47-.5.657-.656"
          />
        </svg>
      </a>
    </header>

    <!-- Keep Home mounted while other pages are shown, so returning to it does not rebuild its
         large DOM (most of it the hidden Detailed sections). Only Home is kept: the other pages
         are small and are set up fresh on each visit, as before. -->
    <RouterView v-slot="{ Component }">
      <KeepAlive include="HomePage">
        <component :is="Component" />
      </KeepAlive>
    </RouterView>

    <SiteFooter v-if="!onPage('/algorithm')" />
  </div>
</template>
