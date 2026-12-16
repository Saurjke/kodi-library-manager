<script setup lang="ts">
import {computed, watch} from 'vue';
import {ArrowUpRight, ChevronLeft, ChevronRight} from '@lucide/vue';
import Odometer from './Odometer.vue';
import PosterImage from './PosterImage.vue';
import {artworkUrl} from './artwork';
import {locale, t} from './i18n';

const groups = [
 {key:'bdmv', label:'Структура Blu-ray (BDMV)'},
 {key:'legacy', label:'Устаревший контейнер'},
 {key:'resolution', label:'Низкое разрешение'},
 {key:'codec', label:'Устаревший кодек'},
 {key:'mp4', label:'Контейнер MP4'},
 {key:'missing', label:'Не хватает данных'},
] as const;
type Group = typeof groups[number]['key'];
type Media = 'movie' | 'series';
export type ReplacementQueueState = {media:Media|'all'; group:Group|null; page:number};
export type ReplacementCandidate = {
 id:number; title?:string|null; poster?:string|null; year?:number|null; resolution?:string|null;
 video_codec?:string|null; media_type:Media; affected_episodes?:number|null; episodes_total?:number|null;
 legacy_containers?:string[];
 issues:{code:string; label:string; group:Group; count:number}[];
};
const props = defineProps<{candidates:ReplacementCandidate[]}>();
const emit = defineEmits<{open:[item:ReplacementCandidate]}>();
const state = defineModel<ReplacementQueueState>({required:true});
const media = computed(()=>state.value.media);
const group = computed(()=>state.value.group);
const page = computed(()=>state.value.page);
const pageSize = 8;
const mediaOptions = [
 {key:'all',label:'Всё'},
 {key:'movie',label:'Фильмы'},
 {key:'series',label:'Сериалы'},
] as const;
const number = computed(()=>new Intl.NumberFormat(locale.value));
const selected = computed(()=>media.value==='all'?props.candidates:props.candidates.filter(item=>item.media_type===media.value));
const breakdown = computed(()=>{
 const counts = new Map<Group,number>();
 for(const item of selected.value){
  for(const key of new Set(item.issues.map(issue=>issue.group)))counts.set(key,(counts.get(key)??0)+1);
 }
 return groups.flatMap(item=>counts.has(item.key)?[{...item,count:counts.get(item.key)!}]:[]);
});
const filtered = computed(()=>group.value?selected.value.filter(item=>item.issues.some(issue=>issue.group===group.value)):selected.value);
const pageCount = computed(()=>Math.max(1,Math.ceil(filtered.value.length/pageSize)));
const start = computed(()=>(page.value-1)*pageSize);
const visible = computed(()=>filtered.value.slice(start.value,start.value+pageSize));
watch(breakdown, values=>{
 if(group.value&&!values.some(item=>item.key===group.value)) state.value={...state.value,group:null,page:1};
});
watch(pageCount, value=>{
 if(page.value>value) state.value={...state.value,page:value};
});

function selectMedia(value: Media|'all'){
 state.value={media:value,group:null,page:1};
}
function selectGroup(value: Group){
 state.value={...state.value,group:group.value===value?null:value,page:1};
}
function stepPage(delta: number){
 state.value={...state.value,page:Math.min(pageCount.value,Math.max(1,page.value+delta))};
}
function caption(item:ReplacementCandidate){
 const context=item.media_type==='series'
  ? t('{0} из {1} серий',number.value.format(item.affected_episodes??0),number.value.format(item.episodes_total??0))
  : [item.resolution,item.video_codec].filter(Boolean).join(' · ');
 return [t(item.media_type==='series'?'Сериал':'Фильм'),item.year,context].filter(Boolean).join(' · ');
}
</script>

<template>
 <section id="replacement-queue" class="quality-command replacement-section" aria-labelledby="replacement-title">
  <div class="panel-heading replacement-heading">
   <div class="replacement-title">
    <h3 id="replacement-title">{{t('Кандидаты на замену')}}</h3>
    <span class="replacement-count"><span aria-hidden="true"> / </span>{{number.format(filtered.length)}} {{t('требуют проверки')}}</span>
   </div>
   <p class="replacement-description">
    {{t('Фильмы и сериалы для проверки по локальному каталогу Kodi.')}}<br>
    {{t('Структуры Blu-ray в приоритете, MP4 можно перенести в MKV без перекодирования, если дорожки совместимы.')}}
   </p>
   <div v-if="candidates.length" class="media-tabs replacement-media" role="group" :aria-label="t('Тип контента')">
    <button v-for="option in mediaOptions" :key="option.key" type="button" :class="{chosen:media===option.key}"
     :aria-pressed="media===option.key" @click="selectMedia(option.key)">{{t(option.label)}}</button>
   </div>
  </div>
  <template v-if="candidates.length">
   <div v-if="breakdown.length" class="replacement-summary" role="group" :aria-label="t('Причины для проверки')">
    <button v-for="item in breakdown" :key="item.key" type="button" class="replacement-summary-item"
     :class="['summary-'+item.key,{chosen:group===item.key}]" :aria-pressed="group===item.key"
     @click="selectGroup(item.key)"><b><Odometer :value="item.count"/></b> {{t(item.label)}}</button>
   </div>
   <div v-if="visible.length" class="replacement-list">
    <button v-for="item in visible" :key="item.media_type+':'+item.id" type="button" class="replacement-item" @click="emit('open',item)">
     <PosterImage :src="artworkUrl(item.media_type,item.id,'poster',item.poster)" :alt="item.title||''"/>
     <span class="replacement-info">
      <b>{{item.title||t('Без названия')}}</b>
      <small>{{caption(item)}}</small>
      <span class="replacement-reasons">
       <span v-for="issue in item.issues" :key="issue.code" :class="'reason-'+issue.group">
        {{t(issue.label)}}<template v-if="issue.group==='legacy'&&item.legacy_containers?.length"> · {{item.legacy_containers.join(' / ')}}</template><template v-if="item.media_type==='series'"> · {{number.format(issue.count)}}</template>
       </span>
      </span>
     </span>
     <ArrowUpRight class="replacement-arrow" :size="16" aria-hidden="true"/>
    </button>
   </div>
   <p v-else class="no-data">{{t('В этой категории кандидатов нет.')}}</p>
   <div v-if="pageCount>1" class="replacement-pager">
    <span>{{t('Показаны')}} {{start+1}}–{{Math.min(start+pageSize,filtered.length)}} {{t('из')}} {{number.format(filtered.length)}}</span>
    <div>
     <button type="button" :disabled="page===1" @click="stepPage(-1)" :aria-label="t('Предыдущая страница')"><ChevronLeft :size="16"/></button>
     <span>{{page}} / {{pageCount}}</span>
     <button type="button" :disabled="page===pageCount" @click="stepPage(1)" :aria-label="t('Следующая страница')"><ChevronRight :size="16"/></button>
    </div>
   </div>
  </template>
  <p v-else class="no-data">{{t('Кандидатов не найдено. Если библиотека ещё не синхронизирована, сначала запусти синхронизацию.')}}</p>
 </section>
</template>
