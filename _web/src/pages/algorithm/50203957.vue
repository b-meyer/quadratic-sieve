<script setup lang="ts">
import { TRACES } from '@/algorithmTraces';
import AlgoTrace from '@/components/AlgoTrace.vue';
</script>

<template>
  <AlgoTrace :trace="TRACES['50203957']" />
</template>
