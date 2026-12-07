<script setup lang="ts">
import {ChevronDown} from '@lucide/vue';
import {ref,computed,onMounted,onBeforeUnmount,nextTick} from 'vue';
const props=defineProps<{modelValue:string,label:string,options:{value:string,label:string}[],local?:boolean,action?:boolean}>();
const emit=defineEmits<{(e:'update:modelValue',value:string):void}>();
const open=ref(false),root=ref<HTMLElement|null>(null),menu=ref<HTMLElement|null>(null);
const trigger=ref<HTMLButtonElement|null>(null);
const menuStyle=ref<Record<string,string>>({});
let anchor:DOMRect|null=null;
const current=computed(()=>props.options.find(o=>o.value===props.modelValue)?.label||props.label);
function closeAndFocus(){
 open.value=false;
 trigger.value?.focus({preventScroll:true});
}
function choose(value:string){emit('update:modelValue',value);closeAndFocus()}
function outside(e:PointerEvent){const target=e.target as Node;if(root.value&&!root.value.contains(target)&&!menu.value?.contains(target))open.value=false}
function dismissScroll(e:Event){
 if(!open.value||e.target===menu.value)return;
 const current=root.value?.getBoundingClientRect();
 if(e.type==='scroll'&&anchor&&current&&current.top===anchor.top&&current.left===anchor.left)return;
 if(menu.value?.contains(document.activeElement))closeAndFocus();
 else open.value=false;
}
function focusOption(option:HTMLButtonElement|null|undefined){
 const list=menu.value;
 if(!option||!list)return;
 option.focus({preventScroll:true});
 const item=option.getBoundingClientRect(), viewport=list.getBoundingClientRect();
 if(item.top<viewport.top)list.scrollTop+=item.top-viewport.top;
 else if(item.bottom>viewport.bottom)list.scrollTop+=item.bottom-viewport.bottom;
}
function menuKeys(event:KeyboardEvent){
 if(event.key==='Escape'||event.key==='Tab'){
  if(event.key==='Escape'){event.preventDefault();event.stopPropagation();}
  closeAndFocus();
  return;
 }
 const options=Array.from(menu.value?.querySelectorAll<HTMLButtonElement>('[role="option"]')??[]);
 if(!options.length)return;
 const current=options.indexOf(document.activeElement as HTMLButtonElement);
 let next:number;
 if(event.key==='Home')next=0;
 else if(event.key==='End')next=options.length-1;
 else if(event.key==='ArrowDown')next=(current+1)%options.length;
 else if(event.key==='ArrowUp')next=(current-1+options.length)%options.length;
 else return;
 event.preventDefault();
 focusOption(options[next]);
}
async function toggle(){if(open.value){open.value=false;return}const r=root.value?.getBoundingClientRect();if(!r)return;
 anchor=r;
 const width=Math.min(Math.max(r.width,185),window.innerWidth-16);
 const left=Math.max(8,Math.min(r.left,window.innerWidth-width-8));
 const below=window.innerHeight-r.bottom;const upward=below<200&&r.top>below;
 menuStyle.value={position:'fixed',left:left+'px',top:upward?'auto':r.bottom+6+'px',bottom:upward?window.innerHeight-r.top+6+'px':'auto',width:width+'px',minWidth:width+'px',maxHeight:Math.min(260,Math.max(0,(upward?r.top:below)-14))+'px'};
 open.value=true;await nextTick();
 const selected=menu.value?.querySelector<HTMLButtonElement>('[aria-selected="true"]')
  ??menu.value?.querySelector<HTMLButtonElement>('[role="option"]');
 focusOption(selected);
}
onMounted(()=>{document.addEventListener('pointerdown',outside);window.addEventListener('scroll',dismissScroll,true);window.addEventListener('resize',dismissScroll)});
onBeforeUnmount(()=>{document.removeEventListener('pointerdown',outside);window.removeEventListener('scroll',dismissScroll,true);window.removeEventListener('resize',dismissScroll)});
</script>
<template>
 <div ref="root" class="dark-select">
  <button ref="trigger" type="button" class="dark-select-trigger" :class="{'dashboard-action':action}" :aria-label="label" aria-haspopup="listbox"
   :aria-expanded="open" @click="toggle" @keydown.down.prevent="toggle">
   {{current}}<ChevronDown class="klm-icon dark-select-chevron" :size="17" aria-hidden="true"/>
  </button>
  <Teleport to="body" :disabled="local">
   <div v-if="open" ref="menu" class="dark-select-options dark-select-portal" :style="menuStyle"
    role="listbox" :aria-label="label" @keydown="menuKeys">
    <button v-for="option in options" :key="option.value" type="button" role="option" tabindex="-1"
     :aria-selected="modelValue===option.value" :class="{selected:modelValue===option.value}"
     @click="choose(option.value)">{{option.label}}</button>
   </div>
  </Teleport>
 </div>
</template>
