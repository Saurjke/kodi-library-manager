<script setup lang="ts">
import {AudioLines} from '@lucide/vue';
import {t} from './i18n';

defineProps<{count?:number|null; label?:string|null}>();
</script>

<template>
  <span v-if="count || (label && label !== '0')" class="poster-dubbing" :aria-label="t(label ? 'Озвучек по сезонам: ' : 'Озвучек: ') + (label || count)">
    <AudioLines class="klm-icon" :size="14" aria-hidden="true"/> {{label || count}}
  </span>
</template>
