<script setup lang="ts">
import { useHead } from '@unhead/vue';
import { computed } from 'vue';
import { useRoute } from 'vue-router';
import { NOTCHES, STATIONS, TRACE_PILLS } from '@/algorithmData';
import { SITE } from '@/site';

useHead({
  title: 'Algorithm · ' + SITE.name,
  meta: [
    {
      name: 'description',
      content:
        'Walkthrough of the Quadratic Sieve as six assembly-line stations, drawn from a real trace of the Python implementation.',
    },
  ],
});

const route = useRoute();
/**
 * Index of the station whose nested page is shown (/algorithm is station N).
 */
const current = computed(() => {
  const path = route.path.replace(/\/+$/, '');
  return Math.max(
    0,
    STATIONS.findIndex((s) => s.to === path),
  );
});
</script>

<template>
  <div
    class="mx-[calc(50%-min(900px,50vw-28px))] -mb-72 flex flex-col max-[820px]:mx-0 max-[820px]:mb-0"
  >
    <div
      class="border-line-soft sticky top-(--nav-h) z-30 flex flex-col gap-7 bg-[color-mix(in_srgb,var(--color-bg)_88%,transparent)] px-2 pt-8 pb-6 backdrop-blur-[8px]"
    >
      <div class="flex flex-wrap items-center gap-12">
        <span class="text-14 font-[750] tracking-[-0.01em]"
          >Quadratic Sieve <span class="text-faint font-medium">· assembly line</span></span
        >
        <!-- Trace pills are shown for the default trace 119 and do not switch traces. -->
        <div class="flex flex-wrap items-center gap-5" aria-label="Trace">
          <span
            v-for="(t, i) in TRACE_PILLS"
            :key="t"
            class="rounded-pill text-12 border px-11 py-4 font-mono"
            :class="
              i === 0 ? 'border-accent bg-accent-soft text-fg' : 'border-line bg-panel text-dim'
            "
            :aria-current="i === 0 ? 'true' : undefined"
            >{{ t }}</span
          >
          <span class="bg-line mx-3 h-18 w-1"></span>
          <span
            class="rounded-pill border-line bg-panel text-dim text-12 border px-11 py-4 font-mono"
            title="The general-N walkthrough: algorithms and optimizations, abstract"
            >N</span
          >
        </div>
      </div>
      <nav class="relative flex items-center" aria-label="Pipeline stations">
        <div class="pointer-events-none absolute inset-x-0 top-0 z-2 h-14" aria-hidden="true">
          <span
            v-for="(x, i) in NOTCHES"
            :key="i"
            class="absolute top-4 ml-4 h-6 w-[1.5px] rounded-[1px]"
            :class="i <= STATIONS[current].done ? 'bg-accent opacity-90' : 'bg-faint opacity-55'"
            :style="{ left: x + '%' }"
          ></span>
        </div>
        <RouterLink
          v-for="(s, i) in STATIONS"
          :key="s.to"
          :to="s.to"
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
        </RouterLink>
      </nav>
    </div>

    <div
      class="grid grid-cols-[minmax(270px,30%)_minmax(0,1fr)] gap-22 pt-10 max-[820px]:grid-cols-1"
    >
      <RouterView />
    </div>
  </div>
</template>
