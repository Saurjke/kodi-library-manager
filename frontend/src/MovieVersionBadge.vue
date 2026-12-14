<script setup lang="ts">
import { Layers3 } from '@lucide/vue';
import { computed } from 'vue';
import { vControlTooltip } from './controlTooltip';
import { t } from './i18n';

const props = defineProps<{ count:number; file?:string }>();
const hint = computed(()=>props.file || t('Версий фильма в Kodi — {0}', props.count));
</script>

<template>
  <span class="edition-badge" v-control-tooltip="hint" role="img" :aria-label="hint">
    <Layers3 :size="16" aria-hidden="true"/>{{count}}
  </span>
</template>
