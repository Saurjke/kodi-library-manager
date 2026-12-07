<script setup lang="ts">
import {computed, nextTick, onBeforeUnmount, onMounted, ref, watch} from 'vue';
import {ArrowLeft, ArrowUpRight, Check, ChevronDown, ChevronLeft, ChevronRight, ClipboardList, Clock3, Files, FileUp, Folder, Info, LoaderCircle, Pencil, Plus, ScanLine, Square, Trash2} from '@lucide/vue';
import {dubbingLabel, locale, t} from './i18n';

type FolderItem = {id:string; title:string; path:string; available:boolean; movies:number; episodes:number; content_kind:'movies'|'series'|'mixed'|null; last_scan_at:string|null; origin:'kodi'|'manual'|'mounted'|'xml'};
type State = 'scanning' | 'stopping' | 'ready' | 'stopped' | 'applying' | 'applied' | 'failed';
type Progress = {total:number; processed:number; probed:number; cached:number; warnings:number; tracks:number};
type Job = Progress & {
 id:string; status:State; folders:string[]; error:string|null; elapsed_seconds:number|null;
 folder_progress:(Progress & {id:string; path:string})[];
 current:{title:string; season:number; episode:number|null; folders:string[]}[];
 summary:{movies:number; shows:number; seasons:number; added:number; removed:number}|null;
};
type Diff = {
 title:string; kind:'movies'|'series'; owner:number; season:number; checked:number; total:number;
 reliable:boolean; changes:boolean; comparison?:boolean; before:string[]; after:string[]; added:string[]; removed:string[];
 coverage:{name:string; files:number}[];
};
type Issue = {
 title:string; season:number; episode:number|null; kind:'movies'|'series'; file_id:number; path:string; code:string; folders:string[];
 tracks:{index:number; name:string|null; language:string|null; codec:string|null; channels:number|null}[];
};
type Report = {total:number; changed:number; partial:boolean; revision:string; items:Diff[]};
type HistoryEntry = {id:string; status:State; total:number; created_at:string; finished_at:string|null; folders:{id:string; path:string|null}[]};
const HISTORY_PAGE = 'reports';
const props = defineProps<{visible:boolean; folderId:string}>();
const emit = defineEmits<{applied:[]; navigate:[id:string]}>();
const folders = ref<FolderItem[]>([]);
const folderIds = ref<string[]>([]);
const job = ref<Job|null>(null);
const report = ref<Report|null>(null);
const issues = ref<{total:number; items:Issue[]}|null>(null);
const fullReport = ref<Report|null>(null);
const fullWarningCount = ref(0);
const reportDialog = ref<HTMLDialogElement|null>(null);
const reportOpen = ref(false);
const reportTab = ref<'results'|'issues'>('results');
const resultError = ref('');
const issueError = ref('');
const reportError = computed(()=>reportTab.value==='results'?resultError.value:issueError.value);
const reportBody = ref<HTMLElement|null>(null);
const retryableIssueCodes = new Set(['missing','unreadable','timeout','changed','playlist_unreadable','nfs_access']);
const scanHistory = ref<{items:HistoryEntry[]; total:number; per_page:number}|null>(null);
const historyPage = ref(1);
const historyError = ref('');
const historyLoading = ref(false);
const error = ref('');
const scanError = ref('');
const invalidatedReport = ref('');
const busy = ref(false);
const startingFolders = ref<string[]>([]);
const historyJob = ref<Job|null>(null);
const loading = ref(true);
const folderLoadError = ref('');
const skipWarnings = ref(false);
const folderDialog = ref<HTMLDialogElement|null>(null);
const addFolderButton = ref<HTMLButtonElement|null>(null);
const editingFolder = ref<FolderItem|null>(null);
const removingFolder = ref<FolderItem|null>(null);
const folderAddress = ref('');
const folderTitle = ref('');
const folderError = ref('');
const changingFolders = ref(false);
const addressInput = ref<HTMLInputElement|null>(null);
const sourcesFile = ref<HTMLInputElement|null>(null);
const sourcesResult = ref<{added:number; skipped:number}|null>(null);
const page = ref(1);
const issuePage = ref(1);
let timer: ReturnType<typeof setTimeout>|undefined;
let disposed = false;
let folderLoadRequest = 0;
let reportRequest = 0;
let issueRequest = 0;
let operation = 0;
let historyRequest = 0;
let selectionRequest = 0;
let fullReportRequest = 0;
let historyPageRequest = 0;
let restoreSavedReport = false;

const active = computed(() => ['scanning','stopping','applying'].includes(job.value?.status ?? ''));
const scanInProgress = computed(() => startingFolders.value.length > 0 || active.value);
const historyMode = computed(() => props.folderId === HISTORY_PAGE);
const selectedFolder = computed(() => folders.value.find(folder => folder.id === props.folderId));
const displayJob = computed(() => {
 if (historyMode.value) return historyJob.value;
 const latest = job.value;
 const scope = latest?.folder_progress.find(item => item.id === props.folderId);
 const samePath = !scope || !selectedFolder.value || scope.path === selectedFolder.value.path;
 if (latest?.folders.includes(props.folderId) && samePath && (active.value || !historyJob.value || historyJob.value.id === latest.id)) return latest;
 return historyJob.value;
});
const startingHere = computed(() => startingFolders.value.includes(props.folderId));
const finished = computed(() => ['ready','stopped','applied'].includes(displayJob.value?.status ?? ''));
const canShowResults = computed(() => finished.value && !startingHere.value);
const progress = computed(() => {
 const value = displayJob.value;
 return value?.folder_progress.find(item => item.id === props.folderId) ?? value;
});
const currentFiles = computed(() => displayJob.value?.current.filter(file => file.folders.includes(props.folderId)) ?? []);
const percentage = computed(() => percent(progress.value, finished.value));
const reportFolder = computed(() => historyMode.value || displayJob.value?.folders.length===1 ? '' : props.folderId);
const staleReport = computed(() => !!displayJob.value && (displayJob.value.error === 'stale_report' ||
 displayJob.value.id === invalidatedReport.value));
const scanNotice = computed(() => scanError.value || displayJob.value?.error || '');
const canApply = computed(() => canShowResults.value && !staleReport.value && displayJob.value?.status!=='applied' && !!fullReport.value?.changed);
const partial = computed(() => !!(displayJob.value &&
 (fullWarningCount.value || displayJob.value.processed < displayJob.value.total || fullReport.value?.partial)));
const currentScanFolder = computed(() => {
 const ids = startingFolders.value.length ? startingFolders.value : (job.value?.folders ?? []);
 const reading = job.value?.current.flatMap(file => file.folders) ?? [];
 const pending = active.value ? job.value?.folder_progress.filter(item => item.processed < item.total).map(item => item.id) ?? [] : [];
 return [...reading, ...pending, ...ids].find(id => folders.value.some(folder => folder.id === id));
});
const availableIds = computed(() => folderIds.value.filter(id => folders.value.some(folder => folder.id === id && folder.available)));
const targets = computed(() => folders.value.filter(folder => availableIds.value.includes(folder.id))
 .reduce((sum,folder) => sum + folderCount(folder), 0));
const fileNumber = computed(() => new Intl.PluralRules(locale.value));
const stateNames: Record<State,string> = {
 scanning:'Проверяем файлы…', stopping:'Останавливаем проверку…', ready:'Проверка завершена',
 stopped:'Проверка остановлена', applying:'Обновляем каталог…', applied:'Каталог обновлён', failed:'Проверка прервана',
};
const scanTitle = computed(() => startingHere.value ? 'Запускаем проверку…' : displayJob.value ? stateNames[displayJob.value.status] : 'Проверка ещё не запускалась');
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

function folderHref(id: string) {
 return '/audio-scan/'+encodeURIComponent(id);
}

function dateLabel(value: string|null, compact = false) {
 if (!value) return '—';
 const date = new Date(value.replace(' ','T')+'Z');
 return compact ? date.toLocaleString(locale.value,{dateStyle:'short',timeStyle:'short'}) : date.toLocaleString(locale.value);
}

