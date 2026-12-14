<script setup lang="ts">
import { computed } from 'vue';

type TitleState = {
  title: string|null;
  source?: string|null;
  russian_title: string|null;
  primary_is_english: boolean;
};

const props = defineProps<{
  mainTitle?: string|null;
  titles?: TitleState|null;
}>();

const normalize = (value: string) => value.normalize('NFKC').trim().replace(/\s+/gu, ' ').toLowerCase();
const main = computed(() => normalize(props.mainTitle ?? ''));
const language = computed(() => props.titles?.primary_is_english ? 'ru' : 'en');
const subtitle = computed(() => {
  const name = language.value === 'ru' ? props.titles?.russian_title : props.titles?.title;
  return name && normalize(name) !== main.value ? name : '';
});
const subtitleLanguage = computed(() => language.value === 'en' && props.titles?.source === 'kodi' ? undefined : language.value);
</script>

<template>
  <p v-if="subtitle" class="media-original-title" :lang="subtitleLanguage">{{ subtitle }}</p>
</template>
