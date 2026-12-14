<script setup lang="ts">
import {computed, onBeforeUnmount, onMounted, ref} from 'vue';
import {ArrowUpRight} from '@lucide/vue';
import DashboardPlot from './DashboardPlot.vue';
import TitlePopover from './TitlePopover.vue';
import {barDelay, barPaint, chartTicks, plotGrid, rankedChartValues, valueAxis, type ChartValue, type PlotTheme} from './dashboardCharts';
import {cursorTipFromKeyboardFocus, cursorTipFromMouse, titleTipPosition, type TitleTipPosition} from './cursorTooltip';
import {locale, t} from './i18n';

const props = defineProps<{
  items: ChartValue[];
  interactive?: boolean;
  focal?: string;
  chronological?: boolean;
  detailTooltip?: boolean;
}>();
const emit = defineEmits<{select: [name: string, filter?: string]}>();
const sorted = computed(() => rankedChartValues(props.items));
const visibleItems = computed(() => props.chronological ? props.items : sorted.value);
const ticks = computed(() => chartTicks(sorted.value[0]?.value ?? 0));
const end = computed(() => ticks.value[ticks.value.length-1]);
const highlight = computed(() => sorted.value.some(item => item.name === props.focal)
  ? props.focal : sorted.value[0]?.name);
const number = computed(() => new Intl.NumberFormat(locale.value));
const active = ref<number|null>(null);
const activeBar = computed(() => active.value===null ? null : {dataIndex: active.value});
const tip = ref<TitleTipPosition|null>(null);
const tipTone = ref('');
const currentItem = computed(() => active.value===null ? null : visibleItems.value[active.value]);

function canSelect(item: ChartValue) { return props.interactive && item.filter!==null; }

function enter(event: MouseEvent|FocusEvent,index: number) {
  active.value = index;
  if (!props.detailTooltip) return;
  const position = event instanceof MouseEvent ? cursorTipFromMouse(event,240) : cursorTipFromKeyboardFocus(event,240);
  if (!position) return;
  const style = getComputedStyle(event.currentTarget as HTMLElement);
  tipTone.value = style.getPropertyValue('--chart-tone').trim() || style.getPropertyValue('--diagram-accent').trim();
  tip.value = titleTipPosition(position);
}

function follow(event: MouseEvent) {
  if (tip.value) tip.value = titleTipPosition(cursorTipFromMouse(event,240));
}

function leave() { active.value = null; tip.value = null; }
function dismissTip(event: KeyboardEvent) { if (event.key==='Escape') leave(); }
onMounted(() => {
  if (!props.detailTooltip) return;
  window.addEventListener('scroll',leave,true);
  window.addEventListener('resize',leave);
  window.addEventListener('keydown',dismissTip);
});
onBeforeUnmount(() => {
  window.removeEventListener('scroll',leave,true);
  window.removeEventListener('resize',leave);
  window.removeEventListener('keydown',dismissTip);
});

function barsOptions(theme: PlotTheme) {
  const tone = theme.color('--chart-tone') || theme.color('--diagram-accent');
  return {
    grid: plotGrid,
    xAxis: valueAxis(theme, end.value, ticks.value[1]),
    yAxis: {type: 'category', inverse: true, show: false, data: visibleItems.value.map(item => item.name)},
    series: [{
      id: 'bars', type: 'bar', silent: true, barMaxWidth: parseFloat(theme.color('--chart-bar-thickness')) || 14,
      animationDelay: barDelay, emphasis: {itemStyle: {borderWidth: 2}},
      data: visibleItems.value.map(item => ({
        name: item.name, value: item.value, itemStyle: barPaint(tone, item.name===highlight.value, true),
      })),
    }],
  };
}
</script>

<template>
  <div v-if="items.length" class="chart-bars" :class="{'chart-bars-interactive':interactive}">
    <div class="chart-bar-body">
      <DashboardPlot class="chart-bar-visual" :options="barsOptions" :highlight="activeBar"/>
      <ul class="chart-bar-list">
      <li v-for="(item,index) in visibleItems" :key="item.name">
        <component :is="canSelect(item) ? 'button' : 'div'" :type="canSelect(item) ? 'button' : undefined"
          class="chart-bar-row" :class="{'chart-bar-focal':item.name===highlight}"
          @mouseenter="enter($event,index)" @mousemove="follow" @mouseleave="leave" @focus="enter($event,index)" @blur="leave"
          @click="canSelect(item) && emit('select',item.name,item.filter??undefined)">
          <span v-if="detailTooltip" class="chart-bar-label">{{item.label ?? t(item.name)}}</span>
          <TitlePopover v-else class="chart-bar-label" :title="item.label ?? t(item.name)" pointer-only/>
          <span aria-hidden="true"></span>
          <strong class="chart-number">{{number.format(item.value)}}</strong>
          <ArrowUpRight v-if="canSelect(item)" :size="14" class="chart-row-icon" aria-hidden="true"/>
        </component>
      </li>
      </ul>
    </div>
    <div class="chart-bar-axis" aria-hidden="true">
      <span></span>
      <span class="chart-axis-values"><span v-for="tick in ticks" :key="tick" :style="{left:100*tick/end+'%'}">{{number.format(tick)}}</span></span>
    </div>
    <Teleport v-if="detailTooltip" to="body">
      <div v-if="tip && currentItem" class="chart-detail-tooltip" role="tooltip"
        :data-below="tip.below || undefined" :style="{left:tip.x+'px',top:tip.y+'px','--chart-tip-tone':tipTone}">
        <i class="chart-popup-key" aria-hidden="true"></i>
        <span>{{currentItem.label ?? t(currentItem.name)}}</span>
        <b>{{number.format(currentItem.value)}}</b>
      </div>
    </Teleport>
  </div>
  <p v-else class="chart-empty">{{t('Нет данных')}}</p>
</template>
