<script setup lang="ts">
import {computed} from 'vue';
import {ArrowUpRight} from '@lucide/vue';
import TitlePopover from './TitlePopover.vue';
import {chartTicks, type ChartValue} from './dashboardCharts';
import {locale, t} from './i18n';

const props = defineProps<{
  items: ChartValue[];
  interactive?: boolean;
  focal?: string;
  chronological?: boolean;
}>();
const emit = defineEmits<{select: [name: string]}>();
const sorted = computed(() => [...props.items].sort((a, b) => b.value - a.value));
const visibleItems = computed(() => props.chronological ? props.items : sorted.value);
const ticks = computed(() => chartTicks(sorted.value[0]?.value ?? 0));
const end = computed(() => ticks.value[ticks.value.length-1]);
const highlight = computed(() => sorted.value.some(item => item.name === props.focal)
  ? props.focal : sorted.value[0]?.name);
const number = computed(() => new Intl.NumberFormat(locale.value));
</script>

<template>
  <div v-if="items.length" class="chart-bars" :class="{'chart-bars-interactive':interactive}">
    <ul class="chart-bar-list">
      <li v-for="item in visibleItems" :key="item.name">
        <component :is="interactive ? 'button' : 'div'" :type="interactive ? 'button' : undefined"
          class="chart-bar-row" :class="{'chart-bar-focal':item.name===highlight}"
          @click="interactive && emit('select',item.name)">
          <TitlePopover class="chart-bar-label" :title="item.label ?? t(item.name)" pointer-only/>
          <span class="chart-bar-track" aria-hidden="true">
            <span class="chart-bar-fill" :style="{inlineSize:100*item.value/end+'%'}"></span>
          </span>
          <strong class="chart-number">{{number.format(item.value)}}</strong>
          <ArrowUpRight v-if="interactive" :size="14" class="chart-row-icon" aria-hidden="true"/>
        </component>
      </li>
    </ul>
    <div class="chart-bar-axis" aria-hidden="true">
      <span></span>
      <span class="chart-axis-values"><span v-for="tick in ticks" :key="tick" :style="{left:100*tick/end+'%'}">{{number.format(tick)}}</span></span>
    </div>
  </div>
  <p v-else class="chart-empty">{{t('Нет данных')}}</p>
</template>
