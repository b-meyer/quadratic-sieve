<script setup lang="ts">
import type { LogEntry } from '@/variantsData';

defineProps<{ entry: LogEntry }>();

/**
 * Logs "view in Metrics" link: Home in Detailed mode, scrolled to Run history. Prefixed with the
 * deploy base so it stays under /quadratic-sieve/ on GitHub Pages.
 */
const HOME_DETAILED_URL = `${import.meta.env.BASE_URL}?detailed=1#run-history`;

/**
 * Chip colours by entry kind (fix = warning, added = pass, spec/tuning = accent).
 */
function kindTone(k: string) {
  if (k === 'fix') return 'bg-xfail-bg text-xfail border-transparent';
  if (k === 'added') return 'bg-pass-bg text-pass border-transparent';
  if (k === 'spec' || k === 'tuning') return 'bg-accent-soft text-accent border-transparent';
  return 'bg-elev-2 text-dim border-line-soft';
}
</script>

<template>
  <li
    class="grid grid-cols-[24px_1fr] gap-10 last:[&>div:first-child]:before:bottom-auto last:[&>div:first-child]:before:h-20"
  >
    <div
      class="before:bg-line relative flex justify-center before:absolute before:top-0 before:-bottom-4 before:w-2 before:content-empty"
    >
      <span
        class="relative z-[1] mt-6 size-12 rounded-full shadow-[0_0_0_4px_var(--color-bg)]"
        :class="
          entry.category === 'algorithm'
            ? 'bg-accent'
            : entry.category === 'language'
              ? 'bg-pass'
              : 'bg-xfail'
        "
      ></span>
    </div>
    <div class="min-w-0 pb-20">
      <div class="flex flex-wrap items-center gap-8">
        <span class="chip" :class="kindTone(entry.kind)">{{ entry.kind }}</span>
        <span v-if="entry.languageLabel" class="chip bg-elev-2 text-dim border-line-soft">{{
          entry.languageLabel
        }}</span>
        <span v-if="entry.specVersion" class="chip bg-accent-soft text-accent border-transparent"
          >spec v{{ entry.specVersion }}</span
        >
        <h3 class="text-[15px] leading-[1.5] font-[650]">{{ entry.title }}</h3>
        <div class="flex-auto"></div>
        <time class="text-faint text-12">{{ entry.date }}</time>
        <code
          v-if="entry.commit"
          class="bg-elev-2 text-dim detail:inline text-12 hidden rounded-[6px] px-7 py-1"
          >{{ entry.commit }}</code
        >
      </div>
      <p class="text-dim text-13 mt-8 mb-0 max-w-820">{{ entry.summary }}</p>
      <ul
        v-if="entry.highlights.length"
        class="text-dim detail:flex mt-8 hidden list-[circle] flex-col gap-3 pl-18 text-[12.5px]"
      >
        <li v-for="(h, i) in entry.highlights" :key="i">{{ h }}</li>
      </ul>
      <a
        v-if="entry.metricsCommit"
        class="btn detail:inline-block text-12 mt-10 hidden px-10 py-4 leading-[normal]"
        :href="HOME_DETAILED_URL"
        :title="'Recorded run at ' + entry.metricsCommit"
      >
        → view in Metrics ({{ entry.metricsCommit }})
      </a>
    </div>
  </li>
</template>
