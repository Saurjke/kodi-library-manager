<script setup lang="ts">
import {ArrowDown, ArrowUp} from '@lucide/vue';
import DarkSelect from './DarkSelect.vue';
import {t} from './i18n';
import {vControlTooltip} from './controlTooltip';

defineProps<{sort:string; desc:boolean; options:{value:string; label:string}[]}>();
const emit=defineEmits<{sort:[field:string, desc:boolean]}>();
</script>

<template>
    <div class="wall-catalog-sort">
      <DarkSelect :model-value="sort" :options="options" :label="t('Сортировка')" action
        @update:model-value="field=>emit('sort',field,field===sort?desc:field!=='name'&&field!=='title')"/>
      <button type="button" class="dashboard-action wall-sort-direction"
        :aria-label="t(desc?'Сортировка по убыванию':'Сортировка по возрастанию')"
        v-control-tooltip="t(desc?'Сортировка по убыванию':'Сортировка по возрастанию')"
        @click="emit('sort',sort||'name',!desc)">
        <component :is="desc?ArrowDown:ArrowUp" :size="17" aria-hidden="true"/>
      </button>
    </div>
</template>

<style scoped>
.wall-catalog-sort {display:flex;align-items:center;gap:8px;min-width:0;flex:0 1 auto}
.wall-catalog-sort .dark-select {min-width:0}
.wall-catalog-sort :deep(.dark-select-trigger) {gap:16px}
.wall-sort-direction {width:40px;padding:0;flex:none}
</style>
