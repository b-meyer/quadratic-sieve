<script setup lang="ts">
import { computed, ref, watch, onMounted, nextTick } from "vue";
import type { TraceRelation } from "../../lib/trace";
import { readPalette, setupCanvas, themeTick, useWidth } from "../../lib/canvas";

/**
 * The exponent matrix, drawn proportionally: one square cell per (relation, factor-base prime),
 * so the canvas aspect ratio is exactly rows : |FB|. Rows not yet filled are drawn as ghost cells.
 * parity 1 = solid accent, even non-zero exponent = tinted, zero = empty.
 */
const props = withDefaults(
  defineProps<{
    fb: number[];
    rels: TraceRelation[];
    /** columns removed by the QR filter (true = cut); shown tinted in red */
    cutCols?: boolean[];
    filled: number;
    rows: number;
    active?: number;
    selected?: number;
    highlight?: number[];
    maxHeight?: number;
  }>(),
  { active: -1, selected: -1, highlight: () => [], maxHeight: 520, cutCols: () => [] },
);
const emit = defineEmits<{ (e: "pick", row: number): void }>();

const wrap = ref<HTMLElement | null>(null);
const canvas = ref<HTMLCanvasElement | null>(null);
const width = useWidth(wrap);

const cols = computed(() => Math.max(1, props.fb.length));
const nrows = computed(() => Math.max(1, props.rows, props.rels.length));
const gutterL = 34;
const gutterT = 18;

const cell = computed(() => {
  const availW = Math.max(60, width.value - gutterL - 6);
  return Math.max(3, Math.min(44, Math.floor(Math.min(availW / cols.value, props.maxHeight / nrows.value))));
});

const hover = ref<{ r: number; c: number; x: number; y: number } | null>(null);

function draw() {
  const c = canvas.value;
  if (!c) return;
  const cs = cell.value;
  const W = gutterL + cols.value * cs + 2;
  const H = gutterT + nrows.value * cs + 2;
  const ctx = setupCanvas(c, W, H);
  if (!ctx) return;
  const P = readPalette();
  const gap = cs >= 8 ? 1 : 0;
  const hl = new Set(props.highlight);

  // labels
  ctx.fillStyle = P.faint;
  ctx.textBaseline = "middle";
  ctx.font = Math.min(11, Math.max(8, cs * 0.55)) + "px " + P.mono;
  ctx.textAlign = "center";
  const stepC = Math.max(1, Math.ceil(24 / cs));
  for (let j = 0; j < cols.value; j += stepC) {
    ctx.fillStyle = props.cutCols[j] ? P.fail : P.faint;
    ctx.fillText(String(props.fb[j] ?? ""), gutterL + j * cs + cs / 2, gutterT / 2);
  }
  ctx.fillStyle = P.faint;
  ctx.textAlign = "right";
  const stepR = Math.max(1, Math.ceil(12 / cs));
  for (let i = 0; i < nrows.value; i += stepR) ctx.fillText("#" + (i + 1), gutterL - 6, gutterT + i * cs + cs / 2);

  // ghost (unfilled) rows
  if (props.filled < nrows.value) {
    const y0 = gutterT + props.filled * cs;
    if (cs >= 8) {
      ctx.strokeStyle = P.grid;
      ctx.lineWidth = 1;
      for (let i = props.filled; i < nrows.value; i++)
        for (let j = 0; j < cols.value; j++) ctx.strokeRect(gutterL + j * cs + gap / 2 + 0.5, gutterT + i * cs + gap / 2 + 0.5, cs - gap - 1, cs - gap - 1);
    } else {
      ctx.fillStyle = P.grid;
      ctx.globalAlpha = 0.5;
      ctx.fillRect(gutterL, y0, cols.value * cs, (nrows.value - props.filled) * cs);
      ctx.globalAlpha = 1;
    }
  }

  // filled rows
  const showNum = cs >= 20;
  ctx.textAlign = "center";
  ctx.font = "600 " + Math.min(14, cs * 0.5) + "px " + P.mono;
  const n = Math.min(props.filled, props.rels.length);
  for (let i = 0; i < n; i++) {
    const e = props.rels[i].exponents;
    const y = gutterT + i * cs;
    if (hl.has(i)) {
      ctx.fillStyle = P.passBg;
      ctx.fillRect(gutterL - 2, y, cols.value * cs + 4, cs);
    }
    for (let j = 0; j < cols.value; j++) {
      const v = e[j] ?? 0;
      const x = gutterL + j * cs;
      if (v === 0) ctx.fillStyle = props.cutCols[j] ? P.failBg : P.elev;
      else if (v & 1) ctx.fillStyle = hl.has(i) ? P.pass : P.accent;
      else ctx.fillStyle = hl.has(i) ? P.passBg : P.accentSoft;
      ctx.fillRect(x + gap / 2, y + gap / 2, cs - gap, cs - gap);
      if (showNum && v > 0) {
        ctx.fillStyle = v & 1 ? "#fff" : P.dim;
        ctx.fillText(String(v), x + cs / 2, y + cs / 2 + 1);
      }
    }
    if (hl.has(i)) {
      ctx.fillStyle = P.pass;
      ctx.fillRect(gutterL - 5, y, 3, cs);
    }
  }
  // active / selected outlines
  const outline = (i: number, col: string, w: number) => {
    if (i < 0 || i >= nrows.value) return;
    ctx.strokeStyle = col;
    ctx.lineWidth = w;
    ctx.strokeRect(gutterL - 1 + w / 2, gutterT + i * cs + w / 2, cols.value * cs + 2 - w, cs - w);
  };
  outline(props.selected, P.text, 1.5);
  outline(props.active, P.warn, 2);
  if (hover.value) outline(hover.value.r, P.dim, 1);
}

