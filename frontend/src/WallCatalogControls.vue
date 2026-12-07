<script setup lang="ts">
import {computed, nextTick, ref, useId} from 'vue';
import {ArrowDown, ArrowUp, SlidersHorizontal} from '@lucide/vue';
import DarkSelect from './DarkSelect.vue';
import DialogHeading from './DialogHeading.vue';
import {t} from './i18n';
import {vControlTooltip} from './controlTooltip';

type Choice = {id:string; label:string};
type Option = {value:string; label:string};
type Filters = {year:string; genre:string; flags:string[]};
const props = defineProps<{
  sort:string; desc:boolean; filters:Filters;
  groups:{label:string; choices:Choice[]}[];
  years:Option[]; genres:Option[];
}>();
const emit = defineEmits<{sort:[field:string, desc:boolean]; apply:[filters:Filters]}>();
const dialog = ref<HTMLDialogElement|null>(null);
const filterButton = ref<HTMLButtonElement|null>(null);
const dialogTitle = useId();
const emptyFilters = (): Filters => ({year:'',genre:'',flags:[]});
const draft = ref<Filters>(emptyFilters());
const count = computed(() => props.filters.flags.length + Number(!!props.filters.year) + Number(!!props.filters.genre));
const sortOptions = computed(() => [
  {value:'premiered',label:t('По дате выхода')},
  {value:'name',label:t('По названию')},
  {value:'rating',label:t('По рейтингу')},
  {value:'dubbings',label:t('По озвучкам')},
  ...(props.sort==='resolution'?[{value:'resolution',label:t('По разрешению')}]:[]),
]);

function openFilters() {
  draft.value = {...props.filters, flags:[...props.filters.flags]};
  dialog.value?.showModal();
}
function selectFilter(id:string, choices:Choice[]) {
  const remaining = draft.value.flags.filter(value => !choices.some(choice => choice.id===value));
  draft.value.flags = draft.value.flags.includes(id) ? remaining : [...remaining,id];
}
function applyFilters() {
  emit('apply',draft.value);
  dialog.value?.close();
}
async function resetAppliedFilters() {
  emit('apply',emptyFilters());
  await nextTick();
  filterButton.value?.focus({preventScroll:true});
}
</script>

<template>
  <div class="wall-catalog-tools">
    <div class="wall-catalog-sort">
      <DarkSelect :model-value="sort" :options="sortOptions" :label="t('Сортировка')"
        @update:model-value="field=>emit('sort',field,field===sort?desc:field!=='name')"/>
      <button type="button" class="dashboard-action wall-sort-direction"
        :aria-label="t(desc?'Сортировка по убыванию':'Сортировка по возрастанию')"
        v-control-tooltip="t(desc?'Сортировка по убыванию':'Сортировка по возрастанию')"
        @click="emit('sort',sort||'name',!desc)">
        <component :is="desc?ArrowDown:ArrowUp" :size="17" aria-hidden="true"/>
      </button>
    </div>
    <slot/>
    <div class="wall-filter-actions">
      <button v-if="count" class="dashboard-action wall-filter-reset" type="button"
        :aria-label="t('Сбросить фильтры')" @click="resetAppliedFilters">{{t('Сбросить')}}</button>
      <button ref="filterButton" class="dashboard-action wall-filter-button" type="button" aria-haspopup="dialog" @click="openFilters">
        <SlidersHorizontal :size="17" aria-hidden="true"/> {{t('Фильтры')}}<span v-if="count" class="wall-filter-count">{{count}}</span>
      </button>
    </div>
  </div>

  <dialog ref="dialog" class="release-dialog wall-filter-dialog" :aria-labelledby="dialogTitle">
    <DialogHeading :title-id="dialogTitle" :title="t('Фильтры')" @close="dialog?.close()"/>
    <div class="wall-filter-fields">
      <div class="wall-filter-select">
        <span>{{t('Год')}}</span>
        <DarkSelect v-model="draft.year" :label="t('Год')" :options="years" local/>
      </div>
      <div class="wall-filter-select">
        <span>{{t('Жанр')}}</span>
        <DarkSelect v-model="draft.genre" :label="t('Жанр')" :options="genres" local/>
      </div>
    </div>
    <template v-for="group in groups" :key="group.label">
      <fieldset v-if="group.choices.length" class="wall-filter-group">
        <legend>{{t(group.label)}}</legend>
        <div class="wall-filter-chips">
          <button v-for="choice in group.choices" :key="choice.id" type="button" class="chip"
            :class="{chosen:draft.flags.includes(choice.id)}" :aria-pressed="draft.flags.includes(choice.id)"
            @click="selectFilter(choice.id,group.choices)">{{t(choice.label)}}</button>
        </div>
      </fieldset>
    </template>
    <div class="release-actions">
      <button class="release-secondary" type="button" @click="draft=emptyFilters()">{{t('Сбросить')}}</button>
      <button class="primary" type="button" @click="applyFilters">{{t('Применить фильтры')}}</button>
    </div>
  </dialog>
</template>

<style scoped>
.wall-catalog-tools,.wall-catalog-sort {display:flex;align-items:center;gap:8px;min-width:0}
.wall-catalog-tools {flex-wrap:wrap;margin-block:0 15px}
.wall-catalog-sort {flex:0 1 auto}
.wall-catalog-sort .dark-select {min-width:0}
.wall-catalog-sort :deep(.dark-select-trigger) {min-height:40px;cursor:pointer}
.wall-sort-direction {width:40px;padding:0;flex:none}
.wall-filter-actions {display:flex;flex-wrap:wrap;justify-content:flex-end;gap:8px;max-width:100%;margin-inline-start:auto}
.wall-filter-count {min-width:1.55em;padding-inline:.2em;border-radius:.3em;background:var(--table-row-highlight);font-weight:700}
.wall-filter-dialog {width:min(580px,calc(100% - 24px))}
.wall-filter-fields {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.wall-filter-select {display:grid;gap:6px;min-width:0}
.wall-filter-select :deep(.dark-select-trigger) {height:40px;min-height:40px}
.wall-filter-group {border:0;margin:16px 0 0;padding:0;min-width:0}
.wall-filter-group legend {padding:0;margin-bottom:6px}
.wall-filter-chips {display:flex;flex-wrap:wrap;gap:6px}
@media(max-width:480px){.wall-filter-fields{grid-template-columns:minmax(0,1fr)}}
</style>
