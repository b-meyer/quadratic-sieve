<script setup lang="ts">
defineProps<{ kind: "why" | "v2"; title: string }>();
</script>

<template>
  <aside class="callout" :class="kind">
    <div class="tag">{{ kind === "why" ? "Why it works" : "Upcoming · spec v2" }}</div>
    <div class="body">
      <b>{{ title }}</b>
      <div class="txt"><slot /></div>
    </div>
  </aside>
</template>

<style scoped>
.callout { display: flex; gap: 14px; align-items: flex-start; padding: 12px 16px; border-radius: 12px; border: 1px solid var(--border-soft); background: var(--bg-elev); font-size: 13px; }
.callout.why { border-left: 3px solid var(--c2); }
.callout.v2 { border-left: 3px solid var(--c5); border-style: dashed; border-left-style: solid; }
.tag { flex: none; font-size: 10.5px; font-weight: 750; text-transform: uppercase; letter-spacing: .06em; padding: 2px 8px; border-radius: 6px; margin-top: 1px; white-space: nowrap; }
.why .tag { background: var(--pass-bg); color: var(--pass); }
.v2 .tag { background: var(--timeout-bg); color: var(--timeout); }
.body b { display: block; margin-bottom: 2px; font-size: 13.5px; }
.txt { color: var(--text-dim); line-height: 1.55; }
.txt :deep(code), .txt :deep(.mono) { color: var(--text); font-size: 12px; }
</style>
