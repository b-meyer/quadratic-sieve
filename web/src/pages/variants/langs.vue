<script setup lang="ts">
import { onUnmounted, provide, watch } from 'vue';
import VariantItem from '@/components/VariantItem.vue';
import { onModeHook } from '@/useModes';
import { VARIANTS } from '@/variantsData';
import { createVariantTree, familyFilter } from '@/variantTree';

const tree = createVariantTree('langs');
provide('variantTree', tree);

// Filtering to one family opens everything under it; clearing the filter restores the expanded tree.
watch(familyFilter, () => {
  const next = createVariantTree('langs');
  tree.open.clear();
  for (const id of next.open) tree.open.add(id);
  tree.filter = next.filter;
});

const stop = onModeHook('detailed', 'off', () => {
  tree.inspected = null;
});
onUnmounted(() => {
  stop();
  familyFilter.value = 'all';
});
</script>

<template>
  <ul class="m-0 min-w-0 list-none p-0 *:before:hidden *:after:hidden">
    <VariantItem :variant="VARIANTS" />
  </ul>
</template>
