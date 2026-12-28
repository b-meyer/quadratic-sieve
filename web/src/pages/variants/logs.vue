<script setup lang="ts">
import { computed, ref } from 'vue';
import LogEntryItem from '@/components/LogEntryItem.vue';
import { LOGS } from '@/variantsData';

const cat = ref<string>('all');
const lang = ref<string>('all');
const query = ref<string>('');

const catPills = computed(() => {
  const base = [
    { id: 'all', label: 'All' },
    { id: 'algorithm', label: 'Algorithm' },
    { id: 'language', label: 'Language' },
  ];
  if (LOGS.some((e) => e.category === 'tooling')) base.push({ id: 'tooling', label: 'Tooling' });
  return base;
});
const langPills = computed(() => {
  const set = new Set<string>();
  for (const e of LOGS) if (e.language) set.add(e.language);
  return ['all', ...[...set].toSorted()];
});
const langLabel = (id: string) =>
  id === 'all' ? 'All languages' : (LOGS.find((e) => e.language === id)?.languageLabel ?? id);

const filtered = computed(() => {
  const q = query.value.trim().toLowerCase();
  return LOGS.filter((e) => {
    if (cat.value !== 'all' && e.category !== cat.value) return false;
    if (lang.value !== 'all' && e.language !== lang.value) return false;
    if (!q) return true;
    const hay = (
      e.title +
      ' ' +
      e.summary +
      ' ' +
      e.highlights.join(' ') +
      ' ' +
      e.commit +
      ' ' +
      (e.language ?? '')
    ).toLowerCase();
    return hay.includes(q);
  });
});
</script>

<template>
  <div class="flex flex-col gap-16">
    <section class="bg-panel border-line rounded-panel flex flex-wrap items-end gap-20 border p-20">
      <div class="flex flex-col gap-6">
        <span class="text-faint text-12 font-semibold tracking-[0.06em] uppercase">Category</span>
        <div class="flex flex-wrap gap-6">
          <button
            v-for="c in catPills"
            :key="c.id"
            class="btn px-13 py-5"
            :class="{ 'btn-active': cat === c.id }"
            @click="cat = c.id"
          >
            {{ c.label }}
          </button>
        </div>
      </div>
      <div v-if="langPills.length > 1" class="flex flex-col gap-6">
        <span class="text-faint text-12 font-semibold tracking-[0.06em] uppercase">Language</span>
        <div class="flex flex-wrap gap-6">
          <button
            v-for="l in langPills"
            :key="l"
            class="btn px-13 py-5"
            :class="{ 'btn-active': lang === l }"
            @click="lang = l"
          >
            {{ langLabel(l) }}
          </button>
        </div>
      </div>
      <div class="flex flex-[1_1_220px] flex-col gap-6">
        <span class="text-faint text-12 font-semibold tracking-[0.06em] uppercase">Search</span>
        <input
          v-model="query"
          type="search"
          placeholder="title, summary, commit…"
          class="w-full max-w-320"
        />
      </div>
    </section>

    <section class="bg-panel border-line rounded-panel border p-20">
      <div class="mb-4 flex flex-wrap items-center gap-12">
        <div class="text-faint text-12 font-semibold tracking-[0.06em] uppercase">
          {{ filtered.length }} of {{ LOGS.length }} entries
        </div>
      </div>
      <div v-if="!filtered.length" class="text-faint text-13 p-24 text-center">
        No entries match the current filter.
      </div>
      <ol v-else class="mt-10 mb-0 list-none p-0">
        <LogEntryItem v-for="e in filtered" :key="e.id" :entry="e" />
      </ol>
    </section>
  </div>
</template>
