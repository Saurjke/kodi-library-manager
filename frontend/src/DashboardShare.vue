<script setup lang="ts">
import {computed, ref} from 'vue';
import {ArrowUpRight} from '@lucide/vue';
import DashboardPlot from './DashboardPlot.vue';
import TitlePopover from './TitlePopover.vue';
import {barPaint, chartColor, plotGrid, translucent, type ChartHit, type ChartValue, type PlotTheme} from './dashboardCharts';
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
const hovered = ref<string|null>(null);
const focused = ref<string|null>(null);
const active = computed(() => hovered.value ?? focused.value);
const total = computed(() => props.items.reduce((sum,item) => sum + item.value,0));
const number = computed(() => new Intl.NumberFormat(locale.value));
const percentage = computed(() => new Intl.NumberFormat(locale.value,{style:'percent',maximumFractionDigits:1}));
const seriesColors = ['blue','teal','violet','orange','pink','cyan','gold','lilac','lime'];

const slices = computed(() => {
  return [...props.items].sort((a,b) => b.value - a.value).map((item, index) => {
    const share = total.value ? item.value / total.value : 0;
    const color = item.color ?? 'var(--chart-series-'+seriesColors[index%seriesColors.length]+')';
    return {...item, share, color};
  });
});
const accent = computed(() => slices.value.find(item => item.name===props.focal && item.share)?.name ?? slices.value[0]?.name);
const segments = computed(() => slices.value.filter(item => item.share > 0));
const activeSlice = computed(() => slices.value.find(item => item.name===active.value));
const activeHit = computed(() => {
  const index = segments.value.findIndex(item => item.name===active.value);
  return index<0 ? null : props.ring ? {dataIndex:index} : {dataIndex:0,seriesIndex:index};
});

function itemFor(hit: ChartHit) {
  return segments.value[props.ring ? hit.dataIndex : (hit.seriesIndex ?? -1)];
}
function inspect(hit: ChartHit|null) {
  hovered.value = hit ? itemFor(hit)?.name ?? null : null;
}
function select(hit: ChartHit) {
  const item = itemFor(hit);
  if (props.interactive && item) emit('select',item.name);
}

function options(theme: PlotTheme) {
  const data = segments.value.map(item => {
    const tone = chartColor(theme,item.color);
    const focal = item.name === accent.value;
    const paint = barPaint(tone, focal, true);
    return {
      name:item.name, value:item.value,
      itemStyle:props.ring ? {
        ...paint,
        color:{type:'radial' as const,x:.5,y:.5,r:.5,colorStops:paint.color.colorStops},
      } : {color:translucent(tone,focal ? 68 : 42),borderColor:translucent(tone,72),borderWidth:1},
      emphasis:{itemStyle:{color:props.ring ? barPaint(tone,true,true).color : translucent(tone,88)}},
    };
  });
  if (props.ring) {
    return {series:[{
      id:'composition',type:'pie',radius:['54%','92%'],startAngle:90,padAngle:0,
      animationType:'expansion',label:{show:false},labelLine:{show:false},
      emphasis:{focus:'self',scale:true,scaleSize:3},cursor:'default',data,
    }]};
  }
  return {
    grid:plotGrid,
    xAxis:{type:'value',show:false,max:total.value},
    yAxis:{type:'category',show:false,data:['share']},
    series:data.map((item,index)=>({
      id:item.name,name:item.name,type:'bar',stack:'share',barWidth:'100%',
      animationDelay:()=>Math.min(index*32,220),cursor:props.interactive ? 'pointer' : 'default',
      emphasis:{focus:'series',itemStyle:item.emphasis.itemStyle},
      data:[item],
    })),
  };
}
</script>

<template>
  <div v-if="total" class="chart-share" :class="{'chart-share-composition':ring,'chart-share-interactive':interactive}">
    <div :class="ring ? 'chart-share-ring' : 'chart-share-plot'">
      <DashboardPlot class="chart-share-engine" :options="options" :highlight="activeHit" @inspect="inspect" @select="select"/>
      <strong v-if="ring && activeSlice" class="chart-share-center chart-number" aria-hidden="true">{{percentage.format(activeSlice.share)}}</strong>
    </div>
    <div class="chart-share-annotation">
      <div v-if="ring" class="chart-share-total">
        <strong class="chart-number">{{number.format(total)}}</strong>
        <span>{{totalLabel}}</span>
      </div>
      <ul class="chart-share-legend" :aria-label="title">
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
