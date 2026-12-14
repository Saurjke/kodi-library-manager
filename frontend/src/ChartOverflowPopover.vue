<script setup lang="ts">
import {computed, nextTick, onBeforeUnmount, onMounted, ref, useId, watch} from 'vue';
import {ArrowUpRight, ChevronDown} from '@lucide/vue';
import {locale, t} from './i18n';
import type {ChartValue} from './dashboardCharts';

const props = defineProps<{chartKey: string; title: string; items: ChartValue[]}>();
const active = defineModel<string|null>({required:true});
const emit = defineEmits<{select: [filter: string]}>();
const id = useId();
const trigger = ref<HTMLButtonElement|null>(null);
const panel = ref<HTMLElement|null>(null);
const pinned = ref(false);
const visible = computed(() => active.value===props.chartKey);
const position = ref<Record<string,string>>({});
const number = computed(() => new Intl.NumberFormat(locale.value));
let closeTimer: ReturnType<typeof setTimeout>|undefined;

function cancelClose() {
  if (closeTimer!==undefined) clearTimeout(closeTimer);
  closeTimer = undefined;
}
function place() {
  const anchor = trigger.value?.getBoundingClientRect();
  if (!anchor) return;
  const width = Math.min(306, window.innerWidth-24);
  const below = window.innerHeight-anchor.bottom-16;
  const above = anchor.top-16;
  position.value = {
    width: width+'px',
    left: Math.max(12,Math.min(anchor.left,window.innerWidth-width-12))+'px',
    maxHeight: Math.min(300,Math.max(below,above))+'px',
    ...(below>=200 || below>=above ? {top:anchor.bottom+6+'px'} : {bottom:window.innerHeight-anchor.top+6+'px'}),
  };
}
function enter() { cancelClose(); place(); active.value = props.chartKey; }
function leave() { cancelClose(); if (!pinned.value) closeTimer = setTimeout(close,180); }
function close() {
  cancelClose();
  pinned.value = false;
  if (visible.value) active.value = null;
}
watch(visible, shown=>{ if (!shown) { cancelClose(); pinned.value = false; } });

async function toggle(event: MouseEvent) {
  if (pinned.value) { close(); return; }
  enter();
  pinned.value = true;
  if (event.detail===0) {
    await nextTick();
    (panel.value?.querySelector('button') ?? panel.value)?.focus({preventScroll:true});
  }
}
function select(filter: string) { close(); emit('select',filter); }
function outside(event: PointerEvent) {
  const target = event.target as Node;
  if (visible.value && !trigger.value?.contains(target) && !panel.value?.contains(target)) close();
}
function escape(event: KeyboardEvent) {
  if (event.key!=='Escape' || !visible.value) return;
  if (panel.value?.contains(document.activeElement)) trigger.value?.focus({preventScroll:true});
  close();
}
function move(event: Event) {
  if (!visible.value || event.target===panel.value) return;
  const anchor = trigger.value?.getBoundingClientRect();
  if (!anchor || anchor.bottom<0 || anchor.top>window.innerHeight) { close(); return; }
  if (pinned.value || trigger.value?.matches(':hover') || panel.value?.matches(':hover')) place();
  else close();
}
onMounted(() => {
  window.addEventListener('pointerdown',outside);
  window.addEventListener('keydown',escape);
  window.addEventListener('scroll',move,true);
  window.addEventListener('resize',move);
});
onBeforeUnmount(() => {
  close();
  window.removeEventListener('pointerdown',outside);
  window.removeEventListener('keydown',escape);
  window.removeEventListener('scroll',move,true);
  window.removeEventListener('resize',move);
});
</script>

<template>
  <div class="chart-overflow">
    <button ref="trigger" type="button" class="chart-overflow-trigger" :aria-expanded="visible"
      :aria-controls="visible?id:undefined" @mouseenter="enter" @mouseleave="leave" @click="toggle">
      {{t('Другие')}} <ChevronDown :size="14" aria-hidden="true"/>
    </button>
    <Teleport to="body">
      <div v-if="visible" :id="id" ref="panel" class="chart-popup chart-overflow-panel" :style="position"
        role="region" tabindex="-1" :aria-label="title" @mouseenter="cancelClose" @mouseleave="leave">
        <strong class="chart-popup-heading">{{title}}</strong>
        <ul v-if="items.length">
          <li v-for="item in items" :key="item.name">
            <button v-if="item.filter" type="button" class="chart-overflow-row" @click="select(item.filter)">
              <span>{{item.label ?? t(item.name)}}</span><b>{{number.format(item.value)}}</b><ArrowUpRight :size="13" aria-hidden="true"/>
            </button>
            <div v-else class="chart-overflow-row"><span>{{item.label ?? t(item.name)}}</span><b>{{number.format(item.value)}}</b></div>
          </li>
        </ul>
        <span v-else class="chart-popup-empty">{{t('Других значений нет')}}</span>
      </div>
    </Teleport>
  </div>
</template>
