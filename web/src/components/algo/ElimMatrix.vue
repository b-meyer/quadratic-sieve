<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from "vue";
import type { ElimStep } from "../../lib/trace";
import { readPalette, setupCanvas, themeTick, useWidth } from "../../lib/canvas";

/**
 * The parity matrix A (mod 2) in spec orientation — one row per factor-base prime, one column per
 * relation — shown part-way through Gauss-Jordan elimination. Column headers turn green once a
 * pivot is found there and amber once the column is known to be free.
 */
const props = defineProps<{ matrix: string[]; steps: ElimStep[]; frame: number; cols: number }>();
const wrap = ref<HTMLElement | null>(null);
const canvas = ref<HTMLCanvasElement | null>(null);
const width = useWidth(wrap);
const gutterL = 30;
const gutterT = 22;
const rows = computed(() => props.matrix.length);
const cell = computed(() => {
  const availW = Math.max(60, width.value - gutterL - 6);
  return Math.max(3, Math.min(32, Math.floor(Math.min(availW / Math.max(1, props.cols), 420 / Math.max(1, rows.value)))));
});

function draw() {
  const c = canvas.value;
  if (!c) return;
  const cs = cell.value;
  const W = gutterL + props.cols * cs + 2;
  const H = gutterT + rows.value * cs + 2;
  const ctx = setupCanvas(c, W, H);
  if (!ctx) return;
  const P = readPalette();
  const gap = cs >= 8 ? 1 : 0;
  const last = props.frame > 0 ? props.steps[props.frame - 1] : null;
  // column header bars
  for (let j = 0; j < props.cols; j++) {
    const st = props.steps[j];
    ctx.fillStyle = j >= props.frame ? P.border : st.pivot_row >= 0 ? P.pass : P.warn;
    ctx.fillRect(gutterL + j * cs + gap / 2, 3, cs - gap, 8);
  }
  ctx.font = Math.min(11, Math.max(8, cs * 0.55)) + "px " + P.mono;
  ctx.fillStyle = P.faint;
  ctx.textBaseline = "middle";
  ctx.textAlign = "center";
  const stepC = Math.max(1, Math.ceil(22 / cs));
  for (let j = 0; j < props.cols; j += stepC) ctx.fillText(String(j + 1), gutterL + j * cs + cs / 2, 17);
  ctx.textAlign = "right";
  const stepR = Math.max(1, Math.ceil(12 / cs));
  for (let i = 0; i < rows.value; i += stepR) ctx.fillText("R" + (i + 1), gutterL - 5, gutterT + i * cs + cs / 2);

  for (let i = 0; i < rows.value; i++) {
    const row = props.matrix[i];
    const bit = (j: number) => row.charCodeAt(j) === 49;
    const y = gutterT + i * cs;
    if (last && last.pivot_row === i) {
      ctx.fillStyle = P.passBg;
      ctx.fillRect(gutterL - 2, y, props.cols * cs + 4, cs);
    } else if (last && last.cleared.includes(i)) {
      ctx.fillStyle = P.warnBg;
      ctx.fillRect(gutterL - 2, y, props.cols * cs + 4, cs);
    }
    for (let j = 0; j < props.cols; j++) {
      const x = gutterL + j * cs;
      ctx.fillStyle = bit(j) ? P.accent : P.elev;
      ctx.fillRect(x + gap / 2, y + gap / 2, cs - gap, cs - gap);
      if (cs >= 14 && bit(j)) {
        ctx.fillStyle = "#fff";
        ctx.font = "600 " + Math.min(12, cs * 0.5) + "px " + P.mono;
        ctx.textAlign = "center";
        ctx.fillText("1", x + cs / 2, y + cs / 2 + 1);
      }
    }
  }
  // pivots found so far
  ctx.strokeStyle = P.pass;
  ctx.lineWidth = 2;
  for (let n = 0; n < props.frame; n++) {
    const st = props.steps[n];
    if (st.pivot_row >= 0) ctx.strokeRect(gutterL + st.col * cs + 1, gutterT + st.pivot_row * cs + 1, cs - 2, cs - 2);
  }
  // current column
  if (last) {
    ctx.strokeStyle = P.warn;
    ctx.lineWidth = 2;
    ctx.strokeRect(gutterL + last.col * cs, 1, cs, gutterT + rows.value * cs);
  }
}
watch([() => props.matrix, () => props.frame, cell, themeTick], () => nextTick(draw));
onMounted(() => nextTick(draw));
</script>

<template>
  <div ref="wrap" style="width: 100%; overflow-x: auto"><canvas ref="canvas" style="display: block"></canvas></div>
</template>
