<script setup lang="ts">
import {computed, nextTick, onBeforeUnmount, onMounted, ref, watch} from 'vue';
import {Check, ChevronDown, ChevronLeft, ChevronRight, FileUp, Folder, Headphones, Pencil, Plus, ScanLine, Square, Trash2, X} from '@lucide/vue';
import {locale, t} from './i18n';

type Kind = 'series' | 'movies' | 'all';
type FolderItem = {id:string; title:string; path:string; available:boolean; movies:number; episodes:number; origin:'kodi'|'manual'|'mounted'|'xml'};
type State = 'scanning' | 'stopping' | 'ready' | 'stopped' | 'applying' | 'applied' | 'failed';
type Job = {
 id:string; status:State; kind:Kind; folders:string[]; total:number; processed:number;
 probed:number; cached:number; warnings:number; tracks:number; error:string|null;
 current:{title:string; season:number; episode:number|null}[];
 summary:{movies:number; shows:number; seasons:number; added:number; removed:number}|null;
};
type Diff = {
 title:string; kind:'movies'|'series'; owner:number; season:number; checked:number; total:number;
 reliable:boolean; changes:boolean; before:string[]; after:string[]; added:string[]; removed:string[];
 coverage:{name:string; files:number}[];
};
type Issue = {
 title:string; season:number; episode:number|null; kind:'movies'|'series'; owner:number; path:string; code:string;
 tracks:{index:number; name:string|null; language:string|null; codec:string|null; channels:number|null}[];
};
const props = defineProps<{visible:boolean}>();
const emit = defineEmits<{open:[]; applied:[]}>();
const folders = ref<FolderItem[]>([]);
const folderIds = ref<string[]>([]);
const kind = ref<Kind>('series');
const job = ref<Job|null>(null);
const recent = ref<{id:string; status:State; total:number; created_at:string}[]>([]);
const report = ref<{total:number; changed:number; partial:boolean; revision:string; items:Diff[]}|null>(null);
const issues = ref<{total:number; items:Issue[]}|null>(null);
const error = ref('');
const busy = ref(false);
const loading = ref(true);
const skipWarnings = ref(false);
const folderForm = ref(false);
const editingFolder = ref<FolderItem|null>(null);
const folderAddress = ref('');
const folderTitle = ref('');
const changingFolders = ref(false);
const addressInput = ref<HTMLInputElement|null>(null);
const sourcesFile = ref<HTMLInputElement|null>(null);
const sourcesResult = ref<{added:number; skipped:number}|null>(null);
const page = ref(1);
const issuePage = ref(1);
const modal = ref<HTMLDialogElement|null>(null);
const notice = ref<'ready'|'stopped'|'applied'|null>(null);
let timer: ReturnType<typeof setTimeout>|undefined;
let disposed = false;
let reportRequest = 0;
let issueRequest = 0;
let operation = 0;
let seenJobId = '';

const active = computed(() => ['scanning','stopping','applying'].includes(job.value?.status ?? ''));
const finished = computed(() => ['ready','stopped','applied'].includes(job.value?.status ?? ''));
const percentage = computed(() => {
 const value = job.value;
 if (!value) return 0;
 return value.total ? Math.floor(value.processed * 100 / value.total) : Number(finished.value) * 100;
});
const partial = computed(() => !!(job.value && (job.value.warnings || job.value.processed < job.value.total || report.value?.partial)));
const availableIds = computed(() => folderIds.value.filter(id => folders.value.some(folder => folder.id === id && folder.available)));
const targets = computed(() => folders.value.filter(folder => availableIds.value.includes(folder.id))
 .reduce((sum,folder) => sum + folderCount(folder), 0));
const fileNumber = computed(() => new Intl.PluralRules(locale.value));
const stateNames: Record<State,string> = {
 scanning:'Проверяем файлы…', stopping:'Останавливаем проверку…', ready:'Проверка завершена',
 stopped:'Проверка остановлена', applying:'Обновляем каталог…', applied:'Каталог обновлён', failed:'Проверка прервана',
};
const issueNames: Record<string,string> = {
 unnamed:'Есть дорожки без названия', no_audio:'Аудиодорожки не найдены', missing:'Файл не найден',
 unreadable:'Не удалось прочитать файл', timeout:'Истекло время чтения', changed:'Файл изменился во время проверки',
 no_path:'В Kodi нет пути к файлу', unsupported:'Формат или путь не поддерживается',
 playlist_required:'Нужен конкретный плейлист BDMV', playlist_unreadable:'Не удалось прочитать плейлист BDMV',
 probe_unavailable:'На сервере недоступен ffprobe',
 nfs_unavailable:'В сборке бэкенда недоступен клиент NFS.',
 nfs_access:'NAS не разрешает чтение этой папки по NFS или недоступен.',
 nfs_disc:'Для плейлиста Blu-ray нужно подключить папку диска к контейнеру.',
 nfs_read_limit:'Для чтения метаданных этого файла понадобится локальное подключение.',
};

