<script setup lang="ts">
import {computed} from 'vue';
import {locale} from './i18n';
import Odometer from './Odometer.vue';

const props = defineProps<{value: string}>();
const date = computed(() => new Date(props.value));
const valid = computed(() => Number.isFinite(date.value.getTime()));
const label = computed(() => valid.value ? date.value.toLocaleString(locale.value) : '');
const parts = computed(() => label.value.split(/([0-9]+)/).map((text, index) => ({
  text, isNumber: index % 2 === 1,
})));
</script>

<template>
  <time v-if="valid" :datetime="date.toISOString()" :aria-label="label" class="klm-date-odometer">
    <span aria-hidden="true"><template v-for="(part, index) in parts" :key="index">
      <Odometer v-if="part.isNumber" :value="Number(part.text)" :minimum-digits="part.text.length" :grouping="false"/><template v-else>{{part.text}}</template>
    </template></span>
  </time>
  <template v-else>—</template>
</template>

<style scoped>
.klm-date-odometer { font-variant-numeric: tabular-nums; }
</style>
