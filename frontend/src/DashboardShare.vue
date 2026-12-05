<script setup lang="ts">
import {computed, ref, useId} from 'vue';
import {ArrowUpRight} from '@lucide/vue';
import TitlePopover from './TitlePopover.vue';
import {type ChartValue} from './dashboardCharts';
import {locale, t} from './i18n';

const props = defineProps<{
  title: string;
  items: ChartValue[];
  interactive?: boolean;
  showTotal?: boolean;
  totalLabel?: string;
  emptyLabel?: string;
  focal?: string;
}>();
const emit = defineEmits<{select: [name: string]}>();
const chartId = useId();
const hovered = ref<string|null>(null);
const focused = ref<string|null>(null);
const active = computed(() => hovered.value ?? focused.value);
const total = computed(() => props.items.reduce((sum,item) => sum + item.value,0));
const number = computed(() => new Intl.NumberFormat(locale.value));
const percentage = computed(() => new Intl.NumberFormat(locale.value,{style:'percent',maximumFractionDigits:1}));
const seriesColors = ['blue','teal','violet','orange','pink','cyan','gold','lilac','lime'];

const slices = computed(() => {
  let offset = 0;
  return [...props.items].sort((a,b) => b.value - a.value).map((item, index) => {
    const share = total.value ? item.value / total.value : 0;
    const color = item.color ?? 'var(--chart-series-'+seriesColors[index%seriesColors.length]+')';
    const slice = {...item, share, x:offset, color};
    offset += share*800;
    return slice;
  });
});
const accent = computed(() => slices.value.find(item => item.name===props.focal && item.share)?.name ?? slices.value[0]?.name);
</script>

<template>
  <div v-if="total" class="chart-share">
    <div v-if="showTotal" class="chart-share-total">
      <strong class="chart-number">{{number.format(total)}}</strong>
      <span>{{totalLabel}}</span>
    </div>
    <svg class="chart-share-plot" viewBox="0 0 800 24" preserveAspectRatio="none" role="img"
      :aria-labelledby="chartId+'-title '+chartId+'-desc'" @mouseleave="hovered=null">
      <title :id="chartId+'-title'">{{title}}</title>
      <desc :id="chartId+'-desc'">{{t('Ширина сегмента показывает долю категории от общего количества.')}}</desc>
      <g v-for="(item,index) in slices.filter(item=>item.share)" :key="item.name"
        :style="{'--chart-share-color':item.color}" @mouseenter="hovered=item.name">
        <rect :x="item.x" y="0" :width="item.share*800" height="24" :data-share="item.share*100"
          :class="{'chart-share-focal':item.name===accent,'is-muted':active!==null&&active!==item.name}"/>
        <line v-if="index" :x1="item.x" :x2="item.x" y1="0" y2="24" vector-effect="non-scaling-stroke"/>
      </g>
    </svg>
    <ul class="chart-share-legend">
      <li v-for="item in slices" :key="item.name">
        <component :is="interactive ? 'button' : 'div'" :type="interactive ? 'button' : undefined" :tabindex="interactive ? undefined : 0"
          class="chart-share-row" :class="{'is-active':active===item.name,'chart-share-focal':item.name===accent}"
          :style="{'--chart-share-color':item.color}"
          @mouseenter="hovered=item.name" @mouseleave="hovered=null" @focus="focused=item.name" @blur="focused=null"
          @click="interactive && emit('select',item.name)">
          <i class="chart-key" aria-hidden="true"></i>
          <TitlePopover class="chart-share-label" :title="item.label ?? t(item.name)" pointer-only/>
          <strong class="chart-number">{{number.format(item.value)}}</strong>
          <span class="chart-number chart-share-percent">{{percentage.format(item.share)}}</span>
          <ArrowUpRight v-if="interactive" :size="14" class="chart-row-icon" aria-hidden="true"/>
        </component>
      </li>
    </ul>
  </div>
  <p v-else class="chart-empty">{{emptyLabel ?? t('Нет данных')}}</p>
</template>
