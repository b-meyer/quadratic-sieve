<script setup lang="ts">
import { polyline } from '../../chart';

defineProps<{
  /**
   * Curve segments already mapped to plot pixels; each is drawn as its own polyline, so the curve
   * is never joined across a break.
   */
  segments: [number, number][][];
}>();
</script>

<template>
  <template v-for="(points, i) in segments" :key="i">
    <polyline
      :points="polyline(points)"
      fill="none"
      stroke="var(--color-panel)"
      stroke-width="5"
      stroke-linejoin="round"
      opacity="0.9"
    />
    <polyline
      :points="polyline(points)"
      fill="none"
      stroke="var(--color-fg)"
      stroke-width="2.4"
      stroke-dasharray="6 4"
      stroke-linejoin="round"
    />
  </template>
</template>
