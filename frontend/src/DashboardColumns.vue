<script setup lang="ts">
import {computed, ref} from 'vue';
import DashboardPlot from './DashboardPlot.vue';
import {barDelay, barPaint, chartColor, chartTicks, plotGrid, valueAxis, type PlotTheme} from './dashboardCharts';
import {locale, t} from './i18n';

const props = defineProps<{
  buckets: number[];
  color: string;
  label: string;
}>();
const items = computed(() => {
  const first = props.buckets.findIndex(value=>value>0);
  return first===-1 ? [] : props.buckets.slice(first).map((value,index)=>{
    const lower = first+index;
    return {name:lower+'–'+(lower+1),value};
  });
});
const peak = computed(() => Math.max(0,...props.buckets));
const ticks = computed(() => chartTicks(peak.value));
const end = computed(() => ticks.value[ticks.value.length-1]);
const total = computed(() => props.buckets.reduce((sum,value)=>sum+value,0));
const number = computed(() => new Intl.NumberFormat(locale.value));
const hovered = ref<string|null>(null);
const focused = ref<string|null>(null);
const selected = ref<string|null>(null);
const active = computed(() => hovered.value ?? focused.value ?? selected.value);
const activeItem = computed(() => items.value.find(item=>item.name===active.value));
const activeColumn = computed(() => {
  const dataIndex = items.value.findIndex(item=>item.name===active.value);
  return dataIndex<0 ? null : {dataIndex};
});

function options(theme: PlotTheme) {
  const tone = chartColor(theme,props.color);
  return {
    grid: plotGrid,
    xAxis: {type: 'category', show: false, data: items.value.map(item => item.name)},
    yAxis: valueAxis(theme, end.value, ticks.value[1]),
    series: [{
      id:'ratings',type:'bar',silent:true,barMaxWidth:32,barCategoryGap:'34%',
      animationDelay:barDelay,emphasis:{itemStyle:{borderWidth:2}},
      data:items.value.map(item=>({name:item.name,value:item.value || null,
        itemStyle:barPaint(tone,item.value===peak.value,false)})),
    }],
  };
}
</script>

<template>
  <div v-if="items.length" class="chart-column-scroll">
    <div class="chart-columns" :style="{'--chart-columns':items.length}" role="group" :aria-label="label">
      <div class="chart-column-scale chart-number" aria-hidden="true">
        <span v-for="tick in ticks" :key="tick" :style="{top:100*(1-tick/end)+'%'}">{{number.format(tick)}}</span>
      </div>
      <div class="chart-column-plot">
        <DashboardPlot class="chart-column-visual" :options="options" :highlight="activeColumn"/>
        <button v-for="item in items" :key="item.name" type="button" class="chart-column"
          :class="{'is-active':active===item.name}" :aria-pressed="selected===item.name"
          :aria-label="t('Оценка')+' '+item.name+' · '+number.format(item.value)"
          @mouseenter="hovered=item.name" @mouseleave="hovered=null"
          @focus="focused=item.name" @blur="focused=null" @click="selected=selected===item.name ? null : item.name">
          <span class="chart-column-track" aria-hidden="true"></span>
          <span class="chart-column-label" aria-hidden="true">{{item.name}}</span>
        </button>
      </div>
    </div>
  </div>
  <div v-if="items.length" class="chart-rating-detail" aria-live="polite">
    <template v-if="activeItem">
      <strong>{{t('Оценка')}} {{activeItem.name}}</strong>
      <span class="chart-number">{{number.format(activeItem.value)}}</span>
    </template>
    <span v-else>{{t('С оценкой · {0}',number.format(total))}}</span>
  </div>
  <p v-else class="chart-empty">{{t('В локальном каталоге пока нет оценок Kodi')}}</p>
</template>
