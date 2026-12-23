<script setup lang="ts">
import { useHead } from '@unhead/vue';
import { SITE } from '@/site';

useHead({
  title: SITE.name,
  meta: [{ name: 'description', content: `${SITE.name} home page.` }],
});
</script>

<template>
  <main class="p-32">
    <h1 class="text-32 text-brand font-bold">{{ SITE.name }}</h1>
  </main>
</template>