function folderCount(folder: FolderItem) {
 return kind.value === 'all' ? folder.movies + folder.episodes : kind.value === 'movies' ? folder.movies : folder.episodes;
}

function fileLabel(count:number) {
 const plural = fileNumber.value.select(count);
 return t(plural==='one' ? '{0} файл' : plural==='few' ? '{0} файла' : '{0} файлов', count);
}

async function request<T>(path:string, body?:object, method=body ? 'POST' : 'GET'):Promise<T> {
 const response = await fetch('/api/audio-scan' + path, {
  method, ...(body ? {headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)} : {}),
 });
 if (!response.ok) {
  const result = await response.json().catch(() => null);
  throw new Error(typeof result?.detail === 'string' ? result.detail : 'scan_request_failed');
 }
 return response.json();
}

const errorNames: Record<string,string> = {
 config_error:'Проверьте настройки медиапапок на NAS.',
 choose_folders:'Выберите доступные папки.',
 scan_not_found:'Отчёт больше недоступен.',
 scan_request_failed:'Не удалось получить данные проверки.',
 scan_failed:'Проверка прервалась. Попробуйте продолжить.',
 apply_failed:'Не удалось применить изменения.',
 not_ready:'Дождитесь окончания текущей операции.',
 stale_report:'После проверки файлы или озвучки изменились. Проверьте изменения ещё раз.',
 confirm_partial:'Подтвердите применение результатов неполной проверки.',
 invalid_nfs_folder:'Введите адрес NFS-папки с локальным IP NAS и путём до папки.',
 unknown_nfs_host:'Сначала синхронизируйте каталог Kodi с файлами с этого NAS.',
 folder_limit:'Можно добавить до 100 папок.',
 folder_not_found:'Эта папка больше недоступна.',
 folder_exists:'Этот адрес уже есть в списке.',
 invalid_sources_xml:'Не удалось прочитать видеоисточники из sources.xml.',
 sources_too_large:'Размер sources.xml превышает 512 КБ.',
};

function message(cause:unknown) {
 error.value = cause instanceof Error ? cause.message : 'scan_request_failed';
}

function schedule() {
 clearTimeout(timer);
 if (disposed || !job.value || !active.value) return;
 const id = job.value.id;
 const token = operation;
 timer = setTimeout(async () => {
  try {
   const value = await request<Job>('/jobs/' + id);
   if (token === operation) accept(value, true);
  } catch { if (token === operation) schedule(); }
 }, 850);
}

function accept(value: Job|null, announce = false) {
 if (disposed) return;
 const previous = job.value;
 job.value = value;
 if (value && value.id !== seenJobId) {
  seenJobId = value.id;
  if (!previous || announce || active.value) {
   folderIds.value = value.folders;
   kind.value = value.kind;
  }
  skipWarnings.value = false;
  page.value = issuePage.value = 1;
  report.value = issues.value = null;
 }
 if (props.visible && finished.value && (previous?.id !== value?.id || previous?.status !== value?.status)) {
  void loadReport();
  if (value?.warnings) void loadIssues();
  void loadRecent();
 }
 if (value?.error) error.value = value.error;
 if (announce && value && ['ready','stopped','applied'].includes(value.status) && previous?.status !== value.status) {
  const key = value.id + '/' + value.status;
  if (localStorage.getItem('klm_audio_scan_notice') !== key) {
   localStorage.setItem('klm_audio_scan_notice',key);
   notice.value = value.status as 'ready'|'stopped'|'applied';
   void nextTick(() => {
    if (modal.value && !modal.value.open) {
     modal.value.showModal();
     modal.value.focus({preventScroll:true});
    }
   });
  }
  if (value.status === 'applied') emit('applied');
 }
 schedule();
}

