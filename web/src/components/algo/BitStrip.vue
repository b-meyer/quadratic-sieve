<script setup lang="ts">
import { nextTick, onMounted, ref, watch } from "vue";
import { readPalette, setupCanvas, themeTick, useWidth } from "../../lib/canvas";

/** A single 0/1 vector drawn as a row of squares (a null-space vector over the relations). */
const props = defineProps<{ bits: ArrayLike<number>; color?: "accent" | "pass" | "warn"; freeCols?: number[]; label?: boolean }>();
const wrap = ref<HTMLElement | null>(null);
const canvas = ref<HTMLCanvasElement | null>(null);
const width = useWidth(wrap);

function draw() {
  const c = canvas.value;
  if (!c) return;
  const n = props.bits.length;
  const cs = Math.max(3, Math.min(16, Math.floor((width.value - 2) / Math.max(1, n))));
  const H = cs + (props.freeCols ? 4 : 0);
  const ctx = setupCanvas(c, n * cs + 2, H + 2);
  if (!ctx) return;
  const P = readPalette();
  const gap = cs >= 8 ? 1 : 0;
  const on = props.color === "pass" ? P.pass : props.color === "warn" ? P.warn : P.accent;
  const free = new Set(props.freeCols ?? []);
  for (let j = 0; j < n; j++) {
    ctx.fillStyle = props.bits[j] ? on : P.elev;
    ctx.fillRect(j * cs + gap / 2 + 1, 1, cs - gap, cs - gap);
    if (free.has(j)) {
      ctx.fillStyle = P.warn;
      ctx.fillRect(j * cs + 1, cs + 2, cs - gap, 2);
    }
  }
}
watch([() => props.bits, () => props.color, width, themeTick], () => nextTick(draw));
onMounted(() => nextTick(draw));
</script>

<template>
  <div ref="wrap" style="width: 100%; overflow-x: auto"><canvas ref="canvas" style="display: block"></canvas></div>
</template>
