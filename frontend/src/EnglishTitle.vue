<script setup lang="ts">
import { Pencil } from '@lucide/vue';
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { t } from './i18n';

type TitleState = {
  title: string|null;
  source: 'manual'|'kodi'|'wikidata'|null;
  lookup_available: boolean;
};

const props = defineProps<{
  mediaType: 'movie'|'series';
  mediaId: number;
  mainTitle?: string|null;
  initial?: TitleState|null;
}>();

const state = ref<TitleState|null>(props.initial ?? null);
const dialog = ref<HTMLDialogElement|null>(null);
const draft = ref('');
const saving = ref(false);
const failed = ref(false);
const url = `/api/media/${props.mediaType}/${props.mediaId}/english-title`;
let lookupRequest: AbortController | undefined;

const normalize = (value: string) => value.normalize('NFKC').trim().replace(/\s+/gu, ' ').toLowerCase();
const subtitle = computed(() => {
  const title = state.value?.title ?? '';
  return normalize(title) === normalize(props.mainTitle ?? '') ? '' : title;
});

async function lookup() {
  if (!state.value?.lookup_available) return;
  const request = new AbortController();
  lookupRequest = request;
  try {
    const response = await fetch(url + '/lookup', {method:'POST', signal:request.signal});
    if (!response.ok) return;
    const result: TitleState = await response.json();
    if (!request.signal.aborted) state.value = result;
  } catch {
    // The title is optional. A later visit can retry a temporary outage.
  }
}

function openEditor() {
  draft.value = state.value?.title ?? '';
  failed.value = false;
  dialog.value?.showModal();
}

function closeEditor() {
  if (!saving.value) dialog.value?.close();
}

async function save(title: string|null) {
  if (saving.value) return;
  saving.value = true;
  failed.value = false;
  try {
    const response = await fetch(url, {
      method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify({title}),
    });
    if (!response.ok) throw new Error(String(response.status));
    const result: TitleState = await response.json();
    lookupRequest?.abort();
    state.value = result;
    dialog.value?.close();
    void lookup();
  } catch {
    failed.value = true;
  } finally {
    saving.value = false;
  }
}

onMounted(() => void lookup());
onBeforeUnmount(() => lookupRequest?.abort());
</script>

<template>
  <div class="english-title-row">
    <p v-if="subtitle" class="media-original-title" lang="en">{{ subtitle }}</p>
    <button class="release-secondary english-title-edit" type="button"
      :aria-label="t('Изменить английское название')" :title="t('Изменить английское название')" @click="openEditor">
      <Pencil :size="15" aria-hidden="true"/>
    </button>
  </div>
  <Teleport to="body">
    <dialog ref="dialog" class="release-dialog dubbing-dialog" aria-labelledby="english-title-heading"
      :aria-busy="saving" @cancel.prevent="closeEditor">
      <div class="release-dialog-heading">
        <h2 id="english-title-heading">{{ t('Английское название') }}</h2>
        <button type="button" class="release-close" :aria-label="t('Закрыть')" :disabled="saving" @click="closeEditor">×</button>
      </div>
      <form @submit.prevent="save(draft.trim())">
        <label class="dubbing-rename-field">
          {{ t('Название для подзаголовка') }}
          <input v-model="draft" class="dubbing-add-input" maxlength="300" :readonly="saving" autofocus>
        </label>
        <p v-if="failed" class="error" role="alert">{{ t('Не удалось сохранить английское название.') }}</p>
        <div class="release-actions">
          <button v-if="state?.source === 'manual'" type="button" class="release-secondary" :disabled="saving"
            @click="save(null)">{{ t('Вернуть автоматическое') }}</button>
          <button type="button" class="release-secondary" :disabled="saving" @click="closeEditor">{{ t('Отмена') }}</button>
          <button type="submit" class="primary" :disabled="saving || !draft.trim()">{{ t('Сохранить') }}</button>
        </div>
      </form>
    </dialog>
  </Teleport>
</template>

<style scoped>
.english-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
}
.english-title-row .media-original-title {
  min-width: 0;
  margin: 0;
}
.english-title-row .english-title-edit {
  display: inline-grid;
  place-items: center;
  flex: 0 0 32px;
  min-height: 32px;
  padding: 0;
}
</style>
