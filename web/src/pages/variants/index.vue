<script setup lang="ts">
import { onUnmounted, provide } from 'vue';
import VariantItem from '@/components/VariantItem.vue';
import { onModeHook } from '@/useModes';
import { VARIANTS, type Variant } from '@/variantsData';
import { createVariantTree } from '@/variantTree';

/**
 * Types shows only Spec v3, the shared implementation branches, and the implementation types. Drop
 * each type's runtime children so those nodes have no expand control.
 */
function typesOnly(node: Variant): Variant {
  if (node.kind === 'impl') {
    const { children: _runtimes, ...rest } = node;
    return rest;
  }
  if (!node.children) return node;
  return { ...node, children: node.children.map(typesOnly) };
}

const variants = typesOnly(VARIANTS);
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
    <VariantItem :variant="variants" />
  </ul>
</template>
