<script setup lang="ts">
// Single continuous theoretical cost curve (dashed dark line over a panel-coloured halo so it
// stays readable over dense runtime lines). No text labels on the line.
import { polyline } from '../../chart';

defineProps<{
  points: [number, number][];
}>();
</script>

<template>
  <template v-if="points.length >= 2">
    <polyline
      :points="polyline(points)"
      fill="none"
      stroke="var(--color-panel)"
      stroke-width="4.8"
      stroke-linecap="round"
      stroke-linejoin="round"
      opacity="0.9"
    />
    <polyline
      :points="polyline(points)"
      fill="none"
      stroke="var(--color-fg)"
      stroke-width="2.4"
      stroke-dasharray="6 4"
      stroke-linecap="round"
      stroke-linejoin="round"
    />
  </template>
</template>
