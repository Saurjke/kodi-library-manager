<script setup lang="ts">
import {X} from '@lucide/vue';
import {t} from './i18n';

defineProps<{title: string; titleId: string; closeDisabled?: boolean}>();
const emit = defineEmits<{close: []}>();
</script>

<template>
 <div class="release-dialog-heading">
  <h2 :id="titleId">{{title}}</h2>
  <button type="button" class="release-close" :aria-label="t('Закрыть')" :disabled="closeDisabled" @click="emit('close')">
   <X :size="18" aria-hidden="true"/>
  </button>
 </div>
</template>
