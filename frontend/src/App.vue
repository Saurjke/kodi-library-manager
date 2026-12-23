<script setup lang="ts">
import type {Component} from 'vue';
import {audioFormatLabel, decadeLabel, dubbingLabel, genreLabel, locale, setLanguage, language, t} from './i18n';
import {ref,shallowRef,onMounted,computed,watch,nextTick,onBeforeUnmount} from 'vue';
import {registerHistoryTranslations} from './i18n';
import AudioScan from './AudioScan.vue';
import Odometer from './Odometer.vue';
import DateOdometer from './DateOdometer.vue';
import './movie-versions.css';
import MovieVersionBadge from './MovieVersionBadge.vue';
import MediaTitleSubtitle from './MediaTitleSubtitle.vue';
type MediaSummary = {
 id:number; title?:string|null; year?:number|string|null; poster?:string|null; fanart?:string|null; rating?:number|string|null;
 genres?:string|null; resolution?:string|null; video_codec?:string|null; hdr?:string|null; hdr_detail?:string|null;
 version_count?:number; version_of?:number|null; version_name?:string|null; kodi_file_id?:number|null; file_path?:string|null;
 dubbing_count?:number; seasons_count?:number|null; episodes_count?:number|null;
};
type EpisodeSummary = {
 id:number; season_number:number|null; number:number|null; title:string|null; file_path:string|null; thumb:string|null;
 plot?:string|null; rating?:number|null; resolution?:string|null; dubbing_count?:number;
 premiered?:string|null; runtime_seconds?:number|null;
};
type Season = { id:number; number:number|null; name:string|null; poster:string|null };
type MovieVersion = MediaSummary & {
 runtime?:string|null; audio_count?:number; resume_seconds?:number; play_count?:number;
};
type MediaDetail = MediaSummary & {
 versions?:MovieVersion[]; season_resolutions?:Record<number,string>;
 plot?:string|null; file_path?:string|null; runtime?:string|null; premiered?:string|null;
 original_title?:string|null;
 english_title?:InstanceType<typeof MediaTitleSubtitle>['$props']['titles'];
 age_rating?:string|null; cast_json?:string|null; seasons?:Season[]; episodes?:EpisodeSummary[];
};
type Collection = {
 id:number; title:string|null; poster:string|null; overview:string|null; fanart:string|null;
 movie_count:number; expected_count:number|null;
};
type CollectionDetail = Collection & { movies:MediaSummary[]; previous_id?:number|null; next_id?:number|null };
type CatalogPage<T> = { items: T[]; total: number; page: number; per_page: number; pages: number; duplicates_scanning?: boolean };
type MediaPage<T> = CatalogPage<T> & { years: (number|string)[]; genres: string[] };
type Items<T> = { items: T[] };
type LibraryCounts = {movies:number; shows:number; episodes:number};
type KodiStatus = {connected:boolean; error?:string|null; movie_count:number|null; library?:LibraryCounts};
type OverviewCounts = Record<'cached_movies'|'cached_shows'|'cached_episodes'|'audio_tracks_total'|'watched'|'unwatched'|'movies_in_collections'|'movies_without_collections',number>;
type LocalSyncStatus = {synced:boolean; local_count:number; last_sync:string|null; source_count?:number|null; overview?:OverviewCounts};
type Dubbing = { id: number; media_type: 'movie' | 'episode'; media_id: number; name: string; dubbing_type?: string | null; source?: 'manual' | 'file' };
type SeasonDubbing = { id: number; show_id: number; season_number: number; name: string; position: number; dubbing_type: string | null; source?: 'manual' | 'file' };
type CatalogView = 'collections' | 'shows' | 'movies';
import {controlTooltip,dismissControlTooltip,dismissControlTooltipOnEscape,hideControlTooltip,vControlTooltip} from './controlTooltip';
import { House, Film, Tv, Layers3, LayoutGrid, Palette, CirclePlay, Sparkles, Star, Crown, Gem, ThumbsUp, Meh, CircleMinus, ScrollText, ListFilter, ArrowDownUp, ArrowUp, ArrowDown, Check, Clock3, Folder, ClipboardList, CopyX, Headphones, Clapperboard, ChevronLeft, ChevronRight, ChevronDown, AudioLines, Grid2X2, Grid3X3, Square, Boxes, PackageOpen, Sun, Monitor, Database, CheckCircle2, Pencil, Trash2, CircleAlert, Info, Moon, RefreshCw, Code2, ServerCog, Tag, Settings2 } from '@lucide/vue';
import GenreOverflow from './GenreOverflow.vue';
import TitlePopover from './TitlePopover.vue';
import WallTitle from './WallTitle.vue';
import SeasonHeadingPopover from './SeasonHeadingPopover.vue';
import DarkSelect from './DarkSelect.vue';
import CatalogSearch from './CatalogSearch.vue';
import CatalogViewSwitch from './CatalogViewSwitch.vue';
import DialogHeading from './DialogHeading.vue';
import ReplacementQueue, {type ReplacementCandidate,type ReplacementQueueState} from './ReplacementQueue.vue';
import MediaQualityBadge from './MediaQualityBadge.vue';
import SeasonDubbingChips from './SeasonDubbingChips.vue';
import PosterDubbingBadge from './PosterDubbingBadge.vue';
import DubbingOrderHandle from './DubbingOrderHandle.vue';
import PosterImage from './PosterImage.vue';
import {artworkUrl} from './artwork';
import FadeBackdrop from './FadeBackdrop.vue';
import ChartOverflowPopover from './ChartOverflowPopover.vue';
import DashboardBars from './DashboardBars.vue';
import DashboardColumns from './DashboardColumns.vue';
import DashboardShare from './DashboardShare.vue';
import DashboardYearMap from './DashboardYearMap.vue';
import CatalogSort from './CatalogSort.vue';
import WallCatalogControls from './WallCatalogControls.vue';
import {rankedChartValues, type ChartValue} from './dashboardCharts';
const syncFeedback=ref<'idle'|'running'|'success'|'error'>('idle');
const syncProgressVisible=ref(false);
const syncButtonSettling=ref(false);
let syncFeedbackTimer:ReturnType<typeof setTimeout>|undefined;
let syncSettleTimer:ReturnType<typeof setTimeout>|undefined;
const status=ref<KodiStatus|null>(null),syncState=ref<LocalSyncStatus|null>(null),movies=ref<MediaSummary[]>([]),total=ref(0),page=ref(1),pages=ref(1),query=ref(''),syncing=ref(false),error=ref(''),selected=ref<MediaDetail|null>(null),view=ref<'table'|'wall'>('wall'),section=ref('dashboard');
const collections=ref<Collection[]>([]),collectionTotal=ref(0),collectionPages=ref(1),collectionSelected=ref<CollectionDetail|null>(null);
const collectionBackdrop=ref('');
const collectionBackdropReady=ref(false);
let collectionBackdropRequest=0;
function loadCollectionBackdrop(c:CollectionDetail|null){
 const request=++collectionBackdropRequest;
 collectionBackdrop.value='';collectionBackdropReady.value=false;
 if(!c)return;
 // Prefer the collection artwork; when missing/broken, use a randomly chosen movie fanart.
 const fallback=[...new Set(c.movies.map(movie=>artworkUrl('movie',movie.id,'fanart',movie.fanart)).filter(Boolean))];
 for(let i=fallback.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[fallback[i],fallback[j]]=[fallback[j],fallback[i]];}
 const candidates=[...new Set([artworkUrl('collection',c.id,'fanart',c.fanart),...fallback].filter(Boolean))];
 const tryImage=(index:number)=>{
  if(request!==collectionBackdropRequest||index>=candidates.length)return;
  const img=new Image();img.onload=()=>{if(request!==collectionBackdropRequest)return;collectionBackdrop.value=candidates[index];requestAnimationFrame(()=>requestAnimationFrame(()=>{if(request===collectionBackdropRequest)collectionBackdropReady.value=true;}));};
  img.onerror=()=>tryImage(index+1);img.src=candidates[index];
 };
 tryImage(0);
}
const closingDubbing=ref<string|null>(null),infiniteMode=ref(false);
const expandedDubbing=ref<string|null>(null),expandedDubbingRows=ref<any[]>([]),expandedDubbingLoading=ref(false);
const loadingNext=ref(false);
// Keep the highest fetched page separate from the page currently visible in the viewport.
let highestLoadedPage=1;
let loadedStartPage=1;
let pageScrollFrame=0;
// The URL page is the visible page, not necessarily the first loaded page.
// Keep the complete rendered catalogue and its scroll position for history navigation.
type CatalogSnapshot={view:"table"|"wall",section:string,media:string,smartMedia:string,page:number,highest:number,start:number,infinite:boolean,scrollY:number,query:string,filters:string[],year:string,movieGenre:string,seriesGenre:string,seriesSort:string,sortField:string,sortDesc:boolean,collections:any[],collectionTotal:number,collectionPages:number,movies:any[],total:number,pages:number,shows:any[],showTotal:number,showPages:number};
const catalogSnapshots=new Map<string,CatalogSnapshot>();
let catalogSnapshotSequence=0;
let scrollRestoreSequence=0;
const collectionReturnCache=new Map<string,CollectionDetail>();
let collectionReturnSequence=0;
async function restoreCollectionPosition(){
 const seq=++collectionReturnSequence;
 const saved=history.state?.klmCollectionScrollY;
 if(typeof saved!=='number')return;
 await nextTick();
 await new Promise<void>(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done())));
 if(seq!==collectionReturnSequence)return;
 window.scrollTo({top:saved,behavior:'instant'});
}
// Freeze catalogue tracking while a detail route is opening or scroll is being restored.
let catalogueNavigationPending=false;
let restoreScrollPending=false;
function saveCatalogSnapshot(){
 if(catalogueNavigationPending||restoreScrollPending||restoring||selected.value||collectionSelected.value||location.pathname!=='/catalog'||location.search.includes('id='))return;
 const oldState=history.state||{};
 const key=oldState.klmCatalogKey||`klm-list-${++catalogSnapshotSequence}`;
 const snapshot:CatalogSnapshot={view:view.value,section:section.value,media:catalogMedia.value,smartMedia:smartMedia.value,page:page.value,highest:highestLoadedPage,start:loadedStartPage,infinite:infiniteMode.value,scrollY:window.scrollY,query:query.value,filters:[...active.value],year:selectedYear.value,movieGenre:movieGenre.value,seriesGenre:seriesGenre.value,seriesSort:seriesSort.value,sortField:sortField.value,sortDesc:sortDesc.value,collections:[...collections.value],collectionTotal:collectionTotal.value,collectionPages:collectionPages.value,movies:[...movies.value],total:total.value,pages:pages.value,shows:[...shows.value],showTotal:showTotal.value,showPages:showPages.value};
 catalogSnapshots.set(key,snapshot);
 history.replaceState({...oldState,klmCatalogKey:key},'',location.href);
}
async function restoreCatalogSnapshot(snapshot:CatalogSnapshot){
 const sequence=++scrollRestoreSequence;
 restoreScrollPending=true;catalogueNavigationPending=false;
 requestGeneration.value++; // invalidate requests from the route reset
 view.value=snapshot.view;section.value=snapshot.section;catalogMedia.value=snapshot.media as typeof catalogMedia.value;
 smartMedia.value=snapshot.smartMedia as typeof smartMedia.value;
 page.value=snapshot.page;highestLoadedPage=snapshot.highest;loadedStartPage=snapshot.start;
 infiniteMode.value=snapshot.infinite;autoPageArmed=false;autoPageLastScrollY=snapshot.scrollY;
 query.value=snapshot.query;active.value=[...snapshot.filters];selectedYear.value=snapshot.year;
 movieGenre.value=snapshot.movieGenre;seriesGenre.value=snapshot.seriesGenre;
 seriesSort.value=snapshot.seriesSort;sortField.value=snapshot.sortField;sortDesc.value=snapshot.sortDesc;
 collections.value=[...snapshot.collections];collectionTotal.value=snapshot.collectionTotal;collectionPages.value=snapshot.collectionPages;
 movies.value=[...snapshot.movies];total.value=snapshot.total;pages.value=snapshot.pages;
 shows.value=[...snapshot.shows];showTotal.value=snapshot.showTotal;showPages.value=snapshot.showPages;
 selected.value=null;collectionSelected.value=null;expandedDubbing.value=null;
 await nextTick();
 // Wait for the entire saved list to be rendered before restoring the scroll offset.
 // A second pass covers browser layout/image decoding after the first paint.
 await new Promise<void>(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve())));
 if(sequence!==scrollRestoreSequence)return;
 const restorePosition=()=>{
  if(sequence!==scrollRestoreSequence)return;
  window.scrollTo({top:snapshot.scrollY,behavior:'instant'});
  autoPageLastScrollY=window.scrollY;
 };
 restorePosition();
 await new Promise<void>(resolve=>setTimeout(resolve,160));
 restorePosition();
 restoreScrollPending=false;
 // The restored viewport is authoritative; page tracking resumes on user scroll.

}
function goBackToPreviousCatalog(){
 if(history.state?.klmDetailFromCatalog){history.back();return true}
 return false;
}
function visiblePageFromScroll(){
 if(restoring||restoreScrollPending||catalogueNavigationPending||!infiniteMode.value||selected.value||collectionSelected.value||section.value==='dashboard')return;
 const nodes=document.querySelectorAll<HTMLElement>('[data-klm-page]');
 if(!nodes.length)return;
 const threshold=Math.min(window.innerHeight*.4,340);
 let current=loadedStartPage;
 for(const node of nodes){
  if(node.getBoundingClientRect().top<=threshold)current=Number(node.dataset.klmPage)||current;
  else break;
 }
 if(current!==page.value){page.value=current;syncCatalogUrl(true);saveCatalogSnapshot()}
}
function trackVisiblePage(){
 if(pageScrollFrame)return;
 pageScrollFrame=requestAnimationFrame(()=>{pageScrollFrame=0;visiblePageFromScroll()});
}
function itemPage(index:number){return loadedStartPage+Math.floor(index/(isCollections.value?50:48))}

// DOM observers must NOT be reactive: a function ref that mutates reactive state
// during patching causes an endless render/observer loop (Chrome OOM).
let autoPageObserver:IntersectionObserver|null=null;
let autoPageElement:HTMLElement|null=null;
let autoPageArmed=false;
let autoPageLastScrollY=0;
function armAutoPagination(){if(restoring||restoreScrollPending||catalogueNavigationPending)return;trackVisiblePage();if(window.scrollY>autoPageLastScrollY+16){autoPageArmed=true;autoPageLastScrollY=window.scrollY;if(autoPageElement&&autoPageElement.getBoundingClientRect().top<window.innerHeight+180)void loadNextPage()}else if(window.scrollY<autoPageLastScrollY-20){autoPageLastScrollY=window.scrollY}}
let searchTimer:ReturnType<typeof setTimeout>|null=null;const requestGeneration=ref(0);
const detailRequest=ref(0);
const pendingDetail=ref<number|null>(null);
async function fetchDetail<T>(url:string,token:number){
 pendingDetail.value=token;
 try{return await api<T>(url);}
 finally{if(pendingDetail.value===token)pendingDetail.value=null;}
}
let expandedDubbingRequest=0;
const pendingCatalog=ref<Partial<Record<CatalogView,number>>>({});
async function loadCatalog(kind:CatalogView,append:boolean,apply:()=>Promise<boolean>,quiet=false){
 const generation=requestGeneration.value;
 error.value='';
 if(!append&&!quiet)pendingCatalog.value[kind]=generation;
 try{return await apply();}
 catch(e){if(generation===requestGeneration.value)error.value=e instanceof Error?e.message:String(e);return false;}
 finally{if(!append&&!quiet&&pendingCatalog.value[kind]===generation)delete pendingCatalog.value[kind];}
}
const shows=ref<MediaSummary[]>([]),showTotal=ref(0),showPages=ref(1),detailTab=ref('info'),seasonNum=ref(0);
const dashboard=ref<any>(null),dashboardLoading=ref(false);
const dashboardError=ref('');
let dashboardRequest:Promise<boolean>|undefined;
let dashboardController:AbortController|undefined;
let kodiStatusRequest:Promise<void>|undefined;
let kodiStatusGeneration=0;
let kodiStatusTimer:ReturnType<typeof setInterval>|undefined;
let syncStatusGeneration=0;
// Both requests can finish in either order. Keep counts and date on the newest snapshot.
const currentStatus=computed(()=>{
 const state=syncState.value;
 const snapshot=dashboard.value?.synced_at;
 if(snapshot && (!state?.last_sync || Date.parse(snapshot)>Date.parse(state.last_sync)))return null;
 return state;
});
const localMovieCount=computed<number|undefined>(()=>currentStatus.value?.local_count??dashboard.value?.cached_movies);
const kodiMovieCount=computed(()=>status.value?.movie_count??currentStatus.value?.source_count??dashboard.value?.cached_movies);
const overviewCounts=computed<OverviewCounts|null>(()=>currentStatus.value?.overview??dashboard.value);
const lastLocalSync=computed<string|null|undefined>(()=>currentStatus.value?currentStatus.value.last_sync:dashboard.value?.synced_at);
const liveCounts=computed<LibraryCounts|undefined>(()=>status.value?.library??dashboard.value?.live);
const dashboardRefreshFeedback=ref<'idle'|'running'|'success'|'error'>('idle');
let dashboardRefreshTimer:ReturnType<typeof setTimeout>|undefined;
const releasePreviewLimit=5;
const expandedReleaseNotes=ref<string[]>([]);
const showAllReleaseHistory=ref(false);
type ReleaseModule = typeof import('./releaseHistory');
const historyModule=shallowRef<ReleaseModule>();
const historyError=ref(false);
const releaseHistory=computed(()=>historyModule.value?.releaseHistory??[]);
async function loadHistory(){
 if(historyModule.value)return true;
 historyError.value=false;
 try{
  const [history,translations]=await Promise.all([import('./releaseHistory'),import('./locales/history.en.json')]);
  registerHistoryTranslations(translations.default);
  historyModule.value=history;
  return true;
 }catch{
  historyError.value=true;
  return false;
 }
}
const visibleReleaseEntries=computed(()=>{
 if(!historyModule.value)return [];
 const {releaseChanges,releaseHistory}=historyModule.value;
 const releases=showAllReleaseHistory.value?releaseHistory:releaseHistory.slice(0,10);
 return releases.map(release=>({...release,changes:releaseChanges(release)}));
});
function toggleReleaseNotes(version:string){
 expandedReleaseNotes.value=expandedReleaseNotes.value.includes(version)
  ?expandedReleaseNotes.value.filter(v=>v!==version):[...expandedReleaseNotes.value,version];
}
// The dashboard API groups the two low-resolution categories separately.
// They represent the same LC catalogue filter, so show one combined metric.
const dashboardResolutions=computed(()=>{
 const rows=dashboard.value?.resolution||[];
 const result:any[]=[];
 let low=0,firstLow=-1;
 for(const row of rows){
  const label=String(row.name||'').toLowerCase();
  if(label==='720p'||label.includes('другое')||label.includes('неизвестно')){
   if(firstLow<0)firstLow=result.length;
   low+=Number(row.value)||0;
  }else result.push(row);
 }
 if(firstLow>=0)result.splice(firstLow,0,{name:'Низкое разрешение',value:low});
 return result;
});
type PosterSize='S'|'M'|'XL';
const legacyWallSize=readWallSize('klm_wall_size')??'M';
const wallSize=ref<PosterSize>(legacyWallSize);
import KodiSetupDialog from './KodiSetupDialog.vue';
import SettingsDialog from './SettingsDialog.vue';
import {optionsKey, readOptions, readBadgeStyle, badgeUrl, badgePreferenceKeys, smartEnabled, smartKeys,
 type ThemeMode, type Preferences, type SettingsSection} from './preferences';
const systemTheme=window.matchMedia('(prefers-color-scheme: dark)');
const savedTheme=localStorage.getItem('klm_theme');
const themeMode=ref<ThemeMode>(savedTheme==='light'||savedTheme==='dark'?savedTheme:'system');
const resolvedTheme=ref<'light'|'dark'>('dark');
function updateTheme(){
 resolvedTheme.value=themeMode.value==='system'
  ?(systemTheme.matches?'dark':'light')
  :themeMode.value;
 document.documentElement.dataset.theme=resolvedTheme.value;
}
function applyTheme(next:ThemeMode){
 themeMode.value=next;
 localStorage.setItem('klm_theme',next);
 updateTheme();
}
updateTheme();
const movieCountWord=(n:any)=>{const value=Math.abs(Math.trunc(Number(n)||0));if(language.value==='en')return value===1?'movie':'movies';const a=value%10,b=value%100;return b>=11&&b<=14?'фильмов':a===1?'фильм':a>=2&&a<=4?'фильма':'фильмов'};
const detailType=ref<'movie'|'series'>('movie');
const choosingVersion=computed(()=>!!selected.value && detailTab.value==='versions');
const detailItems=computed(()=>isSeries.value?shows.value:movies.value);
const detailIndex=computed(()=>detailItems.value.findIndex(item=>item.id===selected.value?.id));
const smartMedia=ref<'movies'|'series'>('movies');
const catalogMedia=ref<'movies'|'series'|'collection'>('movies');
const related=ref<MediaSummary[]>([]);
const relatedShows=ref<MediaSummary[]>([]);
const portalVersion='v1.19.12';

const options=ref(readOptions());
const settingsSection=ref<SettingsSection|null>(null);
const kodiSetup=ref(false);
const kodiSetupDismissed='klm_kodi_setup_dismissed';
const audioScanEnabled=computed(()=>options.value.dubbings&&options.value.audioScan);

function closeSettings(){
 if(kodiSetup.value)localStorage.setItem(kodiSetupDismissed,'1');
 kodiSetup.value=false;
 settingsSection.value=null;
}

function syncAfterSetup(){
 closeSettings();
 if(section.value!=='dashboard')go('dashboard');
 void doSync();
}

async function offerKodiSetup(){
 if(localStorage.getItem(kodiSetupDismissed))return;
 try{
  const connection=await api<{configured:boolean}>('/api/system/connection');
  if(connection.configured===false&&!settingsSection.value){
   kodiSetup.value=true;
   settingsSection.value='connection';
  }
 }catch{/* The catalog can open while the connection settings endpoint is unreachable. */}
}

const badgePreferences=ref<Preferences['badges']>({light:readBadgeStyle('light'),dark:readBadgeStyle('dark')});
const frBadgeUrl=(tag:string)=>badgeUrl(tag,options.value.customBadges?badgePreferences.value[resolvedTheme.value]:'standard');
const anySmart=computed(()=>smartKeys.some(key=>smartEnabled(options.value,key)));

async function openDubbingEditorFromTable(m:any){
 // Keep the catalogue history/scroll snapshot, then open the selected media directly in edit mode.
 if(!await (collectionSelected.value?openCollectionMovie(m,false):isSeries.value?openShow(m):openMovie(m,true,false)))return;
 detailTab.value='audio';
 dubbingEdit.value=true;
 await nextTick();
 const panel=document.querySelector<HTMLElement>('.dubbings-panel');
 panel?.scrollIntoView({behavior:'smooth',block:'start'});
}

const runtimeInfo=ref<any>(null);
let runtimeRequest:Promise<void>|undefined;
function loadRuntimeInfo(){
 if(runtimeRequest)return runtimeRequest;
 runtimeRequest=api('/api/system/runtime')
  .then(data=>{runtimeInfo.value=data;})
  .catch(()=>{runtimeInfo.value=null;})
  .finally(()=>{runtimeRequest=undefined;});
 return runtimeRequest;
}
const routeReady=ref(false);
const releaseDialog=ref<HTMLElement|null>(null);
let releaseTrigger:HTMLElement|null=null;
const releaseModal=ref(false);
const activeReleaseVersion=ref(portalVersion);
const activeRelease=computed(()=>releaseHistory.value.find(r=>r.version===activeReleaseVersion.value)||releaseHistory.value[0]);
const activeReleaseItems=computed(()=>historyModule.value?.releaseChanges(activeRelease.value).slice(0,releasePreviewLimit)??[]);
function openReleaseVersion(version:string){activeReleaseVersion.value=version;releaseModal.value=true}

