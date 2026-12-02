<script setup lang="ts">
import {t} from './i18n';
import {ref,watch,onMounted,onBeforeUnmount,nextTick} from 'vue';
import {cursorTipFromMouse,cursorTipFromKeyboardFocus} from './cursorTooltip';
type Dubbing = {name:string,dubbing_type?:string|null,source?:'manual'|'file'};
const props=defineProps<{names:(string|Dubbing)[],showAll?:boolean}>();
const names=()=>props.names.map(d=>typeof d==='string'?{name:d,dubbing_type:null}:d);
function tooltipFor(d:Dubbing){
 if(d.source==='file')return t('Из файла');
 return d.dubbing_type?t(d.dubbing_type):t('Тип озвучки не указан');
}
const popup=ref<{label:string,top:number,left:number}|null>(null);
function reveal(event:MouseEvent|FocusEvent,label:string){
 const p=event instanceof MouseEvent?cursorTipFromMouse(event,330):cursorTipFromKeyboardFocus(event,330);
 if(!p)return;
 popup.value={label,top:p.y,left:p.x};
}
function conceal(){popup.value=null}

const root=ref<HTMLElement|null>(null);
const visible=ref(0);
let observer:ResizeObserver|null=null;
function measure(){
 if(props.showAll){visible.value=props.names.length;return}
 const el=root.value;if(!el)return;
 const available=el.clientWidth;if(!available){visible.value=0;return}
 const names=props.names.map(d=>typeof d==='string'?d:d.name);
 const canvas=document.createElement('canvas');const ctx=canvas.getContext('2d');
 if(!ctx){visible.value=names.length;return}
 ctx.font='12px Arial, sans-serif';
 const widths=names.map(n=>Math.ceil(ctx.measureText(n).width)+24);
 const gap=6;const reserve=54;
 let used=0,n=0;
 for(let i=0;i<widths.length;i++){
   const needsOverflow=i<widths.length-1;
   if(used+widths[i]+(n?gap:0)+(needsOverflow?reserve+gap:0)>available)break;
   used+=widths[i]+(n?gap:0);n++;
 }
 visible.value=n;
}
onMounted(()=>{observer=new ResizeObserver(measure);if(root.value)observer.observe(root.value);nextTick(measure)});
onBeforeUnmount(()=>observer?.disconnect());
watch(()=>[props.names,props.showAll],()=>nextTick(measure),{deep:true});
</script>
<template><div ref="root" class="season-dubbing-chips" :class="{'season-dubbing-chips-all':showAll}"><template v-if="names().length"><span v-for="(d,i) in names().slice(0,visible)" :key="i" class="season-dubbing-chip" tabindex="0" @mouseenter="reveal($event,tooltipFor(d))" @mousemove="reveal($event,tooltipFor(d))" @mouseleave="conceal" @focus="reveal($event,tooltipFor(d))" @blur="conceal">{{d.name}}</span><span v-if="names().length>visible" class="season-dubbing-overflow" tabindex="0" @mouseenter="reveal($event,names().slice(visible).map(d=>d.name+(d.dubbing_type?' — '+t(d.dubbing_type):'')).join(' · '))" @mousemove="reveal($event,names().slice(visible).map(d=>d.name+(d.dubbing_type?' — '+t(d.dubbing_type):'')).join(' · '))" @mouseleave="conceal" @focus="reveal($event,names().slice(visible).map(d=>d.name+(d.dubbing_type?' — '+t(d.dubbing_type):'')).join(' · '))" @blur="conceal">+{{names().length-visible}}</span></template><span v-else class="muted">{{ t('Не указаны') }}</span><Teleport to="body"><div v-if="popup" class="klm-floating-popover klm-cursor-tooltip" role="tooltip" :style="{top:popup.top+'px',left:popup.left+'px'}">{{popup.label}}</div></Teleport></div></template>
