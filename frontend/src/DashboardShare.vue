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
  ring?: boolean;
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
    const slice = {...item, share, offset, color};
    offset += share;
    return slice;
  });
});
const accent = computed(() => slices.value.find(item => item.name===props.focal && item.share)?.name ?? slices.value[0]?.name);
const segments = computed(() => slices.value.filter(item => item.share > 0).map(item => {
  const length = item.share*100;
  const gap = length < 100 ? Math.min(.9,length/2) : 0;
  return {...item, dash: `${length-gap} 100`, dashOffset: -(item.offset*100+gap/2)};
}));
const activeSlice = computed(() => slices.value.find(item => item.name===active.value));
</script>

<template>
  <div v-if="total" class="chart-share" :class="{'chart-share-composition':ring}">
    <svg v-if="ring" class="chart-share-ring" viewBox="0 0 120 120" role="img"
      :aria-labelledby="chartId+'-title '+chartId+'-desc'">
      <title :id="chartId+'-title'">{{title}}</title>
      <desc :id="chartId+'-desc'">{{t('Длина дуги показывает долю категории от общего количества.')}}</desc>
      <g transform="rotate(-90 60 60)">
        <g v-for="item in segments" :key="item.name" class="chart-share-arc"
          :class="{'chart-share-focal':item.name===accent,'is-muted':active!==null&&active!==item.name,'is-active':active===item.name}"
          :style="{'--chart-share-color':item.color}" @mouseenter="hovered=item.name" @mouseleave="hovered=null">
          <circle v-for="line in ['outline','fill']" :key="line" :class="'chart-share-arc-'+line"
            cx="60" cy="60" r="44" pathLength="100" :stroke-dasharray="item.dash" :stroke-dashoffset="item.dashOffset"/>
        </g>
      </g>
      <text v-if="activeSlice" class="chart-number" x="60" y="60" dominant-baseline="central"
        text-anchor="middle" aria-hidden="true">{{percentage.format(activeSlice.share)}}</text>
    </svg>
    <svg v-else class="chart-share-plot" viewBox="0 0 800 24" preserveAspectRatio="none" role="img"
      :aria-labelledby="chartId+'-title '+chartId+'-desc'">
      <title :id="chartId+'-title'">{{title}}</title>
      <desc :id="chartId+'-desc'">{{t('Ширина сегмента показывает долю категории от общего количества.')}}</desc>
      <rect v-for="item in segments" :key="item.name" :style="{'--chart-share-color':item.color}"
        :x="item.offset*800" y="1" :width="item.share*800" height="22" vector-effect="non-scaling-stroke"
        :class="{'chart-share-focal':item.name===accent,'is-muted':active!==null&&active!==item.name,'is-active':active===item.name}"
        @mouseenter="hovered=item.name" @mouseleave="hovered=null"/>
    </svg>
    <div class="chart-share-annotation">
      <div v-if="ring" class="chart-share-total">
        <strong class="chart-number">{{number.format(total)}}</strong>
        <span>{{totalLabel}}</span>
      </div>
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
      <slot/>
    </div>
  </div>
  <p v-else class="chart-empty">{{emptyLabel ?? t('Нет данных')}}</p>
</template>
