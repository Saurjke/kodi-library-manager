<script setup lang="ts">
import { X } from '@lucide/vue';
import { ref } from 'vue';
import { t } from './i18n';

defineProps<{label:string; placeholder:string}>();
const query = defineModel<string>({required:true});
const input = ref<HTMLInputElement|null>(null);

function clear() {
  query.value = '';
  input.value?.focus({preventScroll:true});
}
</script>

<template>
  <div class="catalog-search">
    <input ref="input" v-model="query" role="searchbox" :placeholder="placeholder" :aria-label="label">
    <button v-if="query" type="button" class="catalog-search-clear" :aria-label="t('Очистить поиск')"
      @click="clear">
      <X :size="18" aria-hidden="true"/>
    </button>
  </div>
</template>

<style scoped>
.catalog-search {
  position:relative;
  flex:1 1 190px;
  min-width:0;
}
.catalog-search input {
  display:block;
  width:100%;
  min-width:0;
  height:50px;
  padding-block:0;
}
.catalog-search:has(.catalog-search-clear) input {padding-inline-end:48px}
.catalog-search .catalog-search-clear {
  position:absolute;
  inset-block-start:50%;
  inset-inline-end:7px;
  transform:translateY(-50%);
  display:grid;
  place-items:center;
  width:34px;
  height:34px;
  padding:0;
  border:0;
  border-radius:8px;
  color:var(--status-ink);
  background:transparent;
  cursor:pointer;
}
.catalog-search .catalog-search-clear:hover {background:var(--table-row-highlight)}
</style>
