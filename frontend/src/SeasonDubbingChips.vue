<script setup lang="ts">
import {dubbingLabel, locale, t} from './i18n';
import {computed,ref,watch,onMounted,onBeforeUnmount,nextTick} from 'vue';
import {cursorTipFromMouse,cursorTipFromKeyboardFocus} from './cursorTooltip';
import DubbingOrderHandle from './DubbingOrderHandle.vue';
type Dubbing = {id?:number,name:string,dubbing_type?:string|null,source?:'manual'|'file'};
const props=defineProps<{names:(string|Dubbing)[],showAll?:boolean,editing?:boolean,scope?:string,saving?:boolean}>();
const emit=defineEmits<{move:[from:number,to:number]; step:[id:number,direction:number]}>();
const names=computed(()=>props.names.map(d=>typeof d==='string'
 ? {id:undefined,name:dubbingLabel(d),dubbing_type:null}
 : {...d,name:dubbingLabel(d.name)}));
const flarrowVariants = computed(()=>{
 const labels = new Set(names.value.map(d=>d.name.trim().toLowerCase()));
 return labels.has('flarrow films') && labels.has('flarrowfilms');
});
function tooltipFor(d:Dubbing){
 if(d.source==='file')return t('Из файла');
 return d.dubbing_type?t(d.dubbing_type):t('Тип озвучки не указан');
}
const popup=ref<{label:string,top:number,left:number}|null>(null);
function reveal(event:MouseEvent|FocusEvent,label:string){
 if(props.editing)return;
 const p=event instanceof MouseEvent?cursorTipFromMouse(event,330):cursorTipFromKeyboardFocus(event,330);
 if(!p)return;
 popup.value={label,top:p.y,left:p.x};
}
function conceal(){popup.value=null}

const root=ref<HTMLElement|null>(null);
const visible=ref(0);
const overflowLabel=()=>names.value.slice(visible.value).map(d=>d.name+(d.dubbing_type?' — '+t(d.dubbing_type):'')).join(' · ');
let observer:ResizeObserver|null=null;
function measure(){
 if(props.showAll||props.editing){visible.value=props.names.length;return}
 const el=root.value;if(!el)return;
 const available=el.clientWidth;if(!available){visible.value=0;return}
 const labels=names.value.map(d=>d.name);
 const canvas=document.createElement('canvas');const ctx=canvas.getContext('2d');
 if(!ctx){visible.value=labels.length;return}
 const {fontFamily,fontWeight}=getComputedStyle(el);
 ctx.font=`${fontWeight} 12px ${fontFamily}`;
 const widths=labels.map(n=>Math.ceil(ctx.measureText(n).width)+24);
 const gap=6;const reserve=54;
 let used=0,n=0;
 for(let i=0;i<widths.length;i++){
   const needsOverflow=i<widths.length-1;
   if(used+widths[i]+(n?gap:0)+(needsOverflow?reserve+gap:0)>available)break;
   used+=widths[i]+(n?gap:0);n++;
 }
 visible.value=n;
}
onMounted(()=>{
 observer=new ResizeObserver(measure);
 if(root.value)observer.observe(root.value);
 void nextTick(measure);
 if(!props.showAll)void document.fonts.ready.then(measure);
});
onBeforeUnmount(()=>observer?.disconnect());
watch(()=>[props.names,props.showAll,props.editing,locale.value],()=>nextTick(measure),{deep:true});
watch(()=>props.editing,conceal);
</script>
<template>
  <div ref="root" class="season-dubbing-chips" :class="{'season-dubbing-chips-all':showAll,'season-dubbing-chips-editable':editing}">
    <template v-if="names.length">
      <template v-for="(d,i) in names.slice(0,editing?names.length:visible)" :key="d.id??i">
        <DubbingOrderHandle v-if="editing&&scope&&d.id!==undefined&&names.length>1" :id="d.id" :scope="scope" :label="d.name" :disabled="saving"
          @move="(from,to)=>emit('move',from,to)" @step="(id,direction)=>emit('step',id,direction)"/>
        <span v-else class="season-dubbing-chip" :tabindex="editing?undefined:0" @mouseenter="reveal($event,tooltipFor(d))"
          @mousemove="reveal($event,tooltipFor(d))" @mouseleave="conceal" @focus="reveal($event,tooltipFor(d))" @blur="conceal">{{d.name}}</span>
      </template>
      <span v-if="!editing&&names.length>visible" class="season-dubbing-overflow" tabindex="0"
        @mouseenter="reveal($event,overflowLabel())" @mousemove="reveal($event,overflowLabel())" @mouseleave="conceal"
        @focus="reveal($event,overflowLabel())" @blur="conceal">+{{names.length-visible}}</span>
    </template>
    <span v-else class="muted">{{t('Не указаны')}}</span>
    <small v-if="flarrowVariants" class="muted dubbing-variant-note">{{t('Варианты для сверки: Flarrow Films и FlarrowFilms')}}</small>
    <Teleport to="body">
      <div v-if="popup&&!editing" class="klm-floating-popover klm-cursor-tooltip klm-dubbing-chip-tooltip" role="tooltip"
        :style="{top:popup.top+'px',left:popup.left+'px'}">{{popup.label}}</div>
    </Teleport>
  </div>
</template>
