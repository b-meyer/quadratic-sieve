<script setup lang="ts">
import { onUnmounted, provide } from 'vue';
import VariantItem from '@/components/VariantItem.vue';
import { onModeHook } from '@/useModes';
import { VARIANTS } from '@/variantsData';
import { createVariantTree } from '@/variantTree';

const tree = createVariantTree('types');
provide('variantTree', tree);

// Details drawers only exist in Detailed mode; close an open one when it is turned off.
const stop = onModeHook('detailed', 'off', () => {
  tree.inspected = null;
});
onUnmounted(stop);
</script>

<template>
  <ul class="m-0 min-w-0 list-none p-0 *:before:hidden *:after:hidden">
    <VariantItem :variant="VARIANTS" />
  </ul>
</template>