async function loadFolders() {
 loading.value = true;
 try {
  folders.value = (await request<{items:FolderItem[]}>('/folders')).items;
 } catch (cause) { message(cause); }
 finally { loading.value = false; }
}

function showFolderForm(folder?:FolderItem) {
 editingFolder.value = folder ?? null;
 folderAddress.value = folder?.path ?? '';
 folderTitle.value = folder?.title ?? '';
 folderForm.value = true;
 void nextTick(() => addressInput.value?.focus());
}

async function saveFolder() {
 if (changingFolders.value || active.value || !folderAddress.value.trim()) return;
 changingFolders.value = true;
 error.value = '';
 try {
  const edited = editingFolder.value;
  const body = {address:folderAddress.value.trim(), title:folderTitle.value.trim() || null};
  const result = await request<{id:string}>(edited ? '/folders/'+edited.id : '/folders', body, edited ? 'PUT' : 'POST');
  await loadFolders();
  if (!edited && !folderIds.value.includes(result.id)) folderIds.value.push(result.id);
  folderAddress.value = folderTitle.value = '';
  folderForm.value = false;
 } catch (cause) { message(cause); }
 finally { changingFolders.value = false; }
}

async function removeFolder(folder:FolderItem) {
 if (changingFolders.value || active.value) return;
 changingFolders.value = true;
 error.value = '';
 try {
  await request('/folders/'+folder.id, undefined, 'DELETE');
  folderIds.value = folderIds.value.filter(id => id !== folder.id);
  folderForm.value = false;
  await loadFolders();
 } catch (cause) { message(cause); }
 finally { changingFolders.value = false; }
}

async function importSources(event:Event) {
 const input = event.target as HTMLInputElement;
 const file = input.files?.[0];
 input.value = '';
 if (!file || active.value || changingFolders.value) return;
 error.value = '';
 sourcesResult.value = null;
 if (file.size > 512 * 1024) { error.value = 'sources_too_large'; return; }
 changingFolders.value = true;
 try {
  sourcesResult.value = await request<{added:number; skipped:number}>('/folders/import', {xml:await file.text()});
  await loadFolders();
 } catch (cause) { message(cause); }
 finally { changingFolders.value = false; }
}

async function loadRecent() {
 try { recent.value = (await request<{items:typeof recent.value}>('/jobs')).items; }
 catch (cause) { message(cause); }
}

async function selectReport(event:Event) {
 const id = (event.target as HTMLSelectElement).value;
 if (id === job.value?.id) return;
 const token = ++operation;
 try {
  const result = await request<Job>('/jobs/'+id);
  if (token === operation) { error.value = ''; accept(result); }
 } catch (cause) { message(cause); }
}

async function loadReport() {
 const id = job.value?.id;
 if (!id) return;
 const sequence = ++reportRequest;
 try {
  const result = await request<NonNullable<typeof report.value>>(`/jobs/${id}/report?page=${page.value}`);
  if (sequence === reportRequest && job.value?.id === id) report.value = result;
 } catch (cause) { message(cause); }
}

async function loadIssues() {
 const id = job.value?.id;
 if (!id) return;
 const sequence = ++issueRequest;
 try {
  const result = await request<NonNullable<typeof issues.value>>(`/jobs/${id}/report?issues=true&page=${issuePage.value}`);
  if (sequence === issueRequest && job.value?.id === id) issues.value = result;
 } catch (cause) { message(cause); }
}

async function send(path:string, body:object = {}) {
 if (busy.value) return;
 const token = ++operation;
 clearTimeout(timer);
 busy.value = true;
 error.value = '';
 try {
  const result = await request<Job>(path, body);
  if (token === operation) accept(result, true);
 } catch (cause) { message(cause); schedule(); }
 finally { busy.value = false; }
}

function start() {
 void send('/jobs', {folders:availableIds.value, kind:kind.value});
}

function apply() {
 if (!job.value || !report.value || (partial.value && !skipWarnings.value)) return;
 void send(`/jobs/${job.value.id}/apply`, {revision:report.value.revision, skip_warnings:skipWarnings.value});
}

function openReport() {
 modal.value?.close();
 emit('open');
 void nextTick(() => document.getElementById('klm-audio-report')?.focus());
}

