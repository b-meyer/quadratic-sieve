<script setup lang="ts">
import { nextTick, onMounted, ref, watch } from "vue";
import { readPalette, setupCanvas, themeTick, useWidth } from "../../lib/canvas";

/**
 * The sieve window k = ⌊√N⌋ … ⌊√N⌋ + scanned, drawn to scale. Each tick is a smooth relation found at that
 * offset (rejected candidates are not stored in the trace). Ticks up to the replay cursor are lit.
 */
const props = defineProps<{ offsets: number[]; scanned: number; filled: number }>();
const emit = defineEmits<{ (e: "seek", filled: number): void }>();
const wrap = ref<HTMLElement | null>(null);
const canvas = ref<HTMLCanvasElement | null>(null);
const width = useWidth(wrap);
const H = 34;

function draw() {
  const c = canvas.value;
  if (!c) return;
  const W = Math.max(80, width.value);
  const ctx = setupCanvas(c, W, H);
  if (!ctx) return;
  const P = readPalette();
  ctx.fillStyle = P.elev;
  ctx.fillRect(0, 0, W, H);
  const span = Math.max(1, props.scanned);
  const cursor = props.filled > 0 ? props.offsets[props.filled - 1] : -1;
  const xAt = (o: number) => ((o + 0.5) / span) * W;
  if (cursor >= 0) {
    ctx.fillStyle = P.accentSoft;
    ctx.fillRect(0, 0, xAt(cursor), H);
  }
  props.offsets.forEach((o, i) => {
    ctx.fillStyle = i < props.filled ? P.pass : P.faint;
    ctx.fillRect(Math.max(0, xAt(o) - 1.5), 3, 3, H - 6);
  });
  if (cursor >= 0) {
    ctx.fillStyle = P.accent;
    ctx.fillRect(Math.max(0, xAt(cursor) - 1), 0, 2, H);
  }
}
watch([() => props.offsets, () => props.scanned, () => props.filled, width, themeTick], () => nextTick(draw));
onMounted(() => nextTick(draw));
function click(ev: MouseEvent) {
  const c = canvas.value;
  if (!c) return;
  const rect = c.getBoundingClientRect();
  const o = ((ev.clientX - rect.left) / rect.width) * props.scanned;
  emit("seek", props.offsets.filter((x) => x <= o).length);
}
</script>

<template>
  <div ref="wrap" style="width: 100%"><canvas ref="canvas" style="cursor: pointer; border-radius: 6px; display: block" @click="click"></canvas></div>
</template>
