<script setup lang="ts">
import {LayoutGrid, List} from '@lucide/vue';
import {t} from './i18n';

type View = 'wall' | 'table';
defineProps<{view: View; label: string}>();
const emit = defineEmits<{select: [view: View]}>();
</script>

<template>
 <div class="switch view-switch" role="group" :aria-label="label">
  <button type="button" :class="{chosen:view==='wall'}" :aria-pressed="view==='wall'"
   :aria-label="t('Режим постеров')" @click="emit('select','wall')">
   <LayoutGrid class="klm-icon" :size="18" aria-hidden="true"/>
  </button>
  <button type="button" :class="{chosen:view==='table'}" :aria-pressed="view==='table'"
   :aria-label="t('Режим таблицы')" @click="emit('select','table')">
   <List class="klm-icon" :size="18" aria-hidden="true"/>
  </button>
 </div>
</template>