watch(() => props.visible, visible => {
 if (!visible) return;
 void loadFolders();
 void loadRecent();
 if (finished.value) { void loadReport(); if (job.value?.warnings) void loadIssues(); }
}, {immediate:true});
watch(page, () => { void loadReport(); });
watch(issuePage, () => { void loadIssues(); });
onMounted(async () => {
 const token = operation;
 try {
  const value = await request<Job|null>('/latest');
  if (token === operation) accept(value, true);
 }
 catch (cause) { if (props.visible) message(cause); }
});
onBeforeUnmount(() => { disposed = true; clearTimeout(timer); });
</script>

<template>
 <div v-if="visible" class="audio-scan">
  <section class="quality-command scan-panel" aria-labelledby="scan-folders-heading">
   <div class="scan-heading"><h2 id="scan-folders-heading">{{t('Папки для проверки')}}</h2>
    <div class="theme-switch scan-segment" role="group" :aria-label="t('Тип медиатеки')">
     <button v-for="item in ([['series','Сериалы'],['movies','Фильмы'],['all','Всё']] as const)" :key="item[0]"
        type="button" :class="{chosen:kind===item[0]}" :aria-pressed="kind===item[0]" :disabled="active"
        @click="kind=item[0]">{{t(item[1])}}</button>
    </div>
   </div>
   <p v-if="loading" role="status">{{t('Загружаем папки…')}}</p>
   <p v-else-if="!folders.length">{{t('Пока нет NFS-папок из Kodi. Синхронизируйте медиатеку, чтобы их увидеть.')}}</p>
   <div v-else class="scan-folders">
    <div v-for="folder in folders" :key="folder.id" class="scan-folder-shell">
     <label class="scan-folder">
     <input v-model="folderIds" type="checkbox" :value="folder.id" :disabled="!folder.available || active">
     <Folder :size="18" aria-hidden="true"/>
     <span><strong>{{folder.title}}</strong><small>{{folder.path}}</small></span>
     <small class="scan-folder-meta">
      <span>{{folder.available ? fileLabel(folderCount(folder)) : t('Папка недоступна')}}</span>
      <span>{{t(folder.origin==='xml'?'Из sources.xml':folder.origin==='kodi'?'Из Kodi':folder.origin==='manual'?'Добавлена вручную':'Подключена на NAS')}}</span>
     </small>
     </label>
     <button class="release-secondary" type="button" :disabled="active||changingFolders"
       :aria-label="t('Редактировать папку {0}',folder.title)" @click="showFolderForm(folder)"><Pencil :size="17" aria-hidden="true"/></button>
    </div>
   </div>
   <div class="scan-actions">
    <button v-if="folders.length" class="primary" type="button" :disabled="active||busy||changingFolders||!targets" @click="start">
     <ScanLine :size="17" aria-hidden="true"/> {{t('Сканировать папки')}}
    </button>
    <button class="release-secondary" type="button" :aria-expanded="folderForm&&!editingFolder" :disabled="active||changingFolders" @click="showFolderForm()">
     <Plus :size="17" aria-hidden="true"/> {{t('Добавить папку')}}
    </button>
    <button class="release-secondary" type="button" :disabled="active||changingFolders" @click="sourcesFile?.click()">
     <FileUp :size="17" aria-hidden="true"/> {{t('Импорт sources.xml')}}
    </button>
    <input ref="sourcesFile" type="file" accept=".xml,application/xml,text/xml" hidden @change="importSources">
   </div>
   <p v-if="sourcesResult" role="status">{{t('Добавлено папок: {0}. Пропущено: {1}.',sourcesResult.added,sourcesResult.skipped)}}</p>
   <form v-if="folderForm" class="scan-folder-form" @submit.prevent="saveFolder">
    <label>{{t('Адрес NFS-папки')}}
     <input ref="addressInput" v-model="folderAddress" class="dubbing-add-input" autocomplete="off"
       inputmode="url" spellcheck="false" maxlength="2048" placeholder="nfs://192.168.1.10/volume1/Video/">
    </label>
    <label>{{t('Название папки (необязательно)')}}
     <input v-model="folderTitle" class="dubbing-add-input" autocomplete="off" maxlength="100">
    </label>
    <div class="scan-form-actions">
     <button class="primary" type="submit" :disabled="active||changingFolders||!folderAddress.trim()">{{t(editingFolder?'Сохранить':'Добавить')}}</button>
     <button class="release-secondary" type="button" @click="folderForm=false">{{t('Отмена')}}</button>
     <button v-if="editingFolder&&(editingFolder.origin==='manual'||editingFolder.origin==='xml')" class="release-secondary"
       type="button" :disabled="active||changingFolders" @click="removeFolder(editingFolder)">
      <Trash2 :size="17" aria-hidden="true"/> {{t('Убрать папку из списка')}}
     </button>
    </div>
   </form>
  </section>

  <p v-if="error" class="error" role="alert">{{t(errorNames[error] || 'Не удалось получить данные проверки.')}}</p>

  <section v-if="job" id="klm-audio-report" class="quality-command scan-panel" tabindex="-1" aria-labelledby="scan-status-heading">
   <div class="scan-heading">
    <h2 id="scan-status-heading" aria-live="polite">{{t(stateNames[job.status])}}</h2>
    <button v-if="job.status==='scanning'||job.status==='stopping'" class="release-secondary" type="button"
       :disabled="busy||job.status==='stopping'" @click="send('/jobs/'+job.id+'/stop')">
     <Square :size="15" aria-hidden="true"/> {{t('Остановить')}}
    </button>
   </div>
   <label v-if="recent.length>1&&!active" class="scan-history">
    {{t('Отчёт проверки')}}
    <select :value="job.id" @change="selectReport">
     <option v-for="entry in recent" :key="entry.id" :value="entry.id">
      {{new Date(entry.created_at.replace(' ','T')+'Z').toLocaleString(locale)}} · {{fileLabel(entry.total)}} · {{t(stateNames[entry.status])}}
     </option>
    </select>
   </label>
   <div class="scan-progress">
    <span v-if="job.status!=='applying'"><strong>{{percentage}}%</strong> · {{t('{0} из {1} файлов',job.processed,job.total)}}</span>
    <progress :value="job.status==='applying' ? undefined : percentage" max="100" :aria-label="t('Ход проверки')"></progress>
   </div>
   <p class="scan-stats">{{t('Перепроверено {0} · Из кэша {1} · Требуют внимания {2}',job.probed,job.cached,job.warnings)}}</p>
   <p v-if="job.status==='scanning'&&job.current.length" class="scan-current">
    {{job.current.map(file => file.title + (file.episode===null ? '' : ' · S'+file.season+' E'+file.episode)).join(' / ')}}
   </p>
   <p v-if="finished&&job.tracks">{{t('Получено аудиодорожек: {0}',job.tracks)}}</p>
   <p v-if="job.status==='ready'&&job.total>0&&job.cached===job.total">{{t('Новых или изменённых файлов нет.')}}</p>

   <p v-if="job.summary" class="scan-summary">
    <Check :size="18" aria-hidden="true"/>
    {{t('Фильмов обновлено: {0}. Сериалов: {1}. Сезонов: {2}. Добавлено озвучек: {3}. Убрано: {4}.',job.summary.movies,job.summary.shows,job.summary.seasons,job.summary.added,job.summary.removed)}}
   </p>
   <template v-if="finished && report">
    <p v-if="!report.changed && job.status!=='applied'">{{t('Подтверждённых изменений в озвучках нет.')}}</p>
    <details v-for="item in report.items" :key="item.kind+item.owner+'/'+item.season" class="scan-row">
     <summary>
      <span>{{item.title || t('Без названия')}} <small v-if="item.kind==='series'">· {{item.season===0?t('Спецматериалы'):t('Сезон ')+item.season}}</small></span>
      <span class="scan-deltas">
       <span v-if="item.added.length" class="scan-add">+{{item.added.length}}</span>
       <span v-if="item.removed.length" class="scan-remove">−{{item.removed.length}}</span>
       <small v-if="!item.reliable">{{t('Неполная проверка')}}</small>
       <ChevronDown :size="16" aria-hidden="true"/>
      </span>
     </summary>
     <div class="scan-row-body">
      <dl class="scan-comparison"><div><dt>{{t('Было')}}</dt><dd>{{item.before.join(', ') || '—'}}</dd></div>
      <div><dt>{{t('Стало')}}</dt><dd>{{item.after.join(', ') || '—'}}</dd></div></dl>
      <p v-if="item.added.length" class="scan-add">{{t('Добавлено')}} · {{item.added.join(', ')}}</p>
      <p v-if="item.removed.length" class="scan-remove">{{t('Убрано')}} · {{item.removed.join(', ')}}</p>
      <p v-if="!item.reliable">{{t('Прежние озвучки сохранены. Проверено {0} из {1} файлов.',item.checked,item.total)}}</p>
      <a :href="'/catalog?media='+item.kind+'&id='+item.owner">{{t('Открыть карточку')}} ↗</a>
      <ul v-if="item.kind==='series'&&item.coverage.length" class="scan-coverage">
       <li v-for="entry in item.coverage" :key="entry.name">{{entry.name}} <small>{{t('{0} из {1} серий',entry.files,item.total)}}</small></li>
      </ul>
     </div>
    </details>
    <div v-if="report.total>30" class="scan-actions">
     <button class="release-secondary" type="button" :disabled="page<=1" :aria-label="t('Предыдущая страница')" @click="page--"><ChevronLeft :size="18"/></button>
     {{page}} / {{Math.ceil(report.total/30)}}
     <button class="release-secondary" type="button" :disabled="page*30>=report.total" :aria-label="t('Следующая страница')" @click="page++"><ChevronRight :size="18"/></button>
    </div>
    <details v-if="issues?.total" class="scan-row scan-issues">
     <summary>{{t('Файлы для проверки вручную')}} <span>{{issues.total}} <ChevronDown :size="16" aria-hidden="true"/></span></summary>
     <ul class="scan-issue-list">
      <li v-for="(item,index) in issues.items" :key="issuePage+'/'+index">
       <strong>{{item.title || t('Без названия')}} <small v-if="item.kind==='series'">· S{{item.season}} E{{item.episode ?? '—'}}</small></strong>
       <span>{{t(issueNames[item.code] || 'Не удалось прочитать файл')}}</span>
       <code>{{item.path || '—'}}</code>
       <small v-for="track in item.tracks.filter(track => !track.name)" :key="track.index">
        {{t('Дорожка {0} без названия',track.index+1)}} · {{[track.language,track.codec,track.channels].filter(Boolean).join(' · ') || '—'}}
       </small>
      </li>
     </ul>
     <div v-if="issues.total>30" class="scan-actions scan-row-body">
      <button class="release-secondary" type="button" :disabled="issuePage<=1" :aria-label="t('Предыдущая страница')" @click="issuePage--"><ChevronLeft :size="18"/></button>
      {{issuePage}} / {{Math.ceil(issues.total/30)}}
      <button class="release-secondary" type="button" :disabled="issuePage*30>=issues.total" :aria-label="t('Следующая страница')" @click="issuePage++"><ChevronRight :size="18"/></button>
     </div>
    </details>
    <div v-if="job.status!=='applied' && report.changed" class="scan-apply">
     <label v-if="partial"><input v-model="skipWarnings" type="checkbox"> {{t('Пропустить проблемные файлы и применить подтверждённые изменения')}}</label>
     <button class="primary" type="button" :disabled="busy||(partial&&!skipWarnings)" @click="apply">{{t('Применить изменения')}}</button>
    </div>
   </template>
  </section>
 </div>
 <dialog ref="modal" class="release-dialog scan-dialog" tabindex="-1" aria-labelledby="scan-modal-title" @close="notice=null">
  <button class="release-close" type="button" :aria-label="t('Закрыть')" @click="modal?.close()"><X :size="20"/></button>
  <Headphones :size="23" aria-hidden="true"/>
  <h2 id="scan-modal-title">{{notice ? t(stateNames[notice]) : ''}}</h2>
  <p v-if="job">{{t('{0} из {1} файлов',job.processed,job.total)}} · {{t('Требуют внимания: {0}',job.warnings)}}</p>
  <div class="release-actions">
   <button class="release-secondary" type="button" @click="modal?.close()">{{t('Закрыть')}}</button>
   <button class="primary" type="button" @click="openReport">{{t('Посмотреть результаты')}}</button>
  </div>
 </dialog>