const releaseTypes:Record<string,string>={
 new:'Новое',feature:'Новое',fix:'Исправление',
 improve:'Улучшение',improvement:'Улучшение',change:'Изменение'
};
// Historical releases used both short and long kind names.
// Normalize before applying the badge class, and never leave a blank marker.
function releaseKind(kind:unknown):'new'|'fix'|'improve'|'change'{
 if(kind==='new'||kind==='feature')return 'new';
 if(kind==='fix')return 'fix';
 if(kind==='improve'||kind==='improvement')return 'improve';
 return 'change';
}

watch(releaseModal,async open=>{
 if(open)releaseTrigger=document.activeElement instanceof HTMLElement?document.activeElement:null;
 await nextTick();
 if(open!==releaseModal.value)return;
 if(open)releaseDialog.value?.focus({preventScroll:true});
 else if(releaseTrigger?.isConnected&&releaseTrigger!==document.body)releaseTrigger.focus({preventScroll:true});
 else document.querySelector<HTMLElement>('main > header h1')?.focus();
});
function onDialogKeydown(event:KeyboardEvent,dialog:HTMLElement|null,close:()=>void){
 if(event.key==='Escape'){event.preventDefault();close();return;}
 if(event.key!=='Tab')return;
 const controls=dialog?.querySelectorAll<HTMLElement>('button:not(:disabled), input:not(:disabled)');
 if(!controls?.length){event.preventDefault();return;}
 const first=controls[0],last=controls[controls.length-1];
 const active=document.activeElement;
 if(event.shiftKey&&(active===first||active===dialog)){event.preventDefault();last.focus();}
 else if(!event.shiftKey&&(active===last||active===dialog)){event.preventDefault();first.focus();}
}
function dismissRelease(){localStorage.setItem('klm_last_seen_release',portalVersion);releaseModal.value=false}
function releaseDetails(){const version=activeReleaseVersion.value;dismissRelease();go('changelog');if(version!==portalVersion){showAllReleaseHistory.value=true;expandedReleaseNotes.value=[version]}}

