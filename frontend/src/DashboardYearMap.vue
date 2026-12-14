<script setup lang="ts">
import {computed, onBeforeUnmount, onMounted, ref} from 'vue';
import type {CustomSeriesOption} from 'echarts/charts';
import DashboardPlot from './DashboardPlot.vue';
import {translucent, type PlotTheme} from './dashboardCharts';
import {cursorTipFromMouse, titleTipPosition, type TitleTipPosition} from './cursorTooltip';
import {decadeLabel, locale, t} from './i18n';

const props = defineProps<{items: {name: string | number; value: number}[]}>();
const emit = defineEmits<{select:[year:number]}>();
const tip = ref<(TitleTipPosition & {year: number})|null>(null);
const number = computed(() => new Intl.NumberFormat(locale.value));
const counts = computed(() => new Map(props.items.map(item => [Number(item.name),item.value])));
const years = computed(() => [...counts.value.keys()].filter(Number.isInteger).sort((a,b)=>a-b));
const total = computed(() => props.items.reduce((sum,item) => sum+item.value,0));
const highest = computed(() => Math.max(1,...counts.value.values()));
const decades = computed(() => {
  const first = years.value[0], last = years.value[years.value.length-1];
  if (first===undefined || last===undefined) return [];
  const start = Math.floor(first/10)*10;
  return Array.from({length:Math.floor(last/10)-start/10+1},(_,index)=>start+index*10);
});
const peakYear = computed(() => years.value.find(year => counts.value.get(year)===highest.value) ?? null);
const value = (year: number) => counts.value.get(year) ?? 0;
const level = (year: number) => Math.ceil(5*value(year)/highest.value);
const label = (year: number) => t('Год {0} · фильмов {1}', year, number.value.format(value(year)));
const tipWidth = 210;
const weights = [6,16,28,43,60,78];

function calendarOptions(theme: PlotTheme) {
  const gap = parseFloat(theme.color('--year-gap'));
  const tone = theme.color('--chart-series-teal');
  const rows = decades.value;
  const series: CustomSeriesOption = {
    id:'release-years',type:'custom',coordinateSystem:'none',silent:true,
    animationDelay: index=>Math.min(index*7,280),
    data:rows.flatMap((decade,row)=>Array.from({length:10},(_,column)=>{
      const year = decade+column;
      return {id:String(year),value:[column,row,level(year),Number(year===peakYear.value)]};
    })),
    renderItem(_params, api) {
      const size = (api.getWidth()+gap)/10-gap;
      const x = Number(api.value(0))*(size+gap), y = Number(api.value(1))*(size+gap);
      return {
        type:'rect',
        shape:{x:x+.5,y:y+.5,width:Math.max(0,size-1),height:Math.max(0,size-1),r:3},
        style:{fill:translucent(tone,weights[Number(api.value(2))]),stroke:translucent(tone,api.value(3) ? 90 : 25),lineWidth:1},
        enterFrom:{shape:{x:x+size/2,y:y+size/2,width:0,height:0},style:{opacity:0}},
      };
    },
  };
  return {series:[series]};
}

function showPointerTip(event: MouseEvent, year: number) {
  tip.value = {year, ...titleTipPosition(cursorTipFromMouse(event, tipWidth))};
}
function hideTip() { tip.value = null; }
onMounted(() => window.addEventListener('scroll', hideTip, true));
onBeforeUnmount(() => window.removeEventListener('scroll', hideTip, true));
</script>

<template>
  <template v-if="decades.length">
    <div class="chart-year-scroll">
      <div class="chart-year-grid" :style="{'--year-rows':decades.length}" role="group" :aria-label="t('Тепловая карта годов выхода фильмов')">
        <DashboardPlot class="chart-year-visual" :options="calendarOptions"/>
        <div v-for="decade in decades" :key="decade" class="chart-year-row">
          <span class="chart-number">{{decadeLabel(decade+'-е')}}</span>
          <button v-for="column in 10" :key="column" type="button" class="chart-year-cell"
            :data-year="decade+column-1" :data-value="value(decade+column-1)"
            :data-level="level(decade+column-1)" :data-focal="decade+column-1===peakYear"
            :aria-label="label(decade+column-1)" tabindex="-1"
            @click="emit('select',decade+column-1)"
            @mousemove="showPointerTip($event,decade+column-1)" @mouseleave="hideTip"/>
        </div>
      </div>
    </div>
    <div class="chart-year-footer">
      <span class="chart-year-legend" :aria-label="t('Интенсивность показывает число фильмов')">
        {{t('Меньше')}} <i v-for="n in 6" :key="n" :data-level="n-1" aria-hidden="true"></i> {{t('Больше')}}
      </span>
      <span>{{number.format(total)}} {{t('фильмов с известным годом')}}</span>
    </div>
    <Teleport to="body">
      <div v-if="tip" class="klm-floating-popover klm-title-tooltip klm-cursor-tooltip" role="tooltip"
        :data-below="tip.below || undefined" :style="{top:tip.y+'px',left:tip.x+'px'}">{{label(tip.year)}}</div>
    </Teleport>
  </template>
  <p v-else class="chart-empty">{{t('Нет данных о годах выхода фильмов')}}</p>
</template>
