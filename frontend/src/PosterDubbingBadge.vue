<script setup lang="ts">
import {AudioLines} from '@lucide/vue';
import {t} from './i18n';

defineProps<{count?:number|null}>();
</script>

<template>
  <span v-if="count" class="poster-dubbing" :aria-label="t('Озвучек: ') + count">
    <AudioLines class="klm-icon" :size="14" aria-hidden="true"/> {{count}}
  </span>
</template>