function sourceLabel(folder: FolderItem) {
 return t(folder.origin==='xml'?'Из sources.xml':folder.origin==='kodi'?'Из Kodi':folder.origin==='manual'?'Добавлена вручную':'Подключена на NAS');
}

function durationLabel(value: number|null) {
 if (value === null) return '—';
 return [Math.floor(value/3600), Math.floor(value/60)%60, value%60].map(unit => String(unit).padStart(2,'0')).join(':');
}

function percent(progress: Progress|null|undefined, done = false) {
 if (!progress?.total) return done ? 100 : 0;
 return Math.floor(progress.processed * 100 / progress.total);
}

function folderIsRunning(id: string) {
 return startingFolders.value.includes(id) || (active.value && job.value?.folders.includes(id));
}

function folderPercent(id: string) {
 return startingFolders.value.includes(id) ? 0 : percent(job.value?.folder_progress.find(item => item.id === id));
}

function folderCount(folder: FolderItem) {
 return folder.movies + folder.episodes;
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

function message(cause:unknown, target=error) {
 target.value = cause instanceof Error ? cause.message : 'scan_request_failed';
}

function schedule() {
 clearTimeout(timer);
 if (disposed || !job.value || !active.value) return;
 const id = job.value.id;
 const token = operation;
 timer = setTimeout(async () => {
  try {
   const value = await request<Job>('/jobs/' + id);
   if (token === operation) accept(value);
  } catch { if (token === operation) schedule(); }
 }, 850);
}

function accept(value: Job|null) {
 if (disposed) return;
 const previous = job.value;
 job.value = value;
 if (value && ['ready','stopped','failed'].includes(value.status) &&
     ((value.id === previous?.id && ['scanning','stopping'].includes(previous.status)) ||
       (value.id !== previous?.id && startingFolders.value.length))) {
  folderIds.value = folderIds.value.filter(id => !value.folders.includes(id));
 }
 if (historyJob.value?.id === value?.id) historyJob.value = value;
 if (value && ['ready','stopped'].includes(value.status) && previous?.status!==value.status && props.visible) void loadFolders();
 if (value?.status==='applied' && previous?.id===value.id && previous.status!=='applied') emit('applied');
 schedule();
}

async function loadFolders() {
 const token = ++folderLoadRequest;
 loading.value = true;
 folderLoadError.value = '';
 try {
  const result = await request<{items:FolderItem[]}>('/folders');
  if (token === folderLoadRequest) folders.value = result.items;
 } catch (cause) {
  if (token === folderLoadRequest) message(cause, folderLoadError);
 } finally {
  if (token === folderLoadRequest) loading.value = false;
 }
}

function showFolderForm(folder?:FolderItem, remove=false) {
 editingFolder.value = !remove ? folder ?? null : null;
 removingFolder.value = remove ? folder ?? null : null;
 folderAddress.value = folder?.path ?? '';
 folderTitle.value = folder?.title ?? '';
 folderError.value = '';
 void nextTick(() => {
  folderDialog.value?.showModal();
  if (!remove) addressInput.value?.focus({preventScroll:true});
 });
}

function closeFolderForm() {
 if (!changingFolders.value) folderDialog.value?.close();
}

function restoreFolderFocus() {
 if (document.activeElement === document.body) addFolderButton.value?.focus({preventScroll:true});
}

async function saveFolder() {
 if (changingFolders.value || scanInProgress.value || !folderAddress.value.trim()) return;
 changingFolders.value = true;
 folderError.value = '';
 try {
  const edited = editingFolder.value;
  const body = {address:folderAddress.value.trim(), title:folderTitle.value.trim() || null};
  const result = await request<{id:string}>(edited ? '/folders/'+edited.id : '/folders', body, edited ? 'PUT' : 'POST');
  await loadFolders();
  if (!edited && !folderIds.value.includes(result.id)) folderIds.value.push(result.id);
  folderDialog.value?.close();
 } catch (cause) { message(cause, folderError); }
 finally { changingFolders.value = false; }
}

async function removeFolder(folder:FolderItem) {
 if (changingFolders.value || scanInProgress.value) return;
 changingFolders.value = true;
 folderError.value = '';
 try {
  await request('/folders/'+folder.id, undefined, 'DELETE');
  folderIds.value = folderIds.value.filter(id => id !== folder.id);
  await loadFolders();
  folderDialog.value?.close();
 } catch (cause) { message(cause, folderError); }
 finally { changingFolders.value = false; }
}

async function importSources(event:Event) {
 const input = event.target as HTMLInputElement;
 const file = input.files?.[0];
 input.value = '';
 if (!file || scanInProgress.value || changingFolders.value) return;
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
 const folder = props.folderId;
 const token = ++historyRequest;
 if (!folder || !props.visible || historyMode.value) return;
 try {
  const result = await request<{items:{id:string;status:State;pending?:boolean}[]}>('/jobs?folder_id='+encodeURIComponent(folder));
  if (token !== historyRequest) return;
  if (restoreSavedReport) {
   restoreSavedReport = false;
   const current = result.items[0];
   const pending = result.items.find(item => item.pending);
   if (pending && current && !['scanning','stopping','applying'].includes(current.status)) {
    await selectReport(pending.id);
    return;
   }
  }
  if (!displayJob.value && result.items[0]) await selectReport(result.items[0].id);
 } catch (cause) { if (token === historyRequest) message(cause, scanError); }
}

async function selectReport(id:string) {
 if (id === displayJob.value?.id) return;
 const token = ++selectionRequest;
 try {
  const result = job.value?.id===id ? job.value : await request<Job>('/jobs/'+id);
  if (token === selectionRequest && (historyMode.value || result.folders.includes(props.folderId))) {
   scanError.value = '';
   historyJob.value = result;
  }
 } catch (cause) { if (token === selectionRequest) message(cause, scanError); }
}

async function loadHistory() {
 if (!props.visible || !historyMode.value) return;
 const token=++historyPageRequest;
 historyLoading.value=true;
 historyError.value='';
 try {
  const result=await request<NonNullable<typeof scanHistory.value>>('/history?page='+historyPage.value);
  if(token!==historyPageRequest)return;
  scanHistory.value=result;
 } catch(cause) {
  if(token===historyPageRequest)message(cause,historyError);
 } finally {
  if(token===historyPageRequest)historyLoading.value=false;
 }
}

function historyFolderLabel(folder:HistoryEntry['folders'][number]) {
 const item=folders.value.find(item=>item.id===folder.id&&(!folder.path||item.path===folder.path));
 return item?.title || folder.path || t('Источник Kodi');
}

async function openReport(id?:string) {
 if(id)await selectReport(id);
 if(!canShowResults.value || (id&&displayJob.value?.id!==id))return;
 reportTab.value='results';
 page.value=issuePage.value=1;
 resultError.value=issueError.value='';
 reportOpen.value=true;
 reportDialog.value?.showModal();
 reportDialog.value?.focus({preventScroll:true});
}

async function loadFullReport() {
 const token=++fullReportRequest;
 const value=displayJob.value;
 if(!value||!props.visible||!canShowResults.value||value.status==='applied')return;
 const url='/jobs/'+value.id+'/report';
 try {
  const [whole,warnings]=await Promise.all([
   request<Report>(url),
   value.warnings ? request<{total:number}>(url+'?issues=true') : Promise.resolve({total:0}),
  ]);
  if(token===fullReportRequest&&value.id===displayJob.value?.id) {
   fullReport.value=whole;
   fullWarningCount.value=warnings.total;
  }
 } catch(cause) {
  if(token===fullReportRequest)message(cause,scanError);
 }
}

async function loadReport(warnings=false) {
 const id = displayJob.value?.id;
 if (!id || !props.visible || !canShowResults.value || !reportOpen.value) return;
 const scope = reportFolder.value;
 const sequence = warnings ? ++issueRequest : ++reportRequest;
 const loadError = warnings ? issueError : resultError;
 loadError.value='';
 const params = new URLSearchParams({page:String(warnings ? issuePage.value : page.value)});
 if (scope) params.set('folder_id',scope);
 if (warnings) params.set('issues','true');
 else params.set('review','true');
 const isCurrent = () => sequence === (warnings ? issueRequest : reportRequest) && displayJob.value?.id===id && reportFolder.value===scope;
 try {
  if (warnings) {
   const result = await request<NonNullable<typeof issues.value>>(`/jobs/${id}/report?${params}`);
   if (isCurrent()) issues.value = result;
  } else {
   const result = await request<NonNullable<typeof report.value>>(`/jobs/${id}/report?${params}`);
   if (isCurrent()) report.value = result;
  }
 } catch (cause) { if (isCurrent()) message(cause, loadError); }
}

async function send(path:string, body:object = {}, reportId?:string) {
 if (busy.value) return;
 const token = ++operation;
 clearTimeout(timer);
 busy.value = true;
 scanError.value = '';
 try {
  const result = await request<Job>(path, body);
  if (token === operation) accept(result);
 } catch (cause) {
  message(cause, scanError);
  if (reportId && scanError.value === 'stale_report') invalidatedReport.value = reportId;
  schedule();
 }
 finally { busy.value = false; }
}

function retryFolder(issue:Issue) {
 const preferred = selectedFolder.value;
 if (preferred?.available && issue.folders.includes(preferred.id)) return preferred;
 return folders.value.find(folder => folder.available && issue.folders.includes(folder.id));
}

async function start(force = false, issue?:Issue) {
 const folder = issue ? retryFolder(issue) : selectedFolder.value;
 if (issue && !folder) return;
 const ids = folder ? (folder.available && folderCount(folder) ? [folder.id] : []) : availableIds.value;
 if (busy.value || scanInProgress.value || loading.value || changingFolders.value || !ids.length || (!folder && !targets.value)) return;
 ++selectionRequest;
 historyJob.value = null;
 reportDialog.value?.close();
 startingFolders.value = ids;
 if (issue && folder && folder.id !== props.folderId) emit('navigate',folder.id);
 const contentKind = folder?.content_kind;
 const kind = issue?.kind ?? (contentKind === 'movies' || contentKind === 'series' ? contentKind : 'all');
 try { await send('/jobs', {folders:ids, kind, force, file_id:issue?.file_id}); }
 finally { startingFolders.value = []; }
}

function apply() {
 const value = displayJob.value;
 if (!value || !canApply.value || scanInProgress.value || !fullReport.value || (partial.value && !skipWarnings.value)) return;
 void send(`/jobs/${value.id}/apply`, {revision:fullReport.value.revision, skip_warnings:skipWarnings.value}, value.id);
}

watch(() => props.visible, visible => {
 if (visible) void loadFolders();
}, {immediate:true});
watch([() => props.visible, () => props.folderId], () => {
 ++selectionRequest;
 historyJob.value = null;
 reportDialog.value?.close();
 ++historyPageRequest;
 historyPage.value=1;
 scanHistory.value=null;
 restoreSavedReport = props.visible && !!props.folderId;
 scanError.value = '';
 void loadRecent();
 void loadHistory();
}, {immediate:true});
watch([() => displayJob.value?.id, () => displayJob.value?.status], () => { if (finished.value) void loadRecent(); });
watch([() => displayJob.value?.id, () => displayJob.value?.status, reportFolder, () => props.visible], () => {
 page.value = issuePage.value = 1;
 skipWarnings.value = false;
 report.value = issues.value = null;
 fullReport.value=null;
 fullWarningCount.value=0;
 void loadFullReport();
});
watch([() => displayJob.value?.id, () => displayJob.value?.status, reportFolder, page, reportOpen], () => { void loadReport(); });
watch([() => displayJob.value?.id, () => displayJob.value?.status, reportFolder, issuePage, reportOpen], () => { void loadReport(true); });
watch([reportTab,page,issuePage],()=>{if(reportBody.value)reportBody.value.scrollTop=0;});
watch([historyPage, () => job.value?.status], () => { void loadHistory(); });
onMounted(async () => {
 const token = operation;
 try {
  const value = await request<Job|null>('/latest');
  if (token === operation) accept(value);
 }
 catch (cause) { if (props.visible && token === operation) message(cause, scanError); }
});
onBeforeUnmount(() => { disposed = true; clearTimeout(timer); });
</script>

<template>
 <div v-if="visible" class="audio-scan">
  <section v-if="!folderId" class="catalog scan-panel scan-folders-panel" aria-labelledby="scan-folders-heading">
   <div class="scan-heading scan-folders-heading"><h2 id="scan-folders-heading">{{t('Папки для проверки')}}</h2>
    <div class="scan-actions">
     <a v-if="currentScanFolder&&scanInProgress" class="primary scan-start-control scan-status-link" :href="folderHref(currentScanFolder)"
       @click.prevent="emit('navigate',currentScanFolder)">
      <LoaderCircle class="scan-spinner" :size="17" aria-hidden="true"/>
      {{t(active && job ? stateNames[job.status] : 'Запускаем проверку…')}}
     </a>
     <button v-else class="primary scan-start-control" type="button" :disabled="scanInProgress||busy||changingFolders||loading||!targets" @click="start()">
      <ScanLine :size="17" aria-hidden="true"/> {{t('Сканировать папки')}}
     </button>
     <a class="dashboard-action scan-status-link" :href="folderHref(HISTORY_PAGE)" @click.prevent="emit('navigate',HISTORY_PAGE)">
      <ClipboardList :size="17" aria-hidden="true"/> {{t('Отчёт проверки')}}
     </a>
    </div>
   </div>
   <div class="scan-guide" role="note" aria-labelledby="scan-folders-guide">
    <div class="scan-guide-rail"><Info :size="20" aria-hidden="true"/></div>
    <div class="scan-guide-body">
     <strong id="scan-folders-guide">{{t('Как работает проверка озвучек')}}</strong>
     <p>{{t('KLM читает названия озвучек из медиафайлов выбранных папок. При повторной проверке результаты для неизменившихся файлов берутся из кэша.') }}</p>
     <p>{{t('Отметьте нужные папки и нажмите «Сканировать папки». Итоги всех запусков доступны в «Отчёте проверки». Папки можно добавить вручную или через импорт sources.xml.') }}</p>
    </div>
   </div>
   <template v-if="loading&&!folders.length">
    <p class="scan-loading-status" role="status">{{t('Загружаем папки…')}}</p>
    <div class="scan-folders scan-folder-skeletons" aria-hidden="true">
     <div v-for="row in 3" :key="row" class="scan-folder-shell">
      <div class="scan-folder scan-folder-skeleton">
       <span class="scan-skeleton-check"></span>
       <span class="scan-skeleton-lines"><span></span><span></span></span>
      </div>
      <span class="scan-folder-action"></span>
      <span class="scan-folder-action"></span>
     </div>
    </div>
   </template>
   <p v-if="folderLoadError" class="error" role="alert">{{t(errorNames[folderLoadError] || 'Не удалось получить данные проверки.')}}</p>
   <p v-if="!loading&&!folderLoadError&&!folders.length">{{t('Пока нет NFS-папок из Kodi. Синхронизируйте медиатеку, чтобы их увидеть.')}}</p>
   <div v-if="folders.length" class="scan-folders" :aria-busy="loading">
    <div v-for="folder in folders" :key="folder.id" class="scan-folder-shell">
     <div class="scan-folder">
      <input v-model="folderIds" class="scan-checkbox" type="checkbox" :value="folder.id"
        :aria-label="t('Выбрать папку {0}',folder.title)" :disabled="!folder.available || scanInProgress || loading">
      <a class="scan-folder-link" :href="folderHref(folder.id)" @click.prevent="emit('navigate',folder.id)">
       <Folder :size="18" aria-hidden="true"/>
       <span class="scan-folder-location"><strong>{{folder.title}}</strong><small>{{folder.path}}</small></span>
       <small class="scan-folder-meta">
        <span v-if="folder.available" class="scan-folder-count" :aria-label="fileLabel(folderCount(folder))">
         <Files :size="14" aria-hidden="true"/> {{folderCount(folder).toLocaleString(locale)}}
        </span>
        <span v-else>{{t('Папка недоступна')}}</span>
        <span class="scan-folder-divider" aria-hidden="true"></span>
        <span class="scan-folder-date" :aria-label="t('Последнее сканирование')+' '+dateLabel(folder.last_scan_at)">
         <Clock3 :size="14" aria-hidden="true"/> {{dateLabel(folder.last_scan_at,true)}}
        </span>
        <span v-if="folderIsRunning(folder.id)" class="scan-folder-state"><LoaderCircle class="scan-spinner" :size="13" aria-hidden="true"/> {{folderPercent(folder.id)}}%</span>
       </small>
      </a>
     </div>
     <button class="dubbing-row-action scan-folder-action" type="button" aria-haspopup="dialog" :disabled="scanInProgress||changingFolders||loading"
       :aria-label="t('Редактировать папку {0}',folder.title)" @click="showFolderForm(folder)"><Pencil :size="20" aria-hidden="true"/></button>
     <button class="dubbing-row-action scan-folder-action scan-folder-remove" type="button" aria-haspopup="dialog" :disabled="scanInProgress||changingFolders||loading"
       :aria-label="t('Убрать папку {0} из списка',folder.title)" @click="showFolderForm(folder,true)"><Trash2 :size="20" aria-hidden="true"/></button>
    </div>
   </div>
   <div class="scan-actions">
    <button ref="addFolderButton" class="release-secondary" type="button" aria-haspopup="dialog" :disabled="scanInProgress||changingFolders||loading" @click="showFolderForm()">
     <Plus :size="17" aria-hidden="true"/> {{t('Добавить папку')}}
    </button>
    <button class="release-secondary" type="button" :disabled="scanInProgress||changingFolders||loading" @click="sourcesFile?.click()">
     <FileUp :size="17" aria-hidden="true"/> {{t('Импорт sources.xml')}}
    </button>
    <input ref="sourcesFile" type="file" accept=".xml,application/xml,text/xml" hidden @change="importSources">
   </div>
   <p v-if="sourcesResult" role="status">{{t('Добавлено папок: {0}. Пропущено: {1}.',sourcesResult.added,sourcesResult.skipped)}}</p>
  </section>

  <div v-else-if="historyMode" class="scan-panel">
   <a class="dashboard-action scan-back" href="/audio-scan" @click.prevent="emit('navigate','')">
    <ArrowLeft :size="17" aria-hidden="true"/> {{t('Все папки')}}
   </a>
   <h2 class="scan-history-title">{{t('История проверок озвучек')}}</h2>
  </div>
  <section v-else class="scan-panel scan-detail" :aria-label="selectedFolder?.title||t('Папки для проверки')">
   <a class="dashboard-action scan-back" href="/audio-scan" @click.prevent="emit('navigate','')">
    <ArrowLeft :size="17" aria-hidden="true"/> {{t('Все папки')}}
   </a>
   <p v-if="loading&&!selectedFolder" role="status">{{t('Загружаем папки…')}}</p>
   <p v-else-if="folderLoadError" class="error" role="alert">{{t(errorNames[folderLoadError] || 'Не удалось получить данные проверки.')}}</p>
   <p v-else-if="!selectedFolder">{{t('Эта папка больше недоступна.')}}</p>
   <template v-else>
    <div class="catalog scan-panel scan-overview">
    <div class="scan-heading scan-detail-heading">
     <div class="scan-detail-identity">
      <span class="scan-detail-icon"><Folder :size="22" aria-hidden="true"/></span>
      <div><h2 id="scan-detail-title">{{selectedFolder.title}}</h2><p class="scan-detail-path">{{selectedFolder.path}}</p></div>
     </div>
     <button class="primary" type="button" :disabled="scanInProgress||busy||loading||!selectedFolder.available||!folderCount(selectedFolder)" @click="start()">
      <ScanLine :size="17" aria-hidden="true"/> {{t('Сканировать папку')}}
     </button>
    </div>
    <div class="scan-guide scan-guide-folder" role="note" aria-labelledby="scan-folder-guide">
     <div class="scan-guide-rail"><Info :size="20" aria-hidden="true"/></div>
     <div class="scan-guide-body">
      <strong id="scan-folder-guide">{{t('Что делает проверка этой папки')}}</strong>
      <p>{{t('«Сканировать папку» читает новые и изменённые файлы. Текущую проверку можно остановить. «Перечитать папку без кэша» запускает полную проверку после завершения.') }}</p>
      <p>{{t('В «Результатах» видны найденные озвучки и файлы для ручной проверки. «Применить изменения» сохраняет подтверждённые озвучки в каталоге для всех папок этого запуска.') }}</p>
     </div>
    </div>
    <dl class="scan-detail-facts">
     <div v-if="selectedFolder.content_kind==='movies'||selectedFolder.content_kind==='mixed'"><dt>{{t('Фильмы')}}</dt><dd>{{selectedFolder.movies.toLocaleString(locale)}}</dd></div>
     <div v-if="selectedFolder.content_kind==='series'||selectedFolder.content_kind==='mixed'"><dt>{{t('Эпизоды')}}</dt><dd>{{selectedFolder.episodes.toLocaleString(locale)}}</dd></div>
     <div><dt>{{t('Последнее сканирование')}}</dt><dd>{{dateLabel(selectedFolder.last_scan_at)}}</dd></div>
     <div><dt>{{t('Источник папки')}}</dt><dd>{{sourceLabel(selectedFolder)}}</dd></div>
    </dl>
    </div>

   </template>
  </section>
  <section v-if="!historyMode&&displayJob&&(canShowResults||displayJob.status==='applying')" class="catalog scan-panel scan-apply-panel">
   <div class="scan-heading">
    <h2>{{t('Обновление каталога')}}</h2>
    <button v-if="canShowResults" type="button" class="dashboard-action" aria-haspopup="dialog" @click="openReport()">
     <ClipboardList :size="17" aria-hidden="true"/> {{t('Результаты')}}
    </button>
   </div>
   <p v-if="displayJob.summary" class="scan-summary">
    <Check :size="18" aria-hidden="true"/>
    {{t('Фильмов обновлено: {0}. Сериалов: {1}. Сезонов: {2}. Добавлено озвучек: {3}. Убрано: {4}.',displayJob.summary.movies,displayJob.summary.shows,displayJob.summary.seasons,displayJob.summary.added,displayJob.summary.removed)}}
   </p>
   <template v-else>
    <p v-if="displayJob.status==='applying'" role="status">{{t('Обновляем каталог…')}}</p>
    <p v-else-if="staleReport">{{t('Запустите новую проверку, чтобы применить изменения.')}}</p>
    <p v-else-if="!fullReport&&!scanNotice" role="status">{{t('Загружаем результаты…')}}</p>
    <p v-else-if="fullReport&&!fullReport.changed">{{t('Подтверждённых изменений в озвучках нет.')}}</p>
    <p v-else-if="fullReport&&displayJob.folders.length>1">{{t('Изменения будут применены ко всем папкам этой проверки.')}}</p>
    <div v-if="canApply||displayJob.status==='applying'" class="scan-apply">
     <label v-if="canApply&&partial"><input v-model="skipWarnings" class="scan-checkbox" type="checkbox"> {{t('Пропустить проблемные файлы и применить подтверждённые изменения')}}</label>
     <button class="primary" type="button" :disabled="!canApply||busy||scanInProgress||(partial&&!skipWarnings)" @click="apply">{{t('Применить изменения')}}</button>
    </div>
   </template>
  </section>
  <section v-if="selectedFolder" class="catalog scan-panel scan-workspace">
     <div class="scan-workspace-toolbar">
      <h3 aria-live="polite">{{t(scanTitle)}}</h3>
      <p v-if="displayJob&&!startingHere" class="scan-duration">
       <Clock3 :size="16" aria-hidden="true"/>
       {{t(['scanning','stopping'].includes(displayJob.status) ? 'Прошло времени: {0}' : 'Затрачено времени: {0}',durationLabel(displayJob.elapsed_seconds))}}
      </p>
     </div>
     <p v-if="scanNotice" class="error" role="alert">{{t(errorNames[scanNotice] || 'Не удалось получить данные проверки.')}}</p>
    <div class="scan-panel">
     <div v-if="startingHere" class="klm-sync-progress scan-progress-track" role="progressbar" :aria-label="t('Ход проверки')">
      <span class="scan-progress-sweep" aria-hidden="true"></span>
     </div>
     <template v-else-if="displayJob&&progress">
   <div class="scan-progress">
    <div v-if="displayJob.status!=='applying'" class="scan-progress-line">
     <span><strong>{{percentage}}%</strong> · {{t('{0} из {1} файлов',progress.processed,progress.total)}}</span>
     <button v-if="displayJob.status==='scanning'||displayJob.status==='stopping'" class="release-secondary" type="button"
       :disabled="busy||displayJob.status==='stopping'" @click="send('/jobs/'+displayJob.id+'/stop')">
      <Square :size="15" aria-hidden="true"/> {{t('Остановить')}}
     </button>
    </div>
    <div class="klm-sync-progress scan-progress-track" role="progressbar"
      :aria-label="t('Ход проверки')" :aria-valuenow="displayJob.status==='applying' ? undefined : percentage">
     <span v-if="displayJob.status!=='applying'" class="scan-progress-fill" :style="{width:percentage+'%'}"></span>
     <span v-if="folderIsRunning(folderId)" class="scan-progress-sweep" aria-hidden="true"></span>
    </div>
   </div>
   <dl class="scan-detail-facts scan-run-stats">
    <div><dt>{{t('Перепроверено')}}</dt><dd>{{progress.probed.toLocaleString(locale)}}</dd></div>
    <div><dt>{{t('Из кэша')}}</dt><dd>{{progress.cached.toLocaleString(locale)}}</dd></div>
    <div><dt>{{t('Требуют внимания')}}</dt><dd>{{progress.warnings.toLocaleString(locale)}}</dd></div>
    <div><dt>{{t('Аудиодорожки')}}</dt><dd>{{progress.tracks.toLocaleString(locale)}}</dd></div>
   </dl>
   <p v-if="displayJob.status==='scanning'" class="scan-current">
    {{currentFiles.length
     ? t('Читаем аудиодорожки: {0}',currentFiles.map(file => file.title + (file.episode===null ? '' : ' · S'+file.season+' E'+file.episode)).join(' / '))
     : t('Сверяем отпечатки файлов…')}}
   </p>
   <p v-if="displayJob.status==='ready'&&progress.total>0&&progress.cached===progress.total">{{t('Новых или изменённых файлов нет.')}}</p>
   <div v-if="finished&&selectedFolder.available&&folderCount(selectedFolder)" class="scan-actions">
    <button class="release-secondary" type="button" :disabled="scanInProgress||busy||loading" @click="start(true)">
     {{t('Перечитать папку без кэша')}}
    </button>
   </div>

     </template>
    </div>
  </section>
  <section v-if="historyMode" class="catalog scan-panel scan-history" :aria-label="t('История проверок озвучек')" :aria-busy="historyLoading">
   <p v-if="historyError" class="error" role="alert">{{t('Не удалось получить данные проверки.')}}</p>
   <p v-else-if="!scanHistory" role="status">{{t('Загружаем историю проверок…')}}</p>
   <p v-else-if="!scanHistory.total">{{t('История проверок пока пуста.')}}</p>
   <p v-if="scanNotice" class="error" role="alert">{{t(errorNames[scanNotice] || 'Не удалось получить данные проверки.')}}</p>
   <ol v-if="scanHistory?.items.length" class="scan-history-list">
    <li v-for="entry in scanHistory.items" :key="entry.id" class="scan-history-row">
     <div class="scan-history-entry">
      <strong>{{dateLabel(entry.finished_at||entry.created_at)}}</strong>
      <div class="scan-history-meta"><span class="scan-track-chip" :aria-live="historyJob?.id===entry.id ? 'polite' : undefined">{{t(stateNames[entry.status])}}</span><span>{{fileLabel(entry.total)}}</span></div>
      <ul class="scan-history-folders">
       <li v-for="folder in entry.folders" :key="folder.id">
        <Folder :size="14" aria-hidden="true"/> <span>{{historyFolderLabel(folder)}}</span>
       </li>
      </ul>
     </div>
     <button v-if="['ready','stopped','applied'].includes(entry.status)" type="button" class="dashboard-action"
       aria-haspopup="dialog" @click="openReport(entry.id)">{{t('Результаты')}}</button>
     <a v-else-if="currentScanFolder&&entry.id===job?.id&&scanInProgress" class="dashboard-action"
       :href="folderHref(currentScanFolder)" @click.prevent="emit('navigate',currentScanFolder)">{{t('Ход проверки')}}</a>
     <div v-if="historyJob?.id===entry.id&&(canApply||historyJob.status==='applying')" class="scan-apply scan-history-apply">
      <p v-if="historyJob.status==='applying'" role="status">{{t('Обновляем каталог…')}}</p>
      <div v-else-if="partial||entry.folders.length>1" class="scan-history-apply-details">
       <p v-if="entry.folders.length>1">{{t('Изменения будут применены ко всем папкам этой проверки.')}}</p>
       <label v-if="partial"><input v-model="skipWarnings" class="scan-checkbox" type="checkbox"> {{t('Пропустить проблемные файлы и применить подтверждённые изменения')}}</label>
      </div>
      <button class="primary" type="button" :disabled="!canApply||busy||scanInProgress||(partial&&!skipWarnings)" @click="apply">{{t('Применить изменения')}}</button>
     </div>
    </li>
   </ol>
   <nav v-if="scanHistory&&scanHistory.total>scanHistory.per_page" class="scan-pagination" :aria-label="t('Страницы истории проверок')">
    <button class="release-secondary" type="button" :disabled="historyLoading||historyPage<=1" :aria-label="t('Предыдущая страница')" @click="historyPage--"><ChevronLeft :size="18"/></button>
    {{historyPage}} / {{Math.ceil(scanHistory.total/scanHistory.per_page)}}
    <button class="release-secondary" type="button" :disabled="historyLoading||historyPage*scanHistory.per_page>=scanHistory.total" :aria-label="t('Следующая страница')" @click="historyPage++"><ChevronRight :size="18"/></button>
   </nav>
  </section>
  <p v-if="!folderId&&(scanError||job?.error)" class="error" role="alert">{{t(errorNames[scanError||job?.error||''] || 'Не удалось получить данные проверки.')}}</p>
  <p v-if="error" class="error" role="alert">{{t(errorNames[error] || 'Не удалось получить данные проверки.')}}</p>


 </div>
 <dialog ref="reportDialog" class="release-dialog scan-report-dialog" tabindex="-1"
   aria-labelledby="scan-report-title" @close="reportOpen=!!reportDialog?.open">
  <div class="release-dialog-heading">
   <h2 id="scan-report-title">{{t('Результаты проверки')}}</h2>
   <button class="release-close" type="button" :aria-label="t('Закрыть')" @click="reportDialog?.close()">×</button>
  </div>
   <div class="media-tabs scan-detail-tabs" role="group" :aria-label="t('Разделы отчёта')">
    <button type="button" :class="{chosen:reportTab==='results'}" :aria-pressed="reportTab==='results'" @click="reportTab='results'">{{t('Найденные озвучки')}}<span v-if="report" class="scan-tab-count">{{report.total}}</span></button>
    <button type="button" :class="{chosen:reportTab==='issues'}" :aria-pressed="reportTab==='issues'" @click="reportTab='issues'">{{t('Ручная проверка')}}<span v-if="issues" class="scan-tab-count">{{issues.total}}</span></button>
   </div>
  <div ref="reportBody" class="scan-panel scan-report-body">
   <p v-if="reportError" class="error" role="alert">{{t(errorNames[reportError] || 'Не удалось получить данные проверки.')}}</p>
   <template v-if="reportOpen&&reportTab==='results'">
    <p v-if="!report&&!reportError" role="status">{{t('Загружаем результаты…')}}</p>
    <p v-else-if="report&&!report.total">{{t('Подтверждённых изменений в озвучках нет.')}}</p>
    <div v-if="report?.items.length" class="scan-report-rows">
    <details v-for="item in report.items" :key="item.kind+item.owner+'/'+item.season" class="scan-row">
     <summary>
      <span class="scan-row-title"><strong>{{item.title || t('Без названия')}}</strong> <small v-if="item.kind==='series'">· {{item.season===0?t('Спецматериалы'):t('Сезон ')+item.season}}</small></span>
      <span class="scan-deltas">
       <span v-if="item.comparison&&item.added.length" class="scan-add">+{{item.added.length}}</span>
       <span v-if="item.comparison&&item.removed.length" class="scan-remove">−{{item.removed.length}}</span>
       <small v-if="!item.reliable">{{t('Неполная проверка')}}</small>
       <ChevronDown :size="16" aria-hidden="true"/>
      </span>
     </summary>
     <div class="scan-row-body scan-track-result">
      <dl class="scan-comparison">
       <div v-if="item.comparison">
        <dt>{{t('Было')}}</dt>
        <dd>
         <ul class="scan-track-list">
          <li v-for="name in item.before" :key="name" class="scan-track-chip" :class="{'scan-remove':item.removed.includes(name)}">{{dubbingLabel(name)}}<small v-if="item.removed.includes(name)">{{t('Убрано')}}</small></li>
         </ul>
        </dd>
       </div>
       <div>
        <dt>{{t(item.comparison ? 'Стало' : 'Текущий результат')}}</dt>
        <dd v-if="item.after.length">
         <ul class="scan-track-list">
          <li v-for="name in item.after" :key="name" class="scan-track-chip" :class="{'scan-add':item.comparison&&item.added.includes(name)}">
           {{dubbingLabel(name)}}
           <small v-if="item.comparison&&item.added.includes(name)">{{t('Добавлено')}}</small>
           <small v-if="item.kind==='series'&&item.coverage.some(entry => entry.name === name)">{{t('{0} из {1} серий',item.coverage.find(entry => entry.name === name)?.files,item.total)}}</small>
          </li>
         </ul>
        </dd>
        <dd v-else>{{t('Озвучки не подтверждены.')}}</dd>
       </div>
      </dl>
      <p v-if="!item.reliable" class="scan-result-note">{{t(item.before.length ? 'Прежние озвучки сохранены. Проверено {0} из {1} файлов.' : 'Проверено {0} из {1} файлов.',item.checked,item.total)}}</p>
     </div>
     <a class="dashboard-action scan-result-link" :href="'/catalog?media='+item.kind+'&id='+item.owner" target="_blank" rel="noopener">
      {{t('Открыть карточку')}} <ArrowUpRight :size="16" aria-hidden="true"/>
     </a>
    </details>
    </div>

   </template>
   <template v-if="reportOpen&&reportTab==='issues'">
    <p v-if="!issues&&!reportError" role="status">{{t('Загружаем результаты…')}}</p>
    <p v-else-if="issues&&!issues.total">{{t('Файлов для ручной проверки нет.')}}</p>
    <div v-if="issues?.total" class="scan-issues">
     <ul class="scan-issue-list">
      <li v-for="(item,index) in issues.items" :key="issuePage+'/'+index">
       <div class="scan-issue-heading">
        <strong>{{item.title || t('Без названия')}} <small v-if="item.kind==='series'">· S{{item.season}} E{{item.episode ?? '—'}}</small></strong>
        <span class="scan-track-chip">{{t(issueNames[item.code] || 'Не удалось прочитать файл')}}</span>
       </div>
       <code>{{item.path || '—'}}</code>
       <small v-for="track in item.tracks.filter(track => !track.name)" :key="track.index">
        {{t('Дорожка {0} без названия',track.index+1)}} · {{[track.language,track.codec,track.channels].filter(Boolean).join(' · ') || '—'}}
       </small>
       <button v-if="item.path&&retryableIssueCodes.has(item.code)&&retryFolder(item)" class="release-secondary scan-retry-file" type="button"
         :disabled="scanInProgress||busy||loading" @click="start(true,item)">{{t('Перечитать файл')}}</button>
      </li>
     </ul>

    </div>
   </template>
  </div>
    <nav v-if="reportOpen && reportTab==='results' && report && report.total>30" class="scan-pagination" :aria-label="t('Страницы результатов')">
     <button class="release-secondary" type="button" :disabled="page<=1" :aria-label="t('Предыдущая страница')" @click="page--"><ChevronLeft :size="18"/></button>
     {{page}} / {{Math.ceil(report.total/30)}}
     <button class="release-secondary" type="button" :disabled="page*30>=report.total" :aria-label="t('Следующая страница')" @click="page++"><ChevronRight :size="18"/></button>
    </nav>
     <nav v-else-if="reportOpen && reportTab==='issues' && issues && issues.total>30" class="scan-pagination" :aria-label="t('Страницы ручной проверки')">
      <button class="release-secondary" type="button" :disabled="issuePage<=1" :aria-label="t('Предыдущая страница')" @click="issuePage--"><ChevronLeft :size="18"/></button>
      {{issuePage}} / {{Math.ceil(issues.total/30)}}
      <button class="release-secondary" type="button" :disabled="issuePage*30>=issues.total" :aria-label="t('Следующая страница')" @click="issuePage++"><ChevronRight :size="18"/></button>
     </nav>
 </dialog>
 <dialog ref="folderDialog" class="release-dialog dubbing-dialog scan-source-dialog"
     aria-labelledby="scan-source-title" :aria-describedby="removingFolder ? 'scan-remove-description' : undefined"
     :role="removingFolder ? 'alertdialog' : undefined" :aria-busy="changingFolders"
     @cancel.prevent="closeFolderForm" @close="restoreFolderFocus">
  <div class="release-dialog-heading">
   <h2 id="scan-source-title">{{t(removingFolder ? 'Убрать папку из списка?' : editingFolder ? 'Редактировать папку' : 'Добавить папку')}}</h2>
   <button class="release-close" type="button" :aria-label="t('Закрыть')" :disabled="changingFolders" @click="closeFolderForm">×</button>
  </div>
  <form @submit.prevent="removingFolder ? removeFolder(removingFolder) : saveFolder()">
   <p v-if="removingFolder" id="scan-remove-description">
    {{t(removingFolder.origin==='kodi'
      ? 'Папка «{0}» добавлена автоматически из Kodi. Убрать её из списка проверки?'
      : 'Папка «{0}» будет убрана из списка проверки.',removingFolder.title)}}
   </p>
   <template v-else>
    <label class="dubbing-rename-field">
     {{t('Адрес NFS-папки')}}
     <input ref="addressInput" v-model="folderAddress" class="dubbing-add-input" autocomplete="off"
       inputmode="url" spellcheck="false" maxlength="2048" placeholder="nfs://192.168.1.10/volume1/Video/"
       :readonly="changingFolders" autofocus required>
    </label>
    <label class="dubbing-rename-field">
     {{t('Название папки (необязательно)')}}
     <input v-model="folderTitle" class="dubbing-add-input" autocomplete="off" maxlength="100" :readonly="changingFolders">
    </label>
   </template>
   <p v-if="folderError" class="error" role="alert">{{t(errorNames[folderError] || 'Не удалось получить данные проверки.')}}</p>
   <div class="release-actions">
    <button class="release-secondary" type="button" :autofocus="!!removingFolder" :disabled="changingFolders" @click="closeFolderForm">{{t('Отмена')}}</button>
    <button v-if="removingFolder" class="dubbing-confirm-action" type="submit" :disabled="scanInProgress||changingFolders">
     {{t('Убрать папку из списка')}}
    </button>
    <button v-else class="primary" type="submit" :disabled="scanInProgress||changingFolders||!folderAddress.trim()">
     {{t(editingFolder ? 'Сохранить' : 'Добавить')}}
    </button>
   </div>
  </form>
 </dialog>

</template>

<style scoped>
.audio-scan { display: grid; grid-template-columns: minmax(0,1fr); gap: 1rem; min-width: 0; --scan-remove-ink:var(--palette-ink-75); }
:global([data-theme="light"] .audio-scan) { --scan-remove-ink:var(--palette-ink-259); }
:global([data-theme="light"] :is(.audio-scan,.scan-report-dialog,.scan-source-dialog) .error) {
 background:var(--palette-surface-299);
 color:var(--palette-ink-376);
 border:1px solid var(--palette-line-262);
}
.scan-panel { display: grid; gap: 1rem; min-width: 0; margin: 0; }
.scan-heading, .scan-actions, .scan-apply, .scan-deltas { display: flex; align-items: center; flex-wrap: wrap; gap: .75rem; }
.scan-heading { justify-content: space-between; }
.scan-folders-heading { min-height: 40px; }
.scan-folders-heading .scan-start-control { display: inline-flex; align-items: center; justify-content: center; gap: .5rem; min-height: 40px; margin: 0; }
.scan-heading h2, .scan-panel p { margin: 0; }
.scan-guide {
 --scan-guide-accent:#65b5ff;
 display:grid;
 grid-template-columns: clamp(2.5rem,5vw,3.25rem) minmax(0,1fr);
 border:1px solid color-mix(in srgb,var(--scan-guide-accent) 62%,var(--surface-border));
 border-radius:.75rem;
 overflow:hidden;
 background:color-mix(in srgb,var(--scan-guide-accent) 10%,transparent);
}
.scan-guide-folder {--scan-guide-accent:#f6c75d}
:global([data-theme="light"] .scan-guide) {--scan-guide-accent:#217adc}
:global([data-theme="light"] .scan-guide-folder) {--scan-guide-accent:#b5770d}
.scan-guide-rail {
 display:flex;
 justify-content:center;
 align-items:flex-start;
 padding-block-start:1rem;
 color:var(--scan-guide-accent);
 background:color-mix(in srgb,var(--scan-guide-accent) 21%,transparent);
}
.scan-guide-body {display:grid;gap:.45rem;padding:.85rem 1rem;line-height:1.55;color:var(--status-ink)}
.scan-guide-body strong {color:var(--status-heading)}
.scan-actions button, .scan-heading > :is(button,a), .scan-summary { display: inline-flex; align-items: center; gap: .5rem; }
.scan-status-link { text-decoration: none; }
.scan-back { justify-self: start; }
.scan-detail, .scan-workspace, .scan-report-dialog { --scan-stat-surface:var(--palette-surface-224); }
:global([data-theme="light"] :is(.scan-detail,.scan-workspace,.scan-report-dialog)) { --scan-stat-surface:var(--palette-surface-229); }
.scan-detail-heading { align-items: center; }
.scan-detail-identity { display: flex; align-items: center; gap: .8rem; flex: 1 1 15rem; min-width: 0; overflow-wrap: anywhere; }
.scan-detail-icon { display: grid; place-items: center; flex: 0 0 44px; height: 44px; border: 1px solid var(--surface-border); border-radius: .75rem; background: var(--scan-stat-surface); color: var(--status-ink); }
.scan-detail-path { color: var(--palette-ink-222); margin-block-start: .4rem; }
.scan-detail-facts { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(100%,9rem),1fr)); gap: .6rem; margin: 0; }
.scan-detail-facts > div { min-width: 0; padding: .75rem .85rem; border: 1px solid var(--surface-border); border-radius: .7rem; background: var(--scan-stat-surface); }
.scan-detail-facts dt { margin-block-end: .3rem; font-size: .79rem; }
.scan-detail-facts dd { margin: 0; font-weight: 700; font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
.scan-workspace-toolbar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .75rem; }
.scan-detail-tabs { align-self: flex-start; margin: 0; }
.scan-report-dialog[open] { display: flex; flex-direction: column; gap: .9rem; width: min(940px,calc(100% - 2rem)); height: min(720px,calc(100dvh - 2rem)); overflow: hidden; }
.scan-report-dialog .release-dialog-heading { flex: 0 0 auto; margin-block-end:calc(var(--dialog-padding) - .9rem); }
.scan-report-dialog > :is(.scan-detail-tabs,.scan-pagination) { flex-shrink: 0; }
.scan-tab-count { margin-inline-start: .45em; font-variant-numeric: tabular-nums; }
.scan-report-body { flex: 1 1 auto; min-height: 0; overflow: auto; overscroll-behavior: contain; padding: 2px; }
.scan-detail h3 { margin: 0; }
.scan-duration { display: inline-flex; align-items: center; gap: .45rem; font-variant-numeric: tabular-nums; }
.scan-spinner { animation: klm-poster-spin 1.3s linear infinite; }
.scan-folders { display: grid; gap: .5rem; --scan-folder-size: 56px; --scan-folder-radius: .65rem; }
.scan-folder-shell { display: flex; align-items: center; gap: .45rem; }
.scan-folder-shell .scan-folder-action { flex: 0 0 var(--scan-folder-size); width: var(--scan-folder-size); height: var(--scan-folder-size); border-radius: var(--scan-folder-radius); }
.scan-folder-action:disabled, .scan-checkbox:disabled { opacity: .55; }
.scan-folder { position: relative; flex: 1; min-width: 0; min-height: var(--scan-folder-size); display: grid; grid-template-columns: auto minmax(0,1fr); gap: .75rem; align-items: center; border: 1px solid var(--surface-border); border-radius: var(--scan-folder-radius); padding: .35rem .8rem; transition: background-color var(--motion-interactive); }
.scan-folder:where(:has(.scan-folder-link):hover,:has(.scan-folder-link:focus-visible),:has(.scan-checkbox:checked)) { background: var(--table-row-highlight); }
.scan-folder-link { display: grid; grid-template-columns: auto minmax(0,1fr) auto; gap: .75rem; align-items: center; color: inherit; text-decoration: none; }
.scan-folder-link::after { content: ''; position: absolute; inset: 0; border-radius: inherit; }
.scan-folder .scan-checkbox { position: relative; z-index: 1; }
.scan-checkbox:enabled { cursor: pointer; }
.scan-folder-action:hover { filter: none; }
.scan-folder-shell .dubbing-row-action.scan-folder-remove:not(:disabled):is(:hover,:focus-visible) { color: var(--scan-remove-ink); }
.scan-folder-location { min-width: 0; }
.scan-folder-location > * { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.scan-folder-location small { color: var(--palette-ink-222); }
.scan-folder .scan-folder-meta { display: flex; align-items: center; justify-content: end; flex-wrap: wrap; gap: .35rem .6rem; font-variant-numeric: tabular-nums; }
.scan-folder-meta > span { display: inline-flex; align-items: center; gap: .3rem; white-space: nowrap; }
.scan-folder-divider { inline-size: 1px; block-size: .9rem; background: var(--surface-border); }
.scan-folder-count { color: var(--palette-ink-142); }
.scan-folder-date { color: var(--palette-ink-235); }
:global([data-theme="light"] .scan-folder-count) { color: #03a9f4; }
:global([data-theme="light"] .scan-folder-date) { color: #00b62c; }
.scan-folder-state { color: var(--status-ink); }
.audio-scan input.scan-checkbox { appearance: none; flex: none; display: grid; place-items: center; width: 18px; height: 18px; margin: 0; padding: 0; border: 1px solid var(--palette-line-70); border-radius: 4px; background: var(--palette-surface-02); }
:global([data-theme="light"] .audio-scan input.scan-checkbox:not(:checked)) { background: var(--palette-surface-232); border-color: var(--palette-ink-257); }
.audio-scan input.scan-checkbox:checked { background: var(--action-accent); border-color: var(--action-accent); }
.audio-scan input.scan-checkbox:hover:enabled { border-color: var(--focus-outline); box-shadow: 0 0 0 3px color-mix(in srgb,var(--focus-outline) 36%,transparent); }
.scan-checkbox:checked::before { content: ''; width: 9px; height: 5px; border: solid var(--palette-white); border-width: 0 0 2px 2px; transform: translateY(-1px) rotate(-45deg); }
@media (forced-colors: active) {
 .audio-scan input.scan-checkbox { appearance: auto; }
 .scan-checkbox:checked::before { content: none; }
}
.scan-loading-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
.scan-folder-skeletons { --scan-skeleton-surface:var(--palette-surface-68); --scan-skeleton-ink:var(--palette-line-47); }
:global([data-theme="light"] .scan-folder-skeletons) { --scan-skeleton-surface:var(--palette-surface-232); --scan-skeleton-ink:var(--palette-line-193); }
.scan-folder-skeletons .scan-folder-shell { animation: scan-folder-pulse 1.3s ease-in-out infinite alternate; }
.scan-folder-skeletons .scan-folder-shell:nth-child(2) { animation-delay: .12s; }
.scan-folder-skeletons .scan-folder-shell:nth-child(3) { animation-delay: .24s; }
.scan-folder-skeletons .scan-folder-action, .scan-folder-skeleton { background: var(--scan-skeleton-surface); border: 1px solid var(--surface-border); }
.scan-folder-shell .scan-folder-skeleton { grid-template-columns: 18px minmax(0,1fr); }
.scan-skeleton-check { width: 18px; height: 18px; border-radius: 4px; background: var(--scan-skeleton-ink); }
.scan-skeleton-lines { display: grid; gap: 7px; }
.scan-skeleton-lines span { width: min(45%,11rem); height: 10px; border-radius: 5px; background: var(--scan-skeleton-ink); }
.scan-skeleton-lines span + span { width: min(75%,20rem); height: 8px; }
@keyframes scan-folder-pulse { from { opacity: .48; } to { opacity: 1; } }
@media (prefers-reduced-motion: reduce) { .scan-folder-skeletons .scan-folder-shell { animation: none; } }
.scan-row-body, .scan-issue-list { display: grid; gap: .65rem; }
.scan-progress { display: grid; gap: .5rem; font-variant-numeric: tabular-nums; }
.scan-progress-line { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .5rem; }
.scan-progress-line button { display: inline-flex; align-items: center; gap: .45rem; }
.scan-progress-track { position: relative; height: .65rem; background: var(--palette-surface-77); }
:global([data-theme="light"] .scan-progress-track) { background: var(--palette-surface-295); box-shadow: var(--ring-divider); }
.klm-sync-progress > .scan-progress-fill { background: var(--focus-outline); animation: none; transition: width .45s ease-out; }
.scan-progress-sweep { position: absolute; inset: 0 auto 0 0; }
:global([data-theme="light"] .scan-progress-sweep) { background: linear-gradient(90deg,var(--palette-surface-296),var(--palette-surface-297)); }
@media (prefers-reduced-motion: reduce) {
 .scan-spinner { animation: none; }
 .klm-sync-progress > .scan-progress-fill { transition: none; }
}
.scan-current { overflow-wrap: anywhere; }
.scan-history-title { margin: 0; }
.scan-history-list, .scan-history-folders { list-style: none; margin: 0; padding: 0; }
.scan-history-row { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .75rem; padding: .8rem; }
.scan-history-row + .scan-history-row { border-block-start: 1px solid var(--surface-border); }
.scan-history-apply { flex-basis: 100%; }
.scan-history-apply-details { display: grid; flex: 1 1 16rem; min-width: 0; gap: .45rem; }
.scan-history-entry { display: grid; flex: 1 1 14rem; min-width: 0; gap: .35rem; }
.scan-history-meta, .scan-history-folders, .scan-history-folders > li { display: flex; flex-wrap: wrap; align-items: center; gap: .3rem .6rem; }
.scan-history-meta, .scan-history-folders { color: var(--status-ink); font-size: .85rem; }
.scan-history-folders > li { overflow-wrap: anywhere; min-width: 0; }
.scan-history-row > :is(button,a) { margin-inline-start: auto; }
.scan-row + .scan-row { border-block-start: 1px solid var(--surface-border); }
.scan-row summary { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .4rem .75rem; padding: .85rem 0; cursor: pointer; list-style: none; }
.scan-row summary::-webkit-details-marker { display:none; }
.scan-row summary > span:last-child { display: inline-flex; align-items: center; gap: .45rem; }
.scan-row[open] > summary svg { transform: rotate(180deg); }
.scan-report-rows .scan-row > summary { padding-inline: .65rem; border-radius: .45rem; transition: background-color var(--motion-interactive); }
.scan-report-rows .scan-row > summary:is(:hover,:focus-visible) { background: var(--table-row-highlight); }
.scan-row-title { overflow-wrap: anywhere; }
.scan-row-title small, .scan-deltas small { color: var(--status-ink); }
.scan-track-result { padding: .75rem .65rem 0; gap: .75rem; }
.scan-comparison { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(100%,14rem),1fr)); gap: .75rem; margin: 0; }
.scan-comparison > div { min-width: 0; padding: .8rem .9rem; border: 1px solid var(--surface-border); border-radius: .65rem; background: var(--scan-stat-surface); }
.scan-comparison dt { font-weight: 700; }
.scan-comparison dd { margin: .55rem 0 0; overflow-wrap: anywhere; }
.scan-track-list, .scan-issue-list { margin: 0; padding: 0; list-style: none; }
.scan-track-list, .scan-issue-heading { display: flex; flex-wrap: wrap; align-items: center; gap: .45rem .6rem; }
.scan-result-note { font-size: .85rem; color: var(--status-ink); }
.scan-row > .scan-result-link { display: flex; width: fit-content; margin: .75rem .65rem 1rem auto; }
.scan-track-chip { display: inline-flex; align-items: baseline; flex-wrap: wrap; gap: .2rem .4rem; max-width: 100%; padding: .28rem .5rem; border: 1px solid var(--surface-border); border-radius: .45rem; font-size: .85rem; }
.scan-track-chip small { color: inherit; opacity: .82; }
.scan-deltas .scan-add, .scan-deltas .scan-remove { border-radius: .4rem; padding: .18rem .45rem; font-weight: 700; }
.scan-add { color: var(--palette-ink-07); }
.scan-deltas .scan-add, .scan-track-chip.scan-add { border-color: var(--palette-line-03); }
.scan-deltas .scan-add, .scan-deltas .scan-remove { border-style: solid; border-width: 1px; }
.scan-deltas .scan-remove, .scan-track-chip.scan-remove { border-color: currentColor; }
.scan-remove { color: var(--palette-ink-15); }
:global([data-theme="light"] .scan-add) { color: var(--palette-ink-258); }
:global([data-theme="light"] .scan-remove) { color: var(--palette-ink-259); }
.scan-issues { border-block-start: 1px solid var(--surface-border); }
.scan-issues, .scan-issues > summary { background: transparent; }
.scan-pagination { display: flex; justify-content: flex-end; align-items: center; gap: .65rem; font-variant-numeric: tabular-nums; }
.scan-pagination > button { display: grid; place-items: center; inline-size: 40px; padding: 0; }
.scan-issue-list { gap: 0; }
.scan-issue-list li { display: grid; gap: .45rem; padding: .75rem 0; }
.scan-issue-list li + li { border-top: 1px solid var(--surface-border); }
.scan-issue-heading { justify-content: space-between; overflow-wrap: anywhere; }
.scan-issue-list :is(code,small) { color: var(--status-ink); white-space: pre-wrap; overflow-wrap: anywhere; }
.scan-retry-file { justify-self: end; }
.scan-apply { justify-content: space-between; border-block-start: 1px solid var(--surface-border); padding-block-start: 1rem; }
.scan-apply > button { margin-inline-start: auto; }
.scan-apply label { display: flex; align-items: center; gap: .5rem; }
.scan-source-dialog .dubbing-rename-field + .dubbing-rename-field { margin-block-start: .85rem; }
.scan-source-dialog .release-actions > .primary { margin-inline-start: 0; }
@media (max-width: 550px) {
 .scan-folders-heading { display: grid; grid-template-rows: auto minmax(40px,auto); gap: .5rem; justify-content: stretch; justify-items: start; }
 .scan-folder { grid-template-columns: auto minmax(0,1fr); gap: .35rem .55rem; }
 .scan-folder-link { grid-template-columns: minmax(0,1fr); gap: .3rem; }
 .scan-folder-link > svg { display: none; }
}
@media (max-width: 420px) {
 .scan-folder-shell { display: grid; grid-template-columns: minmax(0,1fr) auto auto; }
 .scan-folder-shell > .scan-folder { grid-column: 1/-1; }
 .scan-folder-shell > .scan-folder-action:nth-child(2) { grid-column: 2; }
}
</style>
