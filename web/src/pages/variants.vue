<script setup lang="ts">
import { useHead } from '@unhead/vue';
import { computed } from 'vue';
import { useRoute } from 'vue-router';
import { SITE } from '@/site';
import { FAMILIES, TOTAL_TARGETS } from '@/variantsData';
import { familyFilter } from '@/variantTree';

useHead({
  title: 'Variants · ' + SITE.name,
  meta: [
    {
      name: 'description',
      content:
        'Implementation-first inheritance tree of the QSP solvers, rooted at Spec v3: languages that are virtually identical share a branch, with live conformance, counter parity and speed.',
    },
  ],
});

const route = useRoute();
/**
 * Which nested page is shown: Types (/variants), Langs (/variants/langs) or Logs (/variants/logs).
 */
const view = computed(() =>
  route.path.replace(/\/+$/, '').endsWith('/langs')
    ? 'langs'
    : route.path.replace(/\/+$/, '').endsWith('/logs')
      ? 'logs'
      : 'types',
);

const chips = [
  { key: 'all', label: 'All' },
  ...FAMILIES.map((f) => ({ key: f.key, label: f.label })),
];

const VIEWS = [
  {
    id: 'types',
    to: '/variants',
    label: 'Types',
    title: 'Show the implementation types and languages, with runtime lists collapsed',
  },
  {
    id: 'langs',
    to: '/variants/langs',
    label: 'Langs',
    title: 'Expand every branch and runtime',
  },
  {
    id: 'logs',
    to: '/variants/logs',
    label: 'Logs',
    title: 'Show the algorithm and language changelog',
  },
] as const;
</script>

<template>
  <main class="grid min-w-0 gap-16">
    <header>
      <h1 class="text-[26px] leading-normal">Variants</h1>
      <p class="text-dim mt-8 mb-0 max-w-[110ch]">
        How {{ FAMILIES.length }} languages and {{ TOTAL_TARGETS }} runtimes inherit
        <strong class="text-fg">Spec v3</strong>, sharing a branch when implementations match and
        forking only on real differences.
      </p>
    </header>

    <section
      class="grid grid-cols-[repeat(auto-fill,minmax(210px,1fr))] gap-12"
      aria-label="Family summary"
    >
      <div
        v-for="s in FAMILIES"
        :key="s.key"
        class="bg-panel border-line rounded-panel min-w-0 border px-14 py-12"
      >
        <div class="mb-4 font-[650]">{{ s.label }}</div>
        <div class="flex flex-wrap items-center gap-6 text-[12.5px]">
          {{ s.count }} targets
          <span
            v-if="s.total"
            class="rounded-pill text-12 inline-flex items-center gap-4 border px-8 py-1 font-mono"
            :class="
              s.pass === s.total
                ? 'bg-pass-bg text-pass border-transparent'
                : 'bg-fail-bg text-fail border-transparent'
            "
            >{{ s.pass }}/{{ s.total }}</span
          >
        </div>
        <div v-if="s.best" class="text-dim flex flex-wrap items-center gap-6 text-[12.5px]">
          Fastest <code>{{ s.best.key }}</code> {{ s.best.time }} · {{ s.best.mult }}×
        </div>
      </div>
    </section>

    <div class="flex flex-wrap items-center justify-between gap-12">
      <!-- Language filters only apply on Langs; hidden (not removed) elsewhere so the toolbar keeps its size. -->
      <div
        class="*:rounded-pill flex flex-wrap gap-6"
        role="group"
        aria-label="Filter by language family"
        :class="{ invisible: view !== 'langs' }"
        :inert="view !== 'langs'"
        :aria-hidden="view !== 'langs'"
      >
        <button
          v-for="c in chips"
          :key="c.key"
          class="btn text-fg! inline-flex items-center leading-[normal]"
          :class="{ 'btn-active': familyFilter === c.key }"
          :aria-pressed="familyFilter === c.key"
          @click="familyFilter = c.key"
        >
          {{ c.label }}
        </button>
      </div>
      <div class="ml-auto flex flex-wrap gap-6">
        <RouterLink
          v-for="v in VIEWS"
          :key="v.id"
          :to="v.to"
          class="btn text-fg! inline-flex items-center leading-[normal]"
          :class="view === v.id ? 'btn-active text-accent!' : ''"
          :aria-pressed="view === v.id"
          :title="v.title"
          >{{ v.label }}</RouterLink
        >
      </div>
    </div>

    <RouterView />
  </main>
</template>
