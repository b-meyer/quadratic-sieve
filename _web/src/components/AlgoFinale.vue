<script setup lang="ts">
defineProps<{ p: string; q: string; n: string; note: string }>();
</script>

<template>
  <!-- Closes the walkthrough under the last stage: the factors that station found. -->
  <div
    class="border-line-soft bg-elev col-start-2 flex min-h-280 flex-col items-center justify-center gap-12 rounded-[18px] border p-20 shadow-[0_1px_3px_rgba(0,0,0,0.04)] max-[820px]:hidden"
  >
    <div class="text-pass text-14 font-extrabold tracking-[0.16em] uppercase">
      first non-trivial split · stop
    </div>
    <div
      class="**:[b]:text-pass text-center font-mono text-[clamp(26px,4.4vw,56px)] font-extrabold tracking-[-0.02em]"
    >
      <b>{{ p }}</b> × <b>{{ q }}</b> = {{ n }}
    </div>
    <div class="text-dim text-20 font-mono">{{ note }}</div>
  </div>
</template>
