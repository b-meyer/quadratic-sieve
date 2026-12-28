<script setup lang="ts">
import { STATIONS } from '@/algorithmData';
import AlgoStation from '@/components/AlgoStation.vue';
</script>

<template>
  <AlgoStation :station="STATIONS[1]" />
</template>
