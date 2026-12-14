<script setup lang="ts">
import {onBeforeUnmount, onMounted, ref, watch, watchEffect} from 'vue';
import type {EChartsCoreOption} from 'echarts/core';
import type {ChartHit, PlotTheme} from './dashboardCharts';

const props = defineProps<{
  options: (theme: PlotTheme) => EChartsCoreOption;
  highlight?: ChartHit|null;
}>();
const emit = defineEmits<{inspect: [hit: ChartHit|null]; select: [hit: ChartHit]}>();
const surface = ref<HTMLElement|null>(null);
const ready = ref(false);
const reduced = ref(false);
const themeVersion = ref(0);
let chart: ReturnType<typeof import('./dashboardEngine')['createPlot']>|undefined;
let view: IntersectionObserver|undefined;
let size: ResizeObserver|undefined;
let theme: MutationObserver|undefined;
let motion: MediaQueryList|undefined;

function onMotionChange(event: MediaQueryListEvent) { reduced.value = event.matches; }

async function activate() {
  view?.disconnect();
  const {createPlot} = await import('./dashboardEngine');
  if (!surface.value) return;
  chart = createPlot(surface.value);
  chart.on('mouseover', event => emit('inspect', {dataIndex: event.dataIndex, seriesIndex: event.seriesIndex}));
  chart.on('mouseout', () => emit('inspect', null));
  chart.on('click', event => emit('select', {dataIndex: event.dataIndex, seriesIndex: event.seriesIndex}));
  size = new ResizeObserver(([entry]) => {
    const {width,height} = entry.contentRect;
    if (chart && (Math.abs(width-chart.getWidth())>=1 || Math.abs(height-chart.getHeight())>=1)) {
      chart.resize();
    }
  });
  size.observe(surface.value);
  ready.value = true;
}

function highlight(hit: ChartHit|null|undefined) {
  chart?.dispatchAction({type: 'downplay'});
  if (hit) chart?.dispatchAction({type: 'highlight', ...hit});
}
watch(() => props.highlight, highlight);

watchEffect(() => {
  const element = surface.value;
  if (!ready.value || !element) return;
  const canAnimate = !reduced.value;
  const style = getComputedStyle(element);
  const options = props.options({style, color: token => style.getPropertyValue(token).trim()});
  // A theme change updates paint without replaying the draw-in.
  chart?.setOption({
    animation: canAnimate,
    animationDuration: 670,
    animationEasing: 'cubicOut',
    animationDurationUpdate: themeVersion.value ? 240 : 320,
    animationEasingUpdate: 'cubicOut',
    ...options,
  }, {replaceMerge: ['series']});
});

onMounted(() => {
  motion = window.matchMedia('(prefers-reduced-motion: reduce)');
  reduced.value = motion.matches;
  motion.addEventListener('change', onMotionChange);
  theme = new MutationObserver(() => { themeVersion.value++; });
  theme.observe(document.documentElement, {attributes: true, attributeFilter: ['data-theme']});
  if (typeof IntersectionObserver !== 'undefined' && surface.value) {
    view = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) void activate();
    }, {rootMargin: '0px 0px -24px 0px'});
    view.observe(surface.value);
  } else {
    void activate();
  }
});
onBeforeUnmount(() => {
  motion?.removeEventListener('change', onMotionChange);
  view?.disconnect();
  size?.disconnect();
  theme?.disconnect();
  chart?.dispose();
});
</script>

<template><div ref="surface" class="chart-engine" aria-hidden="true"></div></template>
