<script setup lang="ts">
import { useHead } from '@unhead/vue';
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { useRoute } from 'vue-router';
import { STATIONS, TABS } from '@/algorithmData';
import { SITE } from '@/site';

const route = useRoute();
/**
 * The tab whose nested page is shown (/algorithm itself is the first number, 119).
 */
const tab = computed(() => TABS.find((t) => t.to === route.path.replace(/\/+$/, '')) ?? TABS[0]);
/**
 * Index of the station being read, marked on the rail.
 */
const current = ref(0);

useHead({
  title: () => 'Algorithm · ' + (tab.value === TABS[0] ? '' : tab.value.label + ' · ') + SITE.name,
  meta: [
    {
      name: 'description',
      content: () =>
        tab.value.label === 'N'
          ? 'Walkthrough of the Quadratic Sieve for a general N as six assembly-line stations: the algorithms and optimizations of Spec v3.'
          : `Walkthrough of the Quadratic Sieve factoring ${tab.value.label} as six assembly-line stations, drawn from a real trace of the Python implementation.`,
    },
  ],
});

/**
 * Marks the last station whose explanation has reached the top third of the window, or the final
 * one at the end of the page.
 */
function track() {
  const reached = STATIONS.filter(
    (s) => (document.getElementById(s.id)?.getBoundingClientRect().top ?? 0) < innerHeight / 3,
  );
  const atEnd = innerHeight + scrollY > document.documentElement.scrollHeight - 2;
  current.value = atEnd ? STATIONS.length - 1 : Math.max(0, reached.length - 1);
}
onMounted(() => {
  addEventListener('scroll', track, { passive: true });
  track();
});
onBeforeUnmount(() => removeEventListener('scroll', track));
</script>

<template>
  <div
    class="mx-[calc(50%-min(900px,50vw-28px))] -mb-60 flex flex-col max-[820px]:mx-0 max-[820px]:mb-0"
  >
    <div
      class="border-line-soft sticky top-(--nav-h) z-30 flex flex-col gap-7 border-b bg-[color-mix(in_srgb,var(--color-bg)_88%,transparent)] px-2 pt-8 pb-6 backdrop-blur-[8px]"
    >
      <div class="flex flex-wrap items-center gap-12">
        <span class="text-14 font-[750] tracking-[-0.01em]"
          >Quadratic Sieve <span class="text-faint font-medium">· assembly line</span></span
        >
        <nav class="flex flex-wrap items-center gap-5" aria-label="Number to factor">
          <template v-for="t in TABS" :key="t.to">
            <span v-if="t.label === 'N'" class="bg-line mx-3 h-18 w-1"></span>
            <RouterLink
              :to="t.to"
              class="rounded-pill text-12 border px-11 py-4 font-mono"
              :class="
                t !== tab
                  ? 'border-line bg-panel text-dim!'
                  : t.label === 'N'
                    ? 'border-c3 bg-c3 text-white!'
                    : 'border-accent bg-accent-soft text-fg!'
              "
              :title="
                t.label === 'N'
                  ? 'The general-N walkthrough: algorithms and optimizations, abstract'
                  : undefined
              "
              >{{ t.label }}</RouterLink
            >
          </template>
        </nav>
      </div>
      <nav class="relative flex items-center" aria-label="Stations">
        <div class="pointer-events-none absolute inset-x-0 top-0 z-2 h-14" aria-hidden="true">
          <span
            v-for="x in tab.notches"
            :key="x"
            class="absolute top-4 h-6 w-[1.5px] rounded-[1px]"
            :class="
              x < ((current + 1.5) / 6) * 100 ? 'bg-accent opacity-90' : 'bg-faint opacity-55'
            "
            :style="{ left: x + '%' }"
          ></span>
        </div>
        <!-- Plain anchors: the browser scrolls to the station, with or without JavaScript. -->
        <a
          v-for="(s, i) in STATIONS"
          :key="s.id"
          :href="'#' + s.id"
          class="relative flex flex-1 flex-col items-center gap-3 py-2"
          :aria-current="i === current ? 'step' : undefined"
        >
          <span
            v-if="i > 0"
            class="absolute top-6 -left-1/2 h-2 w-full"
            :class="i <= current ? 'bg-accent' : 'bg-line'"
          ></span>
          <span
            class="border-bg relative z-1 size-11 rounded-full border-2"
            :class="[
              i <= current ? 'bg-accent' : 'bg-line',
              i === current ? 'ring-accent-soft scale-[1.45] ring-4' : '',
            ]"
          ></span>
          <span
            class="font-mono text-[10.5px]"
            :class="i === current ? 'text-fg font-[650]' : 'text-faint'"
            >{{ s.label }}</span
          >
        </a>
      </nav>
    </div>

    <!-- The tab's page fills this grid: explanation left, stage right, one row per station. -->
    <div
      class="grid grid-cols-[minmax(270px,30%)_minmax(0,1fr)] gap-22 pt-10 max-[820px]:grid-cols-1"
    >
      <RouterView />
    </div>
  </div>
</template>
