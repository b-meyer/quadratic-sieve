<script setup lang="ts">
import { CTAGS, STATIONS, type Beat } from '@/algorithmData';

/**
 * One figure in the info panel; `tone` highlights the card or colours its value.
 */
export interface Card {
  label: string;
  value: string | number;
  /**
   * Exponent raised after the value.
   */
  power?: string;
  tone?: 'hl' | 'ok' | 'warn';
}

defineProps<{
  /**
   * Position of the station in the pipeline (0 = N … 5 = p×q).
   */
  index: number;
  /**
   * The explanation on the left.
   */
  beat: Beat;
  /**
   * Heading and figures of the info panel; the `panel` slot adds the rest under them.
   */
  heading: string;
  cards?: Card[];
}>();
</script>

<template>
  <!-- Explanation: brief caption normally; full body, callouts and scale note in Detailed. -->
  <section
    :id="STATIONS[index].id"
    class="flex scroll-mt-[calc(var(--nav-h)+92px)] items-center px-4 max-[820px]:scroll-mt-[calc(var(--nav-h)+150px)] max-[820px]:py-[4vh]"
  >
    <div class="border-l-accent **:[b]:text-fg w-full border-l-[3px] pl-16">
      <div class="text-accent text-[11px] font-bold tracking-[0.1em] uppercase">
        {{ beat.eyebrow }}
      </div>
      <h2
        class="mt-6! mb-12! text-[clamp(20px,2vw,28px)] leading-[1.15] font-bold! tracking-[-0.02em]!"
      >
        {{ beat.title }}
      </h2>
      <!-- eslint-disable vue/no-v-html -->
      <p class="text-dim text-16 detail:hidden m-0 leading-[1.55]" v-html="beat.brief"></p>
      <div class="text-dim detail:block hidden">
        <p class="m-0 text-[14.5px] leading-[1.7]" v-html="beat.body"></p>
        <div
          v-for="c in beat.callouts"
          :key="c.t"
          class="border-line-soft text-13 mt-16 flex flex-col gap-4 rounded-[12px] border border-l-[3px] px-14 py-11 leading-[1.55]"
          :class="{
            'border-l-pass': c.k === 'why',
            'border-l-c3': c.k === 'v2',
            'border-l-accent': c.k === 'v3',
            'border-l-faint [border-left-style:dashed]': c.k === 'next',
          }"
        >
          <span
            class="text-[10px] font-bold tracking-[0.09em] uppercase"
            :class="c.k === 'v3' ? 'text-accent' : c.k === 'next' ? 'text-xfail' : 'text-faint'"
            >{{ CTAGS[c.k] }}</span
          >
          <span v-html="c.t"></span>
        </div>
        <div v-if="beat.scale" class="text-faint mt-14 text-[12.5px]">
          <span class="text-c3 mr-5">↗</span> {{ beat.scale }}
        </div>
      </div>
      <!-- eslint-enable vue/no-v-html -->
    </div>
  </section>

  <!-- Stage: the station's drawing, with the info panel on its right. Hidden on narrow screens. -->
  <div
    class="border-line-soft bg-elev flex h-[calc(100vh-var(--nav-h)-100px)] min-h-560 overflow-hidden rounded-[18px] border shadow-[0_1px_3px_rgba(0,0,0,0.04)] max-[820px]:hidden"
  >
    <div class="@container relative min-w-0 flex-1 overflow-hidden"><slot /></div>
    <aside
      class="border-line-soft **:[b]:text-fg flex w-[clamp(290px,31%,400px)] shrink-0 [scrollbar-width:none] flex-col gap-12 overflow-y-auto border-l bg-[color-mix(in_srgb,var(--color-elev-2)_55%,transparent)] px-18 pt-18 pb-16"
    >
      <div class="text-faint text-[12.5px] font-extrabold tracking-[0.12em] uppercase">
        {{ heading }}
      </div>
      <slot name="figure" />
      <div v-if="cards" class="grid grid-cols-2 gap-8">
        <div
          v-for="c in cards"
          :key="c.label"
          class="flex min-w-0 flex-col gap-3 rounded-[12px] border px-12 py-9"
          :class="c.tone === 'hl' ? 'border-accent bg-accent-soft' : 'border-line bg-panel'"
        >
          <span class="text-dim text-12 leading-[1.25]">{{ c.label }}</span>
          <strong
            class="text-22 font-mono font-bold"
            :class="{ 'text-pass': c.tone === 'ok', 'text-xfail': c.tone === 'warn' }"
            >{{ c.value }}<sup v-if="c.power" class="text-12">{{ c.power }}</sup></strong
          >
        </div>
      </div>
      <slot name="panel" />
    </aside>
  </div>
</template>
