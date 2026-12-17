<script setup lang="ts">
defineProps<{ n: number | string; kicker: string; title: string; id?: string }>();
</script>

<template>
  <section class="sec card" :id="id">
    <header>
      <span class="num">{{ n }}</span>
      <div>
        <div class="kicker">{{ kicker }}</div>
        <h2>{{ title }}</h2>
      </div>
    </header>
    <div class="content"><slot /></div>
  </section>
</template>

<style scoped>
.sec { padding: 30px 34px 32px; scroll-margin-top: 16px; }
header { display: flex; gap: 16px; align-items: center; margin-bottom: 18px; }
.num { flex: none; width: 38px; height: 38px; border-radius: 12px; background: var(--accent-soft); color: var(--accent); font-weight: 750; font-size: 18px; display: inline-flex; align-items: center; justify-content: center; }
.kicker { font-size: 11px; text-transform: uppercase; letter-spacing: .09em; color: var(--text-faint); font-weight: 700; }
h2 { font-size: 22px; letter-spacing: -.02em; margin-top: 1px; }
.content { display: flex; flex-direction: column; gap: 18px; }
@media (max-width: 700px) { .sec { padding: 20px 16px; } }
</style>
