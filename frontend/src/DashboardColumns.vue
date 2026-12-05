<script setup lang="ts">
import {computed} from 'vue';
import {type ChartValue} from './dashboardCharts';
import {locale} from './i18n';

const props = defineProps<{
  items: ChartValue[];
  ticks: number[];
  label: string;
  interactive?: boolean;
  active?: number|null;
  selected?: number|null;
}>();
const emit = defineEmits<{inspect:[index: number|null]; select:[index:number]}>();
const end = computed(() => props.ticks[props.ticks.length-1] ?? 1);
const peak = computed(() => Math.max(0,...props.items.map(item => item.value)));
const focal = computed(() => props.items.findIndex(item => item.value===peak.value && item.value>0));
const number = computed(() => new Intl.NumberFormat(locale.value));
</script>

<template>
  <div class="chart-column-scroll" :tabindex="interactive ? undefined : 0"
    :role="interactive ? undefined : 'region'" :aria-label="interactive ? undefined : label">
    <div class="chart-columns" :style="{'--chart-columns':items.length}" role="group" :aria-label="label">
      <div class="chart-column-scale chart-number" aria-hidden="true">
        <span v-for="tick in ticks" :key="tick" :style="{top:100*(1-tick/end)+'%'}">{{number.format(tick)}}</span>
      </div>
      <div class="chart-column-plot">
        <component :is="interactive ? 'button' : 'div'" v-for="(item,index) in items" :key="item.name"
          :type="interactive ? 'button' : undefined" class="chart-column"
          :style="{'--chart-height':100*item.value/end+'%'}"
          :class="{'chart-column-focal':index===focal,'is-active':active===index}"
          :aria-pressed="interactive ? selected===index : undefined"
          :aria-label="interactive ? (item.label ?? item.name)+' · '+number.format(item.value) : undefined"
          @mouseenter="interactive && emit('inspect',index)" @mouseleave="interactive && emit('inspect',null)"
          @focus="interactive && emit('inspect',index)" @blur="interactive && emit('inspect',null)"
          @click="interactive && emit('select',index)">
          <span class="chart-column-track">
            <span v-if="item.value" class="chart-column-fill" aria-hidden="true"></span>
            <strong class="chart-number" :aria-hidden="interactive || undefined">{{number.format(item.value)}}</strong>
          </span>
          <span class="chart-column-label" :aria-hidden="interactive || undefined">{{item.label ?? item.name}}</span>
        </component>
      </div>
    </div>
  </div>
</template>
