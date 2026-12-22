<script setup lang="ts">
defineProps<{
  kicker?: string;
  title: string;
  dek?: string;
  meta?: { k: string; v: string }[];
}>();
</script>

<template>
  <header class="page-header">
    <div v-if="kicker" class="ph-kicker">{{ kicker }}</div>
    <h1 class="ph-title">{{ title }}</h1>
    <p v-if="dek" class="ph-dek">{{ dek }}</p>
    <slot />
    <dl v-if="meta?.length" class="ph-meta">
      <div v-for="m in meta" :key="m.k">
        <dt>{{ m.k }}</dt>
        <dd>{{ m.v }}</dd>
      </div>
    </dl>
  </header>
</template>

<style scoped>
.page-header {
  padding: 8px 0 20px;
}
.ph-kicker {
  color: var(--text-faint);
  font-size: var(--fs-12);
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  margin-bottom: 6px;
}
.ph-title {
  font-size: var(--fs-28);
  line-height: 1.2;
}
.ph-dek {
  max-width: 68ch;
  margin: 8px 0 0;
  color: var(--text-dim);
  font-size: var(--fs-16);
  line-height: 1.55;
}
.ph-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 32px;
  margin: 16px 0 0;
  padding: 10px 0;
  border-top: 1px solid var(--border);
  border-bottom: 1px solid var(--border);
  font-size: var(--fs-13);
}
.ph-meta div {
  min-width: 0;
}
.ph-meta dt {
  color: var(--text-faint);
  font-size: var(--fs-12);
  text-transform: uppercase;
  letter-spacing: 0.06em;
}
.ph-meta dd {
  margin: 0;
}
</style>
