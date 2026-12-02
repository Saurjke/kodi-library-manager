<script setup lang="ts">
import {audioFormatLabel, decadeLabel, genreLabel, locale, setLanguage, language, t} from './i18n';
import {ref,onMounted,computed,watch,nextTick,onBeforeUnmount} from 'vue';
import {releaseHistory,releaseChanges} from './releaseHistory';
import AudioScan from './AudioScan.vue';
type MediaSummary = {
 id:number; title?:string|null; year?:number|string|null; poster?:string|null; rating?:number|string|null;
 genres?:string|null; resolution?:string|null; video_codec?:string|null; hdr?:string|null; hdr_detail?:string|null;
 dubbing_count?:number; dubbing_label?:string; seasons_count?:number|null; episodes_count?:number|null;
};
type EpisodeSummary = {
 id:number; season_number:number|null; number:number|null; title:string|null; file_path:string|null; thumb:string|null;
 plot?:string|null; rating?:number|null; resolution?:string|null; dubbing_count?:number;
};
type Season = { id:number; number:number|null; name:string|null; poster:string|null };
type MediaDetail = MediaSummary & {
 plot?:string|null; fanart?:string|null; file_path?:string|null; runtime?:string|null; premiered?:string|null;
 age_rating?:string|null; cast_json?:string|null; seasons?:Season[]; episodes?:EpisodeSummary[];
};
type Collection = {
 id:number; title:string|null; poster:string|null; overview:string|null; fanart:string|null;
 movie_count:number; expected_count:number|null;
};
type CollectionDetail = Collection & { movies:MediaSummary[] };
type CatalogPage<T> = { items: T[]; total: number; page: number; per_page: number; pages: number; duplicates_scanning?: boolean };
type ShowPage<T> = CatalogPage<T> & { years: number[]; genres: string[] };
type Items<T> = { items: T[] };
type Dubbing = { id: number; media_type: 'movie' | 'episode'; media_id: number; name: string; source?: 'manual' | 'file' };
type SeasonDubbing = { id: number; show_id: number; season_number: number; name: string; position: number; dubbing_type: string | null; source?: 'manual' | 'file' };
type CatalogView = 'collections' | 'shows' | 'movies';
import {cursorTipFromMouse,cursorTipFromKeyboardFocus} from './cursorTooltip';
import { House, Film, Tv, Layers3, LayoutGrid, Palette, CirclePlay, Sparkles, Star, Crown, Gem, ThumbsUp, Meh, CircleMinus, ScrollText, List, ListFilter, ArrowDownUp, ArrowUp, ArrowDown, Check, Clock3, Folder, ClipboardList, CopyX, Headphones, Clapperboard, ChevronLeft, ChevronRight, ChevronDown, ArrowUpRight, AudioLines, Grid2X2, Grid3X3, Square, Mic2, MicOff, Boxes, PackageOpen, EyeOff, ShieldCheck, ScanSearch, MonitorPlay, Video, Layers, Sun, Monitor, Waves, ScanLine, Database, CheckCircle2, Pencil, Trash2, CircleAlert, Moon, RefreshCw, Code2, ServerCog, Activity } from '@lucide/vue';
const insightIcons:any={replacements:ScanSearch,withDub:Mic2,withoutDub:MicOff,unrated:Star,inCollections:Boxes,outCollections:PackageOpen,unwatched:EyeOff,checked:ShieldCheck};
const qualityIcons:any={ '4K':MonitorPlay,'1080p':Video,'Низкое качество':ScanLine,'Dolby Vision':Layers,'SDR':Sun,'HDR':Waves};
const dashboardMetricIcons = [Film, LayoutGrid, Tv, null, null, AudioLines, Check, Clock3];
import GenreOverflow from './GenreOverflow.vue';
import TitlePopover from './TitlePopover.vue';
import WallTitle from './WallTitle.vue';
import SeasonHeadingPopover from './SeasonHeadingPopover.vue';
import DarkSelect from './DarkSelect.vue';
import SeasonDubbingChips from './SeasonDubbingChips.vue';
import PosterImage from './PosterImage.vue';
import FadeBackdrop from './FadeBackdrop.vue';
import AudioOverflowPopover from './AudioOverflowPopover.vue';
const syncFeedback=ref<'idle'|'running'|'success'|'error'>('idle');
const syncProgressVisible=ref(false);
const syncButtonSettling=ref(false);
let syncFeedbackTimer:ReturnType<typeof setTimeout>|undefined;
let syncSettleTimer:ReturnType<typeof setTimeout>|undefined;
const status=ref<any>(null),syncState=ref<any>(null),movies=ref<MediaSummary[]>([]),total=ref(0),page=ref(1),pages=ref(1),query=ref(''),syncing=ref(false),error=ref(''),selected=ref<MediaDetail|null>(null),view=ref<'table'|'wall'>('wall'),section=ref('dashboard');
const collections=ref<Collection[]>([]),collectionTotal=ref(0),collectionPages=ref(1),collectionSelected=ref<CollectionDetail|null>(null);
const collectionBackdrop=ref('');
const collectionBackdropReady=ref(false);
let collectionBackdropRequest=0;
function loadCollectionBackdrop(c:any){
 const request=++collectionBackdropRequest;
 collectionBackdrop.value='';collectionBackdropReady.value=false;
 // Prefer the collection artwork; when missing/broken, use a randomly chosen movie fanart.
 const fallback=[...new Set((c.movies||[]).map((m:any)=>m.fanart).filter((v:any)=>typeof v==='string'&&v.trim()))] as string[];
 for(let i=fallback.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[fallback[i],fallback[j]]=[fallback[j],fallback[i]];}
 const candidates=[...new Set([c.fanart,...fallback].filter((v:any)=>typeof v==='string'&&v.trim()))] as string[];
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
const collectionReturnCache=new Map<number,CollectionDetail>();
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
 if(catalogueNavigationPending||restoreScrollPending||restoring||selected.value||collectionSelected.value||section.value==='dashboard'||section.value==='changelog'||location.search.includes('id='))return;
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
const dashboardRefreshFeedback=ref<'idle'|'running'|'success'|'error'>('idle');
let dashboardRefreshTimer:ReturnType<typeof setTimeout>|undefined;
const releasePreviewLimit=5;
const expandedReleaseNotes=ref<string[]>([]);
const showAllReleaseHistory=ref(false);
const visibleReleaseEntries=computed(()=>{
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
type ThemeMode='light'|'dark'|'system';
const systemTheme=window.matchMedia('(prefers-color-scheme: dark)');
const savedTheme=localStorage.getItem('klm_theme');
const themeMode=ref<ThemeMode>(savedTheme==='light'||savedTheme==='dark'?savedTheme:'system');
function updateTheme(){
 document.documentElement.dataset.theme=themeMode.value==='system'
  ?(systemTheme.matches?'dark':'light')
  :themeMode.value;
}
function applyTheme(next:ThemeMode){
 themeMode.value=next;
 localStorage.setItem('klm_theme',next);
 updateTheme();
}
updateTheme();
const movieCountWord=(n:any)=>{const value=Math.abs(Math.trunc(Number(n)||0));if(language.value==='en')return value===1?'movie':'movies';const a=value%10,b=value%100;return b>=11&&b<=14?'фильмов':a===1?'фильм':a>=2&&a<=4?'фильма':'фильмов'};
const detailType=ref<'movie'|'series'>('movie');
const detailIndex=ref(0);
const detailItems=computed(()=>isSeries.value?shows.value:movies.value);
const smartMedia=ref<'movies'|'series'>('movies');
const catalogMedia=ref<'movies'|'series'|'collection'>('movies');
const related=ref<MediaSummary[]>([]);
const relatedShows=ref<MediaSummary[]>([]);
const portalVersion='v1.10.0';

// Detail-only badge preference. Other screens keep the standard KLM chips.
type DetailBadgeStyle='standard'|'icon-dark'|'split'|'minimal';
const detailBadgeStyle=ref<DetailBadgeStyle>(
 (['standard','icon-dark','split','minimal'].includes(localStorage.getItem('klm_detail_badges')||'')
 ?localStorage.getItem('klm_detail_badges'):'standard') as DetailBadgeStyle
);
watch(detailBadgeStyle,style=>localStorage.setItem('klm_detail_badges',style));
const detailBadgeOptions=[
 {value:'standard',label:'Стандартные'},
 {value:'icon-dark',label:'Icon Dark'},
 {value:'split',label:'Split'},
 {value:'minimal',label:'Minimal'}
];
// Only use actual FR-Badges filenames, with a standard chip for unmapped metadata.
const frBadgeFiles:Record<string,string>={
 '4K':'4k.png','FULL HD':'1080p.png','1080p':'1080p.png','720p':'720p.png','LC':'res-720p.png','OPEN MATTE':'edit-open-matte.png',
 'SDR':'sdr.png','HDR':'hdr.png','HDR10':'hdr10.png','HDR10+':'hdr10plus.png',
 'DV':'dolby-vision.png','DOLBY VISION':'dolby-vision.png',
 'DV 7FEL':'dv-p7.png','DV 7MEL':'dv-p7.png','DV 8.1':'dv-p8.png',
 'HEVC':'hevc.png','H.265':'hevc.png','H.264':'avc.png','AVC':'avc.png',
 'VC-1':'vc1.png','VP9':'vp9.png','XVID':'xvid.png','DIVX':'divx.png',
 'MKV':'mkv.png','MP4':'mp4.png','AVI':'avi.png',
 'BDVM':'src-bluray.png','BDMV':'src-bluray.png',
 'M2TS':'src-remux.png','TS':'src-remux.png',
 'BLU-RAY':'source-bluray.png','UHD BLU-RAY':'source-uhd-bluray.png',
 'WEB-DL':'source-webdl.png','REMUX':'source-remux.png'
};
function badgeFile(tag:string):string|undefined{
 const v=String(tag||'').trim().toUpperCase();
 if(v.startsWith('DV ')&&v.includes('P7'))return 'dv-p7.png';
 if(v.startsWith('DV ')&&v.includes('P8'))return 'dv-p8.png';
 return frBadgeFiles[v] || (v.startsWith('DOLBY VISION')?'dolby-vision.png':undefined);
}
function frBadgeUrl(tag:string):string{
 const file=badgeFile(tag);
 if(!file||detailBadgeStyle.value==='standard')return '';
 const dir={'icon-dark':'Badges-Icon-Dark','split':'Badges-Split','minimal':'Badges-Minimal'}[detailBadgeStyle.value];
 return `/badges/${dir}/${file}`;
}
async function openDubbingEditorFromTable(m:any){
 // Keep the catalogue history/scroll snapshot, then open the selected media directly in edit mode.
 if(!await (isSeries.value?openShow(m):openMovie(m)))return;
 detailTab.value='audio';
 dubbingEdit.value=true;
 await nextTick();
 const panel=document.querySelector<HTMLElement>('.dubbings-panel');
 panel?.scrollIntoView({behavior:'smooth',block:'start'});
}

const runtimeInfo=ref<any>(null);
async function loadRuntimeInfo(){try{runtimeInfo.value=await api('/api/system/runtime')}catch{runtimeInfo.value=null}}
const routeReady=ref(false);
const releaseDialog=ref<HTMLElement|null>(null);
let releaseTrigger:HTMLElement|null=null;
const releaseModal=ref(false);
const activeReleaseVersion=ref(portalVersion);
const activeRelease=computed(()=>releaseHistory.find(r=>r.version===activeReleaseVersion.value)||releaseHistory[0]);
const activeReleaseItems=computed(()=>{
 const {items,notes}=activeRelease.value;
 return (items?.length?items:(notes??[]).map(text=>({kind:'change',text}))).slice(0,releasePreviewLimit);
});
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
 else if(releaseTrigger?.isConnected&&releaseTrigger!==document.body)releaseTrigger.focus();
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
const saveOverlay=ref<'idle'|'saving'|'saved'>('idle');
const seasonPage=computed(()=>Math.max(0,Math.floor(Math.max(0,availableSeasons.value.filter(n=>n>0).indexOf(seasonNum.value))/8)));
const seasonPages=computed(()=>Math.max(1,Math.ceil(availableSeasons.value.filter(n=>n>0).length/8)));
const visibleSeasonNumbers=computed(()=>[...availableSeasons.value.filter(n=>n===0),...availableSeasons.value.filter(n=>n>0).slice(seasonPage.value*8,(seasonPage.value+1)*8)]);
function handleMediaTabKey(event: KeyboardEvent) {
 const tabs = Array.from((event.currentTarget as HTMLElement).querySelectorAll<HTMLButtonElement>('[role="tab"]'));
 const current = tabs.indexOf(event.target as HTMLButtonElement);
 if (current < 0) return;
 const last = tabs.length - 1;
 const next = {
  ArrowLeft: current === 0 ? last : current - 1,
  ArrowRight: current === last ? 0 : current + 1,
  Home: 0,
  End: last,
 }[event.key];
 if (next === undefined) return;
 event.preventDefault();
 tabs[next].click();
 tabs[next].focus();
}
function stepSeasonPage(direction:number){const target=Math.max(0,Math.min(seasonPages.value-1,seasonPage.value+direction));const first=availableSeasons.value.filter(n=>n>0)[target*8];if(first!==undefined)seasonNum.value=first}
function fileContainer(item:any){const raw=decodeKodiPath(String(item?.file_path||''));if(!raw)return '';if(/\.mpls(?:[?#]|$)/i.test(raw)||/\/BDMV\//i.test(raw))return 'BDVM';const match=raw.match(/\.([a-z0-9]{2,6})(?:[?#]|$)/i);return match?match[1].toUpperCase():''}

const seasonDubbings=ref<SeasonDubbing[]>([]),seasonEdit=ref<number|null>(null),seasonDraft=ref<{name:string,dubbing_type:string}[]>([]),seasonSaveSuccess=ref(false);
const dubbings=ref<Dubbing[]>([]),dubbingEdit=ref(false),dubbingDraft=ref(''),dubbingSaving=ref(false);
function refreshAfterAudioImport(){
 if(selected.value)void loadDubbings().catch((cause:unknown)=>{error.value=cause instanceof Error?cause.message:String(cause)});
 if(section.value==='dashboard')void loadDashboard();
}
async function loadDubbings(){
 const id=selected.value?.id;
 if(!id)return;
 const request=detailRequest.value,type=detailType.value;
 if(type==='series'){
  const d=await api<Items<SeasonDubbing>>(`/api/dubbings/shows/${id}/seasons`);
  if(request!==detailRequest.value||selected.value?.id!==id)return;
  seasonDubbings.value=d.items;dubbings.value=[];
 }else{
  const d=await api<Items<Dubbing>>(`/api/dubbings/movie/${id}`);
  if(request!==detailRequest.value||selected.value?.id!==id)return;
  dubbings.value=d.items;seasonDubbings.value=[];
 }
}
const availableSeasons=computed(()=>[...new Set<number>((selected.value?.episodes||[]).flatMap(e=>e.season_number==null?[]:[e.season_number]))].sort((a,b)=>a-b));
const seasonDubbingEntries=(num:number)=>seasonDubbings.value.filter((d:any)=>Number(d.season_number)===num).map((d:any)=>({name:String(d.name),dubbing_type:String(d.dubbing_type||''),source:d.source}));
const seasonDubbingNames=(num:number)=>seasonDubbingEntries(num).map(d=>d.name);
function editSeason(num:number){seasonSaveSuccess.value=false;seasonEdit.value=seasonEdit.value===num?null:num;seasonDraft.value=seasonDubbings.value.filter(d=>d.season_number===num&&d.source!=='file').map(d=>({name:d.name,dubbing_type:d.dubbing_type||''}))}
async function saveSeasonDubbings(num:number){
 const show=selected.value;
 if(!show||dubbingSaving.value)return;
 const token=detailRequest.value;
 dubbingSaving.value=true;saveOverlay.value='saving';
 try{
  await api(`/api/dubbings/shows/${show.id}/seasons/${num}`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({entries:seasonDraft.value})});
  if(token!==detailRequest.value)return;
  await loadDubbings();
  if(token!==detailRequest.value)return;
  seasonSaveSuccess.value=true;
  for(const episode of show.episodes||[]){
   if(episode.season_number!=null)episode.dubbing_count=seasonDubbingNames(episode.season_number).length;
  }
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
  await api(`/api/dubbings/movie/${id}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})});
  if(token!==detailRequest.value)return;
  dubbingDraft.value='';
  await loadDubbings();
 }catch(e:any){if(token===detailRequest.value)error.value=e.message}
 finally{dubbingSaving.value=false}
}
const dubbingAction=ref<{mode:'rename'|'delete';dubbing:Dubbing}|null>(null);
const dubbingDialog=ref<HTMLElement|null>(null);
const dubbingNameInput=ref<HTMLInputElement|null>(null);
const dubbingNameDraft=ref('');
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
  hideDubbingActionTip();
 }
});
function openDubbingAction(mode:'rename'|'delete',dubbing:Dubbing,event:MouseEvent){
 if(dubbingActionPending.value)return;
 hideDubbingActionTip();
 dubbingActionTrigger=event.currentTarget as HTMLElement;
 dubbingActionError.value='';
 dubbingNameDraft.value=dubbing.name;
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
 if(mode==='rename'&&(!name||name===dubbing.name))return;
 const request=detailRequest.value;
 dubbingActionPending.value=true;
 dubbingActionError.value='';
 dubbingDialog.value?.focus({preventScroll:true});
 try{
  const url=`/api/dubbings/${dubbing.id}`;
  if(mode==='rename'){
   await api(url,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})});
  }else await api(url,{method:'DELETE'});
  if(request===detailRequest.value){
   dubbings.value=mode==='rename'
    ?dubbings.value.map(item=>item.id===dubbing.id?{...item,name}:item)
    :dubbings.value.filter(item=>item.id!==dubbing.id);
  }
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
const canFilterDuplicates=computed(()=>['movies','series'].includes(section.value)||
 (section.value==='catalog'&&catalogMedia.value!=='collection'));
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

const sectionNames:any={dashboard:'Главная',catalog:'Каталог',movies:'Фильмы',series:'Сериалы',new:'Новинки',watching:'Смотрим',cartoons:'Мультфильмы',anime:'Аниме',collections:'Коллекции','audio-scan':'Проверка озвучек',changelog:'История изменений'};
const sectionTitle=computed(()=>t(section.value==='catalog'?({movies:'Фильмы',series:'Сериалы',collection:'Коллекции'}[catalogMedia.value]):sectionNames[section.value]||'Каталог'));
const formatRuntime=(value:any)=>{if(value==null||String(value).trim()==='')return '';const raw=String(value).trim();if(/^(\d{1,2}:)?\d{1,2}:\d{2}$/.test(raw)){const parts=raw.split(':').map(Number);const minutes=parts.length===3?parts[0]*60+parts[1]:parts[0];return minutes>=60?t('{0} ч {1} мин', Math.floor(minutes/60), minutes%60):t('{0} мин', minutes);}if(!/^\d+(\.\d+)?$/.test(raw))return raw;const n=Number(raw);if(!Number.isFinite(n)||n<=0)return '';const minutes=n>300?Math.round(n/60):Math.round(n);return minutes>=60?t('{0} ч {1} мин', Math.floor(minutes/60), minutes%60):t('{0} мин', minutes)};
const decodeKodiPath=(value:any)=>{let s=String(value||'');if(!s)return '';if(s.startsWith('bluray://')){s=s.slice(9);if(s.endsWith('/'))s=s.slice(0,-1)}for(let i=0;i<2;i++){try{const decoded=decodeURIComponent(s);if(decoded===s)break;s=decoded}catch{break}}return s};
const codecLabel=(value:any)=>{const c=String(value||'').toLowerCase().replace(/[._\s-]/g,'');if(!c)return '';if(c.includes('hevc')||c.includes('h265')||c==='hev1')return c.includes('hevc')||c==='hev1'?'HEVC':'H.265';if(c.includes('h264')||c.includes('avc')||c==='avc1')return 'H.264';if(c.includes('vc1')||c==='wmv3')return 'VC-1';if(c.includes('av1')||c==='av01')return 'AV1';if(c.includes('vp9'))return 'VP9';if(c.includes('mpeg2'))return 'MPEG-2';if(c.includes('mpeg4')||c.includes('xvid')||c.includes('divx'))return 'MPEG-4';return String(value).trim().toUpperCase()};
const codecTags=(item:any)=>[...new Set(String(item?.video_codec||'').split(/[,;/]/).map(codecLabel).filter(Boolean))];
const dvProfile=(item:any)=>{const h=String(item?.hdr_detail||item?.hdr||'');const m=h.match(/(?:^|[^0-9])(?:7FEL|7MEL|8\.1|8\.2|8\.4|5|7|4)(?![0-9.])/i);return m?m[0].replace(/^[^0-9]*/,''):''};
function hasExplicitOpenMatte(item:any):boolean{
 // A Kodi tag or video version is authoritative; filenames remain a fallback.
 if(item?.open_matte===1||item?.open_matte===true||item?.open_matte==='1')return true;
 const metadata=[item?.title,item?.original_title,item?.file_path,item?.edition].filter(Boolean).join(' ');
 return /\bopen[\s._-]*matte\b/i.test(metadata);
}
const mediaQualityTags=(item:any)=>{const tags:string[]=[];const r=String(item?.resolution||'').toLowerCase();if(r==='4k')tags.push('4K');else if(r==='1080p')tags.push('FULL HD');else if(r&&r!=='—')tags.push('LC');tags.push(...hdrTags(item));const path=decodeKodiPath(item?.file_path).toLowerCase();for(const [pattern,label] of [[/web[ ._-]?dl/,'WEB-DL'],[/bluray|blu-ray|bdremux|bdrip/,'Blu-ray'],[/web[ ._-]?rip/,'WEBRip']] as const){if(pattern.test(path))tags.push(label)}if(detailType.value==='movie'&&hasExplicitOpenMatte(item))tags.push('OPEN MATTE');const raw=String(item?.video_codec||'').split(/[,;/]/).map((x:string)=>x.trim()).filter(Boolean);for(const c of raw){const label=codecLabel(c);if(label)tags.push(label)}return [...new Set(tags)]};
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
function clearFilters(){active.value=['new','watching','cartoons'].includes(section.value)?[section.value]:[];selectedYear.value='';seriesGenre.value='';movieGenre.value='';seriesSort.value='title';syncCatalogUrl();search()}
async function navigateDetail(direction:number){const a=detailItems.value;const i=a.findIndex((x:any)=>x.id===selected.value?.id);const next=i+direction;if(next<0||next>=a.length)return;detailIndex.value=next;try{if(!await (detailType.value==='series'?openShow(a[next],false):openMovie(a[next],false)))return;const q=new URLSearchParams(location.search);q.set('id',String(a[next].id));pushRoute('/catalog?'+q,true)}catch(e:any){error.value=e.message}}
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
const seriesYears=ref<number[]>([]);const seriesGenreOptions=ref<string[]>([]);
const selectedYear=ref('');
const movieGenre=ref('');
const movieYears=computed(()=>[...new Set(movies.value.map((m:any)=>Number(m.year)).filter(Boolean))].sort((a:number,b:number)=>b-a));
const movieGenres=computed(()=>[...new Set(movies.value.flatMap((m:any)=>String(m.genres||'').split(',').map((x:string)=>x.trim()).filter(Boolean)))].sort((a:string,b:string)=>a.localeCompare(b,'ru')));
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
 const base=[...keys,...(animeTable.value?['seasons','episodes']:[]),'dubbings'];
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
async function loadDashboard(showFeedback=false){
 if(dashboardLoading.value)return;
 if(dashboardRefreshTimer)clearTimeout(dashboardRefreshTimer);
 dashboardLoading.value=true;
 if(showFeedback)dashboardRefreshFeedback.value='running';
 try{
  dashboard.value=await api('/api/dashboard');
  if(showFeedback)dashboardRefreshFeedback.value='success';
 }catch(e:any){
  error.value=e.message;
  if(showFeedback)dashboardRefreshFeedback.value='error';
 }finally{
  dashboardLoading.value=false;
  if(showFeedback)dashboardRefreshTimer=setTimeout(()=>{dashboardRefreshFeedback.value='idle'},2200);
 }
}
function effectiveSearchQuery(){const q=query.value.trim();return q.length>=3?q:''}
async function loadCollections(append=false){const gen=requestGeneration.value;return loadCatalog('collections',append,async()=>{const d=await api<CatalogPage<Collection>>(`/api/collections?q=${encodeURIComponent(effectiveSearchQuery())}&page=${page.value}&per_page=50`);if(gen!==requestGeneration.value)return false;collections.value=append?[...collections.value,...d.items]:d.items;collectionTotal.value=d.total;collectionPages.value=d.pages;return true;})}
async function openCollection(c:any,history=true){const token=++detailRequest.value;error.value='';try{if(history){saveCatalogSnapshot();catalogueNavigationPending=true;}const detail=await fetchDetail<CollectionDetail>(`/api/collections/${c.id}`,token);if(token!==detailRequest.value)return false;collectionSelected.value=detail;loadCollectionBackdrop(detail);selected.value=null;if(history)pushRoute('/catalog?media=collection&id='+c.id);await nextTick();if(token!==detailRequest.value)return false;window.scrollTo({top:0,behavior:'instant'});return true;}catch(e){if(token===detailRequest.value){catalogueNavigationPending=false;error.value=e instanceof Error?e.message:String(e);}return false;}}
async function openCollectionMovie(m:any){
 const origin=collectionSelected.value?.id;
 if(origin&&collectionSelected.value){
  collectionReturnCache.set(Number(origin),collectionSelected.value);
  history.replaceState({...history.state,klmCollectionScrollY:window.scrollY},'',location.href);
 }
 // Keep the collection screen rendered while movie details load.
 // Otherwise the generic catalogue briefly flashes during the API request.
 // A collection movie is ONE history transition, not a generic catalogue
 // detail transition followed by replaceState. Keep the collection entry intact.
 catalogueNavigationPending=true;
 try{
  if(!await openMovie(m,false))return;
  collectionSelected.value=null;
  const q=new URLSearchParams({media:'movies',id:String(m.id)});
  if(origin)q.set('from',String(origin));
  pushRoute('/catalog?'+q);
 }finally{catalogueNavigationPending=false}
}
function backToCollections(){++detailRequest.value;if(goBackToPreviousCatalog())return;collectionBackdropRequest++;collectionBackdrop.value='';collectionBackdropReady.value=false;collectionSelected.value=null;selected.value=null;pushRoute('/catalog?media=collection')}
async function refresh(){error.value='';try{status.value=await api('/api/system/status');syncState.value=await api('/api/sync/status');if(syncState.value.local_count&&section.value==='dashboard'){await loadMovies();await loadShows();await loadCollections();}await loadDashboard()}catch(e:any){error.value=e.message}}
async function loadShows(append=false,quiet=false){const gen=requestGeneration.value;return loadCatalog('shows',append,async()=>{const params=new URLSearchParams({q:effectiveSearchQuery(),page:String(page.value),per_page:'48',filters:active.value.join(','),year:selectedYear.value,sort:seriesSort.value,desc:sortDesc.value?'1':'0',genre:seriesGenre.value});const d=await api<ShowPage<MediaSummary>>(`/api/shows?${params}`);if(gen!==requestGeneration.value)return false;shows.value=append?[...shows.value,...d.items]:d.items;showTotal.value=d.total;showPages.value=d.pages;seriesYears.value=d.years||[];seriesGenreOptions.value=d.genres||[];if(!append)updateDuplicateScan(Boolean(d.duplicates_scanning));return true;},quiet)}
async function openShow(s:any,history=true){const token=++detailRequest.value;error.value='';try{if(history){saveCatalogSnapshot();catalogueNavigationPending=true;}detailIndex.value=shows.value.findIndex(x=>x.id===s.id);const detail=await fetchDetail<MediaDetail>(`/api/shows/${s.id}`,token);if(token!==detailRequest.value)return false; detailType.value='series';selected.value=detail;relatedShows.value=[];dubbings.value=[];seasonDubbings.value=[];detailTab.value='description';seasonNum.value=selected.value.seasons?.some((s:any)=>s.number===1)?1:(selected.value.seasons?.find((s:any)=>s.number>0)?.number??0);dubbingEdit.value=false;seasonEdit.value=null;seasonDraft.value=[];if(history)pushRoute('/catalog?media=series'+(section.value==='anime'?'&smart=anime':'')+'&id='+s.id);await nextTick();if(token!==detailRequest.value)return false;window.scrollTo({top:0,behavior:'instant'});try{await loadDubbings()}catch(e){if(token===detailRequest.value)error.value=e instanceof Error?e.message:String(e)}if(token!==detailRequest.value)return false;try{const response=await api<Items<MediaSummary>>(`/api/shows/${s.id}/related`);if(token===detailRequest.value)relatedShows.value=response.items||[]}catch{if(token===detailRequest.value)relatedShows.value=[]}if(token!==detailRequest.value)return false;return true;}catch(e){if(token===detailRequest.value){catalogueNavigationPending=false;error.value=e instanceof Error?e.message:String(e);}return false;}}
async function loadMovies(append=false,quiet=false){const gen=requestGeneration.value;return loadCatalog('movies',append,async()=>{const d=await api<CatalogPage<MediaSummary>>(`/api/movies?q=${encodeURIComponent(effectiveSearchQuery())}&page=${page.value}&per_page=48&filters=${encodeURIComponent(active.value.join(','))}&sort=${sortField.value}&desc=${sortDesc.value?'1':'0'}&year=${encodeURIComponent(selectedYear.value)}&genre=${encodeURIComponent(movieGenre.value)}`);if(gen!==requestGeneration.value)return false;movies.value=append?[...movies.value,...d.items]:d.items;total.value=d.total;pages.value=d.pages;if(!append)updateDuplicateScan(Boolean(d.duplicates_scanning));return true;},quiet)}
async function doSync(){
 if(syncing.value)return;
 if(syncFeedbackTimer)clearTimeout(syncFeedbackTimer);
 if(syncSettleTimer)clearTimeout(syncSettleTimer);
 syncButtonSettling.value=false;
 syncing.value=true;syncFeedback.value='running';syncProgressVisible.value=true;error.value='';
 try{
  await api('/api/sync',{method:'POST'});
  page.value=1;
  await refresh();
  if(error.value)throw new Error(error.value);
  syncFeedback.value='success';
 }catch(e:any){error.value=e.message||t('Ошибка синхронизации');syncFeedback.value='error'}
 finally{
  syncing.value=false;
  syncFeedbackTimer=setTimeout(()=>{syncProgressVisible.value=false;syncButtonSettling.value=syncFeedback.value==='success';syncFeedback.value='idle';syncSettleTimer=setTimeout(()=>{syncButtonSettling.value=false},700)},4200);
 }
}
function search(){++detailRequest.value;highestLoadedPage=1;loadedStartPage=1;autoPageArmed=false;autoPageLastScrollY=window.scrollY;requestGeneration.value++;infiniteMode.value=false;expandedDubbing.value=null;page.value=1;syncCatalogUrl();if(isCollections.value)loadCollections();else if(isSeries.value)loadShows();else loadMovies()}
watch(query,(next,previous)=>{if(searchTimer)clearTimeout(searchTimer);if(!routeReady.value||restoring)return;if(next.trim().length<3&&previous.trim().length<3)return;searchTimer=setTimeout(()=>{if(!selected.value)search()},320)});
const groupedExpandedDubbings=computed(()=>{
 const groups=new Map<number,{name:string,dubbing_type:string}[]>();
 for(const d of expandedDubbingRows.value){
  const sn=Number(d.season??0);
  if(!groups.has(sn))groups.set(sn,[]);
  groups.get(sn)!.push({name:String(d.name),dubbing_type:String(d.type||'')});
 }
 return [...groups.entries()].sort((a,b)=>a[0]-b[0]).map(([season,names])=>({season,names}));
});
async function expandDubbing(m:any){const token=++expandedDubbingRequest;const key=(isSeries.value?'series:':'movie:')+m.id;if(expandedDubbing.value===key){closingDubbing.value=key;setTimeout(()=>{if(closingDubbing.value===key){expandedDubbing.value=null;closingDubbing.value=null}},340);return}closingDubbing.value=null;expandedDubbing.value=key;expandedDubbingRows.value=[];expandedDubbingLoading.value=true;try{if(isSeries.value){const d=await api(`/api/dubbings/shows/${m.id}/seasons`);if(token===expandedDubbingRequest&&expandedDubbing.value===key)expandedDubbingRows.value=(d.items||[]).map((x:any)=>({name:x.name,season:x.season_number,type:x.dubbing_type||''}))}else{const d=await api(`/api/dubbings/movie/${m.id}`);if(token===expandedDubbingRequest&&expandedDubbing.value===key)expandedDubbingRows.value=(d.items||[]).map((x:any)=>({name:x.name,season:null,type:''}))}}catch(e:any){if(token===expandedDubbingRequest&&expandedDubbing.value===key)error.value=e.message}finally{if(token===expandedDubbingRequest)expandedDubbingLoading.value=false}}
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
 syncCatalogUrl();search();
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
 selectedYear.value='';seriesGenre.value='';movieGenre.value='';seriesSort.value='title';if(s==='watching'){sortField.value='title';sortDesc.value=false;}section.value=s;
 smartMedia.value=s==='anime'||s==='series'?'series':'movies';
 catalogMedia.value=s==='collections'?'collection':(['series','anime'].includes(s)?'series':'movies');
 if(s==='audio-scan'){selected.value=null;collectionSelected.value=null;if(record)pushRoute('/audio-scan');return}
 if(s==='dashboard')loadDashboard();if(s==='changelog'){selected.value=null;collectionSelected.value=null;pushRoute('/changelog');return}selected.value=null;collectionSelected.value=null;query.value='';page.value=1;
 active.value=['new','watching','cartoons'].includes(s)?[s]:s==='anime'?['animated']:[];
 // Route restoration must never create another history entry or start an
 // unfiltered page-1 fetch before the URL parameters have been restored.
 if(record)search();
}
async function openMovie(m:any,history=true){const token=++detailRequest.value;error.value='';try{if(history){saveCatalogSnapshot();catalogueNavigationPending=true;}detailIndex.value=movies.value.findIndex(x=>x.id===m.id);const detail=await fetchDetail<MediaDetail>(`/api/movies/${m.id}`,token);if(token!==detailRequest.value)return false; detailType.value='movie';selected.value=detail;related.value=[];dubbings.value=[];seasonDubbings.value=[];detailTab.value='description';dubbingEdit.value=false;if(history)pushRoute('/catalog?media=movies'+(['new','watching','cartoons'].includes(section.value)?'&smart='+section.value:'')+'&id='+m.id);await nextTick();if(token!==detailRequest.value)return false;window.scrollTo({top:0,behavior:'instant'});try{await loadDubbings()}catch(e){if(token===detailRequest.value)error.value=e instanceof Error?e.message:String(e)}if(token!==detailRequest.value)return false;try{const response=await api<Items<MediaSummary>>(`/api/movies/${m.id}/related`);if(token===detailRequest.value)related.value=response.items||[]}catch{if(token===detailRequest.value)related.value=[]}if(token!==detailRequest.value)return false;return true;}catch(e){if(token===detailRequest.value){catalogueNavigationPending=false;error.value=e instanceof Error?e.message:String(e);}return false;}}
const chartColors=['var(--chart-series-blue)','var(--chart-series-teal)','var(--chart-series-orange)','var(--chart-series-violet)','var(--chart-series-pink)','var(--chart-series-slate)','var(--chart-series-cyan)','var(--chart-series-lilac)','var(--chart-series-lime)','var(--chart-series-gold)'];
// Snapshot rating distribution. Three exclusive categories; unrated titles are excluded from the line chart.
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
      el.style.setProperty('--reveal-delay',`${Math.max(0,index)%6*95}ms`);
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
const dubbingActionTip=ref<{text:string,x:number,y:number}|null>(null);
function showDubbingActionTip(event:MouseEvent|FocusEvent){
 const label=(event.currentTarget as HTMLElement).getAttribute('aria-label');
 const position=event instanceof MouseEvent?cursorTipFromMouse(event,210):cursorTipFromKeyboardFocus(event,210);
 if(label&&position)dubbingActionTip.value={text:label,...position};
}
function hideDubbingActionTip(){dubbingActionTip.value=null;}
const heatmapTip=ref<{text:string,x:number,y:number}|null>(null);
function showHeatmapTip(event:MouseEvent|FocusEvent,year:number,count:number){
 const p=event instanceof MouseEvent?cursorTipFromMouse(event,210):cursorTipFromKeyboardFocus(event,210);
 if(!p)return;
 heatmapTip.value={text:t('{0} год · {1} фильмов', year, count),x:p.x,y:p.y};
}
function hideHeatmapTip(){heatmapTip.value=null}
const genreTip=ref<{text:string,x:number,y:number}|null>(null);
function showGenreTip(event:MouseEvent|FocusEvent,name:string,count:number){
 const p=event instanceof MouseEvent?cursorTipFromMouse(event,210):cursorTipFromKeyboardFocus(event,210);
 if(!p)return;
 genreTip.value={text:t('{0} · {1} фильмов', decadeLabel(genreLabel(name)), count),x:p.x,y:p.y};
}
function hideGenreTip(){genreTip.value=null}

const releaseYears=computed<{name:number,value:number}[]>(()=>dashboard.value?.release_years||[]);
const releaseYearCounts=computed<Record<number,number>>(()=>Object.fromEntries(releaseYears.value.map((item:any)=>[Number(item.name),Number(item.value)])));
const releaseYearMax=computed(()=>Math.max(1,...releaseYears.value.map((item:any)=>Number(item.value))));
const releaseYearTotal=computed(()=>releaseYears.value.reduce((sum:number,item:any)=>sum+Number(item.value),0));
const releaseHeatmap=computed(()=>{
  const years=releaseYears.value.map((item:any)=>Number(item.name)).filter(Number.isFinite);
  if(!years.length)return [];
  const start=Math.floor(Math.min(...years)/10)*10;
  const end=Math.ceil((Math.max(...years)+1)/10)*10-1;
  return Array.from({length:Math.ceil((end-start+1)/10)},(_,i)=>({
    decade:start+i*10,
    years:Array.from({length:10},(_,j)=>{
      const year=start+i*10+j,count=releaseYearCounts.value[year]||0;
      return {year,count,intensity:count?Math.max(1,Math.min(5,Math.ceil(count/releaseYearMax.value*5))):0};
    })
  }));
});
const ratingColors:Record<string,string>={movies:'var(--chart-rating-movie)',series:'var(--chart-rating-series)',animation:'var(--chart-rating-animation)'};
const ratingEnabled=ref<string[]>(['movies','series','animation']);
type RatingGroup = {key:string;label:string;count:number;rated:number;buckets:number[]};
const ratingHover=ref<number|null>(null);
const ratingSelected=ref<number|null>(null);
const ratingRange=computed(()=>ratingHover.value??ratingSelected.value);
const ratingGroups=computed<RatingGroup[]>(()=>dashboard.value?.rating_comparison||[]);
const ratingTotal=computed(()=>ratingGroups.value.reduce((sum,group)=>sum+group.count,0));
const visibleRatingGroups=computed(()=>ratingGroups.value.filter(group=>ratingEnabled.value.includes(group.key)));
const ratingTicks=computed(()=>{
 const peak=Math.max(0,...visibleRatingGroups.value.flatMap(group=>group.buckets));
 const step=Math.max(1,Math.ceil(peak/4));
 return [4*step,3*step,2*step,step,0];
});
function ratingRangeLabel(index:number){
 const counts=visibleRatingGroups.value.map(group=>t(group.label)+': '+(group.buckets[index]??0));
 return t('Оценка ')+index+'–'+(index+1)+'. '+counts.join(', ');
}
function ratingToggle(key:string){ratingEnabled.value=ratingEnabled.value.includes(key)?ratingEnabled.value.filter(x=>x!==key):[...ratingEnabled.value,key]}

const hdrHover=ref<number|null>(null);
const mediaPieHover=ref<number|null>(null);
function donutSlices(items:any[]){
 const total=items.reduce((sum:number,x:any)=>sum+Number(x.value??x.count??0),0);
 let offset=0;
 return items.map((item:any,i:number)=>{const pct=total?100*Number(item.value??item.count??0)/total:0;const slice={...item,index:i,pct,offset};offset+=pct;return slice});
}
// Draw each ring sector as a filled SVG path; unlike overlapping stroked circles,
// this has exact radial boundaries and remains stable when hovering.
function donutSectorPath(startPercent:number,endPercent:number){
 const cx=50,cy=50,outer=49,inner=27;
 const start=startPercent*3.6-90,end=endPercent*3.6-90;
 const rad=(a:number)=>a*Math.PI/180;
 const point=(r:number,a:number)=>`${(cx+r*Math.cos(rad(a))).toFixed(5)} ${(cy+r*Math.sin(rad(a))).toFixed(5)}`;
 const sweep=end-start,large=sweep>180?1:0;
 // A full circle needs two arcs; a single SVG arc with equal endpoints is invisible.
 if(sweep>=359.999){const mid=start+180;return `M ${point(outer,start)} A ${outer} ${outer} 0 1 1 ${point(outer,mid)} A ${outer} ${outer} 0 1 1 ${point(outer,end)} L ${point(inner,end)} A ${inner} ${inner} 0 1 0 ${point(inner,mid)} A ${inner} ${inner} 0 1 0 ${point(inner,start)} Z`}
 if(sweep<=0)return '';
 return `M ${point(outer,start)} A ${outer} ${outer} 0 ${large} 1 ${point(outer,end)} L ${point(inner,end)} A ${inner} ${inner} 0 ${large} 0 ${point(inner,start)} Z`;
}
const hdrSlices=computed(()=>donutSlices(dashboard.value?.hdr||[]));
const hdrTotal=computed(()=>hdrSlices.value.reduce((sum,item)=>sum+Number(item.value),0));
const hdrPercent=computed(()=>new Intl.NumberFormat(locale.value,{maximumFractionDigits:1}));

const mediaSlices=computed(()=>donutSlices(ratingGroups.value.map((g:any)=>({...g,value:g.count}))));
const dashboardCards=computed(()=>[{label:'Фильмы в Kodi',value:dashboard.value?.live?.movies},{label:'Сериалы',value:dashboard.value?.live?.shows},{label:'Эпизоды',value:dashboard.value?.live?.episodes},{label:'4K',value:metric('resolution','4K')},{label:'Full HD · 1080p',value:metric('resolution','1080p')},{label:'Аудиодорожек',value:dashboard.value?.audio_tracks_total},{label:'Просмотрено',value:dashboard.value?.watched},{label:'Не просмотрено',value:dashboard.value?.unwatched}]);
function dashboardToCatalog(group:string,label:string){
 go('movies');const value=label.toLowerCase();let filter=['4k','1080p','lc','dolbyvision','hdr','hdr10','hdr10plus','hevc','h264','h265','vc1','av1'].includes(value)?value:'';
 if(group==='resolution'&&!filter)filter=value==='4k'?'4k':value==='1080p'?'1080p':value==='720p'||value.includes('другое')||value.includes('низкое')?'lc':'';
 if(group==='hdr')filter=value==='sdr'||value.startsWith('sdr /')?'sdr':(value.includes('dolby')||/^dv\b/.test(value))?'dolbyvision':value.includes('hdr10+')?'hdr10plus':value.includes('hdr10')?'hdr10':value==='hlg'?'hdr':value==='hdr'?'hdr':'';
 if(group==='genres'){movieGenre.value=label;syncCatalogUrl();search();return}
 if(group==='codecs')filter=value.includes('hevc')?'hevc':value.includes('h.265')?'h265':value.includes('h.264')?'h264':value.includes('av1')?'av1':value.includes('vc-1')?'vc1':'';
 if(filter){active.value=[filter];syncCatalogUrl();search()}
}
const sortField=ref('title'),sortDesc=ref(false);
const openTableFilter=ref<'year'|'genres'|null>(null);
function toggleTableFilter(k:'year'|'genres'){openTableFilter.value=openTableFilter.value===k?null:k}
function applyTableFilter(){openTableFilter.value=null;page.value=1;syncCatalogUrl();search()}
function resetTableFilter(k:'year'|'genres'){if(k==='year')selectedYear.value='';else if(isSeries.value)seriesGenre.value='';else movieGenre.value='';applyTableFilter()}
function sortTableYear(desc:boolean){sortField.value='year';sortDesc.value=desc;if(isSeries.value)seriesSort.value='year';openTableFilter.value=null;syncCatalogUrl();search()}
function sortTableBy(k:string){if(sortField.value===k)sortDesc.value=!sortDesc.value;else{sortField.value=k;sortDesc.value=k!=='title'}if(isSeries.value){seriesSort.value=['rating','year','resolution'].includes(k)?k:'title'}syncCatalogUrl();search()}
// The backend sorts the entire filtered dataset before pagination. Never re-sort only the current page.
const sortedCatalogItems=computed(()=>isSeries.value?shows.value:movies.value);
const replacementCandidates=computed(()=>dashboard.value?.replacement_candidates||[]);
const replacementFilter=ref<'all'|'resolution'|'codec'|'missing'>('all');
function reasonCategory(reason:string){const r=reason.toLowerCase();return r.includes('ниже')||r.includes('разрешени')?'resolution':r.includes('устаревш')||r.includes('кодек')?'codec':'missing'}
const replacementFiltered=computed(()=>replacementFilter.value==='all'?replacementCandidates.value:replacementCandidates.value.filter((m:any)=>(m.reasons||[]).some((r:string)=>reasonCategory(r)===replacementFilter.value)));
const replacementPage=ref(1);
const replacementPageSize=8;
const replacementPages=computed(()=>Math.max(1,Math.ceil(replacementFiltered.value.length/replacementPageSize)));
const replacementVisible=computed(()=>replacementFiltered.value.slice((replacementPage.value-1)*replacementPageSize,replacementPage.value*replacementPageSize));
watch([replacementCandidates,replacementFilter],()=>{replacementPage.value=1});
const replacementBreakdown=computed(()=>([{label:'Низкое разрешение',kind:'resolution'},{label:'Устаревший кодек',kind:'codec'},{label:'Не хватает данных',kind:'missing'}] as const).map(item=>({...item,count:replacementCandidates.value.filter((m:any)=>(m.reasons||[]).some((r:string)=>reasonCategory(r)===item.kind)).length})).filter(item=>item.count>0));
function reasonKind(reason:string){return 'reason-'+reasonCategory(reason)}
const audioTop=(key:string)=>(dashboard.value?.[key]||[]).slice(0,4);
const audioRest=(key:string)=>(dashboard.value?.[key]||[]).slice(4);
const libraryInsights=computed(()=>[
 {label:'Кандидаты на замену',value:dashboard.value?.replacement_total||0,description:'Перейти к списку проверки',action:'replacements',icon:'replacements'},
 {label:'С озвучками',value:dashboard.value?.movies_with_dubbings??0,description:'Фильмов с сохранёнными озвучками',action:'overview',icon:'withDub'},
 {label:'Без озвучки',value:dashboard.value?.movies_without_dubbings??0,description:'Фильмов без сохранённых озвучек',action:'overview',icon:'withoutDub'},
 {label:'Без оценки',value:dashboard.value?.missing_rating||0,description:'Не заполнен рейтинг Kodi',action:'overview',icon:'unrated'},
 {label:'В коллекциях',value:dashboard.value?.movies_in_collections??0,description:'Фильмов, входящих в коллекции Kodi',action:'collections',icon:'inCollections'},
 {label:'Вне коллекций',value:dashboard.value?.movies_without_collections??0,description:'Фильмов без коллекции Kodi',action:'overview',icon:'outCollections'},
 {label:'Не просмотрено',value:dashboard.value?.unwatched||0,description:'По данным просмотров Kodi',action:'overview',icon:'unwatched'},
 {label:'Проверено видео',value:dashboard.value?.cached_movies||0,description:'Фильмов в локальном снимке',action:'sync',icon:'checked'}
]);
function insightAction(action:string){if(action==='collections'){go('collections');return}if(action==='replacements')document.getElementById('replacement-queue')?.scrollIntoView({behavior:'smooth',block:'start'});else document.getElementById('quality-overview')?.scrollIntoView({behavior:'smooth',block:'start'})}

function metric(key:string,name:string){return dashboard.value?.[key]?.find((x:any)=>x.name===name)?.value??0}
function maxValue(items:any[]){return Math.max(1,...(items||[]).map((x:any)=>x.value))}
const hasLocal=computed(()=>Number(syncState.value?.local_count||0)>0);
const showSdrTag=(item:any)=>!hasHdrValue(item);
const hasHdrValue=(item:any)=>{const v=String(item?.hdr||'').trim();return !!v&&!['—','-','none','null','undefined','sdr','unknown','неизвестно'].includes(v.toLowerCase())};
const hdrTags=(m:any)=>{const s=String(m.hdr||'').toLowerCase();const a=[];if(s.includes('dolby')||s.includes('dovi'))a.push('DV'+(dvProfile(m)?' '+dvProfile(m):''));if(s.includes('hdr10+')||s.includes('hdr10plus'))a.push('HDR10+');else if(s.includes('hdr10'))a.push('HDR10');else if(s.includes('hdr'))a.push('HDR');if(s.includes('hlg'))a.push('HLG');return a};
// Visual thresholds only; rating values come unchanged from Kodi.
function ratingTone(value:unknown):string{
 const n=Number(value);
 if(value===null||value===undefined||value===''||!Number.isFinite(n)||n<=0)return 'rating-unrated';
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
 if(tone==='rating-outstanding')return Gem;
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
function value(m:any,k:string,i:number){if(k==='number')return (loadedStartPage-1)*48+i+1;if(k==='year')return m.year||'—';if(k==='genres')return m.genres||'—';if(k==='rating')return ratingLabel(m.rating);return m[k]||'—'}
function pushRoute(path:string,replace=false){
 if(location.pathname+location.search===path)return;
 if(replace)history.replaceState({...history.state},'',path);
 else history.pushState({klmDetailFromCatalog:!!new URLSearchParams(path.split('?')[1]||'').get('id')},'',path);
}
function syncCatalogUrl(replace=false){
 if(section.value==='dashboard'){pushRoute('/dashboard');return}
 if(section.value==='changelog'){pushRoute('/changelog');return}
 const qs=new URLSearchParams();qs.set('media',isCollections.value?'collection':isSeries.value?'series':'movies');
 if(['new','watching','anime','cartoons'].includes(section.value))qs.set('smart',section.value);
 const defaults=['new','watching','cartoons'].includes(section.value)?[section.value]:section.value==='anime'?['animated']:[];
 const extras=active.value.filter(x=>!defaults.includes(x));if(extras.length)qs.set('filters',extras.join(','));
 if(effectiveSearchQuery())qs.set('q',effectiveSearchQuery());if(page.value>1)qs.set('page',String(page.value));
 if(selectedYear.value)qs.set('year',selectedYear.value);
 if(isSeries.value&&seriesGenre.value)qs.set('genre',seriesGenre.value);if(!isSeries.value&&movieGenre.value)qs.set('genre',movieGenre.value);
 if(isSeries.value&&seriesSort.value!=='title')qs.set('sort',seriesSort.value);if(!isSeries.value&&sortField.value!=='title')qs.set('sort',sortField.value);if(sortDesc.value)qs.set('desc','1');
 pushRoute('/catalog?'+qs,replace);
}
function backToCatalog(){++detailRequest.value;if(goBackToPreviousCatalog())return;const params=new URLSearchParams(location.search);const origin=params.get('from');const smart=params.get('smart');selected.value=null;collectionSelected.value=null;
 if(origin&&/^\d+$/.test(origin)){section.value='collections';catalogMedia.value='collection';openCollection({id:Number(origin)});return}
 if(smart&&['new','watching','cartoons','anime'].includes(smart)){go(smart);return}
  if(detailType.value==='series'){section.value='catalog';catalogMedia.value='series'}
 else if(!isCollections.value){section.value='catalog';catalogMedia.value='movies'}
 syncCatalogUrl();search();
}
let restoring=false;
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
 if(first==='dashboard'||first===''){go('dashboard',false);return}
 if(first==='audio-scan'){go('audio-scan',false);return}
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
 if(media==='collection')smart='';
 if(smart==='anime')media='series';if(smart==='cartoons')media='movies';
 go(smart||({movies:'movies',series:'series',collection:'collections'} as Record<string,string>)[media],false);
 catalogMedia.value=media as 'movies'|'series'|'collection';smartMedia.value=media==='series'?'series':'movies';
 const filters=params.get('filters');if(filters){const incoming=filters.split(',').filter(value=>value&&(value!=='duplicates'||canFilterDuplicates.value));const hdrKeys=['sdr','hdr','hdr10','hdr10plus','dolbyvision'];const chosen=incoming.find(x=>hdrKeys.includes(x));active.value=[...active.value,...incoming.filter(x=>!hdrKeys.includes(x)||x===chosen)];}
 query.value=params.get('q')||'';infiniteMode.value=false;page.value=Math.max(1,Number(params.get('page'))||1);highestLoadedPage=page.value;loadedStartPage=page.value;selectedYear.value=params.get('year')||'';seriesGenre.value=media==='series'?(params.get('genre')||''):'';movieGenre.value=media==='movies'?(params.get('genre')||''):'';seriesSort.value=params.get('sort')||'title';sortField.value=['title','rating','year','resolution'].includes(params.get('sort')||'')?(params.get('sort')||'title'):'title';sortDesc.value=params.get('desc')==='1';
 const canonical=new URLSearchParams();canonical.set('media',media);if(smart)canonical.set('smart',smart);
 const restoredFilters=filters?.split(',').filter(value=>value!=='duplicates'||canFilterDuplicates.value).join(',');
 if(restoredFilters)canonical.set('filters',restoredFilters);if(effectiveSearchQuery())canonical.set('q',effectiveSearchQuery());if(page.value>1)canonical.set('page',String(page.value));if(selectedYear.value)canonical.set('year',selectedYear.value);
 if(seriesGenre.value||movieGenre.value)canonical.set('genre',seriesGenre.value||movieGenre.value);if((media==='series'?seriesSort.value:sortField.value)!=='title')canonical.set('sort',media==='series'?seriesSort.value:sortField.value);if(sortDesc.value)canonical.set('desc','1');
 if(id&&/^\d+$/.test(id))canonical.set('id',id);
 pushRoute('/catalog?'+canonical,true);
 if(media==='collection'){
   if(id&&/^\d+$/.test(id)&&collectionReturnCache.has(Number(id))){
     collectionSelected.value=collectionReturnCache.get(Number(id))??null;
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
   await loadMovies();if(id&&/^\d+$/.test(id))await openMovie({id:Number(id)},false);
 }
 }catch(e:any){error.value=e.message||String(e)}finally{restoring=false}
}
watch(isSeries,()=>loadAvailableCodecs());
onMounted(async()=>{systemTheme.addEventListener('change',updateTheme);history.scrollRestoration='manual';window.addEventListener('scroll',armAutoPagination,{passive:true});try{await restoreRoute()}finally{routeReady.value=true}window.addEventListener('popstate',restoreRoute);await refresh();void loadRuntimeInfo();await loadAvailableCodecs();if(localStorage.getItem('klm_last_seen_release')!==portalVersion){activeReleaseVersion.value=portalVersion;releaseModal.value=true}});
onBeforeUnmount(()=>{systemTheme.removeEventListener('change',updateTheme);clearTimeout(duplicateTimer);clearTimeout(navigationProgressTimer);if(dashboardRefreshTimer)clearTimeout(dashboardRefreshTimer);window.removeEventListener('scroll',armAutoPagination);window.removeEventListener('popstate',restoreRoute);autoPageObserver?.disconnect();sharedRevealObserver?.disconnect();castRevealObserver?.disconnect();dashboardRevealObserver?.disconnect();tableRevealObserver?.disconnect();});
</script>
<template><div class="app"><div class="navigation-progress" :data-phase="navigationProgress" :aria-hidden="navigationProgress==='idle'" role="progressbar" :aria-label="t('Загрузка страницы')"></div><aside><a class="brand" href="/dashboard" @click.prevent="go('dashboard')" :aria-label="t('На главную — Kodi Library Manager')"><span class="brand-art"><img class="brand-logo" src="/klm-logo.png" alt=""><span class="brand-version">{{portalVersion}}</span></span><div class="brand-caption"><small class="brand-name-chip">Kodi Library Manager</small></div></a><nav :aria-label="t('Разделы медиатеки')">
 <a href="/dashboard" :aria-label="t('Главная')" :aria-current="(section==='dashboard')?'page':undefined" :class="{active:section==='dashboard'}" @click.prevent="go('dashboard')"><span class="nav-icon nav-dash"><House class="klm-icon" :size="18" aria-hidden="true" /></span><span>{{ t('Главная') }}</span></a>

 <a href="/catalog?media=movies" :aria-label="t('Фильмы')" :aria-current="(section==='movies'||section==='catalog'&&!isSeries)?'page':undefined" :class="{active:section==='movies'||section==='catalog'&&!isSeries}" @click.prevent="go('movies')"><span class="nav-icon nav-catalog"><Film class="klm-icon" :size="18" aria-hidden="true" /></span><span>{{ t('Фильмы') }}</span></a>
 <a href="/catalog?media=series" :aria-label="t('Сериалы')" :aria-current="(section==='series'||section==='catalog'&&isSeries)?'page':undefined" :class="{active:section==='series'||section==='catalog'&&isSeries}" @click.prevent="go('series')"><span class="nav-icon nav-series"><Tv class="klm-icon" :size="18" aria-hidden="true" /></span><span>{{ t('Сериалы') }}</span></a>
 <a href="/catalog?media=collection" :aria-label="t('Коллекции')" :aria-current="(section==='collections'||(section==='catalog'&&catalogMedia==='collection'))?'page':undefined" :class="{active:section==='collections'||(section==='catalog'&&catalogMedia==='collection')}" @click.prevent="go('collections')"><span class="nav-icon nav-collections"><Layers3 class="klm-icon" :size="18" aria-hidden="true" /></span><span>{{ t('Коллекции') }}</span></a>
 <span class="nav-heading">{{ t('УМНЫЕ ФИЛЬТРЫ') }}</span>
 <a href="/catalog?media=movies&amp;smart=watching" :aria-label="t('Смотрим')" :aria-current="(section==='watching')?'page':undefined" :class="{active:section==='watching'}" @click.prevent="go('watching')"><span class="nav-icon nav-watching"><CirclePlay class="klm-icon" :size="18" aria-hidden="true" /></span><span>{{ t('Смотрим') }}</span></a>
 <a href="/catalog?media=movies&amp;smart=new" :aria-label="t('Новинки')" :aria-current="(section==='new')?'page':undefined" :class="{active:section==='new'}" @click.prevent="go('new')"><span class="nav-icon nav-new"><Sparkles class="klm-icon" :size="18" aria-hidden="true" /></span><span>{{ t('Новинки') }}</span></a>
 <a href="/catalog?media=series&amp;smart=anime" :aria-label="t('Аниме')" :aria-current="(section==='anime')?'page':undefined" :class="{active:section==='anime'}" @click.prevent="go('anime')"><span class="nav-icon nav-anime"><Star class="klm-icon" :size="18" aria-hidden="true" /></span><span>{{ t('Аниме') }}</span></a>
 <a href="/catalog?media=movies&amp;smart=cartoons" :aria-label="t('Мультфильмы')" :aria-current="(section==='cartoons')?'page':undefined" :class="{active:section==='cartoons'}" @click.prevent="go('cartoons')"><span class="nav-icon nav-cartoons"><Palette class="klm-icon" :size="18" aria-hidden="true" /></span><span>{{ t('Мультфильмы') }}</span></a>
 </nav><div class="sidebar-footer"><a class="changelog-nav" :aria-label="t('История изменений')" :aria-current="section==='changelog'?'page':undefined" :class="{active:section==='changelog'}" href="/changelog" @click.prevent="go('changelog')"><ScrollText class="klm-icon" :size="18" aria-hidden="true" /><span>{{ t('История изменений') }}</span></a><a class="icons-credit" href="https://lucide.dev" target="_blank" rel="noopener noreferrer">{{ t('Иконки: Lucide · ISC') }}</a></div></aside><main :aria-busy="navigationLoading"><template v-if="routeReady"><header><div><h1 tabindex="-1">{{sectionTitle}}</h1><p>{{section==='new'?t('Добавлено в Kodi за последние 30 дней'):section==='watching'?t('Фильмы и сериалы с точкой продолжения просмотра'):section==='cartoons'?t('Мультфильмы из медиатеки Kodi'):section==='anime'?t('Анимационные сериалы из медиатеки Kodi'):section==='collections'?t('{0} коллекций · минимум два фильма в каждой', collectionTotal):section==='movies'||(section==='catalog'&&catalogMedia==='movies')?t('{0} фильмов в медиатеке Kodi', total):section==='series'||(section==='catalog'&&catalogMedia==='series')?t('{0} сериалов в медиатеке Kodi', showTotal):section==='audio-scan'?t('Извлечение названий аудиодорожек из файлов медиатеки'):section==='changelog'?t('Все изменения Kodi Library Manager — от новой версии к первой'):t('Локальная копия медиатеки Kodi')}}</p></div><div class="header-actions"><span v-if="section==='dashboard'" class="pill kodi-connection" :class="status?.connected?'good':''"><Database class="klm-icon" :size="16" :stroke-width="1.9" aria-hidden="true"/><span>{{status===null&&!error?t('Проверяем подключение…'):status?.connected?t('Kodi подключен'):t('Нет подключения')}}</span><Check v-if="status?.connected" class="klm-icon kodi-connection-check" :size="17" :stroke-width="2.2" aria-hidden="true"/><CircleAlert v-else class="klm-icon" :size="17" aria-hidden="true"/></span><div class="theme-switch language-switch" role="group" :aria-label="t('Язык интерфейса')">
  <button type="button" lang="ru" :class="{chosen:language==='ru'}" :aria-pressed="language==='ru'" aria-label="Русский" @click="setLanguage('ru')">RUS</button>
  <button type="button" lang="en" :class="{chosen:language==='en'}" :aria-pressed="language==='en'" aria-label="English" @click="setLanguage('en')">ENG</button>
</div><div class="theme-switch" role="group" :aria-label="t('Тема интерфейса')"><button type="button" :class="{chosen:themeMode==='light'}" :aria-pressed="themeMode==='light'" :aria-label="t('Светлая тема')" @click="applyTheme('light')"><Sun class="klm-icon" :size="18" aria-hidden="true" /></button><button type="button" :class="{chosen:themeMode==='dark'}" :aria-pressed="themeMode==='dark'" :aria-label="t('Тёмная тема')" @click="applyTheme('dark')"><Moon class="klm-icon" :size="18" aria-hidden="true" /></button><button type="button" :class="{chosen:themeMode==='system'}" :aria-pressed="themeMode==='system'" :aria-label="t('Системная тема')" @click="applyTheme('system')"><Monitor class="klm-icon" :size="18" aria-hidden="true" /></button></div></div></header>
<AudioScan :visible="section==='audio-scan'" @open="section!=='audio-scan'&&go('audio-scan')" @applied="refreshAfterAudioImport"/>
<template v-if="section!=='audio-scan'"><section v-if="section==='dashboard'" class="summary"><div class="klm-summary-stat"><small>{{ t('Фильмов в Kodi') }}</small><strong>{{status?.movie_count??'—'}}</strong></div><div class="klm-summary-stat"><small>{{ t('В локальном каталоге') }}</small><strong>{{syncState?.local_count??0}}</strong></div><div class="klm-summary-stat klm-summary-date"><small>{{ t('Последняя синхронизация') }}</small><strong class="date">{{syncState?.last_sync?new Date(syncState.last_sync).toLocaleString(locale):t('Ещё не выполнялась')}}</strong></div><div class="klm-sync-control" :class="['klm-sync-'+syncFeedback,{'klm-sync-settling':syncButtonSettling}]">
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
<div v-if="section==='dashboard'" class="dashboard-audio-scan"><a class="release-secondary" href="/audio-scan" @click.prevent="go('audio-scan')"><Headphones :size="17" aria-hidden="true"/>{{t('Проверка озвучек')}}</a></div>
 <section v-if="section==='dashboard'" class="klm-platform-grid" :aria-label="t('Технологии и сервер Kodi Library Manager')">
  <article class="klm-platform-card klm-platform-stack">
   <div class="klm-platform-icon"><Code2 :size="26" :stroke-width="1.8" aria-hidden="true" /></div>
   <div class="klm-platform-content"><div class="klm-platform-kicker">{{ t('ТЕХНОЛОГИИ') }}</div><h3>{{ t('На чём работает KLM') }}</h3>
    <div class="klm-platform-parts"><div><span>{{ t('Фронтенд') }}</span><strong>Vue 3 · TypeScript · Vite 7</strong><small>{{ t('Интерфейс и Nginx') }}</small></div><div><span>{{ t('Бэкенд') }}</span><strong>FastAPI · Python 3.13</strong><small>{{ t('MariaDB Kodi · локальная SQLite') }}</small></div></div>
   </div>
  </article>
  <article class="klm-platform-card klm-platform-host">
   <div class="klm-platform-icon"><ServerCog :size="26" :stroke-width="1.8" aria-hidden="true" /></div>
   <div class="klm-platform-content"><div class="klm-platform-kicker">{{ t('ИНФРАСТРУКТУРА') }}</div><h3>{{ t('Сервер медиатеки') }}</h3>
    <div class="klm-platform-parts"><div><span>{{ t('Развёртывание') }}</span><strong>{{ t('Docker · NAS / сервер') }}</strong><small>{{runtimeInfo?.architecture||t('Архитектура определяется…')}} · Linux</small></div><div><span>{{ t('Аппаратная платформа') }}</span><strong>{{runtimeInfo?.cpu_model||t('Характеристики загружаются…')}}</strong><small>{{runtimeInfo?.logical_cpus?runtimeInfo.logical_cpus+t(' логических CPU'):t('CPU не определён')}} · {{runtimeInfo?.memory_gib?runtimeInfo.memory_gib+t(' ГБ RAM'):t('RAM не определена')}}{{runtimeInfo?.hardware_model?' · '+runtimeInfo.hardware_model:''}}</small></div></div>
   </div>
  </article>
 </section><p v-if="error" class="error" role="alert">{{t(error)}}</p><section v-if="section==='dashboard'" class="dashboard" :aria-busy="dashboardLoading">
  <div class="dash-heading"><div><h2>{{ t('Обзор медиатеки') }}</h2><p>{{ t('Общие количества — из Kodi, характеристики видео — из последней синхронизации') }}</p></div><div class="dash-heading-actions"><div class="dashboard-badge-picker"><DarkSelect v-model="detailBadgeStyle" :label="t('Выбор бейджиков')" :options="detailBadgeOptions.map(option=>({...option,label:t(option.label)}))"/></div><button class="dashboard-refresh-button" :class="{'dashboard-refresh-success':dashboardRefreshFeedback==='success','dashboard-refresh-error':dashboardRefreshFeedback==='error'}" @click="loadDashboard(true)" :disabled="dashboardLoading" :aria-busy="dashboardLoading" aria-live="polite"><span v-if="dashboardRefreshFeedback==='running'" class="klm-sync-spinner" aria-hidden="true"></span><CheckCircle2 v-else-if="dashboardRefreshFeedback==='success'" class="klm-icon" :size="18" aria-hidden="true"/><RefreshCw v-else class="klm-icon" :size="17" aria-hidden="true"/><span>{{dashboardRefreshFeedback==='running'?t('Обновляем…'):dashboardRefreshFeedback==='success'?t('Готово'):dashboardRefreshFeedback==='error'?t('Повторить'):t('Обновить')}}</span></button></div></div>
  <p v-if="dashboard?.live_error" class="error">{{ t('Не удалось получить текущие количества из Kodi.') }}</p>
  <div class="dash-metrics"><div v-for="(card,i) in dashboardCards" :key="card.label" v-reveal class="metric-card" :class="'metric-accent-'+i"><div class="metric-card-top"><div class="metric-icon" :class="'metric-'+i"><component :is="dashboardMetricIcons[i]" v-if="dashboardMetricIcons[i]" class="klm-icon" :size="24" aria-hidden="true" /><span v-else>{{['','','','4K','HD','DV'][i]}}</span></div><strong>{{card.value??'—'}}</strong></div><small>{{t(card.label)}}</small></div></div>
  <section class="dash-quicklook" :aria-label="t('Показатели медиатеки')">
    <div v-reveal class="dash-quicklook-card quicklook-accent-4k"><div class="dash-quicklook-head"><div class="dash-quicklook-symbol"><MonitorPlay :size="19" aria-hidden="true" /></div><b>{{ t('4K в медиатеке') }}</b><span>{{dashboard?.cached_movies?Math.round(100*metric('resolution','4K')/dashboard.cached_movies):0}}%</span></div><div class="dash-quicklook-track"><span :style="{width:(dashboard?.cached_movies?100*metric('resolution','4K')/dashboard.cached_movies:0)+'%'}"></span></div><button @click="dashboardToCatalog('resolution','4K')">{{ t('Открыть 4K в каталоге') }} <ArrowUpRight class="klm-icon" :size="14" /></button></div>
    <div v-reveal class="dash-quicklook-card quicklook-accent-watched"><div class="dash-quicklook-head"><div class="dash-quicklook-symbol"><CheckCircle2 :size="19" aria-hidden="true" /></div><b>{{ t('Просмотрено') }}</b><span>{{dashboard?.cached_movies?Math.round(100*(dashboard?.watched||0)/dashboard.cached_movies):0}}%</span></div><div class="dash-quicklook-track watched"><span :style="{width:(dashboard?.cached_movies?100*(dashboard?.watched||0)/dashboard.cached_movies:0)+'%'}"></span></div><small>{{ t('По отметкам Kodi ·') }} {{dashboard?.watched||0}} {{ t('из') }} {{dashboard?.cached_movies||0}}</small></div>
    <div v-reveal class="dash-quicklook-card quicklook-accent-audio"><div class="dash-quicklook-head"><div class="dash-quicklook-symbol"><Headphones :size="19" aria-hidden="true" /></div><b>{{ t('Аудиоформаты') }}</b><span>{{(dashboard?.audio_codecs||[]).length}}</span></div><div class="dash-quicklook-codecs"><span v-for="(item,i) in (dashboard?.audio_codecs||[]).slice(0,3)" :key="item.name" :style="{'--bar-color':chartColors[i%chartColors.length]}">{{t(item.name)}}</span></div><small>{{ t('По данным последней синхронизации') }}</small></div>
  </section>
  <section class="rating-analytics" :aria-label="t('Аналитика рейтингов медиатеки')">
    <div v-reveal class="rating-chart-card rating-chart-wide">
      <div class="panel-heading"><div><h3>{{ t('Распределение рейтингов') }}</h3><p>{{ t('Фильмы, сериалы и анимация · оценки Kodi · текущий снимок') }}</p></div><span>{{ t('Количество произведений') }}</span></div>
      <div class="rating-chart-legend" role="group" :aria-label="t('Показать или скрыть категорию')">
        <button v-for="g in ratingGroups" :key="g.key" type="button" :class="{muted:!ratingEnabled.includes(g.key)}" :aria-pressed="ratingEnabled.includes(g.key)" @click="ratingToggle(g.key)"><i :style="{background:ratingColors[g.key]}"></i><span>{{t(g.label)}}</span><strong>{{g.count}}</strong></button>
      </div>
      <div v-if="!ratingGroups.some(group=>group.rated)" class="rating-chart-empty">{{ t('В локальном каталоге пока нет оценок Kodi') }}</div>
      <div v-else-if="!visibleRatingGroups.length" class="rating-chart-empty">{{ t('Выберите категорию, чтобы увидеть оценки') }}</div>
      <template v-else>
        <div class="rating-histogram" role="group" :aria-label="t('Распределение числа произведений по диапазонам оценок')">
          <div class="rating-scale" aria-hidden="true"><span v-for="tick in ratingTicks" :key="tick">{{tick}}</span></div>
          <div class="rating-bins">
            <button v-for="bin in 10" :key="bin" type="button" class="rating-bin"
              :class="{'is-current':ratingRange===bin-1}" :aria-pressed="ratingSelected===bin-1"
              :aria-label="ratingRangeLabel(bin-1)" @mouseenter="ratingHover=bin-1" @mouseleave="ratingHover=null"
              @focus="ratingHover=bin-1" @blur="ratingHover=null" @click="ratingSelected=ratingSelected===bin-1?null:bin-1">
              <span class="rating-bin-bars" aria-hidden="true">
                <span v-for="group in visibleRatingGroups" :key="group.key" class="rating-bin-bar"
                  :style="{backgroundColor:ratingColors[group.key],height:100*(group.buckets[bin-1]??0)/ratingTicks[0]+'%'}"></span>
              </span>
              <span class="rating-bin-label" aria-hidden="true">{{bin-1}}–{{bin}}</span>
            </button>
          </div>
        </div>
        <div class="rating-chart-detail">
          <template v-if="ratingRange!==null">
            <strong>{{ t('Оценка') }} {{ratingRange}}–{{ratingRange+1}}</strong>
            <span v-for="group in visibleRatingGroups" :key="group.key"><i :style="{background:ratingColors[group.key]}"></i>{{t(group.label)}} — {{group.buckets[ratingRange]??0}}</span>
          </template>
          <template v-else>{{ t('Выберите диапазон, чтобы увидеть значения по категориям') }}</template>
        </div>
      </template>
    </div>
  <section v-reveal class="release-heatmap-card" :aria-label="t('Тепловая карта годов выхода фильмов')">
    <div class="panel-heading"><div><h3>{{ t('Календарь выхода фильмов') }}</h3><p>{{ t('Количество фильмов по годам выпуска · по данным Kodi') }}</p></div><span>{{releaseYearTotal}} {{ t('фильмов с известным годом') }}</span></div>
    <div v-if="releaseHeatmap.length" class="release-heatmap-scroll">
      <div class="release-heatmap-grid" role="img" :aria-label="t('Чем ярче квадрат, тем больше фильмов вышло в соответствующем году')">
        <div v-for="row in releaseHeatmap" :key="row.decade" class="release-heatmap-row">
          <span class="release-heatmap-decade">{{row.decade}}{{ t('-е') }}</span>
          <div class="release-heatmap-cells">
            <div v-for="item in row.years" :key="item.year" class="release-heatmap-cell" :class="'release-level-'+item.intensity" tabindex="0" :aria-label="t('{0} год: {1} {2}',item.year,item.count,movieCountWord(item.count))" @mouseenter="showHeatmapTip($event,item.year,item.count)" @mousemove="showHeatmapTip($event,item.year,item.count)" @mouseleave="hideHeatmapTip" @focus="showHeatmapTip($event,item.year,item.count)" @blur="hideHeatmapTip"></div>
          </div>
        </div>
      </div>
    </div>
    <p v-else class="no-data">{{ t('Нет данных о годах выхода фильмов') }}</p>
    <div class="release-heatmap-legend"><span>{{ t('Меньше') }}</span><i v-for="level in [0,1,2,3,4,5]" :key="level" :class="'release-level-'+level"></i><span>{{ t('Больше') }}</span></div>
  </section>
    <div v-reveal class="rating-chart-card rating-chart-pie"><div class="panel-heading"><div><h3>{{ t('Состав медиатеки') }}</h3><p>{{ t('Без пересечений категорий') }}</p></div></div><div class="rating-pie interactive-donut" @mouseleave="mediaPieHover=null"><svg viewBox="0 0 100 100" role="img" :aria-label="t('Состав медиатеки по категориям')"><circle cx="50" cy="50" r="38" fill="none" stroke="var(--chart-ring-track)" stroke-width="23"/><path v-for="g in mediaSlices" :key="g.key" class="interactive-donut-segment" :class="{'is-dimmed':mediaPieHover!==null&&mediaPieHover!==g.index,'is-active':mediaPieHover===g.index}" :d="donutSectorPath(g.offset,g.offset+g.pct)" :fill="ratingColors[g.key]" @mouseenter="mediaPieHover=g.index" @focus="mediaPieHover=g.index" @blur="mediaPieHover=null" tabindex="0" :aria-label="t(g.label)+': '+g.count"/></svg><div class="rating-pie-center donut-center-overlay"><strong>{{ratingTotal}}</strong><span>{{ t('произведений') }}</span></div></div><div class="rating-pie-legend"><button type="button" v-for="(g,i) in ratingGroups" :key="g.key" class="interactive-legend-row" :class="{'is-dimmed':mediaPieHover!==null&&mediaPieHover!==i,'is-active':mediaPieHover===i}" @mouseenter="mediaPieHover=i" @mouseleave="mediaPieHover=null" @focus="mediaPieHover=i" @blur="mediaPieHover=null"><i :style="{background:ratingColors[g.key]}"></i><span>{{t(g.label)}}</span><b>{{g.count}}</b><small>{{ratingTotal?Math.round(g.count/ratingTotal*100):0}}%</small></button></div><p class="rating-pie-note">{{ t('Анимация выделяется по жанрам Kodi и не дублируется в фильмах и сериалах.') }}</p></div>
  </section>
  <Teleport to="body"><div v-if="genreTip" class="klm-genre-cursor-tip" role="tooltip" :style="{left:genreTip.x+'px',top:genreTip.y+'px'}">{{genreTip.text}}</div></Teleport>
  <Teleport to="body"><div v-if="heatmapTip" class="release-heatmap-floating-tooltip" role="tooltip" :style="{left:heatmapTip.x+'px',top:heatmapTip.y+'px'}">{{heatmapTip.text}}</div></Teleport>
  <div class="dash-insights"><button v-for="item in libraryInsights" :key="item.label" v-reveal class="dash-insight" @click="insightAction(item.action)"><component :is="insightIcons[item.icon]" class="klm-icon dash-insight-icon" :size="30" :stroke-width="1.7" aria-hidden="true"/><span>{{t(item.label)}}</span><strong>{{item.value}}</strong><small>{{t(item.description)}} <span aria-hidden="true">↗</span></small></button></div><div v-if="!dashboard?.has_cached_data" class="dash-note">{{ t('Для графиков по разрешению, кодекам и жанрам сначала нажми «Синхронизировать».') }}</div>
  <section v-reveal class="library-health" :aria-label="t('Сводка качества библиотеки')"><div class="library-health-heading"><div class="library-health-title"><div><h3>{{ t('Пульс медиатеки') }}</h3><p>{{ t('Доля основных форматов в локальном каталоге. Нажми на карточку, чтобы открыть фильмы.') }}</p></div></div><div class="library-health-pulse" aria-hidden="true"><Activity :size="29" :stroke-width="1.9" /></div></div><div class="library-health-track" role="group" :aria-label="t('Разрешения видео')"><button v-for="item in [{label:'4K',count:metric('resolution','4K'),filter:'4k',description:'Ultra HD',icon:MonitorPlay},{label:'1080p',count:metric('resolution','1080p'),filter:'1080p',description:'Full HD',icon:Video},{label:'LC',count:(dashboard?.resolution||[]).filter((r:any)=>!['4K','1080p'].includes(r.name)).reduce((sum:number,r:any)=>sum+r.value,0),filter:'lc',description:t('Низкое разрешение'),icon:ScanLine}]" :key="item.filter" :class="'health-'+item.filter" @click="dashboardToCatalog('resolution',item.filter)" :aria-label="item.label+': '+item.count+t(' фильмов')" :disabled="!item.count"><span class="health-card-top"><span class="health-card-icon"><component :is="item.icon" :size="24" :stroke-width="1.8" aria-hidden="true" /></span><strong>{{item.count}}</strong></span><span class="health-card-label">{{t(item.label)}} <small>{{t(item.description)}}</small></span></button></div></section><section v-reveal class="quality-command" id="quality-overview"><div class="panel-heading"><div><h3>{{ t('Контроль качества медиатеки') }}</h3><p>{{ t('Нажми на показатель, чтобы открыть подходящие фильмы в каталоге. Оценка основана на метаданных последней синхронизации.') }}</p></div><span>{{ t('По данным Kodi') }}</span></div><div class="quality-command-grid"><button v-for="item in [{name:'4K',value:metric('resolution','4K'),filter:'4k'},{name:'1080p',value:metric('resolution','1080p'),filter:'1080p'},{name:'Низкое качество',value:(dashboard?.resolution||[]).filter((r:any)=>!['4K','1080p'].includes(r.name)).reduce((sum:number,r:any)=>sum+r.value,0),filter:'lc'},{name:'Dolby Vision',value:dashboard?.hdr_dv_total||0,filter:'dolbyvision'},{name:'SDR',value:(dashboard?.hdr||[]).filter((x:any)=>/^SDR/i.test(x.name)).reduce((a:number,x:any)=>a+Number(x.value||0),0),filter:'sdr'},{name:'HDR',value:(dashboard?.hdr||[]).filter((x:any)=>!/^SDR/i.test(x.name)).reduce((a:number,x:any)=>a+Number(x.value||0),0),filter:'hdr'}]" :key="item.name" class="quality-command-card" @click="dashboardToCatalog(['dolbyvision','sdr','hdr'].includes(item.filter)?'hdr':'resolution',item.filter)"><component :is="qualityIcons[item.name]" class="klm-icon quality-command-icon" :size="32" :stroke-width="1.7" aria-hidden="true"/><span>{{t(item.name)}}</span><strong>{{item.value}}</strong><small>{{ t('Открыть в каталоге ↗') }}</small></button></div></section>
  <section class="quality-command replacement-section" id="replacement-queue"><div class="panel-heading"><div><h3>{{ t('Кандидаты на замену') }}</h3><p>{{ t('Фильмы с низким разрешением, устаревшим кодеком или отсутствующими техническими сведениями. Отсутствие HDR само по себе не считается недостатком.') }}</p></div><span>{{dashboard?.replacement_total||0}} {{ t('требуют проверки') }}</span></div><div v-if="replacementCandidates.length" class="replacement-summary"><span v-for="item in replacementBreakdown" :key="item.kind" class="replacement-summary-item" :class="['summary-'+item.kind,{chosen:replacementFilter===item.kind}]" role="button" tabindex="0" :aria-pressed="replacementFilter===item.kind" @click="replacementFilter=replacementFilter===item.kind?'all':item.kind" @keydown.enter="replacementFilter=replacementFilter===item.kind?'all':item.kind"><b>{{item.count}}</b> {{t(item.label)}}</span></div><div v-if="replacementCandidates.length" class="replacement-list"><button v-for="m in replacementVisible" :key="m.id" class="replacement-item" @click="go('movies');openMovie(m)"><PosterImage :src="m.poster" :alt="m.title||''"/><span class="replacement-info"><b>{{m.title}}</b><small>{{m.year||t('Год неизвестен')}} · {{m.resolution||t('Разрешение не указано')}} · {{m.video_codec||t('Кодек не указан')}}</small><span class="replacement-reasons"><span v-for="reason in m.reasons" :key="reason" :class="reasonKind(reason)">{{t(reason)}}</span></span></span><span class="replacement-arrow" aria-hidden="true">↗</span></button></div><p v-else class="no-data">{{ t('Кандидатов не найдено. Если библиотека ещё не синхронизирована, сначала запусти синхронизацию.') }}</p><div v-if="replacementPages>1" class="replacement-pager" :aria-label="t('Страницы кандидатов на замену')"><span>{{ t('Показаны') }} {{(replacementPage-1)*replacementPageSize+1}}–{{Math.min(replacementPage*replacementPageSize,replacementFiltered.length)}} {{ t('из') }} {{replacementFiltered.length}}</span><div><button type="button" :disabled="replacementPage===1" @click="replacementPage--" :aria-label="t('Предыдущая страница')">‹</button><span>{{replacementPage}} / {{replacementPages}}</span><button type="button" :disabled="replacementPage===replacementPages" @click="replacementPage++" :aria-label="t('Следующая страница')">›</button></div></div></section>
  <div class="dash-panels"><section v-for="group in [{key:'audio_codecs',title:t('Аудиокодеки')},{key:'audio_channels',title:t('Канальность аудио')},{key:'audio_languages',title:t('Языки аудиодорожек')}]" :key="group.key" v-reveal class="dash-panel"><div class="panel-heading"><h3>{{group.title}}</h3><span>{{ t('По данным Kodi') }}</span></div><div v-for="item in audioTop(group.key)" :key="item.name" class="bar-item"><div class="bar-label"><span>{{audioFormatLabel(item.name)}}</span><b>{{item.value}}</b></div><div class="bar-track"><div class="bar-fill codec-fill" :style="{width:100*item.value/maxValue(dashboard?.[group.key])+'%'}"></div></div></div><AudioOverflowPopover v-if="audioRest(group.key).length" :title="group.title" :label="group.key==='audio_codecs'?t('Все аудиокодеки'):group.key==='audio_channels'?t('Все каналы аудио'):t('Все языки дорожек')" :items="dashboard?.[group.key]||[]"/></section>
    <section v-reveal class="dash-panel"><div class="panel-heading"><h3>{{ t('Разрешение видео') }}</h3><span>{{ t('Количество фильмов') }}</span></div><div v-for="item in dashboardResolutions" :key="item.name" class="bar-item dash-bar-action" role="button" tabindex="0" @click="dashboardToCatalog('resolution',item.name)" @keydown.enter="dashboardToCatalog('resolution',item.name)" @keydown.space.prevent="dashboardToCatalog('resolution',item.name)"><div class="bar-label"><span>{{t(item.name)}}</span><b>{{item.value}}</b></div><div class="bar-track"><div class="bar-fill resolution-fill" :style="{width:100*item.value/maxValue(dashboardResolutions)+'%'}"></div></div></div><p v-if="dashboardResolutions.length" class="resolution-low-note">{{ t('Низкое разрешение — обобщённая категория видео ниже Full HD (1080p) или с неустановленным разрешением. В каталоге такие записи обозначаются чипсом LC.') }}</p><p v-else class="no-data">{{ t('Нет данных') }}</p></section>
    <section v-reveal class="dash-panel hdr-share-panel">
      <div class="panel-heading"><h3>{{ t('HDR и Dolby Vision') }}</h3><span>DV: {{dashboard?.hdr_dv_total||0}} {{ t('· по видеофайлам') }}</span></div>
      <template v-if="hdrTotal">
        <div class="hdr-share-track" aria-hidden="true">
          <span v-for="item in hdrSlices" :key="item.name" class="hdr-share-segment"
            :class="{'is-dimmed':hdrHover!==null&&hdrHover!==item.index}"
            :style="{flexGrow:item.value,backgroundColor:chartColors[item.index%chartColors.length]}"></span>
        </div>
        <div class="hdr-share-legend">
          <button v-for="item in hdrSlices" :key="item.name" type="button" class="hdr-share-row"
            @mouseenter="hdrHover=item.index" @mouseleave="hdrHover=null" @focus="hdrHover=item.index" @blur="hdrHover=null"
            @click="dashboardToCatalog('hdr',item.name)">
            <i aria-hidden="true" :style="{backgroundColor:chartColors[item.index%chartColors.length]}"></i>
            <span>{{t(item.name)}}</span><strong>{{item.value}}</strong><small>{{hdrPercent.format(item.pct)}} %</small>
          </button>
        </div>
      </template>
      <p v-else class="rating-chart-empty">{{ t('В локальном каталоге пока нет данных о форматах видео') }}</p>
    </section>
    <section v-reveal class="dash-panel"><div class="panel-heading"><h3>{{ t('Видеокодеки') }}</h3><span>{{ t('HEVC, H.264 и другие') }}</span></div><div v-for="item in dashboard?.codecs||[]" :key="item.name" class="bar-item dash-bar-action" role="button" tabindex="0" @click="dashboardToCatalog('codecs',item.name)" @keydown.enter="dashboardToCatalog('codecs',item.name)"><div class="bar-label"><span>{{t(item.name)}}</span><b>{{item.value}}</b></div><div class="bar-track"><div class="bar-fill codec-fill" :style="{width:100*item.value/maxValue(dashboard?.codecs)+'%'}"></div></div></div></section>
    <section v-reveal class="dash-panel dash-genre-panel"><div class="panel-heading"><h3>{{ t('Топ-10 жанров') }}</h3><span>{{ t('По фильмам · наведи на столбец') }}</span></div><div class="genre-column-chart" role="group" :aria-label="t('Количество фильмов по десяти наиболее частым жанрам')"><button v-for="item in dashboard?.genres||[]" :key="item.name" type="button" class="genre-column" @focus="showGenreTip($event,item.name,item.value)" @blur="hideGenreTip" :aria-label="genreLabel(item.name)+': '+item.value+t(' фильмов. Открыть каталог')" @click="dashboardToCatalog('genres',item.name)"><span class="genre-column-bar-area" @mouseenter="showGenreTip($event,item.name,item.value)" @mousemove="showGenreTip($event,item.name,item.value)" @mouseleave="hideGenreTip" @focusin="showGenreTip($event,item.name,item.value)" @focusout="hideGenreTip"><span class="genre-column-bar" :style="{height:100*item.value/maxValue(dashboard?.genres)+'%'}"></span></span><span class="genre-column-name">{{genreLabel(item.name)}}</span></button></div><p v-if="!dashboard?.genres?.length" class="no-data">{{ t('Нет данных о жанрах') }}</p></section>
    <section v-reveal class="dash-panel"><div class="panel-heading"><h3>{{ t('Годы выпуска') }}</h3><span>{{ t('По десятилетиям') }}</span></div><div class="vertical-chart"><div v-for="item in dashboard?.decades||[]" :key="item.name" class="vertical-col" :aria-label="decadeLabel(item.name)+': '+item.value+' '+movieCountWord(item.value)"><div class="vertical-track" @mouseenter="showGenreTip($event,item.name,item.value)" @mousemove="showGenreTip($event,item.name,item.value)" @mouseleave="hideGenreTip"><div :style="{height:100*item.value/maxValue(dashboard?.decades)+'%'}"></div></div><small>{{decadeLabel(item.name)}}</small></div></div></section>
  </div>
</section><section v-else-if="section==='changelog'" class="changelog-page" :aria-label="t('Хронология изменений')"><div class="changelog-intro"><span class="changelog-kicker">KODI LIBRARY MANAGER</span><h2>{{ t('История обновлений') }}</h2><p>{{ t('Новые возможности, улучшения и исправления. Самая свежая версия — наверху.') }}</p><span class="changelog-total">{{releaseHistory.length}} {{ t('выпусков ·') }} {{portalVersion}} {{ t('актуальная') }}</span></div><div class="changelog-timeline"><article v-reveal v-for="(release,i) in visibleReleaseEntries" :key="release.version" class="changelog-entry" :class="{'changelog-current':i===0}"><div class="changelog-node" aria-hidden="true"></div><div class="changelog-card"><div class="changelog-card-head"><button type="button" class="changelog-version changelog-version-action" :aria-label="t('Открыть изменения версии ')+release.version" @click="openReleaseVersion(release.version)">{{release.version}}</button><span v-if="i===0" class="changelog-latest">{{ t('Актуальная версия') }}</span></div><div class="changelog-section-title"><span class="changelog-square" aria-hidden="true"></span><h3>{{t(release.title)}}</h3></div><div class="changelog-changes"><div v-for="(item,j) in release.changes.slice(0,releasePreviewLimit)" :key="j" class="changelog-change"><span class="change-type" :class="'change-'+releaseKind(item.kind)">{{t(releaseTypes[releaseKind(item.kind)])}}</span><span>{{t(item.text)}}</span></div></div><div v-if="release.changes.length>releasePreviewLimit" class="changelog-details"><button type="button" class="changelog-details-toggle" :aria-expanded="expandedReleaseNotes.includes(release.version)" :aria-controls="'release-notes-'+release.version" @click="toggleReleaseNotes(release.version)"><span>{{expandedReleaseNotes.includes(release.version)?t('Показать меньше'):t('Показать ещё (')+(release.changes.length-releasePreviewLimit)+')'}}</span><ChevronDown class="klm-icon" :size="17" :class="{'is-open':expandedReleaseNotes.includes(release.version)}" aria-hidden="true"/></button><div v-show="expandedReleaseNotes.includes(release.version)" :id="'release-notes-'+release.version" class="changelog-changes changelog-details-body"><div v-for="(item,j) in release.changes.slice(releasePreviewLimit)" :key="j" class="changelog-change"><span class="change-type" :class="'change-'+releaseKind(item.kind)">{{t(releaseTypes[releaseKind(item.kind)])}}</span><span>{{t(item.text)}}</span></div></div></div></div></article></div><div v-if="releaseHistory.length>10" class="changelog-more-actions"><button type="button" class="changelog-show-all" :aria-expanded="showAllReleaseHistory" @click="showAllReleaseHistory=!showAllReleaseHistory">{{showAllReleaseHistory?t('Свернуть историю'):t('Показать все')}} <span v-if="!showAllReleaseHistory">({{releaseHistory.length-10}})</span><ChevronDown class="klm-icon" :size="16" :class="{'is-open':showAllReleaseHistory}" aria-hidden="true" /></button></div></section><section v-else-if="isCollections && !selected" v-reveal class="collection-detail-page"><div v-if="collectionSelected" class="detail-actions collection-back-actions"><button @click="backToCollections">{{ t('← Все коллекции') }}</button></div><div class="catalog collections-section" :class="{'collection-open':!!collectionSelected}">
 <template v-if="!collectionSelected">
  <div class="toolbar"><input v-model="query" :placeholder="t('Поиск по названиям коллекций (от 3 символов)…')" :aria-label="t('Поиск по названиям коллекций')"><div v-if="view==='wall'" class="toolbar-sizes" role="group" :aria-label="t('Размер постеров коллекций')"><div class="size-switch"><button v-for="size in (['S','M','XL'] as const)" :key="size" :aria-label="t('Размер постеров: ')+size" :class="{chosen:wallSize===size}" :aria-pressed="wallSize===size" @click="setWallSize(size)"><Grid3X3 v-if="size==='S'" class="klm-icon" :size="17" aria-hidden="true" /><Grid2X2 v-else-if="size==='M'" class="klm-icon" :size="18" aria-hidden="true" /><Square v-else class="klm-icon" :size="19" aria-hidden="true" /></button></div></div><div class="switch view-switch" role="group" :aria-label="t('Режим просмотра коллекций')"><button :class="{chosen:view==='wall'}" @click="setView('wall')" :aria-label="t('Режим постеров')" :aria-pressed="view==='wall'"><LayoutGrid class="klm-icon" :size="18" aria-hidden="true" /></button><button :class="{chosen:view==='table'}" @click="setView('table')" :aria-label="t('Табличный режим')" :aria-pressed="view==='table'"><List class="klm-icon" :size="18" aria-hidden="true" /></button></div></div>

  <div v-if="view==='table'" class="table-wrap catalog-table-reveal"><table class="catalog-table collections-table"><colgroup><col class="collection-number-col"/><col/><col class="collection-count-col"/><col class="collection-tech-col"/></colgroup><thead><tr><th>№</th><th>{{ t('Название коллекции') }}</th><th>{{ t('Фильмов') }}</th><th>{{ t('Видео / HDR') }}</th></tr></thead><tbody><tr v-table-reveal v-for="(c,i) in collections" :key="c.id" :data-klm-page="itemPage(i)" @click="openCollection(c)"><td>{{(loadedStartPage-1)*50+i+1}}</td><td class="name"><TitlePopover :title="c.title||t('Без названия')"/></td><td>{{c.movie_count}}<span v-if="Number(c.expected_count)>c.movie_count" class="collection-missing-count"> / {{c.expected_count}}</span></td><td><div class="collection-quality"><span v-for="chip in collectionResolutionChips(c)" :key="chip.label" class="quality-chip" :class="qualityClass(chip.label)">{{chip.text}}</span><span v-for="h in collectionHdr(c)" :key="h" class="tech hdr">{{h}}</span><span v-if="!collectionHdr(c).length" class="tech sdr">SDR</span></div></td></tr></tbody></table></div>
  <div v-else class="wall collection-wall" :class="'wall-'+wallSize.toLowerCase()"><article v-reveal v-for="(c,i) in collections" :key="c.id" :data-klm-page="itemPage(i)" @click="openCollection(c)" role="link" tabindex="0" @keydown.enter.self="openCollection(c)"><div class="poster"><PosterImage :src="c.poster" :alt="c.title||''"/><div class="poster-badges collection-poster-badges"><div v-if="collectionResolutionChips(c).length" class="collection-badge-row"><span v-for="chip in collectionResolutionChips(c)" :key="chip.label" class="resolution-tag" :class="chip.label==='4K'?'quality-4k':qualityClass(chip.label)">{{chip.text}}</span></div><div v-if="!collectionHdr(c).length" class="collection-badge-row"><span class="hdr-tag hdr-tag-sdr">SDR</span></div><div v-if="collectionHdrMain(c).length" class="collection-badge-row"><span v-for="h in collectionHdrMain(c)" :key="h" class="hdr-tag">{{h}}</span></div><div v-if="collectionHdrProfiles(c).length" class="collection-badge-row"><span v-for="h in collectionHdrProfiles(c)" :key="h" class="hdr-tag">{{h}}</span></div></div></div><WallTitle :title="c.title||t('Без названия')"/><small>{{c.movie_count}} {{movieCountWord(c.movie_count)}}<span v-if="Number(c.expected_count)>c.movie_count" class="collection-missing-count"> {{ t('· нет') }} {{Number(c.expected_count)-c.movie_count}} {{ t('из') }} {{c.expected_count}}</span></small></article></div>

  <div v-if="!collections.length&&!error&&!catalogLoading" class="no-results" role="status"><h3>{{effectiveSearchQuery()?t('Коллекции не найдены'):t('Коллекций пока нет')}}</h3><p>{{effectiveSearchQuery()?t('Попробуй другой запрос.'):t('Коллекции из двух и более фильмов появляются после синхронизации с Kodi.')}}</p></div>
  <div v-if="!selected&&!collectionSelected" :ref="setAutoPageElement" class="catalog-auto-sentinel" aria-hidden="true"></div><div class="pagination pagination-count-only"><span>{{collectionTotal}} {{ t('коллекций') }}</span></div>
 </template>
 <template v-else>
  <div class="collection-hero"><div class="collection-hero-backdrop" :class="{'is-visible':collectionBackdropReady}" :style="collectionBackdrop?{'--collection-backdrop':'url('+JSON.stringify(collectionBackdrop)+')'}:{}" aria-hidden="true"></div><span class="collection-hero-poster poster-frame"><PosterImage :src="collectionSelected.poster" :alt="collectionSelected.title||''" eager/></span><div><span class="detail-kind">{{ t('КОЛЛЕКЦИЯ KODI') }}</span><h2>{{collectionSelected.title}}</h2><p>{{collectionSelected.overview||t('Фильмы, объединённые в медиатеке Kodi')}}</p><strong>{{collectionSelected.movie_count}} {{movieCountWord(collectionSelected.movie_count)}} {{ t('в Kodi') }}</strong></div></div>
  <div class="collection-detail-toolbar toolbar"><div class="collection-detail-count">{{ t('В коллекции:') }} {{collectionSelected.movies.length}} {{ t('из') }} {{collectionSelected.movies.length}} <span class="collection-count-source">{{ t('по данным Kodi') }}</span></div><div v-if="view==='wall'" class="toolbar-sizes collection-detail-sizes" role="group" :aria-label="t('Размер постеров внутри коллекции')"><div class="size-switch"><button v-for="size in (['S','M','XL'] as const)" :key="size" :aria-label="t('Размер постеров внутри коллекции: ')+size" :class="{chosen:wallSize===size}" :aria-pressed="wallSize===size" @click="setWallSize(size)"><Grid3X3 v-if="size==='S'" class="klm-icon" :size="17" aria-hidden="true" /><Grid2X2 v-else-if="size==='M'" class="klm-icon" :size="18" aria-hidden="true" /><Square v-else class="klm-icon" :size="19" aria-hidden="true" /></button></div></div><div class="switch view-switch" role="group" :aria-label="t('Вид фильмов коллекции')"><button :class="{chosen:view==='wall'}" @click="setView('wall')" :aria-label="t('Постеры')" :aria-pressed="view==='wall'"><LayoutGrid class="klm-icon" :size="18" aria-hidden="true" /></button><button :class="{chosen:view==='table'}" @click="setView('table')" :aria-label="t('Таблица')" :aria-pressed="view==='table'"><List class="klm-icon" :size="18" aria-hidden="true" /></button></div></div>
  <div v-if="view==='table'" class="table-wrap catalog-table-reveal"><table class="catalog-table collection-movies-table"><colgroup><col style="width:5%"/><col/><col style="width:6%"/><col style="width:13%"/><col style="width:16%"/><col style="width:16%"/><col style="width:11%"/><col style="width:10%"/></colgroup><thead><tr><th>№</th><th>{{ t('Название') }}</th><th>{{ t('Год') }}</th><th>{{ t('Разрешение') }}</th><th>HDR</th><th>{{ t('Видеокодек') }}</th><th>{{ t('Контейнер') }}</th><th>{{ t('Рейтинг') }}</th></tr></thead><tbody><tr v-table-reveal v-for="(m,i) in collectionSelected.movies" :key="m.id" @click="openCollectionMovie(m)"><td>{{i+1}}</td><td class="name">{{m.title}}</td><td>{{m.year||'—'}}</td><td><span v-if="m.resolution" class="quality-chip" :class="qualityClass(m.resolution)">{{qualityLabel(m.resolution)}}</span><span v-else>—</span></td><td><div class="table-badge-group"><span v-for="tag in hdrTags(m)" :key="tag" class="tech hdr">{{tag}}</span><span v-if="!hdrTags(m).length" class="tech sdr">SDR</span></div></td><td><div class="table-badge-group"><span v-for="tag in codecTags(m)" :key="tag" class="tech">{{tag}}</span><span v-if="!codecTags(m).length">—</span></div></td><td><span v-if="fileContainer(m)" class="tech">{{fileContainer(m)}}</span><span v-else>—</span></td><td><span class="klm-rating" :class="ratingTone(m.rating)"><component v-if="ratingLabel(m.rating)!=='—'" :is="ratingIcon(m.rating)" class="klm-rating-icon" :size="15" aria-hidden="true" />{{ratingLabel(m.rating)}}</span></td></tr></tbody></table></div>
  <div v-else class="wall collection-movies-wall" :class="'wall-'+wallSize.toLowerCase()"><article v-reveal v-for="m in collectionSelected.movies" :key="m.id" @click="openCollectionMovie(m)" role="link" tabindex="0" @keydown.enter.self="openCollectionMovie(m)"><div class="poster"><PosterImage :src="m.poster" :alt="m.title||''"/><div class="poster-badges"><span v-if="m.resolution" class="resolution-tag" :class="m.resolution==='4K'?'quality-4k':qualityClass(m.resolution)">{{qualityLabel(m.resolution)}}</span><span v-if="showSdrTag(m)" class="hdr-tag hdr-tag-sdr">SDR</span><span v-for="h in hdrTags(m)" :key="h" class="hdr-tag">{{h}}</span></div><span v-if="m.rating" class="poster-rating klm-rating" :class="ratingTone(m.rating)"><component :is="ratingIcon(m.rating)" class="klm-rating-icon" :size="15" aria-hidden="true" />{{ratingLabel(m.rating)}}</span></div><WallTitle :title="m.title||t('Без названия')"/><small>{{m.year||'—'}}</small></article></div>
 </template>
</div></section><section v-else-if="!hasLocal&&!selected" class="empty"><h2>{{ t('Каталог ещё не синхронизирован') }}</h2><button class="primary" @click="doSync">{{ t('Загрузить фильмы') }}</button></section><section v-else-if="!selected" class="catalog"><div class="toolbar"><input v-model="query" :placeholder="isSeries?t('Поиск по названиям сериалов…'):section==='new'?t('Поиск по новинкам…'):section==='watching'?t('Поиск по просматриваемому…'):section==='cartoons'?t('Поиск по названиям мультфильмов…'):t('Поиск по названиям фильмов…')" :aria-label="t('Поиск по названию')"><div v-if="view==='wall'" class="toolbar-sizes" role="group" :aria-label="t('Размер постеров')"><div class="size-switch"><button v-for="size in (['S','M','XL'] as const)" :key="size" :aria-label="t('Размер постеров: ')+size" :class="{chosen:wallSize===size}" :aria-pressed="wallSize===size" @click="setWallSize(size)"><Grid3X3 v-if="size==='S'" class="klm-icon" :size="17" aria-hidden="true" /><Grid2X2 v-else-if="size==='M'" class="klm-icon" :size="18" aria-hidden="true" /><Square v-else class="klm-icon" :size="19" aria-hidden="true" /></button></div></div><div class="switch view-switch" role="group" :aria-label="t('Режим просмотра')"><button :class="{chosen:view==='wall'}" @click="setView('wall')" :aria-label="t('Режим постеров')" :aria-pressed="view==='wall'"><LayoutGrid class="klm-icon" :size="18" aria-hidden="true" /></button><button :class="{chosen:view==='table'}" @click="setView('table')" :aria-label="t('Режим таблицы')" :aria-pressed="view==='table'"><List class="klm-icon" :size="18" aria-hidden="true" /></button></div></div><div v-if="!smartMode&&section!=='anime'" class="chips catalog-filter-groups"><div class="filter-extra"><button v-for="c in qualityFilters" :key="c.id" class="chip" :class="{chosen:active.includes(c.id)}" @click="toggleChip(c.id)">{{c.label}}</button></div><span v-if="section!=='anime'" class="filter-divider" aria-hidden="true"></span><div v-if="section!=='anime'" class="filter-extra tech-filters" :aria-label="t('Динамический диапазон')"><button v-for="c in hdrFilters" :key="c.id" class="chip" :class="{chosen:active.includes(c.id)}" @click="toggleChip(c.id)">{{c.label}}</button></div><span v-if="visibleCodecFilters.length" class="filter-divider" aria-hidden="true"></span><div v-if="visibleCodecFilters.length" class="filter-extra tech-filters" :aria-label="t('Видеокодек')"><button v-for="c in visibleCodecFilters" :key="c.id" class="chip" :class="{chosen:active.includes(c.id)}" @click="toggleChip(c.id)">{{c.label}}</button></div><div class="catalog-filter-actions"><div v-if="canFilterDuplicates" class="duplicate-filter-group"><span class="filter-divider" aria-hidden="true"></span><button type="button" class="chip" :class="{chosen:duplicatesActive}" :aria-pressed="duplicatesActive" @click="toggleChip('duplicates')">{{ t('Дубликаты') }}</button><span class="filter-divider" aria-hidden="true"></span></div><button class="chip clear-chip reset-text" @click="clearFilters" :title="t('Сбросить фильтры')">{{ t('Сбросить') }}</button></div></div><div v-if="view==='table'" ref="catalogueTableWrap" class="table-wrap catalog-table-reveal"><table class="catalog-table catalog-table-stable" :class="{'series-catalog-table':isSeries,'genre-smart-table':['anime','cartoons'].includes(section)}"><colgroup><col v-for="k in visibleCatalogColumns" :key="k" :class="'catalog-col-'+k" :style="{width:catalogColumnWidths[k]}" /><col v-if="showSeasonColumn" :style="{width:catalogColumnWidths.seasons}"/><col v-if="showEpisodeColumn" :style="{width:catalogColumnWidths.episodes}"/><col v-if="showDubbingColumn" :style="{width:catalogColumnWidths.dubbings}"/></colgroup><thead><tr><th v-for="k in visibleCatalogColumns" :key="k" :aria-sort="['title','rating','year','resolution'].includes(k)&&sortField===k?(sortDesc?'descending':'ascending'):'none'"><span class="th-inner" :class="{'hdr-column-head':k==='hdr','genre-column-head':k==='genres','catalog-container-head':k==='container'}"><SeasonHeadingPopover v-if="k==='container'&&isSeries"/><span v-else class="catalog-header-label">{{t(definitions[k])}}</span><button v-if="['title','rating','resolution'].includes(k)" class="table-sort-control" :aria-label="t('Сортировать: ')+t(definitions[k])" @click="sortTableBy(k)"><component :is="sortField===k?(sortDesc?ArrowDown:ArrowUp):ArrowDownUp" class="klm-icon" :size="16" aria-hidden="true" /></button><span v-if="k==='year'||k==='genres'" class="table-filter-popover" :class="{'filter-is-open':openTableFilter===k,'filter-is-active':k==='year'?!!selectedYear:(isSeries?!!seriesGenre:!!movieGenre)}" @click.stop><button class="table-filter-trigger" :aria-label="t('Фильтровать: ')+t(definitions[k])" :aria-expanded="openTableFilter===k" @click="toggleTableFilter(k as 'year'|'genres')"><ListFilter class="klm-icon" :size="18" aria-hidden="true" /></button><span v-if="openTableFilter===k" class="table-filter-panel"><span class="table-filter-panel-title">{{ t('Фильтр ·') }} {{t(definitions[k])}}</span><div v-if="k==='year'" class="year-sort-options" role="group" :aria-label="t('Сортировка по году')"><button type="button" :class="{chosen:sortField==='year'&&sortDesc}" @click="sortTableYear(true)"><ArrowDown class="klm-icon" :size="15" aria-hidden="true" /> {{ t('Сначала новые') }}</button><button type="button" :class="{chosen:sortField==='year'&&!sortDesc}" @click="sortTableYear(false)"><ArrowUp class="klm-icon" :size="15" aria-hidden="true" /> {{ t('Сначала старые') }}</button></div><DarkSelect v-if="k==='year'" v-model="selectedYear" :label="t('Год')" :options="[{value:'',label:t('Все годы')},...(isSeries?seriesYears:movieYears).map(y=>({value:String(y),label:String(y)}))]" @update:modelValue="applyTableFilter"/><DarkSelect v-else-if="isSeries" v-model="seriesGenre" :label="t('Жанр')" :options="[{value:'',label:t('Все жанры')},...seriesGenreOptions.map(g=>({value:g,label:genreLabel(g)}))]" @update:modelValue="applyTableFilter"/><DarkSelect v-else v-model="movieGenre" :label="t('Жанр')" :options="[{value:'',label:t('Все жанры')},...movieGenres.map(g=>({value:g,label:genreLabel(g)}))]" @update:modelValue="applyTableFilter"/><button class="table-filter-reset" @click="resetTableFilter(k as 'year'|'genres')">{{ t('Сбросить фильтр') }}</button></span></span></span></th><th v-if="showSeasonColumn"><span class="th-inner">{{ t('Сезонов') }}</span></th><th v-if="showEpisodeColumn"><span class="th-inner">{{ t('Серий') }}</span></th><th v-if="showDubbingColumn"><span class="th-inner">{{ t('Озвучки') }}</span></th></tr></thead><tbody><template v-for="(m,i) in sortedCatalogItems" :key="m.id"><tr v-table-reveal :data-klm-page="itemPage(i)" @click="isSeries?openShow(m):openMovie(m)"><td v-for="k in visibleCatalogColumns" :key="k" :class="{name:k==='title','hdr-column-cell':k==='hdr','genre-column-cell':k==='genres'}"><template v-if="k==='container'"><template v-if="isSeries">{{m.seasons_count??0}} / {{m.episodes_count??0}}</template><span v-else-if="fileContainer(m)" class="tech">{{fileContainer(m)}}</span><span v-else>—</span></template><template v-else-if="k==='video'"><div class="table-badge-group"><span v-for="c in codecTags(m)" :key="c" class="tech">{{c}}</span><span v-if="!codecTags(m).length">—</span></div></template><template v-else-if="k==='hdr'"><div class="table-badge-group"><span v-for="h in hdrTags(m)" :key="h" class="tech hdr">{{h}}</span><span v-if="!hdrTags(m).length" class="tech sdr">SDR</span></div></template><template v-else-if="k==='resolution'"><span v-if="m.resolution" class="quality-chip" :class="resolutionChipClass(m)">{{isSeries?resolutionChipLabel(m):qualityLabel(m.resolution)}}</span><span v-else>—</span></template><template v-else-if="k==='genres'"><GenreOverflow :genres="m.genres"/></template><template v-else-if="k==='title'"><TitlePopover :title="m.title||t('Без названия')"/></template><template v-else-if="k==='rating'"><span class="klm-rating" :class="ratingTone(m.rating)"><component v-if="ratingLabel(m.rating)!=='—'" :is="ratingIcon(m.rating)" class="klm-rating-icon" :size="15" aria-hidden="true" />{{ratingLabel(m.rating)}}</span></template><template v-else>{{value(m,k,i)}}</template></td><td v-if="showSeasonColumn">{{m.seasons_count??0}}</td><td v-if="showEpisodeColumn">{{m.episodes_count??0}}</td><td v-if="showDubbingColumn"><button class="tech dubbing-expand-trigger dubbing-wall-style" :aria-expanded="expandedDubbing===(isSeries?'series:':'movie:')+m.id" @click.stop="expandDubbing(m)"><AudioLines class="klm-icon" :size="14" aria-hidden="true" /> {{isSeries?(m.dubbing_label??'0'):(m.dubbing_count??0)}} <ChevronDown class="klm-icon" :size="14" aria-hidden="true" /></button></td></tr><tr v-if="showDubbingColumn&&expandedDubbing===(isSeries?'series:':'movie:')+m.id" :class="{'is-closing':closingDubbing===(isSeries?'series:':'movie:')+m.id}" class="inline-dubbing-row" @click.stop><td :colspan="catalogueLayout.visible.size"><div class="inline-dubbing-content"><p v-if="expandedDubbingLoading">{{ t('Загрузка озвучек…') }}</p><div v-else-if="!expandedDubbingRows.length" class="dubbing-empty inline-dubbing-empty">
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
</table></div></td></tr></template></tbody></table></div><div v-else><div class="wall" :class="'wall-'+wallSize.toLowerCase()"><article v-reveal v-for="(m,i) in isSeries?shows:movies" :key="m.id" :data-klm-page="itemPage(i)" @click="isSeries?openShow(m):openMovie(m)" role="link" tabindex="0" @keydown.enter.self="isSeries?openShow(m):openMovie(m)"><div class="poster"><PosterImage :src="m.poster" :alt="m.title||''"/><div class="poster-badges"><span v-if="isSeries?!!m.resolution:(m.resolution==='4K'||m.resolution==='1080p')" class="resolution-tag" :class="isSeries?resolutionChipClass(m):(m.resolution==='4K'?'quality-4k':'quality-normal')">{{isSeries?resolutionChipLabel(m):m.resolution}}</span><span v-if="showSdrTag(m)" class="hdr-tag hdr-tag-sdr">SDR</span><span v-for="tag in (isSeries?[]:hdrTags(m))" :key="tag" class="hdr-tag">{{tag}}</span></div><span v-if="isSeries&&Number(m.dubbing_count||0)>0" class="poster-dubbing" :aria-label="t('Озвучек: ')+m.dubbing_label"><AudioLines class="klm-icon" :size="14" aria-hidden="true" />{{m.dubbing_label||m.dubbing_count}}</span><span v-if="m.rating" class="poster-rating klm-rating" :class="ratingTone(m.rating)"><component :is="ratingIcon(m.rating)" class="klm-rating-icon" :size="15" aria-hidden="true" />{{ratingLabel(m.rating)}}</span></div><WallTitle :title="m.title||t('Без названия')"/><small>{{m.year||'—'}}</small></article></div></div><div v-if="duplicatesActive&&(isSeries?shows:movies).length===0&&!error&&!catalogLoading" class="no-results" role="status">
 <template v-if="duplicatesScanning"><h3>{{ t('Ищем дубликаты…') }}</h3></template>
 <template v-else>
  <CopyX class="no-results-art" :size="88" :stroke-width="1.5" aria-hidden="true"/>
  <h3>{{ t('Дубликатов не найдено') }}</h3>
  <p>{{ t('По запросу ничего не нашлось') }}</p>
  <button type="button" @click="resetDuplicateFilters">{{ t('Сбросить фильтры') }}</button>
 </template>
</div><div v-else-if="(isSeries?shows:movies).length===0&&!error&&!catalogLoading" class="no-results" role="status"><svg class="no-results-art" viewBox="0 0 164 164" width="164" height="164" fill="none" aria-hidden="true"><circle cx="70" cy="70" r="44" stroke="currentColor" stroke-width="7"/><path d="M102 103L139 140" stroke="currentColor" stroke-width="9" stroke-linecap="round"/><path d="M55 70h30" stroke="currentColor" stroke-width="6" stroke-linecap="round"/><circle cx="70" cy="70" r="57" stroke="currentColor" stroke-opacity=".18" stroke-width="2" stroke-dasharray="5 9"/></svg><h3>{{section==='new'?t('Новинок пока нет'):t('Ничего не найдено')}}</h3><p>{{section==='new'?t('В Kodi пока нет новых фильмов и сериалов в списке недавно добавленного.'):t('Попробуй убрать один из фильтров или изменить поисковый запрос.')}}</p><button v-if="section==='new'" @click="go('movies')">{{ t('Перейти в фильмы') }}</button><button v-else @click="clearFilters">{{ t('Сбросить фильтры') }}</button></div><div v-if="!selected&&!collectionSelected" :ref="setAutoPageElement" class="catalog-auto-sentinel" aria-hidden="true"></div><div class="pagination pagination-count-only"><span>{{isSeries?showTotal:total}} {{isSeries?t('сериалов'):t('фильмов')}}</span></div></section><section v-if="selected" class="detail-page"><div class="detail-actions"><button @click="backToCatalog">{{ t('← Назад в каталог') }}</button><div class="detail-navigation"><button :disabled="detailIndex<=0" @click="navigateDetail(-1)">{{ t('← Предыдущий') }}</button><button :disabled="detailIndex>=detailItems.length-1" @click="navigateDetail(1)">{{ t('Следующий →') }}</button></div></div>
<section class="media-detail detail-swap" :key="detailType+'-'+selected.id"><div v-reveal class="media-cover"><FadeBackdrop :src="selected.fanart"/><span class="media-poster poster-frame"><PosterImage :src="selected.poster" :alt="selected.title||''" eager/></span><div class="media-head"><span class="detail-kind">{{detailType==='series'?t('СЕРИАЛ'):t('ФИЛЬМ')}}</span><h2>{{selected.title}}</h2><div class="media-meta"><span v-if="selected.year">{{selected.year}}</span><span v-if="selected.age_rating" class="age-rating" :title="t('Возрастная классификация Kodi: ')+selected.age_rating">{{selected.age_rating}}</span><span v-if="selected.rating" class="media-score klm-rating" :class="ratingTone(selected.rating)"><component :is="ratingIcon(selected.rating)" class="klm-rating-icon" :size="15" aria-hidden="true" />{{ratingLabel(selected.rating)}}</span><span v-if="selected.runtime">{{formatRuntime(selected.runtime)}}</span><span v-if="mediaQualityTags(selected).length" class="media-meta-divider" aria-hidden="true"></span><span v-if="mediaQualityTags(selected).length" class="media-meta-tags"><span v-for="tag in mediaQualityTags(selected)" :key="tag" class="media-quality-chip" :class="{'media-quality-low':tag==='LC','fr-badge-host':detailBadgeStyle!=='standard'&&!!frBadgeUrl(tag)}">
 <img v-if="frBadgeUrl(tag)" :src="frBadgeUrl(tag)" :alt="tag" class="fr-badge-image" @error="($event.target as HTMLImageElement).parentElement?.classList.remove('fr-badge-host')"/>
 <span class="fr-badge-label">{{tag}}</span></span></span><span v-if="detailType==='movie'&&fileContainer(selected)" class="media-meta-divider" aria-hidden="true"></span><span v-if="detailType==='movie'&&fileContainer(selected)" class="media-quality-chip" :class="{'fr-badge-host':detailBadgeStyle!=='standard'&&!!frBadgeUrl(fileContainer(selected))}">
 <img v-if="frBadgeUrl(fileContainer(selected))" :src="frBadgeUrl(fileContainer(selected))" :alt="fileContainer(selected)" class="fr-badge-image" @error="($event.target as HTMLImageElement).parentElement?.classList.remove('fr-badge-host')"/>
 <span class="fr-badge-label">{{fileContainer(selected)}}</span></span><span v-if="selected.seasons">{{seriesSeasonCount(selected)}} {{ t('сезонов ·') }} {{seriesEpisodeCount(selected)}} {{ t('серий') }}</span>

 </div><div class="genre-tags"><span v-for="genre in String(selected.genres||'').split(/[,/]/).map((x:string)=>x.trim()).filter(Boolean)" :key="genre">{{genreLabel(genre)}}</span></div><p class="media-synopsis">{{selected.plot||t('Описание отсутствует в Kodi')}}</p><div v-if="(detailType==='movie'&&selected.file_path)||(detailType==='series'&&seriesLocation(selected))" class="media-file-path klm-path-popover" tabindex="0" :aria-label="t('Расположение файла на NAS')" @mouseenter="movePathTip" @mousemove="movePathTip" @mouseleave="hidePathTip" @focus="focusPathTip" @blur="hidePathTip"><Folder class="klm-icon" :size="20" aria-hidden="true" /><span>{{detailType==='series'?seriesLocation(selected):decodeKodiPath(selected.file_path)}}</span></div></div></div>
<div v-reveal class="media-content"><div class="media-tabs" role="tablist" :aria-label="t('Информация о медиа')" @keydown="handleMediaTabKey"><button type="button" role="tab" id="media-tab-description" :aria-selected="detailTab==='description'" :tabindex="detailTab==='description' ? 0 : -1" :aria-controls="detailTab==='description' ? 'media-panel-description' : undefined" :class="{chosen:detailTab==='description'}" @click="detailTab='description'"><ClipboardList class="klm-icon" :size="20" aria-hidden="true" /><span>{{ t('Характеристики') }}</span></button><button v-if="selected.seasons" type="button" role="tab" id="media-tab-seasons" :aria-selected="detailTab==='seasons'" :tabindex="detailTab==='seasons' ? 0 : -1" :aria-controls="detailTab==='seasons' ? 'media-panel-seasons' : undefined" :class="{chosen:detailTab==='seasons'}" @click="detailTab='seasons';seasonNum=selected.seasons.some((s:any)=>s.number===1)?1:(selected.seasons.find((s:any)=>s.number>0)?.number??0)"><Clapperboard class="klm-icon" :size="20" aria-hidden="true" /><span>{{ t('Сезоны') }}</span></button><button type="button" role="tab" id="media-tab-audio" :aria-selected="detailTab==='audio'" :tabindex="detailTab==='audio' ? 0 : -1" :aria-controls="detailTab==='audio' ? 'media-panel-audio' : undefined" :class="{chosen:detailTab==='audio'}" @click="detailTab='audio'"><Headphones class="klm-icon" :size="20" aria-hidden="true" /><span>{{ t('Звуковые дорожки') }}</span></button></div>
<div v-if="detailTab==='description'" v-reveal id="media-panel-description" role="tabpanel" aria-labelledby="media-tab-description" tabindex="0" class="media-panel"><dl class="media-facts"><dt>{{ t('Название') }}</dt><dd>{{selected.title}}</dd><dt>{{ t('Год') }}</dt><dd>{{selected.year||'—'}}</dd><dt>{{ t('Жанры') }}</dt><dd>{{genreLabel(selected.genres)||'—'}}</dd><dt>{{ t('Рейтинг') }}</dt><dd><span class="klm-rating" :class="ratingTone(selected.rating)"><component v-if="ratingLabel(selected.rating)!=='—'" :is="ratingIcon(selected.rating)" class="klm-rating-icon" :size="15" aria-hidden="true" />{{ratingLabel(selected.rating)}}</span></dd><dt v-if="selected.seasons">{{ t('Сезонов / серий') }}</dt><dd v-if="selected.seasons">{{seriesSeasonCount(selected)}} / {{seriesEpisodeCount(selected)}}</dd><dt>{{ t('Продолжительность') }}</dt><dd>{{formatRuntime(selected.runtime)||'—'}}</dd><dt>{{ t('Разрешение') }}</dt><dd>{{detailResolutionLabel(selected)}}</dd><dt v-if="selected.video_codec">{{ t('Видеокодек') }}</dt><dd v-if="selected.video_codec">{{selected.video_codec||'—'}}</dd><dt v-if="hasHdrValue(selected)">HDR / Dolby Vision</dt><dd v-if="hasHdrValue(selected)">{{selected.hdr}}{{selected.hdr_detail&&!String(selected.hdr).includes(selected.hdr_detail)?' · '+selected.hdr_detail:''}}</dd><dt v-if="selected.premiered">{{ t('Премьера') }}</dt><dd v-if="selected.premiered">{{selected.premiered}}</dd></dl><section v-if="castMembers.length" class="cast-section"><h3>{{ t('В главных ролях') }}</h3><div class="cast-list"><article v-reveal v-for="(person,i) in castMembers" :key="i" class="cast-card"><PosterImage v-if="person.photo" :src="person.photo" :alt="person.name"/><div v-else class="cast-avatar" aria-hidden="true">♙</div><b>{{person.name}}</b><small v-if="person.role">{{person.role}}</small></article></div></section><section v-if="detailType==='series'&&relatedShows.length&&detailTab==='description'" v-reveal class="related-section"><h3>{{ t('Похожие сериалы') }}</h3><div class="wall wall-s"><article v-reveal v-for="m in relatedShows" :key="m.id" @click="openShow(m)" role="link" tabindex="0" @keydown.enter.self="openShow(m)"><div class="poster"><PosterImage :src="m.poster" :alt="m.title||''"/><span v-if="m.rating" class="poster-rating klm-rating" :class="ratingTone(m.rating)"><component :is="ratingIcon(m.rating)" class="klm-rating-icon" :size="15" aria-hidden="true" />{{ratingLabel(m.rating)}}</span></div><WallTitle :title="m.title||t('Без названия')"/></article></div></section></div>
<div v-if="detailTab==='audio'" v-reveal id="media-panel-audio" role="tabpanel" aria-labelledby="media-tab-audio" tabindex="0" class="media-panel dubbings-panel"><div v-if="detailType==='movie'&&!movieDubbings.length&&!dubbingEdit" class="dubbing-empty"><div class="dubbing-empty-icon" aria-hidden="true">♫</div><strong>{{ t('Озвучки пока не добавлены') }}</strong><p>{{ t('У этого фильма есть звуковые дорожки, но их названия ещё не внесены в каталог.') }}</p><button class="primary" @click="dubbingEdit=true">{{ t('＋ Добавить озвучки') }}</button></div><div v-if="(detailType==='series'&&seasonDubbings.length)||movieDubbings.length||dubbingEdit" class="dubbing-heading"><div><p class="hint">{{ t('Озвучки, внесённые вручную или найденные в файлах') }}</p></div><button class="primary dubbing-mode-button" @click="dubbingEdit=!dubbingEdit"><span :class="{'dubbing-actions-hidden':!dubbingEdit}">{{ t('✓ Завершить редактирование') }}</span><span :class="{'dubbing-actions-hidden':dubbingEdit}">{{ t('✎ Редактировать') }}</span></button></div>
<template v-if="detailType==='series'"><div v-if="!seasonDubbings.length&&!dubbingEdit" class="dubbing-empty"><div class="dubbing-empty-icon" aria-hidden="true">♫</div><strong>{{ t('Озвучки пока не добавлены') }}</strong><p>{{ t('Добавь озвучки по сезонам — без повторения одних и тех же названий для каждой серии.') }}</p><button class="primary" @click="dubbingEdit=true">{{ t('＋ Добавить озвучки') }}</button></div><table v-if="seasonDubbings.length||dubbingEdit" class="dubbing-table dubbing-seasons"><thead><tr><th>№</th><th>{{ t('Сезон') }}</th><th>{{ t('Озвучки') }}</th><th class="action-column"><span :class="{'dubbing-actions-hidden':!dubbingEdit}">{{ t('Изменить') }}</span></th></tr></thead><tbody><template v-for="(sn,i) in availableSeasons" :key="sn"><tr><td>{{i+1}}</td><td><b>{{sn===0?t('Спецматериалы'):t('Сезон ')+sn}}</b></td><td><SeasonDubbingChips :names="seasonDubbingEntries(sn)"/></td><td class="dubbing-action-cell"><button class="small-action dubbing-season-action" :class="{'dubbing-actions-hidden':!dubbingEdit}" :aria-label="t('Изменить озвучки сезона ')+sn" @click="editSeason(sn)">{{seasonEdit===sn?'−':'+'}}</button></td></tr><tr v-if="dubbingEdit&&seasonEdit===sn" class="dubbing-editor-row"><td colspan="4"><div class="episode-editor"><h4>{{ t('Ручные озвучки') }} · {{sn===0?t('Спецматериалы'):t('Сезон ')+sn}}</h4><table class="dubbing-subtable"><thead><tr><th>№</th><th>{{ t('Название озвучки') }}</th><th>{{ t('Тип озвучки') }}</th><th>{{ t('Удалить') }}</th></tr></thead><tbody><tr v-for="(entry,j) in seasonDraft" :key="j"><td>{{j+1}}</td><td><input v-model="entry.name" :aria-label="t('Название озвучки сезона')" :placeholder="t('Например, AniLibria')" maxlength="200"></td><td><DarkSelect v-model="entry.dubbing_type" :label="t('Тип озвучки')" :options="[{value:'',label:t('Не указан')},...dubbingTypes.map(type=>({value:type,label:t(type)}))]"/></td><td><button class="danger-icon" @click="seasonDraft.splice(j,1)" :aria-label="t('Удалить озвучку')">✕</button></td></tr></tbody></table><div class="editor-actions"><button class="editor-btn editor-btn-add" :disabled="dubbingSaving||seasonSaveSuccess" @click="seasonDraft.push({name:'',dubbing_type:''})"><span aria-hidden="true">＋</span> {{ t('Добавить строку') }}</button><span v-if="seasonSaveSuccess" class="editor-save-feedback" role="status"><span aria-hidden="true">✓</span> {{ t('Изменения сохранены') }}</span><button class="editor-btn editor-btn-save" :disabled="dubbingSaving||seasonSaveSuccess" @click="saveSeasonDubbings(sn)">{{dubbingSaving?t('Сохранение…'):seasonSaveSuccess?t('✓ Сохранено'):t('✓ Сохранить')}}</button><button class="editor-btn editor-btn-cancel" :disabled="dubbingSaving||seasonSaveSuccess" @click="seasonEdit=null">{{ t('Отмена') }}</button></div></div></td></tr></template></tbody></table></template>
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
      <tr v-for="(d,i) in dubbings" :key="d.id">
        <td>{{i+1}}</td>
        <td>{{d.name}} <small v-if="d.source==='file'" class="dub-file-label">{{t('Из файла')}}</small></td>
        <td class="dubbing-action-cell">
          <div v-if="d.source!=='file'" class="dubbing-row-actions" :class="{'dubbing-actions-hidden':!dubbingEdit}">
            <button type="button" class="dubbing-row-action" :aria-label="t('Редактировать озвучку')"
              @mouseenter="showDubbingActionTip" @mousemove="showDubbingActionTip" @mouseleave="hideDubbingActionTip"
              @focus="showDubbingActionTip" @blur="hideDubbingActionTip" @keydown.esc="hideDubbingActionTip"
              @click="openDubbingAction('rename',d,$event)">
              <Pencil class="klm-icon" :size="16" aria-hidden="true"/>
            </button>
            <button type="button" class="dubbing-row-action danger-icon" :aria-label="t('Удалить озвучку')"
              @mouseenter="showDubbingActionTip" @mousemove="showDubbingActionTip" @mouseleave="hideDubbingActionTip"
              @focus="showDubbingActionTip" @blur="hideDubbingActionTip" @keydown.esc="hideDubbingActionTip"
              @click="openDubbingAction('delete',d,$event)">
              <Trash2 class="klm-icon" :size="16" aria-hidden="true"/>
            </button>
          </div>
        </td>
      </tr>
    </tbody>
  </table>
  <form v-if="dubbingEdit" class="dubbing-add" @submit.prevent="saveDubbing">
    <input v-model="dubbingDraft" class="dubbing-add-input" :aria-label="t('Название озвучки')" :placeholder="t('Название озвучки')">
    <button type="submit" class="dubbing-add-button" :disabled="dubbingSaving||!dubbingDraft.trim()">
      {{dubbingSaving?t('Добавляем…'):t('+ Добавить озвучку')}}
    </button>
  </form>
</template></div>
<div v-if="detailTab==='seasons'&&selected.seasons" v-reveal id="media-panel-seasons" role="tabpanel" aria-labelledby="media-tab-seasons" tabindex="0" class="media-panel"><div class="season-pager"><button v-if="seasonPages>1" class="season-pager-arrow" :disabled="seasonPage===0" @click="stepSeasonPage(-1)" :aria-label="t('Предыдущие сезоны')"><ChevronLeft class="klm-icon" :size="22" aria-hidden="true" /></button><div class="season-segment" role="group" :aria-label="t('Выбор сезона')"><button v-for="sn in visibleSeasonNumbers" :key="sn" class="season-segment-button" :class="{chosen:seasonNum===sn}" :aria-pressed="seasonNum===sn" @click="seasonNum=sn">{{sn===0?t('Спецматериалы'):t('Сезон ')+sn}}</button></div><button v-if="seasonPages>1" class="season-pager-arrow" :disabled="seasonPage>=seasonPages-1" @click="stepSeasonPage(1)" :aria-label="t('Следующие сезоны')"><ChevronRight class="klm-icon" :size="22" aria-hidden="true" /></button><span v-if="seasonPages>1" class="season-page-count">{{seasonPage+1}} / {{seasonPages}}</span></div><div v-for="e in (selected.episodes||[]).filter(e=>e.season_number===seasonNum)" :key="e.id" v-reveal class="episode-row"><img v-if="e.thumb" :src="e.thumb" :alt="e.title||''" loading="lazy"><div><b>{{e.number}}. {{e.title}}</b><p class="episode-meta"><span class="klm-rating" :class="ratingTone(e.rating)"><component v-if="ratingLabel(e.rating)!=='—'" :is="ratingIcon(e.rating)" class="klm-rating-icon" :size="14" aria-hidden="true" />{{ratingLabel(e.rating)}}</span> <span class="episode-info-chip episode-resolution-chip">{{e.resolution||'—'}}</span><span class="episode-info-chip episode-audio-count-chip">{{ t('Озвучек:') }} {{e.dubbing_count??0}}</span></p><p>{{e.plot}}</p></div></div></div>
<section v-if="detailType==='movie'&&related.length" v-reveal class="related-section"><h3>{{ t('Похожие фильмы') }}</h3><div class="wall wall-s"><article v-reveal v-for="m in related" :key="m.id" @click="openMovie(m)" role="link" tabindex="0" @keydown.enter.self="openMovie(m)"><div class="poster"><PosterImage :src="m.poster" :alt="m.title||''"/><span v-if="m.rating" class="poster-rating klm-rating" :class="ratingTone(m.rating)"><component :is="ratingIcon(m.rating)" class="klm-rating-icon" :size="15" aria-hidden="true" />{{ratingLabel(m.rating)}}</span></div><WallTitle :title="m.title||t('Без названия')"/></article></div></section></div></section></section></template></template></main><Teleport to="body">
  <div v-if="dubbingActionTip" class="klm-floating-popover klm-cursor-tooltip" role="tooltip"
    :style="{left:dubbingActionTip.x+'px',top:dubbingActionTip.y+'px'}">{{dubbingActionTip.text}}</div>
  <Transition name="release-fade">
    <div v-if="dubbingAction" class="release-backdrop" @click.self="closeDubbingAction">
      <section ref="dubbingDialog" class="release-dialog dubbing-dialog" tabindex="-1"
        :role="dubbingAction.mode==='delete'?'alertdialog':'dialog'" aria-modal="true" aria-labelledby="dubbing-action-title"
        :aria-describedby="dubbingAction.mode==='delete'?'dubbing-delete-description':undefined"
        :aria-busy="dubbingActionPending" @keydown="onDialogKeydown($event,dubbingDialog,closeDubbingAction)">
        <button type="button" class="release-close" :aria-label="t('Закрыть')" :disabled="dubbingActionPending" @click="closeDubbingAction">×</button>
        <h2 id="dubbing-action-title">{{dubbingAction.mode==='rename'?t('Редактировать озвучку'):t('Удалить озвучку?')}}</h2>
        <form @submit.prevent="submitDubbingAction">
          <label v-if="dubbingAction.mode==='rename'" class="dubbing-rename-field">
            {{ t('Название озвучки') }}
            <input ref="dubbingNameInput" v-model="dubbingNameDraft" class="dubbing-add-input" maxlength="200"
              :disabled="dubbingActionPending" required>
          </label>
          <p v-else id="dubbing-delete-description">{{t('«{0}» будет удалена из каталога озвучек.',dubbingAction.dubbing.name)}}</p>
          <p v-if="dubbingActionError" class="error" role="alert">{{t(dubbingActionError)}}</p>
          <div class="release-actions">
            <button type="button" class="release-secondary" :disabled="dubbingActionPending" @click="closeDubbingAction">{{ t('Отмена') }}</button>
            <button v-if="dubbingAction.mode==='rename'" type="submit" class="primary"
              :disabled="dubbingActionPending||!dubbingNameDraft.trim()||dubbingNameDraft.trim()===dubbingAction.dubbing.name">
              {{dubbingActionPending?t('Сохраняем…'):t('Сохранить')}}
            </button>
            <button v-else type="submit" class="dubbing-confirm-action" :disabled="dubbingActionPending">
              {{dubbingActionPending?t('Удаляем…'):t('Удалить')}}
            </button>
          </div>
        </form>
      </section>
    </div>
  </Transition>
  <span v-if="pathTip" class="klm-path-cursor-tip" role="tooltip" :style="{left:pathTip.x+'px',top:pathTip.y+'px'}">{{ t('Путь к файлу в медиатеке Kodi') }}</span></Teleport><Transition name="klm-loader"><div v-if="saveOverlay!=='idle'" class="klm-loader-backdrop" role="status" aria-live="polite"><div class="klm-loader-card"><div v-if="saveOverlay==='saving'" class="klm-loader-spinner"></div><div v-else class="klm-loader-check">✓</div><strong>{{saveOverlay==='saving'?t('Сохраняем изменения…'):t('Изменения сохранены')}}</strong><small>{{saveOverlay==='saving'?t('Обновляем каталог озвучек'):t('Готово')}}</small></div></div></Transition><Transition name="release-fade"><div v-if="releaseModal" class="release-backdrop" @click.self="dismissRelease"><section ref="releaseDialog" class="release-dialog" tabindex="-1" @keydown="onDialogKeydown($event,releaseDialog,dismissRelease)" role="dialog" aria-modal="true" aria-labelledby="release-title"><button class="release-close" @click="dismissRelease" :aria-label="t('Закрыть')">×</button><div class="release-eyebrow"><span class="release-dot"></span> {{ t('ОБНОВЛЕНИЕ ·') }} {{activeRelease.version}}</div><h2 id="release-title">{{t(activeRelease.title)}}</h2><p>{{ t('Изменения выбранной версии Kodi Library Manager:') }}</p><div class="release-notes"><div v-for="(item,i) in activeReleaseItems" :key="i"><span class="change-type" :class="'change-'+releaseKind(item.kind)">{{t(releaseTypes[releaseKind(item.kind)])}}</span><span>{{t(item.text)}}</span></div></div><div class="release-actions"><button class="primary" @click="releaseDetails">{{ t('Показать подробнее') }}</button><button class="release-secondary" @click="dismissRelease">{{ t('Закрыть') }}</button></div></section></div></Transition></div></template>