watch([() => props.cutCols, () => props.filled, () => props.rels, () => props.fb, () => props.rows, () => props.active, () => props.selected, () => props.highlight, cell, themeTick], () => nextTick(draw));
onMounted(() => nextTick(draw));
watch(hover, draw);

function locate(ev: MouseEvent) {
  const c = canvas.value;
  if (!c) return null;
  const rect = c.getBoundingClientRect();
  const x = ev.clientX - rect.left - gutterL;
  const y = ev.clientY - rect.top - gutterT;
  const j = Math.floor(x / cell.value);
  const i = Math.floor(y / cell.value);
  if (i < 0 || j < 0 || i >= props.filled || i >= props.rels.length || j >= cols.value) return null;
  return { r: i, c: j, x: ev.clientX - rect.left, y: ev.clientY - rect.top };
}
function onMove(ev: MouseEvent) {
  hover.value = locate(ev);
}
function onClick(ev: MouseEvent) {
  const h = locate(ev);
  if (h) emit("pick", h.r);
}

const tip = computed(() => {
  const h = hover.value;
  if (!h) return null;
  const rel = props.rels[h.r];
  const e = rel.exponents[h.c] ?? 0;
  return { rel, p: props.fb[h.c], e, x: h.x, y: h.y };
});
</script>

<template>
  <div ref="wrap" class="grid-wrap">
    <div class="scroller">
      <canvas ref="canvas" @mousemove="onMove" @mouseleave="hover = null" @click="onClick" style="cursor: crosshair"></canvas>
    </div>
    <div v-if="tip" class="tip" :style="{ left: Math.min(tip.x + 14, width - 230) + 'px', top: tip.y + 14 + 'px' }">
      <div class="t-title">relation #{{ tip.rel.index + 1 }} · prime {{ tip.p }}</div>
      <div class="t-row">x = {{ tip.rel.x }} (offset +{{ tip.rel.offset }})</div>
      <div class="t-row">Q(x) = x² − {{ tip.rel.m }}·N = {{ tip.rel.q }}</div>
      <div class="t-row">exponent {{ tip.e }} → parity <b>{{ tip.e & 1 }}</b> {{ tip.e > 0 && (tip.e & 1) === 0 ? "(even: vanishes mod 2)" : "" }}</div>
    </div>
  </div>
</template>

<style scoped>
.grid-wrap { position: relative; width: 100%; }
.scroller { overflow-x: auto; overflow-y: hidden; }
canvas { display: block; }
.tip {
  position: absolute; pointer-events: none; z-index: 5;
  background: var(--bg-elev-2); border: 1px solid var(--border); border-radius: 8px;
  padding: 7px 10px; font-size: 12px; box-shadow: var(--shadow); width: 220px;
}
.t-title { font-weight: 650; margin-bottom: 2px; }
.t-row { color: var(--text-dim); font-family: var(--font-mono); font-size: 11.5px; word-break: break-all; }
</style>