const dubbingTypes=['Дубляж','Многоголосный','Двухголосый','Одноголосый','Авторский одноголосый'];
const dubbingTypeOptions=computed(()=>[{value:'',label:t('Не указан')},...dubbingTypes.map(type=>({value:type,label:t(type)}))]);
const saveOverlay=ref<'idle'|'saving'|'saved'>('idle');
const seasonPage=computed(()=>Math.max(0,Math.floor(Math.max(0,availableSeasons.value.filter(n=>n>0).indexOf(seasonNum.value))/8)));
const seasonPages=computed(()=>Math.max(1,Math.ceil(availableSeasons.value.filter(n=>n>0).length/8)));
const visibleSeasonNumbers=computed(()=>[...availableSeasons.value.filter(n=>n===0),...availableSeasons.value.filter(n=>n>0).slice(seasonPage.value*8,(seasonPage.value+1)*8)]);
function stepSeasonPage(direction:number){const target=Math.max(0,Math.min(seasonPages.value-1,seasonPage.value+direction));const first=availableSeasons.value.filter(n=>n>0)[target*8];if(first!==undefined)seasonNum.value=first}
function fileContainer(item:any){const raw=decodeKodiPath(String(item?.file_path||''));if(!raw)return '';if(/\.mpls(?:[?#]|$)/i.test(raw)||/\/BDMV\//i.test(raw))return 'BDVM';const match=raw.match(/\.([a-z0-9]{2,6})(?:[?#]|$)/i);return match?match[1].toUpperCase():''}

const seasonDubbings=ref<SeasonDubbing[]>([]),seasonEdit=ref<number|null>(null),seasonSaveSuccess=ref(false);
const seasonDraft=ref<{id?:number,name:string,dubbing_type:string,source?:'manual'|'file'}[]>([]);
const seasonDraftIds=ref<number[]>([]);
const dubbings=ref<Dubbing[]>([]),dubbingEdit=ref(false),dubbingDraft=ref(''),dubbingSaving=ref(false);
const dubbingOrderHint=computed(()=>t('\u041f\u0435\u0440\u0435\u0442\u0430\u0449\u0438\u0442\u0435 \u043e\u0437\u0432\u0443\u0447\u043a\u0443, \u0447\u0442\u043e\u0431\u044b \u043f\u043e\u043c\u0435\u043d\u044f\u0442\u044c \u043f\u043e\u0440\u044f\u0434\u043e\u043a.'));
const dubbingModeLabel=computed(()=>t(dubbingEdit.value?'Завершить редактирование':'Редактировать озвучки'));
const movieDubbingTypeDraft=ref('');
const normalizeLabel=(name:string)=>name.normalize('NFKC').trim().replace(/\s+/gu,' ').toLowerCase();
const heroGenres=computed(()=>genreLabel(selected.value?.genres).split(/[,/]/)
 .map(genre=>genre.trim().replace(/^\p{Ll}/u, letter=>letter.toLocaleUpperCase(locale.value)))
 .filter(Boolean).join(' / '));
const heroDubbingCount=computed(()=>{
 const items=detailType.value==='series'?seasonDubbings.value:dubbings.value;
 return new Set(items.map(entry=>normalizeLabel(entry.name))).size;
});
function refreshAfterAudioImport(){
 if(selected.value)void loadDubbings().catch((cause:unknown)=>{error.value=cause instanceof Error?cause.message:String(cause)});
 if(section.value==='dashboard')void loadDashboard(true);
}
async function loadDubbings(){
 if(!options.value.dubbings)return;
 const id=selected.value?.id;
 if(!id)return;
 const request=detailRequest.value,type=detailType.value;
 if(type==='series'){
  const d=await api<Items<SeasonDubbing>>(`/api/dubbings/shows/${id}/seasons`);
  if(request!==detailRequest.value||selected.value?.id!==id)return;
  seasonDubbings.value=d.items;dubbings.value=[];
  const count=new Set(d.items.map(entry=>normalizeLabel(entry.name))).size;
  for(const item of shows.value)if(item.id===id)item.dubbing_count=count;
 }else{
  const d=await api<Items<Dubbing>>(`/api/dubbings/movie/${id}`);
  if(request!==detailRequest.value||selected.value?.id!==id)return;
  dubbings.value=d.items;seasonDubbings.value=[];
  for(const item of movies.value)if(item.id===id)item.dubbing_count=d.items.length;
  for(const collection of collectionReturnCache.values()){
   const item=collection.movies.find(movie=>movie.id===id);
   if(item)item.dubbing_count=d.items.length;
  }
 }
}
const availableSeasons=computed(()=>[...new Set<number>((selected.value?.episodes||[]).flatMap(e=>e.season_number==null?[]:[e.season_number]))].sort((a,b)=>a-b));
const seasonDubbingEntries=(num:number)=>seasonDubbings.value.filter(d=>d.season_number===num);
const selectedSeasonEpisodes=computed(()=>{
 const formatter=new Intl.DateTimeFormat(locale.value,{day:'2-digit',month:'2-digit',year:'numeric',timeZone:'UTC'});
 return (selected.value?.episodes||[]).filter(e=>e.season_number===seasonNum.value).map(episode=>{
  const date=episode.premiered?.trim().match(/^\d{4}-\d{2}-\d{2}/)?.[0];
  const aired=date?new Date(date):null;
  const premiere=aired&&Number.isFinite(aired.getTime())&&aired.toISOString().slice(0,10)===date
   ?formatter.format(aired):'';
  const seconds=episode.runtime_seconds;
  const duration=seconds&&seconds>0?formatMinutes(Math.max(1,Math.round(seconds/60))):'';
  return {...episode,premiere,duration};
 });
});
const selectedSeasonQuality=computed(()=>detailQuality(selected.value?.season_resolutions?.[seasonNum.value]));
const selectedSeasonDubbingCount=computed(()=>seasonDubbingEntries(seasonNum.value).length);
const canReorderDubbings=computed(()=>detailType.value==='movie'
 ? movieDubbings.value.length>1
 : availableSeasons.value.some(season=>seasonDubbingEntries(season).length>1));

async function moveDubbing(fromId:number,toId:number,season?:number){
 const media=selected.value;
 if(!media||!dubbingEdit.value||dubbingSaving.value||dubbingActionPending.value||fromId===toId)return;
 const entries=season===undefined?movieDubbings.value:seasonDubbingEntries(season);
 const order=entries.map(entry=>entry.id);
 const from=order.indexOf(fromId),to=order.indexOf(toId);
 if(from<0||to<0)return;
 order.splice(from,1);
 order.splice(to,0,fromId);
 const token=detailRequest.value;
 const params={method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({ids:order})};
 dubbingSaving.value=true;
 error.value='';
 try{
  if(season===undefined){
   const result=await api<Items<Dubbing>>(`/api/dubbings/movie/${media.id}/order`,params);
   if(token===detailRequest.value)dubbings.value=result.items;
  }else{
   const result=await api<Items<SeasonDubbing>>(`/api/dubbings/shows/${media.id}/seasons/${season}/order`,params);
   if(token===detailRequest.value)seasonDubbings.value=result.items;
  }
 }catch(cause){
  if(token===detailRequest.value)error.value=t(cause instanceof Error?cause.message:String(cause));
 }finally{
  dubbingSaving.value=false;
 }
}
function editSeason(num:number){
 seasonSaveSuccess.value=false;
 seasonEdit.value=seasonEdit.value===num?null:num;
 const entries=seasonDubbingEntries(num);
 seasonDraftIds.value=entries.map(d=>d.id);
 seasonDraft.value=entries.map(d=>({id:d.id,name:d.name,dubbing_type:d.dubbing_type||'',source:d.source}));
}
function tableDubbingCount(count=0){return count>10?'9+':count}
async function saveSeasonDubbings(num:number){
 const show=selected.value;
 if(!show||dubbingSaving.value)return;
 const token=detailRequest.value;
 dubbingSaving.value=true;saveOverlay.value='saving';
 try{
  await api(`/api/dubbings/shows/${show.id}/seasons/${num}`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({
   entries:seasonDraft.value.filter(entry=>entry.name.trim()).map(({id,name,dubbing_type})=>({id,name,dubbing_type})),
   expected_ids:seasonDraftIds.value,
  })});
  if(token!==detailRequest.value)return;
  await loadDubbings();
  if(token!==detailRequest.value)return;
  seasonSaveSuccess.value=true;
  saveOverlay.value='saved';
  await new Promise(resolve=>setTimeout(resolve,950));
  if(token===detailRequest.value&&seasonEdit.value===num){seasonEdit.value=null;seasonSaveSuccess.value=false;}
 }catch(e:any){if(token===detailRequest.value)error.value=e.message}
 finally{dubbingSaving.value=false;saveOverlay.value='idle'}
}
async function saveDubbing(){
 const name=dubbingDraft.value.trim(),id=selected.value?.id,token=detailRequest.value;
 if(!name||!id||dubbingSaving.value)return;
 dubbingSaving.value=true;
 try{
  await api(`/api/dubbings/movie/${id}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name,dubbing_type:movieDubbingTypeDraft.value||null})});
  if(token!==detailRequest.value)return;
  dubbingDraft.value='';
  movieDubbingTypeDraft.value='';
  await loadDubbings();
 }catch(e:any){if(token===detailRequest.value)error.value=e.message}
 finally{dubbingSaving.value=false}
}
const dubbingAction=ref<{mode:'rename'|'delete';dubbing:Dubbing}|null>(null);
const dubbingDialog=ref<HTMLElement|null>(null);
const dubbingNameInput=ref<HTMLInputElement|null>(null);
const dubbingNameDraft=ref('');
const dubbingActionTypeDraft=ref('');
const dubbingActionChanged=computed(()=>{
 const original=dubbingAction.value?.dubbing;
 return !!original && !!dubbingNameDraft.value.trim() &&
  (dubbingNameDraft.value.trim()!==original.name || dubbingActionTypeDraft.value!==(original.dubbing_type||''));
});
const dubbingActionPending=ref(false);
const dubbingActionError=ref('');
let dubbingActionTrigger:HTMLElement|null=null;
watch(dubbingAction,async action=>{
 await nextTick();
 if(action!==dubbingAction.value)return;
 if(action){
  if(action.mode==='rename'){
   dubbingNameInput.value?.focus({preventScroll:true});
   dubbingNameInput.value?.select();
  }else dubbingDialog.value?.focus({preventScroll:true});
  return;
 }
 const fallback=document.querySelector<HTMLElement>('.dubbing-add .dubbing-add-input');
 (dubbingActionTrigger?.isConnected?dubbingActionTrigger:fallback)?.focus({preventScroll:true});
 dubbingActionTrigger=null;
});
watch([selected,detailTab,dubbingEdit],([media,tab,editing],[previousMedia])=>{
 if(media!==previousMedia||!editing||tab!=='audio'){
  dubbingAction.value=null;
  hideControlTooltip();
 }
});
function openDubbingAction(mode:'rename'|'delete',dubbing:Dubbing,event:MouseEvent){
 if(dubbingActionPending.value||dubbingSaving.value)return;
 hideControlTooltip();
 dubbingActionTrigger=event.currentTarget as HTMLElement;
 dubbingActionError.value='';
 dubbingNameDraft.value=dubbing.name;
 dubbingActionTypeDraft.value=dubbing.dubbing_type||'';
 dubbingAction.value={mode,dubbing};
}
function closeDubbingAction(){
 if(!dubbingActionPending.value)dubbingAction.value=null;
}
async function submitDubbingAction(){
 const action=dubbingAction.value;
 if(!action||dubbingActionPending.value)return;
 const {mode,dubbing}=action;
 const name=dubbingNameDraft.value.trim();
 if(mode==='rename'&&!dubbingActionChanged.value)return;
 const request=detailRequest.value;
 dubbingActionPending.value=true;
 dubbingActionError.value='';
 dubbingDialog.value?.focus({preventScroll:true});
 try{
  const url=`/api/dubbings/${dubbing.id}?media_id=${dubbing.media_id}`;
  if(mode==='rename'){
   await api(url,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({name,dubbing_type:dubbingActionTypeDraft.value||null})});
  }else await api(url,{method:'DELETE'});
  if(request===detailRequest.value)await loadDubbings();
  if(dubbingAction.value===action)dubbingAction.value=null;
 }catch(e){
  if(dubbingAction.value===action){
   dubbingActionError.value=e instanceof Error?e.message:String(e);
  }
 }finally{
  dubbingActionPending.value=false;
  if(dubbingAction.value===action&&mode==='rename')await nextTick(()=>dubbingNameInput.value?.focus({preventScroll:true}));
 }
}
const isSeries=computed(()=>section.value==='series'||(section.value==='catalog'&&catalogMedia.value==='series')||(['new','watching','cartoons','anime'].includes(section.value)&&smartMedia.value==='series'));
const isCollections=computed(()=>section.value==='collections'||(section.value==='catalog'&&catalogMedia.value==='collection'));
const isCatalogPage=computed(()=>['movies','series','collections','catalog','new','watching','cartoons','anime'].includes(section.value));
const catalogLoading=computed(()=>{
 const kind=isCollections.value?'collections':isSeries.value?'shows':'movies';
 return pendingCatalog.value[kind]===requestGeneration.value;
});
const navigationLoading=computed(()=>!routeReady.value||pendingDetail.value===detailRequest.value||
 (section.value==='dashboard'?dashboardLoading.value&&!dashboard.value:
  section.value!=='changelog'&&catalogLoading.value));
const navigationProgress=ref<'idle'|'loading'|'complete'>('idle');
let navigationProgressStarted=0;
let navigationProgressTimer:ReturnType<typeof setTimeout>|undefined;
watch(navigationLoading,loading=>{
 clearTimeout(navigationProgressTimer);
 if(loading){
  if(navigationProgress.value!=='loading')navigationProgressStarted=performance.now();
  navigationProgress.value='loading';
  return;
 }
 if(navigationProgress.value==='idle')return;
 const remaining=Math.max(0,360-(performance.now()-navigationProgressStarted));
 navigationProgressTimer=setTimeout(()=>{
  navigationProgress.value='complete';
  navigationProgressTimer=setTimeout(()=>{navigationProgress.value='idle';},340);
 },remaining);
},{immediate:true});
const smartMode=computed(()=>['new','watching','cartoons'].includes(section.value));
const canFilterDuplicates=computed(()=>(isCatalogPage.value&&!isSeries.value&&!isCollections.value)||['movies','series'].includes(section.value)||
 (section.value==='catalog'&&catalogMedia.value!=='collection'));
const catalogSelections=computed(()=>canFilterDuplicates.value?[{id:'duplicates',label:'Дубликаты'}]:[]);
const duplicatesActive=computed(()=>canFilterDuplicates.value&&active.value.includes('duplicates'));
const duplicatesScanning=ref(false);
let duplicateTimer:ReturnType<typeof setTimeout>|undefined;
function updateDuplicateScan(pending:boolean){
 clearTimeout(duplicateTimer);
 duplicatesScanning.value=pending;
 if(!pending||!duplicatesActive.value)return;
 const generation=requestGeneration.value;
 duplicateTimer=setTimeout(()=>{
  if(generation!==requestGeneration.value||selected.value||!duplicatesActive.value||loadingNext.value)return;
  void (isSeries.value?loadShows(false,true):loadMovies(false,true));
 },2500);
}
function resetDuplicateFilters(){
 query.value='';
 clearFilters();
}

const audioFolderId=ref('');
function showAudioFolder(id:string){
 audioFolderId.value=id;
 pushRoute(id ? '/audio-scan/'+encodeURIComponent(id) : '/audio-scan');
 window.scrollTo({top:0,behavior:'instant'});
}
const sectionNames:any={dashboard:'Главная',catalog:'Каталог',movies:'Фильмы',series:'Сериалы',new:'Новинки',watching:'Смотрим',cartoons:'Мультфильмы',anime:'Аниме',collections:'Коллекции','audio-scan':'Проверка озвучек',changelog:'История изменений'};
const sectionTitle=computed(()=>t(section.value==='catalog'?({movies:'Фильмы',series:'Сериалы',collection:'Коллекции'}[catalogMedia.value]):sectionNames[section.value]||'Каталог'));
function formatMinutes(minutes:number){
 return minutes>=60?t('{0} ч {1} мин',Math.floor(minutes/60),minutes%60):t('{0} мин',minutes);
}
const totalSeriesRuntime=computed(()=>{
 if(detailType.value!=='series')return null;
 const episodes=selected.value?.episodes||[];
 const durations=episodes.map(episode=>Number(episode.runtime_seconds)).filter(seconds=>Number.isFinite(seconds)&&seconds>0);
 if(!durations.length)return null;
 const minutes=Math.max(1,Math.round(durations.reduce((total,seconds)=>total+seconds,0)/60));
 const hours=Math.floor(minutes/60);
 const days=hours>24?Math.floor(hours/24):0;
 const unit=(value:number,name:'day'|'hour'|'minute')=>value?new Intl.NumberFormat(locale.value,{style:'unit',unit:name,unitDisplay:'long'}).format(value):'';
 const time=[unit(hours-days*24,'hour'),unit(minutes%60,'minute')].filter(Boolean).join(' ');
 return {
  label:[unit(days,'day'),time].filter(Boolean).join(', '),
  title:t(durations.length===episodes.length?'Общая длительность сериала':'Сумма по эпизодам с известной длительностью'),
 };
});
const formatRuntime=(value:any)=>{
 const raw=String(value??'').trim();
 if(!raw)return '';
 if(/^(\d{1,2}:)?\d{1,2}:\d{2}$/.test(raw)){
  const parts=raw.split(':').map(Number);
  return formatMinutes(parts.length===3?parts[0]*60+parts[1]:parts[0]);
 }
 if(!/^\d+(\.\d+)?$/.test(raw))return raw;
 const n=Number(raw);
 return Number.isFinite(n)&&n>0?formatMinutes(Math.round(n>300?n/60:n)):'';
};
const decodeKodiPath=(value:any)=>{let s=String(value||'');if(!s)return '';if(s.startsWith('bluray://')){s=s.slice(9);if(s.endsWith('/'))s=s.slice(0,-1)}for(let i=0;i<2;i++){try{const decoded=decodeURIComponent(s);if(decoded===s)break;s=decoded}catch{break}}return s};
const codecLabel=(value:any)=>{const c=String(value||'').toLowerCase().replace(/[._\s-]/g,'');if(!c)return '';if(c.includes('hevc')||c.includes('h265')||c==='hev1')return c.includes('hevc')||c==='hev1'?'HEVC':'H.265';if(c.includes('h264')||c.includes('avc')||c==='avc1')return 'H.264';if(c.includes('vc1')||c==='wmv3')return 'VC-1';if(c.includes('av1')||c==='av01')return 'AV1';if(c.includes('vp9'))return 'VP9';if(c.includes('mpeg2'))return 'MPEG-2';if(c.includes('mpeg4')||c.includes('xvid')||c.includes('divx'))return 'MPEG-4';return String(value).trim().toUpperCase()};
const codecTags=(item:any)=>[...new Set(String(item?.video_codec||'').split(/[,;/]/).map(codecLabel).filter(Boolean))];
const dvProfile=(item:any)=>{const h=String(item?.hdr_detail||item?.hdr||'');const m=h.match(/(?:^|[^0-9])(?:7FEL|7MEL|8\.1|8\.2|8\.4|5|7|4)(?![0-9.])/i);return m?m[0].replace(/^[^0-9]*/,''):''};
function hasExplicitOpenMatte(item:any):boolean{
 // A Kodi tag or video version is authoritative; filenames remain a fallback.
 if(item?.open_matte===1||item?.open_matte===true||item?.open_matte==='1')return true;
 const metadata=[item?.title,item?.original_title,item?.file_path,item?.edition,item?.version_name].filter(Boolean).join(' ');
 return /(?:^|[^a-z0-9])open[\s._-]*matte(?![a-z0-9])/i.test(metadata);
}
function detailQuality(resolution?:string|null){
 if(!resolution||resolution==='—')return '';
 return resolution.toLowerCase()==='1080p'?'FULL HD':qualityLabel(resolution);
}
const mediaQualityTags=(item:any)=>{
 const quality=detailType.value==='series'&&hasMixedResolution(item)?'MIXED':detailQuality(
  detailType.value==='series'?seriesResolutionValues(item)[0]:item.resolution);
 const tags:string[]=quality?[quality]:[];
 tags.push(...hdrTags(item));const path=decodeKodiPath(item?.file_path).toLowerCase();for(const [pattern,label] of [[/web[ ._-]?dl/,'WEB-DL'],[/bluray|blu-ray|bdremux|bdrip/,'Blu-ray'],[/web[ ._-]?rip/,'WEBRip']] as const){if(pattern.test(path))tags.push(label)}if(detailType.value==='movie'&&hasExplicitOpenMatte(item))tags.push('OPEN MATTE');const raw=String(item?.video_codec||'').split(/[,;/]/).map((x:string)=>x.trim()).filter(Boolean);for(const c of raw){const label=codecLabel(c);if(label)tags.push(label)}return [...new Set(tags)]};
// Series location is the common parent of all episode paths, not a single episode's directory.
const seriesLocation=(item:any)=>{
 const paths=(item?.episodes||[]).map((e:any)=>decodeKodiPath(e.file_path)).filter(Boolean) as string[];
 if(!paths.length)return '';
 const split=(s:string)=>s.replace(/\\/g,'/').split('/').slice(0,-1);
 const first=split(paths[0]);let common=first.length;
 for(const path of paths.slice(1)){const parts=split(path);let i=0;while(i<common&&i<parts.length&&first[i]===parts[i])i++;common=i;}
 // Remove a trailing Season N folder even for single-season shows.
 const result=first.slice(0,common);if(result.length&&/^(season|сезон|specials|спецматериалы)[ _-]*\d*$/i.test(result[result.length-1]))result.pop();
 return result.join('/');
};
const castMembers=computed(()=>{try{const cast=JSON.parse(selected.value?.cast_json||'[]');return Array.isArray(cast)?cast.filter(member=>member&&typeof member.name==='string'):[]}catch{return []}});
const movieDubbings=computed(()=>dubbings.value.filter(d=>d.media_type==='movie'));
const qualityLabel=(v:any)=>String(v||'').toLowerCase()==='4k'?'4K':String(v||'').toLowerCase()==='1080p'?'1080p':'LC';
const qualityClass=(v:any)=>qualityLabel(v)==='4K'?'quality-4k':qualityLabel(v)==='LC'?'quality-low':'quality-normal';
const seriesResolutionValues=(item:any)=>String(item?.resolution_summary||item?.resolution||'').split('/').map((v:string)=>v.trim()).filter(Boolean);
const hasMixedResolution=(item:any)=>seriesResolutionValues(item).length>1;
const resolutionChipLabel=(item:any)=>isSeries.value&&hasMixedResolution(item)?'MIXED':qualityLabel(item?.resolution);
const resolutionChipClass=(item:any)=>isSeries.value&&hasMixedResolution(item)?'quality-mixed':qualityClass(item?.resolution);
const detailResolutionLabel=(item:any)=>detailType.value==='series'?(seriesResolutionValues(item).join(' / ')||item?.resolution||'—'):(item?.resolution||'—');
function collectionResolutionChips(c:any){
 // Group by the displayed quality tier, not by the raw Kodi resolution value:
 // 720p, 480p and unknown must never produce duplicate LC chips.
 const counts:[string,number][]=[['4K',Number(c.count_4k||0)],['1080p',Number(c.count_1080p||0)],['LC',Number(c.low_quality_count||0)]];
 return counts.filter(([,n])=>n>0).map(([label,n])=>({label,text:n>1?`${label} +${n-1}`:label}));
}
const collectionHdr=(c:any)=>String(c.hdr_values||'').split(',').filter(Boolean).flatMap((h:string)=>hdrTags({hdr:h})).filter((h:string,i:number,a:string[])=>a.indexOf(h)===i);
const collectionHdrMain=(c:any)=>collectionHdr(c).filter((h:string)=>!h.startsWith('DV'));
const collectionHdrProfiles=(c:any)=>{const tags=collectionHdr(c).filter((h:string)=>h.startsWith('DV'));if(!tags.length)return [];const profiles=tags.filter((h:string)=>h!=='DV');return profiles.length>2?['DV +'+profiles.length]:profiles.length?profiles:['DV']};
function catalogViewKey(){
 const mode=section.value;
 if(['new','watching','anime','cartoons'].includes(mode))return mode;
 if(catalogMedia.value==='collection'||mode==='collections')return collectionSelected.value?'collection-detail':'collection';
 return catalogMedia.value==='series'||mode==='series'?'series':'movies';
}
function readWallSize(key:string):PosterSize|null{
 const size=localStorage.getItem(key);
 return size==='S'||size==='M'||size==='XL'?size:null;
}
function wallSizeStorageKey(section:string){
 return section==='collection-detail'?'klm_collection_detail_wall_size':'klm_wall_size_'+section;
}
function restoreCatalogPreferences(){
 const key=catalogViewKey();
 view.value=localStorage.getItem('klm_view_'+key)==='table'?'table':'wall';
 wallSize.value=readWallSize(wallSizeStorageKey(key))??(key==='collection-detail'?'M':legacyWallSize);
}
function setView(v:'table'|'wall'){view.value=v;localStorage.setItem('klm_view_'+catalogViewKey(),v)}
watch([section,catalogMedia,collectionSelected],restoreCatalogPreferences,{immediate:true});
function setWallSize(size:PosterSize){
 wallSize.value=size;
 localStorage.setItem(wallSizeStorageKey(catalogViewKey()),size);
}
function sectionFilters(sectionName=section.value){return ['new','watching','cartoons'].includes(sectionName)?[sectionName]:sectionName==='anime'?['animated']:[]}
function clearFilters(){active.value=sectionFilters();selectedYear.value='';seriesGenre.value='';movieGenre.value='';search()}
async function navigateDetail(direction:number){const a=detailItems.value;const i=a.findIndex((x:any)=>x.id===selected.value?.id);const next=i+direction;if(next<0||next>=a.length)return;try{if(!await (detailType.value==='series'?openShow(a[next],false):openMovie(a[next],false,!duplicatesActive.value)))return;const q=new URLSearchParams(location.search);q.set('id',String(a[next].id));if(choosingVersion.value)q.set('versions','1');else q.delete('versions');pushRoute('/catalog?'+q,true)}catch(e:any){error.value=e.message}}
const qualityFilters=[{id:'1080p',label:'1080p'},{id:'4k',label:'4K'},{id:'lc',label:'LC'}];
const hdrFilters=[{id:'sdr',label:'SDR'},{id:'hdr',label:'HDR'},{id:'hdr10',label:'HDR10'},{id:'hdr10plus',label:'HDR10+'},{id:'dolbyvision',label:'Dolby Vision'}];
const knownCodecFilters=[{id:'hevc',label:'HEVC'},{id:'h264',label:'H.264'},{id:'h265',label:'H.265'},{id:'vc1',label:'VC-1'},{id:'av1',label:'AV1'},{id:'vp9',label:'VP9'},{id:'mpeg2',label:'MPEG-2'},{id:'mpeg4',label:'MPEG-4'}];
const availableCodecs=ref<string[]>([]);
const codecFilters=ref<{id:string,label:string}[]>(knownCodecFilters);
const visibleCodecFilters=computed(()=>codecFilters.value.filter(c=>availableCodecs.value.includes(c.id)&&c.id!=='h265').map(c=>c.id==='hevc'?{...c,label:'HEVC'}:c));
async function loadAvailableCodecs(){try{
 const data=await api('/api/catalog/available-codecs');
 const items=isSeries.value?data.series_details:data.movies_details;
 codecFilters.value=Array.isArray(items)?items.map((item:any)=>({id:item.id,label:item.label})):knownCodecFilters;
 availableCodecs.value=Array.isArray(items)?items.map((item:any)=>item.id):((isSeries.value?data.series:data.movies)||[]);
}catch{codecFilters.value=knownCodecFilters;availableCodecs.value=[]}}
const seriesYears=ref<(number|string)[]>([]);const seriesGenreOptions=ref<string[]>([]);
const selectedYear=ref('');
const movieGenre=ref('');
const movieYears=ref<(number|string)[]>([]);
const movieGenres=ref<string[]>([]);
const seriesSort=ref('title');
const seriesGenre=ref('');
const seriesSeasonCount=(item:any)=>new Set((item?.episodes||[]).filter((e:any)=>Number(e.season_number)>0).map((e:any)=>Number(e.season_number))).size;
const seriesEpisodeCount=(item:any)=>(item?.episodes||[]).filter((e:any)=>Number(e.season_number)>0).length;

const active=ref<string[]>([]);
const definitions:any={number:'№',title:'Название',year:'Год',genres:'Жанр',resolution:'Разрешение',hdr:'HDR',video:'Кодек',rating:'Рейтинг',container:'Контейнер'};
const defaults=['number','title','year','genres','resolution','hdr','video','rating','container'];
function savedColumns(){try{const x=JSON.parse(localStorage.getItem('klm_columns_v0195')||localStorage.getItem('klm_columns_v017')||'null');return Array.isArray(x)&&defaults.every(k=>x.includes(k))?x:(Array.isArray(x)&&x.length===defaults.length-1?([...x,'container']):defaults)}catch{return defaults}}
const columns=ref<string[]>(savedColumns());
const catalogueTableWrap=ref<HTMLElement|null>(null);
const catalogueTableWidth=ref(0);
watch(catalogueTableWrap,(element,_,onCleanup)=>{
 if(!element)return;
 const measure=()=>{catalogueTableWidth.value=element.clientWidth};
 measure();
 const observer=new ResizeObserver(measure);
 observer.observe(element);
 onCleanup(()=>observer.disconnect());
},{flush:'post'});

const animeTable=computed(()=>isSeries.value&&section.value==='anime');
const catalogueMinWidths:Record<string,number>={
 number:38,title:145,year:79,genres:116,resolution:136,hdr:118,video:96,
 rating:110,container:115,seasons:94,episodes:74,dubbings:103
};
const catalogueHideOrder=['genres','container','dubbings','hdr','video','number','episodes','seasons','resolution','year','rating'];
const catalogueLayout=computed(()=>{
 // The saved container slot holds either the file container or the season/episode count.
 const keys=columns.value.filter(key=>Object.prototype.hasOwnProperty.call(catalogueMinWidths,key)&&
  !(animeTable.value&&(key==='container'||key==='hdr')));
 const base=[...keys,...(animeTable.value?['seasons','episodes']:[]),...(options.value.dubbings?['dubbings']:[])];
 const visible=new Set(base);
 let minimum=base.reduce((sum,key)=>sum+catalogueMinWidths[key]!,0);
 const width=catalogueTableWidth.value||minimum;
 for(const key of catalogueHideOrder){
  if(minimum<=width)break;
  if(visible.delete(key))minimum-=catalogueMinWidths[key]!;
 }
 return {visible,minimum,width};
});
const visibleCatalogColumns=computed(()=>columns.value.filter(key=>catalogueLayout.value.visible.has(key)));
const showSeasonColumn=computed(()=>catalogueLayout.value.visible.has('seasons'));
const showEpisodeColumn=computed(()=>catalogueLayout.value.visible.has('episodes'));
const showDubbingColumn=computed(()=>catalogueLayout.value.visible.has('dubbings'));
const catalogColumnWidths=computed(()=>{
 const {visible,minimum,width}=catalogueLayout.value;
 const extra=Math.max(0,width-minimum);
 const weight:Record<string,number>={title:5,genres:2,hdr:2,video:2,resolution:1};
 const sum=[...visible].reduce((total,key)=>total+(weight[key]??0),0);
 return Object.fromEntries([...visible].map(key=>[
  key, key==='title'?undefined:(catalogueMinWidths[key]!+extra*(weight[key]??0)/Math.max(1,sum))+'px'
 ]));
});
watch(catalogueLayout,({visible})=>{
 if(openTableFilter.value&&!visible.has(openTableFilter.value))openTableFilter.value=null;
 if(!visible.has('dubbings')&&expandedDubbing.value){
  expandedDubbingRequest++;
  expandedDubbing.value=null;
  closingDubbing.value=null;
  expandedDubbingLoading.value=false;
 }
});
async function api<T=any>(url:string,opts:RequestInit={}):Promise<T>{
 // The same server can serve browsers with different grouping preferences.
 if(!options.value.groupMovies&&/^\/api\/(movies|collections)(?:[/?]|$)/.test(url)){
  url+=(url.includes('?')?'&':'?')+'group_movies=false';
 }
 const response=await fetch(url,opts);
 if(response.ok)return response.json();
 const fallback=t('Ошибка запроса (HTTP {0})', response.status);
 if(response.headers.get('content-type')?.includes('application/json')){
  const body=await response.json().catch(()=>null);
  if(typeof body?.detail==='string'&&body.detail.trim())throw new Error(body.detail);
  if(Array.isArray(body?.detail))throw new Error(t('Проверьте данные запроса (HTTP {0})', response.status));
 }
 throw new Error(fallback);
}
function loadDashboard(force=false){
 if(dashboardRequest&&!force)return dashboardRequest;
 dashboardController?.abort();
 const controller=new AbortController();
 dashboardController=controller;
 dashboardLoading.value=true;
 dashboardError.value='';
 dashboardRequest=api('/api/dashboard?include_live=false',{signal:controller.signal})
  .then(data=>{
   if(controller.signal.aborted)return false;
   dashboard.value=data;
   return true;
  })
  .catch(cause=>{
   if(!controller.signal.aborted)dashboardError.value=cause instanceof Error?cause.message:String(cause);
   return false;
  })
  .finally(()=>{
   if(dashboardController!==controller)return;
   dashboardRequest=undefined;
   dashboardController=undefined;
   dashboardLoading.value=false;
  });
 return dashboardRequest;
}

function loadKodiStatus(force=false){
 if(kodiStatusRequest&&!force)return kodiStatusRequest;
 const generation=++kodiStatusGeneration;
 if(force)status.value=null;
 kodiStatusRequest=api<KodiStatus>('/api/system/status?include_library=true')
  .then(data=>{if(generation===kodiStatusGeneration)status.value=data;})
  .catch(()=>{if(generation===kodiStatusGeneration)status.value={connected:false,movie_count:null};})
  .finally(()=>{if(generation===kodiStatusGeneration)kodiStatusRequest=undefined;});
 return kodiStatusRequest;
}

function refreshVisibleKodiStatus(){
 if(section.value==='dashboard'&&!document.hidden)void loadKodiStatus();
}

async function loadLocalStatus(){
 const generation=++syncStatusGeneration;
 try{
  const data=await api<LocalSyncStatus>('/api/sync/status?include_overview=true');
  if(generation===syncStatusGeneration)syncState.value=data;
 }catch{/* Keep the latest successful status. The overview also provides the local count and last sync. */}
}
type TitleRefresh = {state:'idle'|'running'|'completed'|'error';checked:number;total:number};
async function refreshDashboardData(){
 if(dashboardLoading.value||dashboardRefreshFeedback.value==='running')return;
 if(dashboardRefreshTimer)clearTimeout(dashboardRefreshTimer);
 dashboardRefreshFeedback.value='running';
 error.value='';
 const dashboardRequest=loadDashboard();
 void loadLocalStatus();
 void loadKodiStatus();
 try{
  const url='/api/metadata/titles/refresh';
  let job=await api<TitleRefresh>(url,{method:'POST'});
  while(job.state==='running'){
   await new Promise(resolve=>window.setTimeout(resolve,1500));
   job=await api<TitleRefresh>(url);
  }
  const dashboardReady=await dashboardRequest;
  if(job.state==='error')throw new Error(t('Не удалось обновить альтернативные названия.'));
  dashboardRefreshFeedback.value=dashboardReady?'success':'error';
 }catch(cause){
  dashboardRefreshFeedback.value='error';
  error.value=cause instanceof Error?cause.message:String(cause);
 }finally{
  dashboardRefreshTimer=setTimeout(()=>{dashboardRefreshFeedback.value='idle'},2200);
 }
}
function effectiveSearchQuery(){const q=query.value.trim();return q.length>=3?q:''}
function collectionParams(){
 const params=new URLSearchParams();
 if(effectiveSearchQuery())params.set('q',effectiveSearchQuery());
 if(sortField.value!=='title')params.set('sort',sortField.value);
 if(sortDesc.value)params.set('desc','1');
 return params;
}
async function loadCollections(append=false){
 const gen=requestGeneration.value;
 return loadCatalog('collections',append,async()=>{
  const params=collectionParams();
  params.set('page',String(page.value));
  params.set('per_page','50');
  const d=await api<CatalogPage<Collection>>('/api/collections?'+params);
  if(gen!==requestGeneration.value)return false;
  collections.value=append?[...collections.value,...d.items]:d.items;
  collectionTotal.value=d.total;
  collectionPages.value=d.pages;
  return true;
 });
}
function collectionRoute(id?:number){
 const params=new URLSearchParams({media:'collection'});
 collectionParams().forEach((value,key)=>params.set(key,value));
 if(page.value>1)params.set('page',String(page.value));
 if(id!==undefined)params.set('id',String(id));
 return '/catalog?'+params;
}
async function openCollection(c:{id:number},fromList=true){
 const token=++detailRequest.value;
 error.value='';
 if(fromList){saveCatalogSnapshot();catalogueNavigationPending=true;}
 try{
  const search=collectionParams();
  const detail=await fetchDetail<CollectionDetail>(`/api/collections/${c.id}?${search}`,token);
  if(token!==detailRequest.value)return false;
  collectionSelected.value=detail;
  loadCollectionBackdrop(detail);
  selected.value=null;
  if(fromList)pushRoute(collectionRoute(c.id));
  await nextTick();
  if(token!==detailRequest.value)return false;
  window.scrollTo({top:0,behavior:'instant'});
  return true;
 }catch(e){
  if(token===detailRequest.value){catalogueNavigationPending=false;error.value=e instanceof Error?e.message:String(e);}
  return false;
 }
}
async function navigateCollection(id?:number|null){
 if(id!=null&&await openCollection({id},false))pushRoute(collectionRoute(id),true);
}
async function openCollectionMovie(m:any,choose=true){
 const origin=collectionSelected.value?.id;
 if(origin&&collectionSelected.value){
  collectionReturnCache.set(collectionRoute(origin),collectionSelected.value);
  history.replaceState({...history.state,klmCollectionScrollY:window.scrollY},'',location.href);
 }
 // Keep the collection screen rendered while movie details load.
 // Otherwise the generic catalogue briefly flashes during the API request.
 // A collection movie is ONE history transition, not a generic catalogue
 // detail transition followed by replaceState. Keep the collection entry intact.
 catalogueNavigationPending=true;
 try{
  if(!await openMovie(m,false,choose))return false;
  collectionSelected.value=null;
  const q=new URLSearchParams({media:'movies',id:String(m.id)});
  if(origin)q.set('from',String(origin));
  if(choosingVersion.value)q.set('versions','1');
  pushRoute('/catalog?'+q);
  return true;
 }finally{catalogueNavigationPending=false}
}
function backToCollections(){++detailRequest.value;if(goBackToPreviousCatalog())return;collectionBackdropRequest++;collectionBackdrop.value='';collectionBackdropReady.value=false;collectionSelected.value=null;selected.value=null;pushRoute(collectionRoute())}
async function loadShows(append=false,quiet=false){const gen=requestGeneration.value;return loadCatalog('shows',append,async()=>{const params=new URLSearchParams({q:effectiveSearchQuery(),page:String(page.value),per_page:'48',filters:active.value.join(','),year:selectedYear.value,sort:seriesSort.value,desc:sortDesc.value?'1':'0',genre:seriesGenre.value});const d=await api<MediaPage<MediaSummary>>(`/api/shows?${params}`);if(gen!==requestGeneration.value)return false;shows.value=append?[...shows.value,...d.items]:d.items;showTotal.value=d.total;showPages.value=d.pages;seriesYears.value=d.years||[];seriesGenreOptions.value=d.genres||[];if(!append)updateDuplicateScan(Boolean(d.duplicates_scanning));return true;},quiet)}
async function openShow(s:any,history=true){const token=++detailRequest.value;error.value='';try{if(history){saveCatalogSnapshot();catalogueNavigationPending=true;}const detail=await fetchDetail<MediaDetail>(`/api/shows/${s.id}`,token);if(token!==detailRequest.value)return false; activateDashboardDetail('series');detailType.value='series';selected.value=detail;relatedShows.value=[];dubbings.value=[];seasonDubbings.value=[];detailTab.value='description';seasonNum.value=selected.value.seasons?.some((s:any)=>s.number===1)?1:(selected.value.seasons?.find((s:any)=>s.number>0)?.number??0);dubbingEdit.value=false;seasonEdit.value=null;seasonDraft.value=[];if(history)pushRoute('/catalog?media=series'+(section.value==='anime'?'&smart=anime':'')+'&id='+s.id);await nextTick();if(token!==detailRequest.value)return false;window.scrollTo({top:0,behavior:'instant'});try{await loadDubbings()}catch(e){if(token===detailRequest.value)error.value=e instanceof Error?e.message:String(e)}if(token!==detailRequest.value)return false;try{const response=await api<Items<MediaSummary>>(`/api/shows/${s.id}/related`);if(token===detailRequest.value)relatedShows.value=response.items||[]}catch{if(token===detailRequest.value)relatedShows.value=[]}if(token!==detailRequest.value)return false;return true;}catch(e){if(token===detailRequest.value){catalogueNavigationPending=false;error.value=e instanceof Error?e.message:String(e);}return false;}}
async function loadMovies(append=false,quiet=false){const gen=requestGeneration.value;return loadCatalog('movies',append,async()=>{const d=await api<MediaPage<MediaSummary>>(`/api/movies?q=${encodeURIComponent(effectiveSearchQuery())}&page=${page.value}&per_page=48&filters=${encodeURIComponent(active.value.join(','))}&sort=${sortField.value}&desc=${sortDesc.value?'1':'0'}&year=${encodeURIComponent(selectedYear.value)}&genre=${encodeURIComponent(movieGenre.value)}`);if(gen!==requestGeneration.value)return false;movies.value=append?[...movies.value,...d.items]:d.items;total.value=d.total;pages.value=d.pages;movieYears.value=d.years||[];movieGenres.value=d.genres||[];if(!append)updateDuplicateScan(Boolean(d.duplicates_scanning));return true;},quiet)}
async function doSync(){
 if(syncing.value)return;
 if(syncFeedbackTimer)clearTimeout(syncFeedbackTimer);
 if(syncSettleTimer)clearTimeout(syncSettleTimer);
 syncButtonSettling.value=false;
 syncing.value=true;syncFeedback.value='running';syncProgressVisible.value=true;error.value='';
 try{
  await api('/api/sync',{method:'POST'});
  // Back navigation must not restore a pre-sync version count or old file IDs.
  catalogSnapshots.clear();
  collectionReturnCache.clear();
  const localStatus=loadLocalStatus();
  const localDashboard=loadDashboard(true);
  void loadKodiStatus();
  let catalogRequest:Promise<unknown>|undefined;
  if(isCatalogPage.value&&!selected.value&&!collectionSelected.value){
   if(!isCollections.value)void loadAvailableCodecs();
   catalogRequest=isCollections.value?loadCollections():isSeries.value?loadShows():loadMovies();
  }
  await Promise.all([localStatus,localDashboard,catalogRequest]);
  syncFeedback.value='success';
 }catch(e:any){error.value=e.message||t('Ошибка синхронизации');syncFeedback.value='error'}
 finally{
  syncing.value=false;
  syncFeedbackTimer=setTimeout(()=>{syncProgressVisible.value=false;syncButtonSettling.value=syncFeedback.value==='success';syncFeedback.value='idle';syncSettleTimer=setTimeout(()=>{syncButtonSettling.value=false},700)},4200);
 }
}
function search(){++detailRequest.value;highestLoadedPage=1;loadedStartPage=1;autoPageArmed=false;autoPageLastScrollY=window.scrollY;requestGeneration.value++;infiniteMode.value=false;expandedDubbing.value=null;page.value=1;syncCatalogUrl();if(isCollections.value)loadCollections();else if(isSeries.value)loadShows();else loadMovies()}
watch(query,(next,previous)=>{
 if(searchTimer){clearTimeout(searchTimer);searchTimer=null;}
 if(!routeReady.value||restoring)return;
 if(next.trim().length<3&&previous.trim().length<3)return;
 if(!next){
  if(!selected.value&&!collectionSelected.value)search();
  return;
 }
 searchTimer=setTimeout(()=>{if(!selected.value&&!collectionSelected.value)search()},320);
});
const groupedExpandedDubbings=computed(()=>{
 const groups=new Map<number,{name:string,dubbing_type:string}[]>();
 for(const d of expandedDubbingRows.value){
  const sn=Number(d.season??0);
  if(!groups.has(sn))groups.set(sn,[]);
  groups.get(sn)!.push({name:String(d.name),dubbing_type:String(d.type||'')});
 }
 return [...groups.entries()].sort((a,b)=>a[0]-b[0]).map(([season,names])=>({season,names}));
});
async function expandDubbing(m:any){const token=++expandedDubbingRequest;const key=(isSeries.value?'series:':'movie:')+m.id;if(expandedDubbing.value===key){closingDubbing.value=key;setTimeout(()=>{if(closingDubbing.value===key){expandedDubbing.value=null;closingDubbing.value=null}},340);return}closingDubbing.value=null;expandedDubbing.value=key;expandedDubbingRows.value=[];expandedDubbingLoading.value=true;try{if(isSeries.value){const d=await api(`/api/dubbings/shows/${m.id}/seasons`);if(token===expandedDubbingRequest&&expandedDubbing.value===key)expandedDubbingRows.value=(d.items||[]).map((x:any)=>({name:x.name,season:x.season_number,type:x.dubbing_type||''}))}else{const d=await api(`/api/dubbings/movie/${m.id}`);if(token===expandedDubbingRequest&&expandedDubbing.value===key)expandedDubbingRows.value=(d.items||[]).map((x:any)=>({name:x.name,season:null,type:x.dubbing_type||''}))}}catch(e:any){if(token===expandedDubbingRequest&&expandedDubbing.value===key)error.value=e.message}finally{if(token===expandedDubbingRequest)expandedDubbingLoading.value=false}}
async function loadNextPage(){
 if(duplicatesActive.value&&duplicatesScanning.value)return;
 if(loadingNext.value||selected.value||collectionSelected.value||!routeReady.value||!autoPageArmed)return;
 const max=isCollections.value?collectionPages.value:isSeries.value?showPages.value:pages.value;
 if(highestLoadedPage>=max)return;
 autoPageArmed=false; // require another deliberate downward scroll before another page
 loadingNext.value=true;
 const generation=requestGeneration.value;
 const previousPage=page.value;
 const previousInfiniteMode=infiniteMode.value;
 const nextPage=highestLoadedPage+1;
 page.value=nextPage;
 try{
  const loaded=await (isCollections.value?loadCollections(true):isSeries.value?loadShows(true):loadMovies(true));
  if(generation!==requestGeneration.value)return;
  if(!loaded){page.value=previousPage;infiniteMode.value=previousInfiniteMode;return;}
  infiniteMode.value=true;
  highestLoadedPage=nextPage;
  syncCatalogUrl(true);
 }finally{loadingNext.value=false}
}
function setAutoPageElement(el:any){
 const element=el instanceof HTMLElement?el:null;
 if(element===autoPageElement)return; // Vue calls function refs again on every patch
 autoPageObserver?.disconnect();autoPageElement=element;
 if(!element||typeof IntersectionObserver==='undefined')return;
 autoPageObserver=new IntersectionObserver(entries=>{
  if(autoPageArmed&&entries.some(e=>e.isIntersecting))void loadNextPage();
 },{rootMargin:'0px 0px 180px 0px'});
 autoPageObserver.observe(element);
}

function toggleChip(id:string){
 const exclusive=['4k','1080p','lc'];
  const hdrExclusive=['sdr','hdr','hdr10','hdr10plus','dolbyvision'];
 let a=active.value.filter(x=>!(exclusive.includes(id)&&exclusive.includes(x)&&x!==id)&&!(hdrExclusive.includes(id)&&hdrExclusive.includes(x)&&x!==id));
 a=a.includes(id)?a.filter(x=>x!==id):[...a,id];
 active.value=a;
 // Genre filters apply within the chosen media type, never switch movies to series automatically.
 if(id==='anime'&&a.includes('anime'))a=a.filter(x=>x!=='cartoons');
 if(id==='cartoons'&&a.includes('cartoons'))a=a.filter(x=>x!=='anime');
 active.value=a;
 search();
}
let sectionNavigationSequence=0;
function go(s:string,record=true){
 if(record){
  // User-initiated sidebar navigation starts a NEW page at its top.
  // Save the old catalogue position first; browser Back uses its snapshot.
  saveCatalogSnapshot();
  const sequence=++sectionNavigationSequence;
  ++scrollRestoreSequence; // cancel a pending snapshot scroll restoration
  restoreScrollPending=false;
  window.scrollTo({top:0,behavior:'instant'});
  // The previous page may be taller than the newly rendered page.
  // Repeat after Vue updates and layout, guarding against rapid navigation.
  void nextTick().then(()=>requestAnimationFrame(()=>{
   if(sequence===sectionNavigationSequence)window.scrollTo({top:0,behavior:'instant'});
  }));
 }
 catalogueNavigationPending=false;
 ++detailRequest.value;++requestGeneration.value;
 if(searchTimer){clearTimeout(searchTimer);searchTimer=null;}
 selectedYear.value='';seriesGenre.value='';movieGenre.value='';section.value=s;
 smartMedia.value=s==='anime'||s==='series'?'series':'movies';
 catalogMedia.value=s==='collections'?'collection':(['series','anime'].includes(s)?'series':'movies');
 restoreCatalogSort();
 if(s==='audio-scan'){selected.value=null;collectionSelected.value=null;if(record)showAudioFolder('');return}
 selected.value=null;collectionSelected.value=null;query.value='';page.value=1;
 active.value=sectionFilters(s);
 if(s==='dashboard'){
  if(routeReady.value)void loadLocalStatus();
  void loadDashboard();
  void loadKodiStatus();
  if(options.value.platform&&!runtimeInfo.value)void loadRuntimeInfo();
  if(record)pushRoute('/dashboard');
  return;
 }
 if(s==='changelog'){void loadHistory();if(record)pushRoute('/changelog');return}
 // Route restoration must never create another history entry or start an
 // unfiltered page-1 fetch before the URL parameters have been restored.
 if(record)search();
}
function showAllVersions(item:MediaSummary){
 if(history.state?.klmFromVersions){backToCatalog();return}
 void openMovie(item,true,true);
}
function editionLabel(item:MediaSummary){
 const name=item.version_name?.trim()||'';
 const custom=name&&!/^(?:стандартное издание|стандартная версия|standard (?:edition|version)|default(?: version)?)$/i.test(name);
 const path=editionFile(item).replace(/[._-]+/g,' ');
 const cuts:string[]=[];
 if(custom)cuts.push(name);
 if(hasExplicitOpenMatte(item)&&!/open[ ._-]*matte/i.test(name))cuts.push('Open Matte');
 if(/\bimax\b/i.test(path)&&!/imax/i.test(name))cuts.push('IMAX');
 if(/\b(?:ai )?upscal(?:e|ed)?\b/i.test(path)&&!/upscal/i.test(name))cuts.push('Upscale');
 // Use stream resolution first. A 1080p file can be a "4K Remastered" transfer.
 const resolution=item.resolution||path.match(/\b(?:2160p|1080p|720p)\b/i)?.[0];
 const quality=resolution?.toLowerCase()==='2160p'?'4K':resolution;
 const range=hdrTags(item)[0]||(/^sdr$/i.test(item.hdr?.trim()||'')?'SDR':'');
 return [...new Set([...cuts,quality,range].filter(Boolean))].join(' · ')||t('Версия Kodi');
}
const editionLabels=computed(()=>{
 const versions=selected.value?.versions||[];
 const labels=versions.map(editionLabel);
 // Only add technical details when the shorter labels still collide.
 for(const field of [
  (m:MovieVersion)=>mediaQualityTags(m).filter(tag=>['WEB-DL','Blu-ray','WEBRip'].includes(tag)).join(' / '),
  (m:MovieVersion)=>m.video_codec?codecLabel(m.video_codec):'',
  fileContainer,
  (m:MovieVersion)=>m.runtime?formatRuntime(m.runtime):'',
  (m:MovieVersion)=>t('Файл №{0}',m.kodi_file_id??m.id),
 ]){
  const before=labels.slice();
  versions.forEach((m,i)=>{
   const peers=versions.filter((_,j)=>before[j]===before[i]);
   if(peers.length<2)return;
   const value=field(m);
   if(value&&peers.some(peer=>field(peer)!==value))labels[i]+=' · '+value;
  });
 }
 return labels;
});
const singleKodiTitle=computed(()=>new Set(selected.value?.versions?.map(v=>v.version_of??v.id)).size===1);
function editionFile(item:MediaSummary){
 const path=decodeKodiPath(item.file_path);
 return path.split(/[\\/]/).filter(Boolean).pop() || t('Файл №{0}',item.kodi_file_id);
}
function editionHint(item:MediaSummary){
 return [editionLabel(item),decodeKodiPath(item.file_path)].filter(Boolean).join(' · ');
}
async function openMovie(m:{id:number},record=true,choose=!!selected.value||!duplicatesActive.value){
 const token=++detailRequest.value;
 error.value='';
 try{
  if(record){saveCatalogSnapshot();catalogueNavigationPending=true;}
  const detail=await fetchDetail<MediaDetail>(`/api/movies/${m.id}`,token);
  if(token!==detailRequest.value)return false;
  const showPicker=choose && (detail.versions?.length??0)>1;
  activateDashboardDetail('movies');
  detailType.value='movie';
  selected.value=detail;
  related.value=[];dubbings.value=[];seasonDubbings.value=[];
  detailTab.value=showPicker?'versions':'description';
  dubbingEdit.value=false;
  if(record){
   const q=new URLSearchParams({media:'movies',id:String(m.id)});
   if(['new','watching','cartoons'].includes(section.value))q.set('smart',section.value);
   if(showPicker)q.set('versions','1');
   else if(duplicatesActive.value&&!choose)q.set('filters',wallFilters.value.flags.join(','));
   pushRoute('/catalog?'+q);
  }
  await nextTick();
  if(token!==detailRequest.value)return false;
  window.scrollTo({top:0,behavior:'instant'});
  if(showPicker)return true;
  try{await loadDubbings()}catch(e){if(token===detailRequest.value)error.value=e instanceof Error?e.message:String(e)}
  if(token!==detailRequest.value)return false;
  try{
   const response=await api<Items<MediaSummary>>(`/api/movies/${m.id}/related`);
   if(token===detailRequest.value)related.value=response.items||[];
  }catch{if(token===detailRequest.value)related.value=[]}
  return token===detailRequest.value;
 }catch(e){
  if(token===detailRequest.value){catalogueNavigationPending=false;error.value=e instanceof Error?e.message:String(e);}
  return false;
 }
}
// Progressive reveal: the element remains visible if IntersectionObserver is unavailable.
// Native image loading="lazy" separately defers poster image requests.
// A single observer for all reveal elements prevents hundreds of independent observers.
let sharedRevealObserver:IntersectionObserver|null=null;
let castRevealObserver:IntersectionObserver|null=null;
let dashboardRevealObserver:IntersectionObserver|null=null;
let tableRevealObserver:IntersectionObserver|null=null;
function observeTableRow(el:HTMLElement){
 if(typeof IntersectionObserver==='undefined'||window.matchMedia('(prefers-reduced-motion: reduce)').matches)return;
 if(!tableRevealObserver){
  tableRevealObserver=new IntersectionObserver(entries=>{
   for(const entry of entries){
    const row=entry.target as HTMLElement;
    row.classList.toggle('table-reveal-visible',entry.isIntersecting);
   }
  },{threshold:0.01,rootMargin:'0px 0px -8px 0px'});
 }
 const rect=el.getBoundingClientRect();
 el.classList.add('table-reveal-ready');
 if(rect.top<window.innerHeight&&rect.bottom>0)el.classList.add('table-reveal-visible');
 tableRevealObserver.observe(el);
}
const vTableReveal={
 mounted(el:HTMLElement){observeTableRow(el)},
 unmounted(el:HTMLElement){tableRevealObserver?.unobserve(el)}
};

const dashboardObserver=()=>{
  if(!dashboardRevealObserver){
    dashboardRevealObserver=new IntersectionObserver(entries=>{
      for(const entry of entries){
        const el=entry.target as HTMLElement;
        // No unobserve: re-entering from above or below must replay the reveal.
        // Only hide when fully outside viewport, not when partially visible.
        if(entry.isIntersecting)el.classList.add('reveal-visible');
        else {
          // Above the viewport: slide down into view on upward scroll.
          // Below the viewport: rise into view on downward scroll.
          el.dataset.revealDirection=entry.boundingClientRect.bottom<=0?'up':'down';
          el.classList.remove('reveal-visible');
        }
      }
    },{threshold:0,rootMargin:'0px'});
  }
  return dashboardRevealObserver;
};

const actorRevealObserver=()=>{
  if(!castRevealObserver){
    castRevealObserver=new IntersectionObserver(entries=>{
      for(const entry of entries){
        if(entry.isIntersecting){
          const el=entry.target as HTMLElement;
          el.classList.add('reveal-visible');
          castRevealObserver?.unobserve(el);
        }
      }
    },{threshold:0.22,rootMargin:'0px 0px -80px 0px'});
  }
  return castRevealObserver;
};
const revealObserver=()=>{
  if(!sharedRevealObserver){
    sharedRevealObserver=new IntersectionObserver(entries=>{
      for(const entry of entries){
        if(entry.isIntersecting){
          const el=entry.target as HTMLElement;
          el.classList.add('reveal-visible');
          sharedRevealObserver?.unobserve(el);
        }
      }
    },{threshold:0.01,rootMargin:'0px 0px -24px 0px'});
  }
  return sharedRevealObserver;
};
const vReveal = {
  mounted(el:HTMLElement){
    if(typeof IntersectionObserver==='undefined'||window.matchMedia('(prefers-reduced-motion: reduce)').matches)return;
    // Stagger posters and dashboard cards without delaying content already visible.
    if(el.matches('.wall article, .cast-card, .dashboard .metric-card, .dashboard .dash-quicklook-card')){
      const siblings=Array.from(el.parentElement?.children||[]);
      const index=siblings.indexOf(el);
      const step=el.matches('.wall article')?55:95;
      el.style.setProperty('--reveal-delay',`${Math.max(0,index)%6*step}ms`);
    }
    // Initial viewport content must never be hidden while waiting for scroll.
    const rect=el.getBoundingClientRect();
    const inDashboard=!!el.closest('.dashboard');
    if(!inDashboard&&rect.bottom<0){el.classList.add('reveal-visible');return;}
    el.classList.add('reveal-ready');
    if(inDashboard&&rect.top<window.innerHeight&&rect.bottom>0)el.classList.add('reveal-visible');
    if(el.matches('.cast-card'))actorRevealObserver().observe(el);
    else if(el.closest('.dashboard'))dashboardObserver().observe(el);
    else revealObserver().observe(el);
  },
  unmounted(el:HTMLElement){sharedRevealObserver?.unobserve(el);castRevealObserver?.unobserve(el);dashboardRevealObserver?.unobserve(el)}
};
const pathTip=ref<{x:number,y:number}|null>(null);
function movePathTip(event:MouseEvent){
  const x=Math.min(window.innerWidth-12,Math.max(12,event.clientX));
  const y=Math.max(12,event.clientY-14);
  pathTip.value={x,y};
}
function focusPathTip(event:FocusEvent){
  // Mouse clicks also fire focus. Do not replace the cursor-anchored tooltip
  // coordinates with the centre of the path element on pointer focus.
  const target=event.currentTarget as HTMLElement;
  if(!target.matches(':focus-visible'))return;
  const rect=target.getBoundingClientRect();
  pathTip.value={x:Math.min(window.innerWidth-12,Math.max(12,rect.left+rect.width/2)),y:Math.max(12,rect.top-14)};
}
function hidePathTip(){pathTip.value=null;}
// Keep the scale fixed when a series is hidden so the remaining distributions stay comparable.
type RatingGroup = {key:string;label:string;count:number;rated:number;buckets:number[]};
const ratingColors:Record<string,string>={
 movies:'var(--diagram-accent)',
 series:'var(--chart-rating-series)',
 animation:'var(--chart-rating-animation)',
};
const ratingGroups=computed<RatingGroup[]>(()=>dashboard.value?.rating_comparison||[]);
const showAnimationRatings=computed(()=>smartEnabled(options.value,'anime')||smartEnabled(options.value,'cartoons'));
const ratingCharts=computed(()=>[
 {key:'movies',label:'Фильмы'},
 {key:'series',label:'Сериалы'},
 {key:'animation',label:'Мультфильмы / аниме'},
].filter(group=>group.key!=='animation'||showAnimationRatings.value).map(group=>({
 ...group,color:ratingColors[group.key],buckets:ratingGroups.value.find(item=>item.key===group.key)?.buckets??[],
})));
const libraryComposition=computed<ChartValue[]>(()=>ratingGroups.value.map(group=>({
 name:group.label,value:group.count,color:ratingColors[group.key],
})));
const hdrBars=computed<ChartValue[]>(()=>dashboard.value?.hdr||[]);
const hdrFocal=computed(()=>hdrBars.value.filter(item=>item.name.startsWith('Dolby Vision'))
 .sort((a,b)=>b.value-a.value)[0]?.name);
const codecChartFilters:Record<string,string>={
 'HEVC / H.265':'hevc','H.264':'h264','VC-1':'vc1',AV1:'av1',VP9:'vp9','MPEG-2':'mpeg2','MPEG-4':'mpeg4',
};
const openFormatOverflow=ref<string|null>(null);
const formatCharts=computed(()=>[
 {key:'audio_codecs',className:'chart-audio_codecs',title:'Аудиокодеки'},
 {key:'audio_channels',className:'chart-audio_channels',title:'Канальность аудио'},
 {key:'audio_languages',className:'chart-audio_languages',title:'Языки аудиодорожек'},
 {key:'codecs',className:'chart-video-codecs',title:'Видеокодеки'},
].map(group=>{
 const video=group.key==='codecs';
 const rows=(dashboard.value?.[group.key]||[]) as ChartValue[];
 const ranked=rankedChartValues(rows.map(item=>video
  ? {...item,filter:item.filter??codecChartFilters[item.name]??null}
  : {...item,label:audioFormatLabel(item.name)}));
 return {...group,video,top:ranked.slice(0,4),others:ranked.slice(4)};
}));
const genreBars=computed<ChartValue[]>(()=>((dashboard.value?.genres||[]) as ChartValue[])
 .map(item=>({...item,label:genreLabel(item.name)})));
const decadeBars=computed<ChartValue[]>(()=>((dashboard.value?.decades||[]) as ChartValue[])
 .map(item=>{
  const decade=/^(\d{3}0)-е$/.exec(item.name);
  const start=decade ? Number(decade[1]) : null;
  return {...item,label:decadeLabel(t(item.name)),filter:start===null ? null : `${start}-${start+9}`};
 })
 .sort((a,b)=>(parseInt(a.name,10)||Infinity)-(parseInt(b.name,10)||Infinity)));
const chartNumber=computed(()=>new Intl.NumberFormat(locale.value));
type DashboardMetric = {label:string; value:number|null|undefined; icon:Component};
const dashboardMetrics=computed<DashboardMetric[]>(()=>[
 {label:'Фильмы',value:overviewCounts.value?.cached_movies ?? localMovieCount.value ?? liveCounts.value?.movies,icon:Film},
 {label:'Сериалы',value:overviewCounts.value?.cached_shows ?? liveCounts.value?.shows,icon:LayoutGrid},
 {label:'Эпизоды',value:overviewCounts.value?.cached_episodes ?? liveCounts.value?.episodes,icon:Tv},
 {label:'Аудиодорожек',value:overviewCounts.value?.audio_tracks_total,icon:AudioLines},
 {label:'Просмотрено',value:overviewCounts.value?.watched,icon:Check},
 {label:'Не просмотрено',value:overviewCounts.value?.unwatched,icon:Clock3},
 {label:'В коллекциях',value:overviewCounts.value?.movies_in_collections,icon:Boxes},
 {label:'Вне коллекций',value:overviewCounts.value?.movies_without_collections,icon:PackageOpen},
]);
function dashboardToCatalog(group:string,label:string){
 const value=label.toLowerCase();let filter=['4k','1080p','lc','dolbyvision','hdr','hdr10','hdr10plus','hevc','h264','h265','vc1','av1'].includes(value)?value:'';
 if(group==='resolution'&&!filter)filter=value==='4k'?'4k':value==='1080p'?'1080p':value==='720p'||value.includes('другое')||value.includes('низкое')?'lc':'';
 if(group==='hdr')filter=value==='sdr'||value.startsWith('sdr /')?'sdr':(value.includes('dolby')||/^dv\b/.test(value))?'dolbyvision':value.includes('hdr10+')?'hdr10plus':value.includes('hdr10')?'hdr10':value==='hlg'?'hdr':value==='hdr'?'hdr':'';
 if(group==='codecs')filter=value;
 rememberDashboardScroll();
 go('movies',false);
 if(group==='genres')movieGenre.value=label;
 else if(filter)active.value=[filter];
 window.scrollTo({top:0,behavior:'instant'});
 search();
}
function openCalendarYear(year:number|string){
 rememberDashboardScroll();
 go('movies',false);
 selectedYear.value=String(year);
 sortField.value='year';
 sortDesc.value=true;
 window.scrollTo({top:0,behavior:'instant'});
 search();
}
const sortField=ref('title'),sortDesc=ref(false);
const catalogSortFields=['title','name','premiered','rating','year','resolution','dubbings','new'];
const collectionSortOptions=computed(()=>[
 {value:'title',label:t('По названию')},
 {value:'count',label:t('По числу фильмов')},
 {value:'added',label:t('По дате добавления')},
]);
function catalogSortKey(){
 if(isCollections.value)return 'klm_sort_collections';
 const key=catalogViewKey();
 return `klm_sort_${key}_${isSeries.value?'series':'movies'}`;
}
function setCatalogSort(field:string,descending:boolean){
 const allowed=isCollections.value?collectionSortOptions.value.some(option=>option.value===field):catalogSortFields.includes(field);
 if(field==='dubbings'&&!options.value.dubbings)descending=false;
 const normalized=allowed&&(field!=='dubbings'||options.value.dubbings)?field:'title';
 sortField.value=normalized;
 seriesSort.value=normalized;
 sortDesc.value=descending;
}
function restoreCatalogSort(params?:URLSearchParams){
 if(params?.has('sort')||params?.has('desc')){
  setCatalogSort(params.get('sort')||'title',params.get('desc')==='1');
  return;
 }
 const [field,descending]=(localStorage.getItem(catalogSortKey())||'title:0').split(':');
 setCatalogSort(field,descending==='1');
}
function saveCatalogSort(field:string,descending:boolean){
 setCatalogSort(field,descending);
 localStorage.setItem(catalogSortKey(),`${sortField.value}:${descending?'1':'0'}`);
}
const wallSort=computed(()=>{
 const field=isSeries.value?seriesSort.value:sortField.value;
 if(field==='year')return 'premiered';
 if(field==='title')return ['new','watching'].includes(section.value)&&!sortDesc.value?'':'name';
 return field;
});
const wallFilterGroups=computed(()=>[
 {label:'Разрешение',choices:qualityFilters},
 {label:'Динамический диапазон',choices:hdrFilters},
 {label:'Видеокодек',choices:visibleCodecFilters.value},
 {label:'Подборки',choices:catalogSelections.value},
]);
const wallFilters=computed(()=>({
 year:selectedYear.value,genre:isSeries.value?seriesGenre.value:movieGenre.value,
 flags:active.value.filter(id=>!sectionFilters().includes(id)),
}));
const yearFilterLabel=computed(()=>/^\d{4}-\d{4}$/.test(selectedYear.value)?t('Десятилетие'):t('Год'));
const yearFilterValue=computed(()=>selectedYear.value.replace('-', '–'));
const yearOptions=computed(()=>[
 {value:'',label:t('Все годы')},
 ...[...new Set([selectedYear.value,...(isSeries.value?seriesYears.value:movieYears.value).map(String)].filter(Boolean))]
  .sort((a,b)=>parseInt(b,10)-parseInt(a,10)).map(year=>({value:year,label:year.replace('-', '–')})),
]);
const wallGenreOptions=computed(()=>[
 {value:'',label:t('Все жанры')},
 ...[...new Set([wallFilters.value.genre,...(isSeries.value?seriesGenreOptions.value:movieGenres.value)].filter(Boolean))]
  .map(genre=>({value:genre,label:genreLabel(genre)})),
]);
function applyWallFilters(filters:{year:string;genre:string;flags:string[]}){
 selectedYear.value=filters.year;
 if(isSeries.value)seriesGenre.value=filters.genre;
 else movieGenre.value=filters.genre;
 active.value=[...sectionFilters(),...filters.flags];
 search();
}
function sortWall(field:string,descending:boolean){
 saveCatalogSort(field,descending);
 search();
}
const openTableFilter=ref<'year'|'genres'|null>(null);
function toggleTableFilter(k:'year'|'genres'){openTableFilter.value=openTableFilter.value===k?null:k}
function applyTableFilter(){openTableFilter.value=null;page.value=1;syncCatalogUrl();search()}
function resetTableFilter(k:'year'|'genres'){if(k==='year')selectedYear.value='';else if(isSeries.value)seriesGenre.value='';else movieGenre.value='';applyTableFilter()}
function sortTableYear(desc:boolean){saveCatalogSort('year',desc);openTableFilter.value=null;search()}
function sortTableBy(k:string){
 const current=sortField.value==='name'?'title':sortField.value;
 const smartTitle=k==='title'&&['new','watching'].includes(section.value);
 const descending=current===k&&!(smartTitle&&sortField.value==='title')?!sortDesc.value:k!=='title';
 saveCatalogSort(smartTitle?'name':k,descending);
 search();
}
// The backend sorts the entire filtered dataset before pagination. Never re-sort only the current page.
const sortedCatalogItems=computed(()=>isSeries.value?shows.value:movies.value);
const replacementQueueState=ref<ReplacementQueueState>({media:'all',group:null,page:1});
function openReplacement(item:ReplacementCandidate){
 rememberDashboardScroll();
 void (item.media_type==='series'?openShow(item):openMovie(item));
}
function activateDashboardDetail(media:'movies'|'series'){
 if(section.value!=='dashboard')return;
 section.value=media;
 catalogMedia.value=media;
 smartMedia.value=media;
 restoreCatalogSort();
 void (media==='series'?loadShows(false,true):loadMovies(false,true));
}

const showSdrTag=(item:any)=>!hasHdrValue(item);
const hasHdrValue=(item:any)=>{const v=String(item?.hdr||'').trim();return !!v&&!['—','-','none','null','undefined','sdr','unknown','неизвестно'].includes(v.toLowerCase())};
const hdrTags=(m:any)=>{const s=String(m.hdr||'').toLowerCase();const a=[];if(s.includes('dolby')||s.includes('dovi'))a.push('DV'+(dvProfile(m)?' '+dvProfile(m):''));if(s.includes('hdr10+')||s.includes('hdr10plus'))a.push('HDR10+');else if(s.includes('hdr10'))a.push('HDR10');else if(s.includes('hdr'))a.push('HDR');if(s.includes('hlg'))a.push('HLG');return a};
// Visual thresholds only; rating values come unchanged from Kodi.
function ratingTone(value:unknown):string{
 const n=Number(value);
 if(value===null||value===undefined||value===''||!Number.isFinite(n)||n<=0)return 'rating-unrated';
 if(n>=10)return 'rating-perfect';
 if(n>=9)return 'rating-outstanding';
 if(n>=8)return 'rating-excellent';
 if(n>=7)return 'rating-good';
 if(n>=6)return 'rating-average';
 if(n>=5)return 'rating-low';
 return 'rating-poor';
}
// Unified icons for all Kodi rating presentations.
function ratingIcon(value:unknown){
 const tone=ratingTone(value);
 if(tone==='rating-outstanding'||tone==='rating-perfect')return Gem;
 if(tone==='rating-excellent')return Crown;
 if(tone==='rating-good')return Star;
 if(tone==='rating-average')return ThumbsUp;
 if(tone==='rating-low')return Meh;
 return CircleMinus;
}
function ratingLabel(value:unknown):string{
 const n=Number(value);
 return value===null||value===undefined||value===''||!Number.isFinite(n)||n<=0?'—':n.toFixed(1);
}
const russianAgeScale=[0,6,12,16,18];
// Display equivalents for KLM's Russian interface. Kodi's original code stays available in the tooltip.
const russianAgeRatings:Record<string,number>={
 G:0,PG:6,'PG-13':16,R:18,'NC-17':18,
 'TV-G':0,'TV-Y':0,'TV-Y7':12,'TV-Y7-FV':12,'TV-PG':6,'TV-14':16,'TV-MA':18,
};
const heroAgeRating=computed(()=>{
 const code=(selected.value?.age_rating??'').normalize('NFKC').trim().toUpperCase()
  .replace(/^[A-Z]{2}\s*:\s*/, '')
  .replace(/^(?:MPAA:?\s*)?(?:RATED\s+)?/, '')
  .replace(/\s*[-–—]\s*/g,'-')
  .replace(/\s+FOR\s+.*$/, '');
 if(language.value==='en')return code;
 const numeric=/^(\d{1,2})\s*\+?$/.exec(code);
 const age=numeric
  ?russianAgeScale.find(threshold=>threshold>=Number(numeric[1]))??18
  :russianAgeRatings[code];
 return age===undefined?'':age+'+';
});
function value(m:any,k:string,i:number){if(k==='number')return (loadedStartPage-1)*48+i+1;if(k==='year')return m.year||'—';if(k==='genres')return m.genres||'—';if(k==='rating')return ratingLabel(m.rating);return m[k]||'—'}
function rememberDashboardScroll(){
 if(section.value==='dashboard')history.replaceState({...history.state,klmDashboardScrollY:window.scrollY},'',location.href);
}
function pushRoute(path:string,replace=false){
 if(location.pathname+location.search===path)return;
 if(replace)history.replaceState({...history.state},'',path);
 else {
  const detail=!!new URLSearchParams(path.split('?')[1]||'').get('id');
  const fromDashboard=location.pathname==='/'||location.pathname==='/dashboard';
  history.pushState({klmFromVersions:detail&&new URLSearchParams(location.search).has("versions"),klmDetailFromCatalog:detail,klmDetailFromDashboard:detail&&fromDashboard},'',path);
 }
}
function syncCatalogUrl(replace=false){
 if(section.value==='dashboard'){pushRoute('/dashboard');return}
 if(section.value==='changelog'){pushRoute('/changelog');return}
 const qs=new URLSearchParams();qs.set('media',isCollections.value?'collection':isSeries.value?'series':'movies');
 if(['new','watching','anime','cartoons'].includes(section.value))qs.set('smart',section.value);
 const defaults=sectionFilters();
 const extras=active.value.filter(x=>!defaults.includes(x));if(extras.length)qs.set('filters',extras.join(','));
 if(effectiveSearchQuery())qs.set('q',effectiveSearchQuery());if(page.value>1)qs.set('page',String(page.value));
 if(selectedYear.value)qs.set('year',selectedYear.value);
 if(isSeries.value&&seriesGenre.value)qs.set('genre',seriesGenre.value);if(!isSeries.value&&movieGenre.value)qs.set('genre',movieGenre.value);
 if(isSeries.value&&seriesSort.value!=='title')qs.set('sort',seriesSort.value);if(!isSeries.value&&sortField.value!=='title')qs.set('sort',sortField.value);if(sortDesc.value)qs.set('desc','1');
 pushRoute('/catalog?'+qs,replace);
}
function detailBackLabel(){return t(history.state?.klmFromVersions?'← К версиям':history.state?.klmDetailFromDashboard?'← На главную':'← Назад в каталог')}
function backToCatalog(){++detailRequest.value;if(goBackToPreviousCatalog())return;const params=new URLSearchParams(location.search);const origin=params.get('from');const smart=params.get('smart');selected.value=null;collectionSelected.value=null;
 if(origin&&/^\d+$/.test(origin)){section.value='collections';catalogMedia.value='collection';openCollection({id:Number(origin)});return}
 if(smart&&['new','watching','cartoons','anime'].includes(smart)){go(smart);return}
  if(detailType.value==='series'){section.value='catalog';catalogMedia.value='series'}
 else if(!isCollections.value){section.value='catalog';catalogMedia.value='movies'}
 syncCatalogUrl();search();
}
let restoring=false;
async function applyPreferences(next:Preferences){
 const old=options.value;
 const regroup=old.groupMovies!==next.options.groupMovies;
 const changeAudio=old.dubbings!==next.options.dubbings;
 const changeSmart=old.smart!==next.options.smart||smartKeys.some(key=>old[key]!==next.options[key]);
 localStorage.setItem(optionsKey,JSON.stringify(next.options));
 for(const key of ['dark','light'] as const)localStorage.setItem(badgePreferenceKeys[key],next.badges[key]);
 options.value=next.options;
 badgePreferences.value=next.badges;
 setLanguage(next.language);
 applyTheme(next.theme);
 settingsSection.value=null;
 if(section.value==='dashboard'&&options.value.platform&&!runtimeInfo.value)void loadRuntimeInfo();
 if(regroup||changeAudio||changeSmart){
  catalogSnapshots.clear();
  collectionReturnCache.clear();
 }
 if(changeAudio&&!options.value.dubbings){
  ++expandedDubbingRequest;
  expandedDubbing.value=null;
  dubbingEdit.value=false;
  seasonEdit.value=null;
  if(detailTab.value==='audio')detailTab.value='description';
 }
 const hiddenSmart=smartKeys.some(key=>section.value===key&&!smartEnabled(options.value,key));
 const hiddenAudio=section.value==='audio-scan'&&!audioScanEnabled.value;
 const hiddenSort=isCatalogPage.value&&sortField.value==='dubbings'&&!options.value.dubbings;
 if(hiddenAudio||hiddenSmart||hiddenSort||(regroup&&isCatalogPage.value&&!isSeries.value)){
  await restoreRoute();
 }else if(changeAudio&&options.value.dubbings&&selected.value&&!choosingVersion.value){
  try{await loadDubbings()}catch(e){error.value=String(e)}
 }
}
async function restoreRoute(){
 if(restoring)return;
 ++sectionNavigationSequence; // do not let an earlier menu navigation override history scroll restoration
 restoring=true;catalogueNavigationPending=false;
 try{
 const path=location.pathname.split('/').filter(Boolean),params=new URLSearchParams(location.search);
 const first=path[0]||'dashboard';
 const snapshotKey=history.state?.klmCatalogKey;
 const snapshot=snapshotKey?catalogSnapshots.get(snapshotKey):null;
 if(first==='catalog'&&!params.get('id')&&snapshot){
  await restoreCatalogSnapshot(snapshot);
  return;
 }
 if(first==='dashboard'||first===''){
  go('dashboard',false);
  const scrollY=history.state?.klmDashboardScrollY;
  await nextTick();
  window.scrollTo({top:typeof scrollY==='number'?scrollY:0,behavior:'instant'});
  return;
 }
 if(first==='audio-scan'&&!audioScanEnabled.value){
  pushRoute('/dashboard',true);
  go('dashboard',false);
  return;
 }
 if(first==='audio-scan'){
  const legacy=path[1]==='reports'||path[1]==='results';
  audioFolderId.value=legacy?'':path[1]||'';
  if(legacy)pushRoute('/audio-scan',true);
  go('audio-scan',false);return
 }
 if(first==='changelog'){go('changelog',false);return}
 let media=params.get('media')||'movies',smart=params.get('smart')||'';
 let id=params.get('id');
 // Old links remain usable but are immediately normalized to /catalog?media=...
 if(first==='shows'&&path[1]){media='series';id=path[1]}
 else if(first==='movies'){media=path[1]?'movies':(params.get('media')||'movies');id=path[1]||id}
 else if(first==='series'){media='series';id=path[1]||id}
 else if(first==='collections'){media='collection';id=path[1]||id}
 else if(['anime','cartoons','new','watching'].includes(first)){smart=first;media=first==='anime'?'series':'movies'}
 else if(first!=='catalog'){go('dashboard',false);return}
 if(!['movies','series','collection'].includes(media))media='movies';
 if(!['new','watching','anime','cartoons'].includes(smart))smart='';
 if(media==='collection'||!smartEnabled(options.value,smart))smart='';
 if(smart==='anime')media='series';if(smart==='cartoons')media='movies';
 go(smart||({movies:'movies',series:'series',collection:'collections'} as Record<string,string>)[media],false);
 catalogMedia.value=media as 'movies'|'series'|'collection';smartMedia.value=media==='series'?'series':'movies';
 const incoming=[...new Set((params.get('filters')||'').split(',')
  .map(value=>value==='versions'&&media==='movies'?'duplicates':value)
  .filter(value=>value&&value!=='versions'&&(value!=='duplicates'||canFilterDuplicates.value)))];
 const hdrKeys=['sdr','hdr','hdr10','hdr10plus','dolbyvision'];
 const chosen=incoming.find(value=>hdrKeys.includes(value));
 const restoredFilters=incoming.filter(value=>!hdrKeys.includes(value)||value===chosen);
 active.value=[...active.value,...restoredFilters];
 query.value=params.get('q')||'';infiniteMode.value=false;page.value=Math.max(1,Number(params.get('page'))||1);highestLoadedPage=page.value;loadedStartPage=page.value;selectedYear.value=params.get('year')||'';seriesGenre.value=media==='series'?(params.get('genre')||''):'';movieGenre.value=media==='movies'?(params.get('genre')||''):'';
 restoreCatalogSort(params);
 const canonical=new URLSearchParams();canonical.set('media',media);if(smart)canonical.set('smart',smart);
 if(restoredFilters.length)canonical.set('filters',restoredFilters.join(','));if(effectiveSearchQuery())canonical.set('q',effectiveSearchQuery());if(page.value>1)canonical.set('page',String(page.value));if(selectedYear.value)canonical.set('year',selectedYear.value);
 if(seriesGenre.value||movieGenre.value)canonical.set('genre',seriesGenre.value||movieGenre.value);if((media==='series'?seriesSort.value:sortField.value)!=='title')canonical.set('sort',media==='series'?seriesSort.value:sortField.value);if(sortDesc.value)canonical.set('desc','1');
 if(id&&/^\d+$/.test(id)){
  canonical.set('id',id);
  if(media==='movies'&&params.get('versions')==='1')canonical.set('versions','1');
  const from=params.get('from');
  if(media==='movies'&&from&&/^\d+$/.test(from))canonical.set('from',from);
 }
 pushRoute('/catalog?'+canonical,true);
 if(media==='collection'){
   if(id&&/^\d+$/.test(id)&&collectionReturnCache.has(collectionRoute(Number(id)))){
     collectionSelected.value=collectionReturnCache.get(collectionRoute(Number(id)))??null;
     selected.value=null;
     loadCollectionBackdrop(collectionSelected.value);
     await restoreCollectionPosition();
   }else{
     await loadCollections();
     if(id&&/^\d+$/.test(id)){
       await openCollection({id:Number(id)},false);
       await restoreCollectionPosition();
     }
   }
 }else if(media==='series'){
   await loadShows();if(id&&/^\d+$/.test(id))await openShow({id:Number(id)},false);
 }else{
   await loadMovies();if(id&&/^\d+$/.test(id))await openMovie({id:Number(id)},false,canonical.has('versions'));
 }
 }catch(e:any){error.value=e.message||String(e)}finally{restoring=false}
}
watch([section,isSeries],()=>{if(isCatalogPage.value&&!isCollections.value)void loadAvailableCodecs()});
onMounted(async()=>{
 window.addEventListener('scroll',hideControlTooltip,true);
 window.addEventListener('pointerdown',dismissControlTooltip,true);
 window.addEventListener('keydown',dismissControlTooltipOnEscape,true);
 systemTheme.addEventListener('change',updateTheme);
 history.scrollRestoration='manual';
 window.addEventListener('focus',refreshVisibleKodiStatus);
 kodiStatusTimer=setInterval(refreshVisibleKodiStatus,60000);
 const setupRequest=offerKodiSetup();
 window.addEventListener('scroll',armAutoPagination,{passive:true});
 void loadLocalStatus();
 try{await restoreRoute()}finally{routeReady.value=true}
 window.addEventListener('popstate',restoreRoute);
 await setupRequest;
 if(!settingsSection.value&&options.value.releaseNotes&&localStorage.getItem('klm_last_seen_release')!==portalVersion && await loadHistory()){
  activeReleaseVersion.value=portalVersion;
  releaseModal.value=true;
 }
});
onBeforeUnmount(()=>{clearInterval(kodiStatusTimer);window.removeEventListener('focus',refreshVisibleKodiStatus);window.removeEventListener('scroll',hideControlTooltip,true);window.removeEventListener('pointerdown',dismissControlTooltip,true);window.removeEventListener('keydown',dismissControlTooltipOnEscape,true);hideControlTooltip();systemTheme.removeEventListener('change',updateTheme);clearTimeout(duplicateTimer);clearTimeout(navigationProgressTimer);if(dashboardRefreshTimer)clearTimeout(dashboardRefreshTimer);dashboardController?.abort();window.removeEventListener('scroll',armAutoPagination);window.removeEventListener('popstate',restoreRoute);autoPageObserver?.disconnect();sharedRevealObserver?.disconnect();castRevealObserver?.disconnect();dashboardRevealObserver?.disconnect();tableRevealObserver?.disconnect();});
</script>
<template><div class="app"><div class="navigation-progress" :data-phase="navigationProgress" :aria-hidden="navigationProgress==='idle'" role="progressbar" :aria-label="t('Загрузка страницы')"></div><aside><a class="brand" href="/dashboard" @click.prevent="go('dashboard')" :aria-label="t('На главную — Kodi Library Manager')"><span class="brand-art"><img class="brand-logo" src="/klm-logo.png" alt=""><span class="brand-version">{{portalVersion}}</span></span><div class="brand-caption"><small class="brand-name-chip">Kodi Library Manager</small></div></a><nav :aria-label="t('Разделы медиатеки')">
 <a href="/dashboard" :aria-label="t('Главная')" :aria-current="(section==='dashboard')?'page':undefined" :class="{active:section==='dashboard'}" @click.prevent="go('dashboard')"><span class="nav-icon nav-dash"><House class="klm-icon" :size="18" aria-hidden="true" /></span><span>{{ t('Главная') }}</span></a>

 <a href="/catalog?media=movies" :aria-label="t('Фильмы')" :aria-current="(section==='movies'||section==='catalog'&&!isSeries)?'page':undefined" :class="{active:section==='movies'||section==='catalog'&&!isSeries}" @click.prevent="go('movies')"><span class="nav-icon nav-catalog"><Film class="klm-icon" :size="18" aria-hidden="true" /></span><span>{{ t('Фильмы') }}</span></a>
 <a href="/catalog?media=series" :aria-label="t('Сериалы')" :aria-current="(section==='series'||section==='catalog'&&isSeries)?'page':undefined" :class="{active:section==='series'||section==='catalog'&&isSeries}" @click.prevent="go('series')"><span class="nav-icon nav-series"><Tv class="klm-icon" :size="18" aria-hidden="true" /></span><span>{{ t('Сериалы') }}</span></a>
 <a href="/catalog?media=collection" :aria-label="t('Коллекции')" :aria-current="(section==='collections'||(section==='catalog'&&catalogMedia==='collection'))?'page':undefined" :class="{active:section==='collections'||(section==='catalog'&&catalogMedia==='collection')}" @click.prevent="go('collections')"><span class="nav-icon nav-collections"><Layers3 class="klm-icon" :size="18" aria-hidden="true" /></span><span>{{ t('Коллекции') }}</span></a>
 <span v-if="anySmart" class="nav-heading">{{ t('УМНЫЕ ФИЛЬТРЫ') }}</span>
 <a v-if="smartEnabled(options,'watching')" href="/catalog?media=movies&amp;smart=watching" :aria-label="t('Смотрим')" :aria-current="(section==='watching')?'page':undefined" :class="{active:section==='watching'}" @click.prevent="go('watching')"><span class="nav-icon nav-watching"><CirclePlay class="klm-icon" :size="18" aria-hidden="true" /></span><span>{{ t('Смотрим') }}</span></a>
 <a v-if="smartEnabled(options,'new')" href="/catalog?media=movies&amp;smart=new" :aria-label="t('Новинки')" :aria-current="(section==='new')?'page':undefined" :class="{active:section==='new'}" @click.prevent="go('new')"><span class="nav-icon nav-new"><Sparkles class="klm-icon" :size="18" aria-hidden="true" /></span><span>{{ t('Новинки') }}</span></a>
 <a v-if="smartEnabled(options,'anime')" href="/catalog?media=series&amp;smart=anime" :aria-label="t('Аниме')" :aria-current="(section==='anime')?'page':undefined" :class="{active:section==='anime'}" @click.prevent="go('anime')"><span class="nav-icon nav-anime"><Star class="klm-icon" :size="18" aria-hidden="true" /></span><span>{{ t('Аниме') }}</span></a>
 <a v-if="smartEnabled(options,'cartoons')" href="/catalog?media=movies&amp;smart=cartoons" :aria-label="t('Мультфильмы')" :aria-current="(section==='cartoons')?'page':undefined" :class="{active:section==='cartoons'}" @click.prevent="go('cartoons')"><span class="nav-icon nav-cartoons"><Palette class="klm-icon" :size="18" aria-hidden="true" /></span><span>{{ t('Мультфильмы') }}</span></a>
 </nav><div class="sidebar-footer">
 <button type="button" class="changelog-nav settings-trigger" aria-haspopup="dialog" :aria-label="t('Настройки')"
  v-control-tooltip="t('Настройки KLM')" @click="settingsSection='appearance'">
  <Settings2 class="klm-icon" :size="18" aria-hidden="true"/>
 </button>
 <a class="changelog-nav" v-control-tooltip="t('История версий KLM')" :aria-label="t('История изменений')" :aria-current="section==='changelog'?'page':undefined" :class="{active:section==='changelog'}" href="/changelog" @click.prevent="go('changelog')"><ScrollText class="klm-icon" :size="18" aria-hidden="true" /></a></div></aside><main :aria-busy="navigationLoading"><template v-if="routeReady"><header><div><h1 tabindex="-1">{{sectionTitle}}</h1><p>{{section==='new'?t('Добавлено в Kodi за последние 30 дней'):section==='watching'?t('Фильмы и сериалы с точкой продолжения просмотра'):section==='cartoons'?t('Мультфильмы из медиатеки Kodi'):section==='anime'?t('Анимационные сериалы из медиатеки Kodi'):section==='collections'?t('{0} коллекций · минимум два фильма в каждой', collectionTotal):section==='movies'||(section==='catalog'&&catalogMedia==='movies')?t('{0} фильмов в медиатеке Kodi', total):section==='series'||(section==='catalog'&&catalogMedia==='series')?t('{0} сериалов в медиатеке Kodi', showTotal):section==='audio-scan'?t('Извлечение названий аудиодорожек из файлов медиатеки'):section==='changelog'?t('Все изменения Kodi Library Manager — от новой версии к первой'):t('Локальная копия медиатеки Kodi')}}</p></div><div class="header-actions"><template v-if="section==='dashboard'">
 <button v-if="status&&!status.connected" type="button" class="pill kodi-connection kodi-connection-action"
   aria-haspopup="dialog" @click="kodiSetup=status.error==='kodi_not_configured';settingsSection='connection'">
  <Database :size="16" aria-hidden="true"/>
  {{t(status.error==='kodi_not_configured'?'Подключить Kodi':'Нет подключения')}}
  <Settings2 :size="16" aria-hidden="true"/>
 </button>
 <span v-else class="pill kodi-connection" :class="{good:status?.connected}" role="status">
  <Database class="klm-icon" :size="16" :stroke-width="1.9" aria-hidden="true"/>
  <span>{{status===null?t('Проверяем подключение…'):t('Kodi подключен')}}</span>
  <Check v-if="status?.connected" class="klm-icon kodi-connection-check" :size="17" :stroke-width="2.2" aria-hidden="true"/>
 </span>
</template><div v-if="options.languageSwitch" class="theme-switch language-switch" role="group" :aria-label="t('Язык интерфейса')">
  <button type="button" lang="ru" :class="{chosen:language==='ru'}" :aria-pressed="language==='ru'" aria-label="Русский" @click="setLanguage('ru')">RUS</button>
  <button type="button" lang="en" :class="{chosen:language==='en'}" :aria-pressed="language==='en'" aria-label="English" @click="setLanguage('en')">ENG</button>
</div><div v-if="options.themeSwitch" class="theme-switch" role="group" :aria-label="t('Тема интерфейса')"><button type="button" :class="{chosen:themeMode==='light'}" :aria-pressed="themeMode==='light'" :aria-label="t('Светлая тема')" @click="applyTheme('light')"><Sun class="klm-icon" :size="18" aria-hidden="true" /></button><button type="button" :class="{chosen:themeMode==='dark'}" :aria-pressed="themeMode==='dark'" :aria-label="t('Тёмная тема')" @click="applyTheme('dark')"><Moon class="klm-icon" :size="18" aria-hidden="true" /></button><button type="button" :class="{chosen:themeMode==='system'}" :aria-pressed="themeMode==='system'" :aria-label="t('Системная тема')" @click="applyTheme('system')"><Monitor class="klm-icon" :size="18" aria-hidden="true" /></button></div></div></header>
<AudioScan v-if="audioScanEnabled" :visible="section==='audio-scan'" :folder-id="audioFolderId" @navigate="showAudioFolder" @applied="refreshAfterAudioImport"/>
<template v-if="section!=='audio-scan'">
<p v-if="error&&section!=='dashboard'" class="error" role="alert">{{t(error)}}</p>
<section v-if="section==='dashboard'" class="dashboard" :aria-busy="dashboardLoading">
<section v-reveal class="summary">
 <div class="klm-summary-stat">
  <small>{{ t('Фильмов в Kodi') }}</small>
  <strong><Odometer v-if="kodiMovieCount!=null" :value="kodiMovieCount"/><template v-else>—</template></strong>
 </div>
 <div class="klm-summary-stat">
  <small>{{ t('В локальном каталоге') }}</small>
  <strong><Odometer v-if="localMovieCount!=null" :value="localMovieCount"/><template v-else>—</template></strong>
 </div>
 <div class="klm-summary-stat klm-summary-date"><small>{{ t('Последняя синхронизация') }}</small><strong class="date"><DateOdometer v-if="lastLocalSync" :value="lastLocalSync"/><template v-else>{{syncState||dashboard?t('Ещё не выполнялась'):'—'}}</template></strong></div>
 <div class="klm-sync-control" :class="['klm-sync-'+syncFeedback,{'klm-sync-settling':syncButtonSettling}]">
  <div class="klm-sync-info" aria-live="polite">
   <div v-if="syncProgressVisible" class="klm-sync-progress-wrap">
    <span class="klm-sync-caption" :class="{'klm-sync-caption-success':syncFeedback==='success'}">{{syncFeedback==='running'?t('Синхронизируем медиатеку…'):syncFeedback==='success'?t('Синхронизация прошла успешно'):syncFeedback==='error'?t('Не удалось обновить медиатеку'):''}}</span>
    <div class="klm-sync-progress" :class="{'klm-sync-progress-done':syncFeedback==='success','klm-sync-progress-error':syncFeedback==='error'}" role="progressbar" :aria-label="syncFeedback==='success'?t('Синхронизация завершена'):t('Синхронизация медиатеки')" :aria-valuenow="syncFeedback==='success'?100:undefined" aria-valuemin="0" aria-valuemax="100"><span></span></div>
    <span class="klm-sync-hint" :class="{'klm-sync-done':syncFeedback==='success'}">{{syncFeedback==='running'?t('Обновляем локальную копию медиатеки Kodi'):syncFeedback==='success'?'':(error?t(error):t('Попробуй повторить синхронизацию'))}}</span>
   </div>

  </div>
  <button class="primary klm-sync-button" :disabled="syncing||!status?.connected" @click="doSync" :aria-busy="syncing">
   <RefreshCw v-if="syncFeedback==='idle'" class="klm-icon" :size="17" aria-hidden="true"/>
   <span v-else-if="syncFeedback==='running'" class="klm-sync-spinner" aria-hidden="true"></span>
   <CheckCircle2 v-else-if="syncFeedback==='success'" class="klm-icon" :size="18" aria-hidden="true"/>
   <CircleAlert v-else class="klm-icon" :size="18" aria-hidden="true"/>
   <span>{{syncFeedback==='running'?t('Синхронизируем…'):syncFeedback==='success'?t('Готово'):syncFeedback==='error'?t('Повторить'):t('Синхронизировать')}}</span>
  </button>
 </div></section>

<p v-if="error" class="error" role="alert">{{t(error)}}</p>
<section v-if="options.platform" class="klm-platform-grid" :aria-label="t('Технологии и сервер Kodi Library Manager')">
  <article v-reveal class="klm-platform-card klm-platform-stack">
   <div class="klm-platform-icon"><Code2 :size="26" :stroke-width="1.8" aria-hidden="true" /></div>
   <div class="klm-platform-content"><div class="klm-platform-kicker">{{ t('ТЕХНОЛОГИИ') }}</div><h3>{{ t('На чём работает KLM') }}</h3>
    <div class="klm-platform-parts"><div><span>{{ t('Фронтенд') }}</span><strong>Vue 3 · TypeScript · Vite 7</strong><small>{{ t('Интерфейс и Nginx') }}</small></div><div><span>{{ t('Бэкенд') }}</span><strong>FastAPI · Python 3.13</strong><small>{{ t('MariaDB Kodi · локальная SQLite') }}</small></div></div>
   </div>
  </article>
  <article v-reveal class="klm-platform-card klm-platform-host">
   <div class="klm-platform-icon"><ServerCog :size="26" :stroke-width="1.8" aria-hidden="true" /></div>
   <div class="klm-platform-content"><div class="klm-platform-kicker">{{ t('ИНФРАСТРУКТУРА') }}</div><h3>{{ t('Сервер медиатеки') }}</h3>
    <div class="klm-platform-parts"><div><span>{{ t('Развёртывание') }}</span><strong>{{ t('Docker · NAS / сервер') }}</strong><small>{{runtimeInfo?.architecture||t('Архитектура определяется…')}} · Linux</small></div><div><span>{{ t('Аппаратная платформа') }}</span><strong>{{runtimeInfo?.cpu_model||t('Характеристики загружаются…')}}</strong><small>{{runtimeInfo?.logical_cpus?runtimeInfo.logical_cpus+t(' логических CPU'):t('CPU не определён')}} · {{runtimeInfo?.memory_gib?runtimeInfo.memory_gib+t(' ГБ RAM'):t('RAM не определена')}}{{runtimeInfo?.hardware_model?' · '+runtimeInfo.hardware_model:''}}</small></div></div>
   </div>
  </article>
 </section>
  <div v-reveal class="dash-heading">
   <div class="dashboard-overview-title">
    <h2>{{t('Обзор медиатеки')}}</h2>
    <p>{{t('Фильмы, сериалы, эпизоды, аудиодорожки и статус просмотра.')}}</p>
   </div>
   <div class="dashboard-toolbar">
  <button class="dashboard-action dashboard-refresh-button" type="button" aria-describedby="dashboard-refresh-hint"
    :class="{'dashboard-refresh-success':dashboardRefreshFeedback==='success','dashboard-refresh-error':dashboardRefreshFeedback==='error'}"
    @click="refreshDashboardData" :disabled="dashboardLoading||dashboardRefreshFeedback==='running'"
    :aria-busy="dashboardLoading||dashboardRefreshFeedback==='running'" aria-live="polite">
   <span v-if="dashboardRefreshFeedback==='running'" class="klm-sync-spinner" aria-hidden="true"></span>
   <CheckCircle2 v-else-if="dashboardRefreshFeedback==='success'" class="klm-icon" :size="17" aria-hidden="true"/>
   <RefreshCw v-else class="klm-icon" :size="17" aria-hidden="true"/>
   <span class="dashboard-refresh-caption">
    <span aria-hidden="true">{{t('Обновить данные')}}</span>
    <span>{{dashboardRefreshFeedback==='running'?t('Обновляем…'):dashboardRefreshFeedback==='success'?t('Готово'):dashboardRefreshFeedback==='error'?t('Повторить'):t('Обновить данные')}}</span>
   </span>
  </button>
  <button v-if="options.customBadges" class="dashboard-action" type="button" aria-haspopup="dialog" @click="settingsSection='badges'"><Tag class="klm-icon" :size="17" aria-hidden="true"/>{{t('Стиль бейджей')}}</button>
  <a v-if="audioScanEnabled" class="dashboard-action" href="/audio-scan" @click.prevent="go('audio-scan')"><Headphones class="klm-icon" :size="17" aria-hidden="true"/>{{t('Проверка озвучек')}}</a>
  <small id="dashboard-refresh-hint" class="dashboard-refresh-hint">{{t('Обновление пересчитывает показатели и загружает альтернативные названия.')}}</small>
 </div>
  </div>
  <p v-if="dashboardError" class="error" role="alert">{{t(dashboardError)}}</p>
  <div class="dash-metrics" role="list" :aria-label="t('Показатели медиатеки')">
   <div v-for="(card,i) in dashboardMetrics" :key="card.label" v-reveal role="listitem"
     class="metric-card" :class="'metric-accent-'+i">
    <div class="metric-card-top">
     <div class="metric-icon"><component :is="card.icon" class="klm-icon" :size="24" aria-hidden="true"/></div>
     <strong><Odometer v-if="card.value!=null" :value="card.value"/><template v-else>—</template></strong>
    </div>
    <small>{{t(card.label)}}</small>
   </div>
  </div>
  <p v-if="!dashboard&&dashboardLoading" class="dash-note" role="status">{{t('Загружаем данные медиатеки…')}}</p>
  <template v-if="dashboard">
  <ReplacementQueue v-if="options.replacements" v-reveal v-model="replacementQueueState" :candidates="dashboard?.replacement_candidates||[]" @open="openReplacement"/>
  <div id="quality-overview" class="dash-panels">
    <section v-reveal class="analytics-panel chart-fill-panel chart-resolution-panel">
      <div class="panel-heading"><h3>{{t('Разрешение видео')}}</h3><span>{{t('Количество фильмов')}}</span></div>
      <DashboardBars :items="dashboardResolutions" focal="4K" interactive @select="dashboardToCatalog('resolution',$event)"/>
      <p v-if="dashboardResolutions.length" class="chart-footnote">{{t('Низкое разрешение — обобщённая категория видео ниже Full HD (1080p) или с неустановленным разрешением. В каталоге такие записи обозначаются чипсом LC.')}}</p>
    </section>
    <section v-reveal class="analytics-panel">
      <div class="panel-heading">
        <h3>{{t('HDR и Dolby Vision')}}</h3>
        <span>DV: {{chartNumber.format(dashboard?.hdr_dv_total||0)}} {{t('· по видеофайлам')}}</span>
      </div>
      <DashboardShare :title="t('HDR и Dolby Vision')" :items="hdrBars" :focal="hdrFocal" interactive
        :empty-label="t('В локальном каталоге пока нет данных о форматах видео')" @select="dashboardToCatalog('hdr',$event)"/>
    </section>
  </div>

  <section class="rating-section" aria-labelledby="rating-distribution-title">
    <div v-reveal class="panel-heading rating-section-heading">
      <h3 id="rating-distribution-title">{{t('Распределение рейтингов')}}</h3>
      <span>{{t('Количество произведений')}}</span>
    </div>
    <div class="rating-panels" :class="{'rating-panels-pair':ratingCharts.length===2}">
      <section v-for="group in ratingCharts" :key="group.key" v-reveal class="analytics-panel rating-panel"
        :aria-labelledby="'rating-panel-'+group.key">
        <div class="panel-heading"><h4 :id="'rating-panel-'+group.key">{{t(group.label)}}</h4></div>
        <DashboardColumns :label="t(group.label)" :buckets="group.buckets" :color="group.color"/>
      </section>
    </div>
  </section>

  <div class="dashboard-chart-pair">
    <section v-reveal class="analytics-panel">
      <div class="panel-heading">
        <div><h3>{{t('Календарь выхода фильмов')}}</h3><p>{{t('Количество фильмов по годам выпуска · по данным Kodi')}}</p></div>
      </div>
      <DashboardYearMap :items="dashboard?.release_years||[]" @select="openCalendarYear"/>
    </section>
    <section v-reveal class="analytics-panel">
      <div class="panel-heading"><h3>{{t('Состав медиатеки')}}</h3></div>
      <DashboardShare :title="t('Состав медиатеки')" :items="libraryComposition" ring :total-label="t('произведений')">
        <p class="chart-footnote">{{t('Анимация выделяется по жанрам Kodi и не дублируется в фильмах и сериалах.')}}</p>
      </DashboardShare>
    </section>
  </div>

  <p v-if="!dashboard?.has_cached_data" class="dash-note">{{t('Для графиков по разрешению, кодекам и жанрам сначала нажми «Синхронизировать».')}}</p>
  <div class="dash-panels">
    <section v-for="group in formatCharts" :key="group.key" v-reveal class="analytics-panel" :class="group.className">
      <div class="panel-heading"><h3>{{t(group.title)}}</h3><span>{{t(group.video?'Количество фильмов':'По данным Kodi')}}</span></div>
      <DashboardBars :items="group.top" :interactive="group.video" detail-tooltip
        @select="(_name,filter)=>filter && dashboardToCatalog('codecs',filter)"/>
      <ChartOverflowPopover v-model="openFormatOverflow" :chart-key="group.key" :title="t(group.title)"
        :items="group.others" @select="dashboardToCatalog('codecs',$event)"/>
    </section>
    <section v-reveal class="analytics-panel chart-genre-panel">
      <div class="panel-heading"><h3>{{t('Топ-10 жанров')}}</h3><span>{{t('Количество фильмов')}}</span></div>
      <DashboardBars :items="genreBars" interactive @select="dashboardToCatalog('genres',$event)"/>
    </section>
    <section v-reveal class="analytics-panel chart-decade-panel chart-fill-panel">
      <div class="panel-heading"><h3>{{t('Годы выпуска')}}</h3><span>{{t('По десятилетиям')}}</span></div>
      <DashboardBars :items="decadeBars" chronological interactive @select="(_name,period)=>period && openCalendarYear(period)"/>
    </section>
    <section v-if="options.dubbings" v-reveal class="analytics-panel chart-top-dubbings chart-top-series">
      <div class="panel-heading"><h3>{{t('Топ-10 озвучек сериалов')}}</h3><span>{{t('Количество сериалов')}}</span></div>
      <DashboardBars :items="dashboard?.top_dubbings?.series||[]"/>
    </section>
    <section v-if="options.dubbings" v-reveal class="analytics-panel chart-top-dubbings chart-top-movies">
      <div class="panel-heading"><h3>{{t('Топ-10 озвучек фильмов')}}</h3><span>{{t('Количество фильмов')}}</span></div>
      <DashboardBars :items="dashboard?.top_dubbings?.movies||[]"/>
    </section>
  </div>
  </template>
</section><section v-else-if="section==='changelog'" class="changelog-page" :aria-label="t('Хронология изменений')"><div v-if="!historyModule" role="status">
 <button v-if="historyError" type="button" class="dashboard-action" @click="loadHistory">{{t('Повторить')}}</button>
 <span v-else>{{t('Загрузка страницы')}}</span>
</div><template v-else><div class="changelog-intro"><span class="changelog-kicker">KODI LIBRARY MANAGER</span><h2>{{ t('История обновлений') }}</h2><p>{{ t('Новые возможности, улучшения и исправления. Самая свежая версия — наверху.') }}</p><span class="changelog-total">{{releaseHistory.length}} {{ t('выпусков ·') }} {{portalVersion}} {{ t('актуальная') }}</span></div><div class="changelog-timeline"><article v-reveal v-for="(release,i) in visibleReleaseEntries" :key="release.version" class="changelog-entry" :class="{'changelog-current':i===0}"><div class="changelog-node" aria-hidden="true"></div><div class="changelog-card"><div class="changelog-card-head"><button type="button" class="changelog-version changelog-version-action" :aria-label="t('Открыть изменения версии ')+release.version" @click="openReleaseVersion(release.version)">{{release.version}}</button><span v-if="i===0" class="changelog-latest">{{ t('Актуальная версия') }}</span></div><div class="changelog-section-title"><span class="changelog-square" aria-hidden="true"></span><h3>{{t(release.title)}}</h3></div><div class="changelog-changes"><div v-for="(item,j) in release.changes.slice(0,releasePreviewLimit)" :key="j" class="changelog-change"><span class="change-type" :class="'change-'+releaseKind(item.kind)">{{t(releaseTypes[releaseKind(item.kind)])}}</span><span>{{t(item.text)}}</span></div></div><div v-if="release.changes.length>releasePreviewLimit" class="changelog-details"><button type="button" class="changelog-details-toggle" :aria-expanded="expandedReleaseNotes.includes(release.version)" :aria-controls="'release-notes-'+release.version" @click="toggleReleaseNotes(release.version)"><span>{{expandedReleaseNotes.includes(release.version)?t('Показать меньше'):t('Показать ещё (')+(release.changes.length-releasePreviewLimit)+')'}}</span><ChevronDown class="klm-icon" :size="17" :class="{'is-open':expandedReleaseNotes.includes(release.version)}" aria-hidden="true"/></button><div v-show="expandedReleaseNotes.includes(release.version)" :id="'release-notes-'+release.version" class="changelog-changes changelog-details-body"><div v-for="(item,j) in release.changes.slice(releasePreviewLimit)" :key="j" class="changelog-change"><span class="change-type" :class="'change-'+releaseKind(item.kind)">{{t(releaseTypes[releaseKind(item.kind)])}}</span><span>{{t(item.text)}}</span></div></div></div></div></article></div><div v-if="releaseHistory.length>10" class="changelog-more-actions"><button type="button" class="changelog-show-all" :aria-expanded="showAllReleaseHistory" @click="showAllReleaseHistory=!showAllReleaseHistory">{{showAllReleaseHistory?t('Свернуть историю'):t('Показать все')}} <span v-if="!showAllReleaseHistory">({{releaseHistory.length-10}})</span><ChevronDown class="klm-icon" :size="16" :class="{'is-open':showAllReleaseHistory}" aria-hidden="true" /></button></div></template></section><section v-else-if="isCollections && !selected" v-reveal class="collection-detail-page"><div v-if="collectionSelected" class="detail-actions collection-back-actions"><button type="button" class="dashboard-action" @click="backToCollections">{{ t('← Все коллекции') }}</button>
 <div class="detail-navigation">
  <button type="button" class="dashboard-action" :disabled="collectionSelected.previous_id==null" @click="navigateCollection(collectionSelected.previous_id)">{{ t('← Предыдущая') }}</button>
  <button type="button" class="dashboard-action" :disabled="collectionSelected.next_id==null" @click="navigateCollection(collectionSelected.next_id)">{{ t('Следующая →') }}</button>
 </div>
</div><div class="catalog collections-section" :class="{'collection-open':!!collectionSelected}">
 <template v-if="!collectionSelected">
  <div class="toolbar"><CatalogSearch v-model="query" :placeholder="t('Поиск по названиям коллекций (от 3 символов)…')" :label="t('Поиск по названиям коллекций')"/><div v-if="view==='wall'" class="toolbar-sizes" role="group" :aria-label="t('Размер постеров коллекций')"><div class="size-switch"><button v-for="size in (['S','M','XL'] as const)" :key="size" :aria-label="t('Размер постеров: ')+size" :class="{chosen:wallSize===size}" :aria-pressed="wallSize===size" @click="setWallSize(size)"><Grid3X3 v-if="size==='S'" class="klm-icon" :size="17" aria-hidden="true" /><Grid2X2 v-else-if="size==='M'" class="klm-icon" :size="18" aria-hidden="true" /><Square v-else class="klm-icon" :size="19" aria-hidden="true" /></button></div></div><CatalogViewSwitch :view="view" :label="t('Режим просмотра коллекций')" @select="setView"/></div>

  <CatalogSort class="collection-sort" :sort="sortField" :desc="sortDesc" :options="collectionSortOptions" @sort="sortWall"/>
  <div v-if="view==='table'" class="table-wrap catalog-table-reveal"><table class="catalog-table collections-table"><colgroup><col class="collection-number-col"/><col/><col class="collection-count-col"/><col class="collection-tech-col"/></colgroup><thead><tr><th>№</th><th>{{ t('Название коллекции') }}</th><th>{{ t('Фильмов') }}</th><th>{{ t('Видео / HDR') }}</th></tr></thead><tbody><tr v-table-reveal v-for="(c,i) in collections" :key="c.id" :data-klm-page="itemPage(i)" @click="openCollection(c)"><td>{{(loadedStartPage-1)*50+i+1}}</td><td class="name"><TitlePopover :title="c.title||t('Без названия')"/></td><td>{{c.movie_count}}<span v-if="Number(c.expected_count)>c.movie_count" class="collection-missing-count"> / {{c.expected_count}}</span></td><td><div class="collection-quality"><span v-for="chip in collectionResolutionChips(c)" :key="chip.label" class="quality-chip" :class="qualityClass(chip.label)">{{chip.text}}</span><span v-for="h in collectionHdr(c)" :key="h" class="tech hdr">{{h}}</span><span v-if="!collectionHdr(c).length" class="tech sdr">SDR</span></div></td></tr></tbody></table></div>
  <div v-else class="wall collection-wall" :class="'wall-'+wallSize.toLowerCase()"><article v-reveal v-for="(c,i) in collections" :key="c.id" :data-klm-page="itemPage(i)" @click="openCollection(c)" role="link" tabindex="0" @keydown.enter.self="openCollection(c)"><div class="poster"><PosterImage :src="artworkUrl('collection',c.id,'poster',c.poster)" :alt="c.title||''"/><div class="poster-badges collection-poster-badges"><div v-if="collectionResolutionChips(c).length" class="collection-badge-row"><span v-for="chip in collectionResolutionChips(c)" :key="chip.label" class="resolution-tag" :class="chip.label==='4K'?'quality-4k':qualityClass(chip.label)">{{chip.text}}</span></div><div v-if="!collectionHdr(c).length" class="collection-badge-row"><span class="hdr-tag hdr-tag-sdr">SDR</span></div><div v-if="collectionHdrMain(c).length" class="collection-badge-row"><span v-for="h in collectionHdrMain(c)" :key="h" class="hdr-tag">{{h}}</span></div><div v-if="collectionHdrProfiles(c).length" class="collection-badge-row"><span v-for="h in collectionHdrProfiles(c)" :key="h" class="hdr-tag">{{h}}</span></div></div></div><WallTitle :title="c.title||t('Без названия')"/><small>{{c.movie_count}} {{movieCountWord(c.movie_count)}}<span v-if="Number(c.expected_count)>c.movie_count" class="collection-missing-count"> {{ t('· нет') }} {{Number(c.expected_count)-c.movie_count}} {{ t('из') }} {{c.expected_count}}</span></small></article></div>

  <div v-if="!collections.length&&!error&&!catalogLoading" class="no-results" role="status"><h3>{{effectiveSearchQuery()?t('Коллекции не найдены'):t('Коллекций пока нет')}}</h3><p>{{effectiveSearchQuery()?t('Попробуй другой запрос.'):t('Коллекции из двух и более фильмов появляются после синхронизации с Kodi.')}}</p></div>
  <div v-if="!selected&&!collectionSelected" :ref="setAutoPageElement" class="catalog-auto-sentinel" aria-hidden="true"></div><div class="pagination pagination-count-only"><span>{{collectionTotal}} {{ t('коллекций') }}</span></div>
 </template>
 <template v-else>
  <div class="collection-hero"><div class="collection-hero-backdrop" :class="{'is-visible':collectionBackdropReady}" :style="collectionBackdrop?{'--collection-backdrop':'url('+JSON.stringify(collectionBackdrop)+')'}:{}" aria-hidden="true"></div><span class="collection-hero-poster poster-frame"><PosterImage :src="artworkUrl('collection',collectionSelected.id,'poster',collectionSelected.poster)" :alt="collectionSelected.title||''" eager/></span><div><span class="detail-kind">{{ t('КОЛЛЕКЦИЯ KODI') }}</span><h2>{{collectionSelected.title}}</h2><p>{{collectionSelected.overview||t('Фильмы, объединённые в медиатеке Kodi')}}</p><strong>{{collectionSelected.movie_count}} {{movieCountWord(collectionSelected.movie_count)}} {{ t('в Kodi') }}</strong></div></div>
  <div class="collection-detail-toolbar toolbar"><div class="collection-detail-count">{{ t('В коллекции:') }} {{collectionSelected.movies.length}} {{ t('из') }} {{collectionSelected.movies.length}} <span class="collection-count-source">{{ t('по данным Kodi') }}</span></div><div v-if="view==='wall'" class="toolbar-sizes collection-detail-sizes" role="group" :aria-label="t('Размер постеров внутри коллекции')"><div class="size-switch"><button v-for="size in (['S','M','XL'] as const)" :key="size" :aria-label="t('Размер постеров внутри коллекции: ')+size" :class="{chosen:wallSize===size}" :aria-pressed="wallSize===size" @click="setWallSize(size)"><Grid3X3 v-if="size==='S'" class="klm-icon" :size="17" aria-hidden="true" /><Grid2X2 v-else-if="size==='M'" class="klm-icon" :size="18" aria-hidden="true" /><Square v-else class="klm-icon" :size="19" aria-hidden="true" /></button></div></div><CatalogViewSwitch :view="view" :label="t('Вид фильмов коллекции')" @select="setView"/></div>
  <div v-if="view==='table'" class="table-wrap catalog-table-reveal collection-movies-table-wrap"><table class="catalog-table collection-movies-table"><colgroup><col style="width:5%"/><col/><col style="width:6%"/><col style="width:13%"/><col style="width:13%"/><col style="width:13%"/><col style="width:10%"/><col style="width:9%"/><col v-if="options.dubbings" style="width:9%"/></colgroup><thead><tr><th>№</th><th>{{ t('Название') }}</th><th>{{ t('Год') }}</th><th>{{ t('Разрешение') }}</th><th>HDR</th><th>{{ t('Видеокодек') }}</th><th>{{ t('Контейнер') }}</th><th>{{ t('Рейтинг') }}</th><th v-if="options.dubbings">{{t('Озвучки')}}</th></tr></thead><tbody><template v-for="(m,i) in collectionSelected.movies" :key="m.id"><tr v-table-reveal @click="openCollectionMovie(m)"><td>{{i+1}}</td><td class="name"><TitlePopover :title="m.title||t('Без названия')"/></td><td>{{m.year||'—'}}</td><td><span v-if="m.resolution" class="quality-chip" :class="qualityClass(m.resolution)">{{qualityLabel(m.resolution)}}</span><span v-else>—</span></td><td><div class="table-badge-group"><span v-for="tag in hdrTags(m)" :key="tag" class="tech hdr">{{tag}}</span><span v-if="!hdrTags(m).length" class="tech sdr">SDR</span></div></td><td><div class="table-badge-group"><span v-for="tag in codecTags(m)" :key="tag" class="tech">{{tag}}</span><span v-if="!codecTags(m).length">—</span></div></td><td><span v-if="fileContainer(m)" class="tech">{{fileContainer(m)}}</span><span v-else>—</span></td><td><span class="klm-rating" :class="ratingTone(m.rating)"><component v-if="ratingLabel(m.rating)!=='—'" :is="ratingIcon(m.rating)" class="klm-rating-icon" :size="15" aria-hidden="true" />{{ratingLabel(m.rating)}}</span></td>
   <td v-if="options.dubbings"><button class="tech dubbing-expand-trigger dubbing-wall-style" type="button" :aria-label="t('Озвучек: ')+(m.dubbing_count??0)"
     :aria-expanded="expandedDubbing==='movie:'+m.id" @click.stop="expandDubbing(m)">
    <AudioLines class="klm-icon" :size="14" aria-hidden="true"/> {{tableDubbingCount(m.dubbing_count)}}
    <ChevronDown :size="13" aria-hidden="true"/>
   </button></td></tr>
   <tr v-if="expandedDubbing==='movie:'+m.id" class="inline-dubbing-row" :class="{'is-closing':closingDubbing==='movie:'+m.id}" @click.stop>
    <td colspan="9"><div class="inline-dubbing-content">
     <p v-if="expandedDubbingLoading" class="muted" role="status">{{t('Загрузка озвучек…')}}</p>
     <div v-else-if="!expandedDubbingRows.length" class="dubbing-empty">
      <div class="dubbing-empty-icon" aria-hidden="true">♫</div>
      <strong>{{t('Озвучки пока не добавлены')}}</strong>
      <button class="primary" type="button" @click.stop="openDubbingEditorFromTable(m)">{{t('＋ Добавить озвучки')}}</button>
     </div>
     <table v-else class="dubbing-table inline-dubbing-table">
      <thead><tr><th scope="col">{{t('Озвучки')}}</th></tr></thead>
      <tbody><tr><td><SeasonDubbingChips :names="expandedDubbingRows" show-all/></td></tr></tbody>
     </table>
    </div></td>
   </tr></template></tbody></table></div>
  <div v-else class="wall collection-movies-wall" :class="'wall-'+wallSize.toLowerCase()"><article v-reveal v-for="m in collectionSelected.movies" :key="m.id" @click="openCollectionMovie(m)" role="link" tabindex="0" @keydown.enter.self="openCollectionMovie(m)"><div class="poster"><PosterImage :src="artworkUrl('movie',m.id,'poster',m.poster)" :alt="m.title||''"/><MovieVersionBadge v-if="(m.version_count??0)>1" :count="m.version_count!" :file="duplicatesActive?editionHint(m):undefined"/><div class="poster-badges"><span v-if="m.resolution" class="resolution-tag" :class="m.resolution==='4K'?'quality-4k':qualityClass(m.resolution)">{{qualityLabel(m.resolution)}}</span><span v-if="showSdrTag(m)" class="hdr-tag hdr-tag-sdr">SDR</span><span v-for="h in hdrTags(m)" :key="h" class="hdr-tag">{{h}}</span></div><span v-if="m.rating" class="poster-rating klm-rating" :class="ratingTone(m.rating)"><component :is="ratingIcon(m.rating)" class="klm-rating-icon" :size="15" aria-hidden="true" />{{ratingLabel(m.rating)}}</span><PosterDubbingBadge v-if="options.dubbings" :count="m.dubbing_count"/></div><WallTitle :title="m.title||t('Без названия')"/><small>{{m.year||'—'}}</small></article></div>
 </template>
</div></section><section v-else-if="syncState?.synced===false&&!selected&&!catalogLoading&&!(isSeries?showTotal:total)" class="empty"><h2>{{ t('Каталог ещё не синхронизирован') }}</h2><button class="primary" @click="doSync">{{ t('Загрузить фильмы') }}</button></section><section v-else-if="!selected" class="catalog"><div class="toolbar"><CatalogSearch v-model="query" :placeholder="isSeries?t('Поиск по названиям сериалов…'):section==='new'?t('Поиск по новинкам…'):section==='watching'?t('Поиск по просматриваемому…'):section==='cartoons'?t('Поиск по названиям мультфильмов…'):t('Поиск по названиям фильмов…')" :label="t('Поиск по названию')"/><div v-if="view==='wall'" class="toolbar-sizes" role="group" :aria-label="t('Размер постеров')"><div class="size-switch"><button v-for="size in (['S','M','XL'] as const)" :key="size" :aria-label="t('Размер постеров: ')+size" :class="{chosen:wallSize===size}" :aria-pressed="wallSize===size" @click="setWallSize(size)"><Grid3X3 v-if="size==='S'" class="klm-icon" :size="17" aria-hidden="true" /><Grid2X2 v-else-if="size==='M'" class="klm-icon" :size="18" aria-hidden="true" /><Square v-else class="klm-icon" :size="19" aria-hidden="true" /></button></div></div><CatalogViewSwitch :view="view" :label="t('Режим просмотра')" @select="setView"/></div><WallCatalogControls v-if="view==='wall'" :dubbings="options.dubbings" :sort="wallSort" :desc="sortDesc" :filters="wallFilters"
 :groups="wallFilterGroups" :years="yearOptions" :genres="wallGenreOptions" @sort="sortWall" @apply="applyWallFilters">
 <button v-if="duplicatesActive" type="button" class="chip chosen catalog-year-chip duplicate-filter-chip"
   :aria-label="t('Снять фильтр «Дубликаты»')" @click="toggleChip('duplicates')">
  {{t('Дубликаты')}} <span aria-hidden="true">×</span>
 </button>
 <button v-if="selectedYear" type="button" class="chip chosen catalog-year-chip" :aria-label="t('Сбросить фильтр по периоду {0}',yearFilterValue)" @click="resetTableFilter('year')">
  {{yearFilterLabel}} · {{yearFilterValue}} <span aria-hidden="true">×</span>
 </button>
</WallCatalogControls>
<div v-else-if="canFilterDuplicates||(!smartMode&&section!=='anime')" class="chips catalog-filter-groups">
 <template v-if="!smartMode">
 <div class="filter-extra"><button v-for="c in qualityFilters" :key="c.id" class="chip" :class="{chosen:active.includes(c.id)}" @click="toggleChip(c.id)">{{c.label}}</button></div>
 <div class="filter-extra tech-filters filter-group-separated" :aria-label="t('Динамический диапазон')"><button v-for="c in hdrFilters" :key="c.id" class="chip" :class="{chosen:active.includes(c.id)}" @click="toggleChip(c.id)">{{c.label}}</button></div>
 <div v-if="visibleCodecFilters.length" class="filter-extra tech-filters filter-group-separated" :aria-label="t('Видеокодек')"><button v-for="c in visibleCodecFilters" :key="c.id" class="chip" :class="{chosen:active.includes(c.id)}" @click="toggleChip(c.id)">{{c.label}}</button></div>
 <div v-if="selectedYear" class="filter-group-separated">
  <button type="button" class="chip chosen catalog-year-chip" :aria-label="t('Сбросить фильтр по периоду {0}',yearFilterValue)" @click="resetTableFilter('year')">
   {{yearFilterLabel}} · {{yearFilterValue}} <span aria-hidden="true">×</span>
  </button>
 </div>
 </template>
 <div class="catalog-filter-actions">
  <div v-if="catalogSelections.length" :class="{'filter-group-separated':!smartMode}" class="edition-filter-options">
   <button v-for="choice in catalogSelections" :key="choice.id" type="button" class="chip"
     :class="{chosen:active.includes(choice.id)}" :aria-pressed="active.includes(choice.id)"
     @click="toggleChip(choice.id)">{{t(choice.label)}}</button>
  </div>
  <div class="filter-group-separated"><button class="chip clear-chip reset-text" @click="clearFilters" v-control-tooltip="t('Сбросить фильтры')">{{t('Сбросить')}}</button></div>
 </div>
</div><div v-if="view==='table'" ref="catalogueTableWrap" class="table-wrap catalog-table-reveal"><table class="catalog-table catalog-table-stable" :class="{'series-catalog-table':isSeries,'genre-smart-table':['anime','cartoons'].includes(section)}"><colgroup><col v-for="k in visibleCatalogColumns" :key="k" :class="'catalog-col-'+k" :style="{width:catalogColumnWidths[k]}" /><col v-if="showSeasonColumn" :style="{width:catalogColumnWidths.seasons}"/><col v-if="showEpisodeColumn" :style="{width:catalogColumnWidths.episodes}"/><col v-if="showDubbingColumn" :style="{width:catalogColumnWidths.dubbings}"/></colgroup><thead><tr><th v-for="k in visibleCatalogColumns" :key="k" :aria-sort="['title','rating','year','resolution'].includes(k)&&(sortField===k||(k==='title'&&sortField==='name'))?(sortDesc?'descending':'ascending'):'none'"><span class="th-inner" :class="{'hdr-column-head':k==='hdr','genre-column-head':k==='genres','catalog-container-head':k==='container'}"><SeasonHeadingPopover v-if="k==='container'&&isSeries"/><span v-else class="catalog-header-label">{{t(definitions[k])}}</span><button v-if="['title','rating','resolution'].includes(k)" class="table-sort-control" :aria-label="t('Сортировать: ')+t(definitions[k])" @click="sortTableBy(k)"><component :is="(sortField===k||(k==='title'&&sortField==='name'))?(sortDesc?ArrowDown:ArrowUp):ArrowDownUp" class="klm-icon" :size="16" aria-hidden="true" /></button><span v-if="k==='year'||k==='genres'" class="table-filter-popover" :class="{'filter-is-open':openTableFilter===k,'filter-is-active':k==='year'?!!selectedYear:(isSeries?!!seriesGenre:!!movieGenre)}" @click.stop><button class="table-filter-trigger" :aria-label="t('Фильтровать: ')+t(definitions[k])" :aria-expanded="openTableFilter===k" @click="toggleTableFilter(k as 'year'|'genres')"><ListFilter class="klm-icon" :size="18" aria-hidden="true" /></button><span v-if="openTableFilter===k" class="table-filter-panel"><span class="table-filter-panel-title">{{ t('Фильтр ·') }} {{t(definitions[k])}}</span><div v-if="k==='year'" class="year-sort-options" role="group" :aria-label="t('Сортировка по году')"><button type="button" :class="{chosen:sortField==='year'&&sortDesc}" @click="sortTableYear(true)"><ArrowDown class="klm-icon" :size="15" aria-hidden="true" /> {{ t('Сначала новые') }}</button><button type="button" :class="{chosen:sortField==='year'&&!sortDesc}" @click="sortTableYear(false)"><ArrowUp class="klm-icon" :size="15" aria-hidden="true" /> {{ t('Сначала старые') }}</button></div><DarkSelect v-if="k==='year'" v-model="selectedYear" :label="t('Год')" :options="yearOptions" @update:modelValue="applyTableFilter"/><DarkSelect v-else-if="isSeries" v-model="seriesGenre" :label="t('Жанр')" :options="[{value:'',label:t('Все жанры')},...seriesGenreOptions.map(g=>({value:g,label:genreLabel(g)}))]" @update:modelValue="applyTableFilter"/><DarkSelect v-else v-model="movieGenre" :label="t('Жанр')" :options="[{value:'',label:t('Все жанры')},...movieGenres.map(g=>({value:g,label:genreLabel(g)}))]" @update:modelValue="applyTableFilter"/><button class="table-filter-reset" @click="resetTableFilter(k as 'year'|'genres')">{{ t('Сбросить фильтр') }}</button></span></span></span></th><th v-if="showSeasonColumn"><span class="th-inner">{{ t('Сезонов') }}</span></th><th v-if="showEpisodeColumn"><span class="th-inner">{{ t('Серий') }}</span></th><th v-if="showDubbingColumn"><span class="th-inner">{{ t('Озвучки') }}</span></th></tr></thead><tbody><template v-for="(m,i) in sortedCatalogItems" :key="m.id"><tr v-table-reveal :data-klm-page="itemPage(i)" @click="isSeries?openShow(m):openMovie(m)"><td v-for="k in visibleCatalogColumns" :key="k" :class="{name:k==='title','hdr-column-cell':k==='hdr','genre-column-cell':k==='genres'}"><template v-if="k==='container'"><template v-if="isSeries">{{m.seasons_count??0}} / {{m.episodes_count??0}}</template><span v-else-if="fileContainer(m)" class="tech">{{fileContainer(m)}}</span><span v-else>—</span></template><template v-else-if="k==='video'"><div class="table-badge-group"><span v-for="c in codecTags(m)" :key="c" class="tech">{{c}}</span><span v-if="!codecTags(m).length">—</span></div></template><template v-else-if="k==='hdr'"><div class="table-badge-group"><span v-for="h in hdrTags(m)" :key="h" class="tech hdr">{{h}}</span><span v-if="!hdrTags(m).length" class="tech sdr">SDR</span></div></template><template v-else-if="k==='resolution'"><span v-if="m.resolution" class="quality-chip" :class="resolutionChipClass(m)">{{isSeries?resolutionChipLabel(m):qualityLabel(m.resolution)}}</span><span v-else>—</span></template><template v-else-if="k==='genres'"><GenreOverflow :genres="m.genres"/></template><template v-else-if="k==='title'">
  <TitlePopover :title="m.title||t('Без названия')"/>
 </template><template v-else-if="k==='rating'"><span class="klm-rating" :class="ratingTone(m.rating)"><component v-if="ratingLabel(m.rating)!=='—'" :is="ratingIcon(m.rating)" class="klm-rating-icon" :size="15" aria-hidden="true" />{{ratingLabel(m.rating)}}</span></template><template v-else>{{value(m,k,i)}}</template></td><td v-if="showSeasonColumn">{{m.seasons_count??0}}</td><td v-if="showEpisodeColumn">{{m.episodes_count??0}}</td><td v-if="showDubbingColumn"><button class="tech dubbing-expand-trigger dubbing-wall-style" :aria-label="t('Озвучек: ')+(m.dubbing_count??0)" :aria-expanded="expandedDubbing===(isSeries?'series:':'movie:')+m.id" @click.stop="expandDubbing(m)"><AudioLines class="klm-icon" :size="14" aria-hidden="true" /> {{tableDubbingCount(m.dubbing_count)}} <ChevronDown class="klm-icon" :size="14" aria-hidden="true" /></button></td></tr><tr v-if="showDubbingColumn&&expandedDubbing===(isSeries?'series:':'movie:')+m.id" :class="{'is-closing':closingDubbing===(isSeries?'series:':'movie:')+m.id}" class="inline-dubbing-row" @click.stop><td :colspan="catalogueLayout.visible.size"><div class="inline-dubbing-content"><p v-if="expandedDubbingLoading">{{ t('Загрузка озвучек…') }}</p><div v-else-if="!expandedDubbingRows.length" class="dubbing-empty inline-dubbing-empty">
  <div class="dubbing-empty-icon" aria-hidden="true">♫</div>
  <strong>{{ t('Озвучки пока не добавлены') }}</strong>
  <p>{{isSeries?t('У этого сериала есть звуковые дорожки, но их названия ещё не внесены в каталог.'):t('У этого фильма есть звуковые дорожки, но их названия ещё не внесены в каталог.')}}</p>
  <button class="primary" type="button" @click.stop="openDubbingEditorFromTable(m)">{{ t('＋ Добавить озвучки') }}</button>
 </div><table v-else class="dubbing-table inline-dubbing-table" :class="{'dubbing-seasons inline-dubbing-seasons':isSeries}">
  <thead><tr><th v-if="isSeries" scope="col">{{ t('Сезон') }}</th><th scope="col">{{ t('Озвучки') }}</th></tr></thead>
  <tbody v-if="isSeries">
    <tr v-for="group in groupedExpandedDubbings" :key="group.season">
      <td><b>{{group.season===0?t('Спецматериалы'):t('Сезон ')+group.season}}</b></td>
      <td><SeasonDubbingChips :names="group.names" show-all/></td>
    </tr>
  </tbody>
  <tbody v-else><tr><td><SeasonDubbingChips :names="expandedDubbingRows" show-all/></td></tr></tbody>
</table></div></td></tr></template></tbody></table></div><div v-else><div class="wall" :class="'wall-'+wallSize.toLowerCase()"><article v-reveal v-for="(m,i) in isSeries?shows:movies" :key="m.id" :data-klm-page="itemPage(i)" @click="isSeries?openShow(m):openMovie(m)" role="link" tabindex="0" @keydown.enter.self="isSeries?openShow(m):openMovie(m)"><div class="poster"><PosterImage :src="artworkUrl(isSeries?'series':'movie',m.id,'poster',m.poster)" :alt="m.title||''"/><MovieVersionBadge v-if="(m.version_count??0)>1" :count="m.version_count!" :file="duplicatesActive?editionHint(m):undefined"/><div class="poster-badges"><span v-if="isSeries?!!m.resolution:(m.resolution==='4K'||m.resolution==='1080p')" class="resolution-tag" :class="isSeries?resolutionChipClass(m):(m.resolution==='4K'?'quality-4k':'quality-normal')">{{isSeries?resolutionChipLabel(m):m.resolution}}</span><span v-if="showSdrTag(m)" class="hdr-tag hdr-tag-sdr">SDR</span><span v-for="tag in (isSeries?[]:hdrTags(m))" :key="tag" class="hdr-tag">{{tag}}</span></div><PosterDubbingBadge v-if="options.dubbings" :count="m.dubbing_count"/><span v-if="m.rating" class="poster-rating klm-rating" :class="ratingTone(m.rating)"><component :is="ratingIcon(m.rating)" class="klm-rating-icon" :size="15" aria-hidden="true" />{{ratingLabel(m.rating)}}</span></div><WallTitle :title="m.title||t('Без названия')"/><small v-if="duplicatesActive&&(m.version_count??0)>1" class="edition-filename" v-control-tooltip="editionHint(m)">{{editionFile(m)}}</small><small v-else>{{m.year||'—'}}</small></article></div></div><div v-if="duplicatesActive&&(isSeries?shows:movies).length===0&&!error&&!catalogLoading" class="no-results" role="status">
 <template v-if="duplicatesScanning"><h3>{{ t('Ищем дубликаты…') }}</h3></template>
 <template v-else>
  <CopyX class="no-results-art" :size="88" :stroke-width="1.5" aria-hidden="true"/>
  <h3>{{ t('Дубликатов не найдено') }}</h3>
  <p>{{ t('По запросу ничего не нашлось') }}</p>
  <button type="button" @click="resetDuplicateFilters">{{ t('Сбросить фильтры') }}</button>
 </template>
</div><div v-else-if="(isSeries?shows:movies).length===0&&!error&&!catalogLoading" class="no-results" role="status"><svg class="no-results-art" viewBox="0 0 164 164" width="164" height="164" fill="none" aria-hidden="true"><circle cx="70" cy="70" r="44" stroke="currentColor" stroke-width="7"/><path d="M102 103L139 140" stroke="currentColor" stroke-width="9" stroke-linecap="round"/><path d="M55 70h30" stroke="currentColor" stroke-width="6" stroke-linecap="round"/><circle cx="70" cy="70" r="57" stroke="currentColor" stroke-opacity=".18" stroke-width="2" stroke-dasharray="5 9"/></svg><h3>{{section==='new'?t('Новинок пока нет'):t('Ничего не найдено')}}</h3><p>{{section==='new'?t('В Kodi пока нет новых фильмов и сериалов в списке недавно добавленного.'):t('Попробуй убрать один из фильтров или изменить поисковый запрос.')}}</p><button v-if="section==='new'" @click="go('movies')">{{ t('Перейти в фильмы') }}</button><button v-else @click="clearFilters">{{ t('Сбросить фильтры') }}</button></div><div v-if="!selected&&!collectionSelected" :ref="setAutoPageElement" class="catalog-auto-sentinel" aria-hidden="true"></div><div class="pagination pagination-count-only"><span>{{isSeries?showTotal:total}} {{isSeries?t('сериалов'):t('фильмов')}}</span></div></section><section v-if="selected" class="detail-page"><div class="detail-actions"><button type="button" class="dashboard-action" @click="backToCatalog">{{detailBackLabel()}}</button><div v-if="!choosingVersion&&(!selected.versions?.length||duplicatesActive)" class="detail-navigation"><button type="button" class="dashboard-action" :disabled="detailIndex<=0" @click="navigateDetail(-1)">{{ t('← Предыдущий') }}</button><button type="button" class="dashboard-action" :disabled="detailIndex<0||detailIndex>=detailItems.length-1" @click="navigateDetail(1)">{{ t('Следующий →') }}</button></div></div>
<section class="media-detail detail-swap" :key="detailType+'-'+selected.id+'-'+choosingVersion">
 <div v-reveal class="media-cover">
  <FadeBackdrop :src="artworkUrl(detailType==='series'?'series':'movie',selected.id,'fanart',selected.fanart)"/>
  <div class="media-poster-column">
   <span class="media-poster poster-frame"><PosterImage :src="artworkUrl(detailType==='series'?'series':'movie',selected.id,'poster',selected.poster)" :alt="selected.title||''" eager/></span>
   <button v-if="!choosingVersion&&selected.versions?.length" type="button" class="dashboard-action edition-switch"
     @click="showAllVersions(selected)"><Layers3 :size="16" aria-hidden="true"/>{{t('Версии')}} ({{selected.versions.length}})</button>
  </div>
  <div class="media-head">
   <span class="detail-kind">{{choosingVersion?t('ВЕРСИИ ФИЛЬМА'):detailType==='series'?t('СЕРИАЛ'):t('ФИЛЬМ')}}</span>
   <div class="media-meta media-intro-meta">
    <span v-if="ratingLabel(selected.rating)!=='—'" class="media-score klm-rating" :class="ratingTone(selected.rating)">
     <component :is="ratingIcon(selected.rating)" class="klm-rating-icon" :size="15" aria-hidden="true"/>{{ratingLabel(selected.rating)}}
    </span>
    <span v-if="heroAgeRating" class="media-age-rating" v-control-tooltip="t('Возрастная классификация Kodi: ')+selected.age_rating">{{heroAgeRating}}</span>
    <span v-if="selected.year" class="media-release-year">{{selected.year}}</span>
    <dl v-if="!choosingVersion&&(detailType==='series'||options.dubbings)" class="media-overview-facts">
     <div v-if="detailType==='series'" v-control-tooltip="t('Сезонов')">
      <dt><Layers3 :size="17" aria-hidden="true"/><span class="media-stat-label">{{t('Сезонов')}}</span></dt>
      <dd>{{seriesSeasonCount(selected)}}</dd>
     </div>
     <div v-if="detailType==='series'" v-control-tooltip="t('Серий')">
      <dt><Clapperboard :size="17" aria-hidden="true"/><span class="media-stat-label">{{t('Серий')}}</span></dt>
      <dd>{{seriesEpisodeCount(selected)}}</dd>
     </div>
     <div v-if="options.dubbings" v-control-tooltip="t('Озвучек')">
      <dt><Headphones :size="17" aria-hidden="true"/><span class="media-stat-label">{{t('Озвучек')}}</span></dt>
      <dd>{{heroDubbingCount}}</dd>
     </div>
    </dl>
   </div>
   <p v-if="heroGenres" class="media-genres">{{ heroGenres }}</p>
   <div class="media-title-group">
    <h2>{{selected.title||t('Без названия')}}</h2>
    <MediaTitleSubtitle :main-title="selected.title" :titles="selected.english_title"/>
   </div>
   <div v-if="!choosingVersion&&(mediaQualityTags(selected).length||(detailType==='movie'&&(selected.runtime||fileContainer(selected)))||totalSeriesRuntime)" class="media-meta media-technical-meta">
    <span v-if="mediaQualityTags(selected).length" class="media-meta-tags">
     <MediaQualityBadge v-for="tag in mediaQualityTags(selected)" :key="tag" :label="tag" :image="frBadgeUrl(tag)"/>
    </span>
    <span v-if="detailType==='movie'&&fileContainer(selected)" class="media-container-meta">
     <MediaQualityBadge :label="fileContainer(selected)" :image="frBadgeUrl(fileContainer(selected))"/>
    </span>
    <span v-if="detailType==='movie'&&selected.runtime" class="media-runtime">{{formatRuntime(selected.runtime)}}</span>
    <span v-else-if="totalSeriesRuntime" class="media-runtime media-series-runtime" v-control-tooltip="totalSeriesRuntime.title">{{totalSeriesRuntime.label}}</span>
   </div>
   <p class="media-synopsis">{{selected.plot||t('Описание отсутствует в Kodi')}}</p>
   <div v-if="(detailType==='movie'&&!choosingVersion&&selected.file_path)||(detailType==='series'&&seriesLocation(selected))" class="media-file-path">
    <span class="klm-path-popover" tabindex="0" :aria-label="t('Расположение файла на NAS')" @mouseenter="movePathTip" @mousemove="movePathTip" @mouseleave="hidePathTip" @focus="focusPathTip" @blur="hidePathTip">
     <Folder class="klm-icon" :size="20" aria-hidden="true"/>{{detailType==='series'?seriesLocation(selected):decodeKodiPath(selected.file_path)}}
    </span>
   </div>
  </div>
 </div>
<div v-if="choosingVersion" class="media-content edition-list">
  <h3>{{t('Выберите версию')}} <span> / {{selected.versions?.length}}</span></h3>
  <div class="edition-grid">
   <button v-for="(edition,index) in selected.versions" :key="edition.id" type="button"
     class="edition-card" @click="openMovie(edition,true,false)">
    <span class="edition-heading">
     <span class="edition-number">{{index+1}}</span>
     <strong>{{editionLabels[index]}}</strong>
     <span v-if="singleKodiTitle&&!edition.version_of" class="edition-default"><Check :size="14"/>{{t('Основная в Kodi')}}</span>
     <ChevronRight class="edition-arrow" :size="19" aria-hidden="true"/>
    </span>
    <span class="media-meta edition-specs">
     <MediaQualityBadge v-for="tag in mediaQualityTags(edition)" :key="tag" :label="tag" :image="frBadgeUrl(tag)"/>
     <MediaQualityBadge v-if="fileContainer(edition)" :label="fileContainer(edition)" :image="frBadgeUrl(fileContainer(edition))"/>
     <span v-if="edition.runtime"><Clock3 :size="15"/>{{formatRuntime(edition.runtime)}}</span>
     <span v-if="edition.audio_count" v-control-tooltip="t('Аудиодорожки')"><AudioLines :size="16"/>{{edition.audio_count}}</span>
    </span>
    <span class="edition-path"><Folder :size="16"/>{{decodeKodiPath(edition.file_path)||editionFile(edition)}}</span>
   </button>
  </div>
 </div>
<div v-else v-reveal class="media-content"><div class="media-tabbar"><div class="media-tabs" role="tablist" :aria-label="t('Информация о медиа')"><button type="button" role="tab" id="media-tab-description" :aria-selected="detailTab==='description'" :aria-controls="detailTab==='description' ? 'media-panel-description' : undefined" :class="{chosen:detailTab==='description'}" @click="detailTab='description'"><ClipboardList class="klm-icon" :size="20" aria-hidden="true" /><span>{{ t('Характеристики') }}</span></button><button v-if="selected.seasons" type="button" role="tab" id="media-tab-seasons" :aria-selected="detailTab==='seasons'" :aria-controls="detailTab==='seasons' ? 'media-panel-seasons' : undefined" :class="{chosen:detailTab==='seasons'}" @click="detailTab='seasons';seasonNum=selected.seasons.some((s:any)=>s.number===1)?1:(selected.seasons.find((s:any)=>s.number>0)?.number??0)"><Layers3 class="klm-icon" :size="20" aria-hidden="true" /><span>{{ t('Сезоны') }}</span></button><button v-if="options.dubbings" type="button" role="tab" id="media-tab-audio" :aria-selected="detailTab==='audio'" :aria-controls="detailTab==='audio' ? 'media-panel-audio' : undefined" :class="{chosen:detailTab==='audio'}" @click="detailTab='audio'"><Headphones class="klm-icon" :size="20" aria-hidden="true" /><span>{{ t('Звуковые дорожки') }}</span></button></div>
 <div v-if="detailTab==='audio'&&((detailType==='series'&&seasonDubbings.length)||movieDubbings.length||dubbingEdit)" class="dubbing-tab-actions">
  <button v-if="dubbingEdit&&canReorderDubbings" type="button" class="dashboard-action dubbing-order-help" data-tooltip-touch
   v-control-tooltip="dubbingOrderHint" :aria-label="dubbingOrderHint"><Info :size="18" aria-hidden="true"/></button>
  <button type="button" class="primary dubbing-mode-button" @click="dubbingEdit=!dubbingEdit"
   v-control-tooltip="dubbingModeLabel" :aria-label="dubbingModeLabel">
   <component :is="dubbingEdit?Check:Pencil" :size="18" aria-hidden="true"/>
  </button>
 </div>
</div>

<div v-if="detailTab==='description'" v-reveal id="media-panel-description" role="tabpanel" aria-labelledby="media-tab-description" tabindex="0" class="media-panel"><dl class="media-facts"><dt>{{ t('Название') }}</dt><dd>{{selected.title}}</dd><dt>{{ t('Год') }}</dt><dd>{{selected.year||'—'}}</dd><dt>{{ t('Жанры') }}</dt><dd>{{genreLabel(selected.genres)||'—'}}</dd><dt>{{ t('Рейтинг') }}</dt><dd><span class="klm-rating" :class="ratingTone(selected.rating)"><component v-if="ratingLabel(selected.rating)!=='—'" :is="ratingIcon(selected.rating)" class="klm-rating-icon" :size="15" aria-hidden="true" />{{ratingLabel(selected.rating)}}</span></dd><dt v-if="selected.seasons">{{ t('Сезонов / серий') }}</dt><dd v-if="selected.seasons">{{seriesSeasonCount(selected)}} / {{seriesEpisodeCount(selected)}}</dd><dt>{{ t('Продолжительность') }}</dt><dd>{{formatRuntime(selected.runtime)||'—'}}</dd><dt>{{ t('Разрешение') }}</dt><dd>{{detailResolutionLabel(selected)}}</dd><dt v-if="selected.video_codec">{{ t('Видеокодек') }}</dt><dd v-if="selected.video_codec">{{selected.video_codec||'—'}}</dd><dt v-if="hasHdrValue(selected)">HDR / Dolby Vision</dt><dd v-if="hasHdrValue(selected)">{{selected.hdr}}{{selected.hdr_detail&&!String(selected.hdr).includes(selected.hdr_detail)?' · '+selected.hdr_detail:''}}</dd><dt v-if="selected.premiered">{{ t('Премьера') }}</dt><dd v-if="selected.premiered">{{selected.premiered}}</dd></dl><section v-if="castMembers.length" class="cast-section"><h3>{{ t('В главных ролях') }}</h3><div class="cast-list"><article v-reveal v-for="(person,i) in castMembers" :key="i" class="cast-card"><PosterImage v-if="person.photo" :src="person.photo" :alt="person.name"/><div v-else class="cast-avatar" aria-hidden="true">♙</div><b>{{person.name}}</b><small v-if="person.role">{{person.role}}</small></article></div></section><section v-if="detailType==='series'&&relatedShows.length&&detailTab==='description'" v-reveal class="related-section"><h3>{{ t('Похожие сериалы') }}</h3><div class="wall wall-s"><article v-reveal v-for="m in relatedShows" :key="m.id" @click="openShow(m)" role="link" tabindex="0" @keydown.enter.self="openShow(m)"><div class="poster"><PosterImage :src="artworkUrl('series',m.id,'poster',m.poster)" :alt="m.title||''"/><MovieVersionBadge v-if="(m.version_count??0)>1" :count="m.version_count!" :file="duplicatesActive?editionHint(m):undefined"/><span v-if="m.rating" class="poster-rating klm-rating" :class="ratingTone(m.rating)"><component :is="ratingIcon(m.rating)" class="klm-rating-icon" :size="15" aria-hidden="true" />{{ratingLabel(m.rating)}}</span></div><WallTitle :title="m.title||t('Без названия')"/></article></div></section></div>
<div v-if="detailTab==='audio'" v-reveal id="media-panel-audio" role="tabpanel" aria-labelledby="media-tab-audio" tabindex="0" class="media-panel dubbings-panel"><div v-if="detailType==='movie'&&!movieDubbings.length&&!dubbingEdit" class="dubbing-empty"><div class="dubbing-empty-icon" aria-hidden="true">♫</div><strong>{{ t('Озвучки пока не добавлены') }}</strong><p>{{ t('У этого фильма есть звуковые дорожки, но их названия ещё не внесены в каталог.') }}</p><button class="primary" @click="dubbingEdit=true">{{ t('＋ Добавить озвучки') }}</button></div>
<template v-if="detailType==='series'"><div v-if="!seasonDubbings.length&&!dubbingEdit" class="dubbing-empty"><div class="dubbing-empty-icon" aria-hidden="true">♫</div><strong>{{ t('Озвучки пока не добавлены') }}</strong><p>{{ t('Добавь озвучки по сезонам — без повторения одних и тех же названий для каждой серии.') }}</p><button class="primary" @click="dubbingEdit=true">{{ t('＋ Добавить озвучки') }}</button></div><table v-if="seasonDubbings.length||dubbingEdit" class="dubbing-table dubbing-seasons"><thead><tr><th>№</th><th>{{ t('Сезон') }}</th><th>{{ t('Озвучки') }}</th><th class="action-column"><span :class="{'dubbing-actions-hidden':!dubbingEdit}">{{ t('Изменить') }}</span></th></tr></thead><tbody><template v-for="(sn,i) in availableSeasons" :key="sn"><tr><td>{{i+1}}</td><td><b>{{sn===0?t('Спецматериалы'):t('Сезон ')+sn}}</b></td><td><SeasonDubbingChips :names="seasonDubbingEntries(sn)" :editing="dubbingEdit" :scope="'show:'+selected.id+':'+sn" :saving="dubbingSaving" @move="(from,to)=>moveDubbing(from,to,sn)"/></td><td class="dubbing-action-cell"><button class="small-action dubbing-season-action" :class="{'dubbing-actions-hidden':!dubbingEdit}" :aria-label="t('Изменить озвучки сезона ')+sn" @click="editSeason(sn)">{{seasonEdit===sn?'−':'+'}}</button></td></tr><tr v-if="dubbingEdit&&seasonEdit===sn" class="dubbing-editor-row"><td colspan="4"><div class="episode-editor"><h4>{{ t('Озвучки') }} · {{sn===0?t('Спецматериалы'):t('Сезон ')+sn}}</h4><table class="dubbing-subtable"><thead><tr><th>№</th><th>{{ t('Название озвучки') }}</th><th>{{ t('Тип озвучки') }}</th><th>{{ t('Удалить') }}</th></tr></thead><tbody><tr v-for="(entry,j) in seasonDraft" :key="j"><td>{{j+1}}</td><td><input v-model="entry.name" :aria-label="t('Название озвучки сезона')" :placeholder="t('Например, AniLibria')" maxlength="200"> <small v-if="entry.source==='file'" class="dub-file-label">{{t('Из файла')}}</small></td><td><DarkSelect v-model="entry.dubbing_type" :label="t('Тип озвучки')" :options="dubbingTypeOptions"/></td><td><button class="danger-icon" @click="seasonDraft.splice(j,1)" :aria-label="t('Удалить озвучку')">✕</button></td></tr></tbody></table><div class="editor-actions"><button class="editor-btn editor-btn-add" :disabled="dubbingSaving||seasonSaveSuccess" @click="seasonDraft.push({name:'',dubbing_type:''})"><span aria-hidden="true">＋</span> {{ t('Добавить строку') }}</button><span v-if="seasonSaveSuccess" class="editor-save-feedback" role="status"><span aria-hidden="true">✓</span> {{ t('Изменения сохранены') }}</span><button class="editor-btn editor-btn-save" :disabled="dubbingSaving||seasonSaveSuccess" @click="saveSeasonDubbings(sn)">{{dubbingSaving?t('Сохранение…'):seasonSaveSuccess?t('✓ Сохранено'):t('✓ Сохранить')}}</button><button class="editor-btn editor-btn-cancel" :disabled="dubbingSaving||seasonSaveSuccess" @click="seasonEdit=null">{{ t('Отмена') }}</button></div></div></td></tr></template></tbody></table></template>
<template v-else>
  <table v-if="movieDubbings.length||dubbingEdit" class="dubbing-table dubbing-movie-table">
    <thead>
      <tr>
        <th>№</th>
        <th>{{ t('Озвучка') }}</th>
        <th class="action-column"><span :class="{'dubbing-actions-hidden':!dubbingEdit}">{{ t('Действия') }}</span></th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="(d,i) in movieDubbings" :key="d.id">
        <td>{{i+1}}</td>
        <td><DubbingOrderHandle v-if="dubbingEdit&&movieDubbings.length>1" :id="d.id" :scope="'movie:'+selected.id"
            :label="dubbingLabel(d.name)" :disabled="dubbingSaving||dubbingActionPending" @move="moveDubbing"/>
          <span v-else>{{dubbingLabel(d.name)}}</span> <small v-if="d.dubbing_type" class="dub-file-label">{{t(d.dubbing_type)}}</small>
          <small v-if="d.source==='file'" class="dub-file-label">{{t('Из файла')}}</small></td>
        <td class="dubbing-action-cell">
          <div class="dubbing-row-actions" :class="{'dubbing-actions-hidden':!dubbingEdit}">
            <button type="button" class="dubbing-row-action" :aria-label="t('Редактировать озвучку')"
              v-control-tooltip="t('Редактировать озвучку')"
              @click="openDubbingAction('rename',d,$event)">
              <Pencil class="klm-icon" :size="16" aria-hidden="true"/>
            </button>
            <button type="button" class="dubbing-row-action danger-icon" :aria-label="t('Удалить озвучку')"
              v-control-tooltip="t('Удалить озвучку')"
              @click="openDubbingAction('delete',d,$event)">
              <Trash2 class="klm-icon" :size="16" aria-hidden="true"/>
            </button>
          </div>
        </td>
      </tr>
    </tbody>
  </table>
  <form v-if="dubbingEdit" class="dubbing-add dubbing-movie-add" @submit.prevent="saveDubbing">
    <input v-model="dubbingDraft" class="dubbing-add-input" :aria-label="t('Название озвучки')" :placeholder="t('Название озвучки')">
    <DarkSelect v-model="movieDubbingTypeDraft" :label="t('Тип озвучки')" :options="dubbingTypeOptions"/>
    <button type="submit" class="dubbing-add-button" :disabled="dubbingSaving||!dubbingDraft.trim()">
      {{dubbingSaving?t('Добавляем…'):t('+ Добавить озвучку')}}
    </button>
  </form>
</template></div>
<div v-if="detailTab==='seasons'&&selected.seasons" v-reveal id="media-panel-seasons" role="tabpanel" aria-labelledby="media-tab-seasons" tabindex="0" class="media-panel"><div class="season-pager"><button v-if="seasonPages>1" class="season-pager-arrow" :disabled="seasonPage===0" @click="stepSeasonPage(-1)" :aria-label="t('Предыдущие сезоны')"><ChevronLeft class="klm-icon" :size="22" aria-hidden="true" /></button><div class="season-segment" role="group" :aria-label="t('Выбор сезона')"><button v-for="sn in visibleSeasonNumbers" :key="sn" class="season-segment-button" :class="{chosen:seasonNum===sn}" :aria-pressed="seasonNum===sn" @click="seasonNum=sn">{{sn===0?t('Спецматериалы'):t('Сезон ')+sn}}</button></div><button v-if="seasonPages>1" class="season-pager-arrow" :disabled="seasonPage>=seasonPages-1" @click="stepSeasonPage(1)" :aria-label="t('Следующие сезоны')"><ChevronRight class="klm-icon" :size="22" aria-hidden="true" /></button><span v-if="seasonPages>1" class="season-page-count">{{seasonPage+1}} / {{seasonPages}}</span><div v-if="options.dubbings||selectedSeasonQuality" class="season-summary" aria-live="polite">
  <dl v-if="options.dubbings" class="media-overview-facts">
   <div v-control-tooltip="t('Озвучки сезона')">
    <dt><Headphones :size="17" aria-hidden="true"/><span class="media-stat-label">{{t('Озвучки сезона')}}</span></dt>
    <dd>{{selectedSeasonDubbingCount}}</dd>
   </div>
  </dl>
  <span v-if="selectedSeasonQuality" class="media-meta season-quality">
   <MediaQualityBadge :label="selectedSeasonQuality" :image="frBadgeUrl(selectedSeasonQuality)"/>
  </span>
 </div></div><div v-for="e in selectedSeasonEpisodes" :key="e.id" v-reveal class="episode-row"><img v-if="e.thumb" :src="artworkUrl('episode',e.id,'thumb',e.thumb)" :alt="e.title||''" loading="lazy"><div><b>{{e.number}}. {{e.title}}</b><p v-if="e.premiere||e.duration||ratingLabel(e.rating)!=='—'" class="episode-meta">
  <span v-if="ratingLabel(e.rating)!=='—'" class="klm-rating" :class="ratingTone(e.rating)">
   <component :is="ratingIcon(e.rating)" class="klm-rating-icon" :size="14" aria-hidden="true"/>{{ratingLabel(e.rating)}}
  </span>
  <time v-if="e.premiere" :datetime="e.premiered?.trim().slice(0,10)" v-control-tooltip="t('Премьера')">{{e.premiere}}</time>
  <span v-if="e.duration" class="episode-runtime" v-control-tooltip="t('Длительность серии')">{{e.duration}}</span>
 </p><p>{{e.plot}}</p></div></div></div>
<section v-if="detailType==='movie'&&related.length" v-reveal class="related-section"><h3>{{ t('Похожие фильмы') }}</h3><div class="wall wall-s"><article v-reveal v-for="m in related" :key="m.id" @click="openMovie(m)" role="link" tabindex="0" @keydown.enter.self="openMovie(m)"><div class="poster"><PosterImage :src="artworkUrl('movie',m.id,'poster',m.poster)" :alt="m.title||''"/><MovieVersionBadge v-if="(m.version_count??0)>1" :count="m.version_count!" :file="duplicatesActive?editionHint(m):undefined"/><span v-if="m.rating" class="poster-rating klm-rating" :class="ratingTone(m.rating)"><component :is="ratingIcon(m.rating)" class="klm-rating-icon" :size="15" aria-hidden="true" />{{ratingLabel(m.rating)}}</span></div><WallTitle :title="m.title||t('Без названия')"/></article></div></section></div></section></section></template></template></main><Teleport to="body">
  <div v-if="controlTooltip" class="klm-floating-popover klm-title-tooltip klm-cursor-tooltip klm-control-tip" role="tooltip"
    :data-below="controlTooltip.below||undefined"
    :style="{'--tip-x':controlTooltip.x+'px',top:controlTooltip.y+'px'}">{{controlTooltip.text}}</div>
  <Transition name="release-fade">
    <div v-if="dubbingAction" class="release-backdrop" @click.self="closeDubbingAction">
      <section ref="dubbingDialog" class="release-dialog dubbing-dialog" tabindex="-1"
        :role="dubbingAction.mode==='delete'?'alertdialog':'dialog'" aria-modal="true" aria-labelledby="dubbing-action-title"
        :aria-describedby="dubbingAction.mode==='delete'?'dubbing-delete-description':undefined"
        :aria-busy="dubbingActionPending" @keydown="onDialogKeydown($event,dubbingDialog,closeDubbingAction)">
        <DialogHeading title-id="dubbing-action-title"
          :title="dubbingAction.mode==='rename'?t('Редактировать озвучку'):t('Удалить озвучку?')"
          :close-disabled="dubbingActionPending" @close="closeDubbingAction"/>
        <form id="dubbing-action-form" class="dialog-body" @submit.prevent="submitDubbingAction">
          <template v-if="dubbingAction.mode==='rename'">
          <label class="dubbing-rename-field">
            {{ t('Название озвучки') }}
            <input ref="dubbingNameInput" v-model="dubbingNameDraft" class="dubbing-add-input" maxlength="200"
              :disabled="dubbingActionPending" required>
          </label>
          <div class="dubbing-rename-field dubbing-type-field">
            <span>{{ t('Тип озвучки') }}</span>
            <DarkSelect v-model="dubbingActionTypeDraft" :label="t('Тип озвучки')" :options="dubbingTypeOptions" local/>
          </div>
          </template>
          <p v-else id="dubbing-delete-description">{{t('«{0}» будет удалена из каталога озвучек.',dubbingAction.dubbing.name)}}</p>
          <p v-if="dubbingActionError" class="error" role="alert">{{t(dubbingActionError)}}</p>
        </form>
        <div class="release-actions">
          <button type="button" class="release-secondary" :disabled="dubbingActionPending" @click="closeDubbingAction">{{ t('Отмена') }}</button>
          <button v-if="dubbingAction.mode==='rename'" type="submit" form="dubbing-action-form" class="primary"
            :disabled="dubbingActionPending||!dubbingActionChanged">
            {{dubbingActionPending?t('Сохраняем…'):t('Сохранить')}}
          </button>
          <button v-else type="submit" form="dubbing-action-form" class="dubbing-confirm-action" :disabled="dubbingActionPending">
            {{dubbingActionPending?t('Удаляем…'):t('Удалить')}}
          </button>
        </div>
      </section>
    </div>
  </Transition>
  <span v-if="pathTip" class="klm-path-cursor-tip" role="tooltip" :style="{left:pathTip.x+'px',top:pathTip.y+'px'}">{{ t('Путь к файлу в медиатеке Kodi') }}</span></Teleport>
  <KodiSetupDialog v-if="kodiSetup" @connected="loadKodiStatus(true)" @cancel="closeSettings" @sync="syncAfterSetup"/>
  <SettingsDialog v-else-if="settingsSection" :initial="settingsSection" :version="portalVersion"
    :preferences="{options,theme:themeMode,language,badges:badgePreferences}"
    @connected="loadKodiStatus(true)" @cancel="closeSettings" @apply="applyPreferences"/>
  <Transition name="klm-loader"><div v-if="saveOverlay!=='idle'" class="klm-loader-backdrop" role="status" aria-live="polite"><div class="klm-loader-card"><div v-if="saveOverlay==='saving'" class="klm-loader-spinner"></div><div v-else class="klm-loader-check">✓</div><strong>{{saveOverlay==='saving'?t('Сохраняем изменения…'):t('Изменения сохранены')}}</strong><small>{{saveOverlay==='saving'?t('Обновляем каталог озвучек'):t('Готово')}}</small></div></div></Transition><Transition name="release-fade"><div v-if="releaseModal" class="release-backdrop" @click.self="dismissRelease"><section ref="releaseDialog" class="release-dialog" tabindex="-1" @keydown="onDialogKeydown($event,releaseDialog,dismissRelease)" role="dialog" aria-modal="true" aria-labelledby="release-title">
  <DialogHeading title-id="release-title" :title="t(activeRelease.title)" @close="dismissRelease"/>
  <div class="dialog-body" tabindex="0">
    <div class="release-eyebrow"><span class="release-dot"></span> {{ t('ОБНОВЛЕНИЕ ·') }} {{activeRelease.version}}</div>
    <p>{{ t('Изменения выбранной версии Kodi Library Manager:') }}</p>
    <div class="release-notes">
      <div v-for="(item,i) in activeReleaseItems" :key="i">
        <span class="change-type" :class="'change-'+releaseKind(item.kind)">{{t(releaseTypes[releaseKind(item.kind)])}}</span>
        <span>{{t(item.text)}}</span>
      </div>
    </div>
  </div>
  <div class="release-actions">
    <button class="release-secondary" @click="dismissRelease">{{ t('Закрыть') }}</button>
    <button class="primary" @click="releaseDetails">{{ t('Показать подробнее') }}</button>
  </div>
</section></div></Transition></div></template>