</template>

<style scoped>
.audio-scan { display: grid; grid-template-columns: minmax(0,1fr); gap: 1rem; min-width: 0; }
.scan-panel { display: grid; gap: 1rem; min-width: 0; margin: 0; }
.scan-heading, .scan-actions, .scan-apply, .scan-deltas { display: flex; align-items: center; flex-wrap: wrap; gap: .75rem; }
.scan-heading { justify-content: space-between; }
.scan-heading h2, .scan-panel p { margin: 0; }
.scan-actions button, .scan-heading > button, .scan-summary { display: inline-flex; align-items: center; gap: .5rem; }
.scan-segment { height: auto; border-radius: .75rem; }
.scan-segment button { width: auto; padding-inline: .75rem; }
.scan-folders { display: grid; gap: .5rem; }
.scan-folder-shell { display: flex; align-items: stretch; gap: .45rem; }
.scan-folder-shell > button { display: grid; place-items: center; align-self: center; }
.scan-folder { flex: 1; min-width: 0; }
.scan-folder-form { display: grid; gap: .65rem; grid-template-columns: minmax(0,2fr) minmax(0,1fr); align-items: end; }
.scan-folder-form label { display: grid; gap: .35rem; min-width: 0; }
.scan-folder-form input { width: 100%; }
.scan-form-actions { display: flex; flex-wrap: wrap; gap: .5rem; grid-column: 1/-1; }
.scan-folder { display: grid; grid-template-columns: auto auto minmax(0,1fr) auto; gap: .75rem; align-items: center; border: 1px solid var(--surface-border); border-radius: .65rem; padding: .65rem .8rem; }
.scan-folder strong, .scan-folder small { display: block; overflow-wrap: anywhere; }
.scan-folder .scan-folder-meta { display: grid; justify-self: end; text-align: end; }
.scan-folder input, .scan-apply input { accent-color: var(--focus-outline); }
.scan-row-body, .scan-issue-list { display: grid; gap: .65rem; }
.scan-row-body > a { justify-self: start; }
.scan-progress { display: grid; gap: .5rem; font-variant-numeric: tabular-nums; }
.scan-progress progress { display: block; width: 100%; height: .65rem; accent-color: var(--focus-outline); }
.scan-current { overflow-wrap: anywhere; }
.scan-history { display: grid; grid-template-columns: minmax(0,1fr); gap: .35rem; justify-items: start; min-width: 0; }
.scan-history select { width: min(100%,24rem); min-width: 0; text-overflow: ellipsis; padding: .5rem; border: 1px solid var(--surface-border); border-radius: .55rem; background: var(--palette-surface-224); color: inherit; }
:global([data-theme="light"]) .scan-history select { background: var(--palette-surface-229); }
.scan-row { border-block-start: 1px solid var(--surface-border); }
.scan-row summary { display: flex; align-items: center; justify-content: space-between; gap: .75rem; padding: .75rem 0; cursor: pointer; list-style: none; }
.scan-row summary::-webkit-details-marker { display:none; }
.scan-row summary > span:last-child { display: inline-flex; align-items: center; gap: .45rem; }
.scan-row[open] > summary svg { transform: rotate(180deg); }
.scan-row-body { padding: .25rem 0 .85rem; }
.scan-comparison { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(100%,14rem),1fr)); gap: .75rem; margin: 0; }
.scan-comparison dt { font-weight: 700; }
.scan-comparison dd { margin: .25rem 0 0; overflow-wrap: anywhere; }
.scan-stats, .scan-folder small, .scan-coverage small { opacity: .8; }
.scan-deltas .scan-add, .scan-deltas .scan-remove { border-radius: .4rem; padding: .18rem .45rem; font-weight: 700; }
.scan-deltas .scan-add { border: 1px solid var(--palette-line-03); }
.scan-deltas .scan-remove { border: 1px solid currentColor; }
.scan-remove { color: var(--palette-ink-15); }
.scan-coverage, .scan-issue-list { margin: 0; padding: 0; list-style: none; }
.scan-coverage { display: flex; flex-wrap: wrap; gap: .4rem .8rem; }
.scan-issue-list li { display: grid; gap: .3rem; padding: .65rem 0; }
.scan-issue-list li + li { border-top: 1px solid var(--surface-border); }
.scan-issue-list code { white-space: pre-wrap; overflow-wrap: anywhere; }
.scan-apply { justify-content: space-between; }
.scan-apply label { display: flex; align-items: center; gap: .5rem; }
.scan-dialog { margin: auto; }
.scan-dialog::backdrop { background: var(--palette-surface-135); backdrop-filter: blur(var(--overlay-blur)); }
:global([data-theme="light"]) .scan-dialog::backdrop { background: var(--palette-surface-264); }
@media (max-width: 550px) {
 .scan-folder-form { grid-template-columns: minmax(0,1fr); }
 .scan-folder { grid-template-columns: auto auto minmax(0,1fr); }
 .scan-folder > small { grid-column: 3; }
 .scan-segment { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); max-width: 100%; }
 .scan-segment button { min-width: 0; padding-inline: .35rem; white-space: normal; }
}
</style>
