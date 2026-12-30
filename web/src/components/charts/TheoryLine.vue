<script setup lang="ts">
import { polyline } from '../../chart';

defineProps<{
  /**
   * Curve vertices already mapped to plot pixels.
   */
  points: [number, number][];
}>();
</script>

<template>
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
