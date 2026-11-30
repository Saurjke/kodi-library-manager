<script setup lang="ts">
import {audioFormatLabel} from './i18n';
import { ref, computed, onBeforeUnmount } from 'vue';
import { ChevronDown } from '@lucide/vue';
defineProps<{title:string;label:string;items:{name:string;value:number}[]}>();
const trigger = ref<HTMLElement|null>(null);
const panel = ref<HTMLElement|null>(null);
const hovering = ref(false);
const pinned = ref(false);
const visible = computed(()=>hovering.value||pinned.value);
const pos = ref({top:0,left:0});
let closeTimer:ReturnType<typeof setTimeout>|undefined;
function cancelClose(){if(closeTimer)clearTimeout(closeTimer);closeTimer=undefined;}
function placeAtCursor(e:MouseEvent){
 // Hover panel remains near the cursor; keep room on screen for a long list.
 const width=Math.min(340,window.innerWidth-24);
 const left=Math.max(12,Math.min(window.innerWidth-width-12,e.clientX-width/2));
 const top=(window.innerHeight-e.clientY>=240)?Math.min(e.clientY+14,window.innerHeight-48):Math.max(12,e.clientY-320);
 pos.value={top,left};
}
function placeAtTrigger(){
 const el=trigger.value;if(!el)return;
 const r=el.getBoundingClientRect(),width=Math.min(340,window.innerWidth-24);
 pos.value={top:window.innerHeight-r.bottom>240?r.bottom+10:Math.max(12,r.top-320),left:Math.max(12,Math.min(window.innerWidth-width-12,r.left))};
}
function follow(e:MouseEvent){cancelClose();hovering.value=true;if(!pinned.value)placeAtCursor(e)}
function enterPanel(){cancelClose();hovering.value=true}
function focus(e:FocusEvent){cancelClose();hovering.value=true;if((e.currentTarget as HTMLElement).matches(':focus-visible'))placeAtTrigger()}
function leave(){cancelClose();closeTimer=setTimeout(()=>{hovering.value=false;},240);}
function toggle(){cancelClose();pinned.value=!pinned.value;if(pinned.value&&!hovering.value)placeAtTrigger();}
function onEscape(e:KeyboardEvent){if(e.key==='Escape'){pinned.value=false;hovering.value=false;trigger.value?.focus();}}
function onOutside(e:PointerEvent){if(pinned.value&&!trigger.value?.contains(e.target as Node)&&!panel.value?.contains(e.target as Node))pinned.value=false;}
function onScroll(){if(pinned.value)placeAtTrigger();else if(visible.value)hovering.value=false;}
window.addEventListener('keydown',onEscape);
window.addEventListener('pointerdown',onOutside);
window.addEventListener('scroll',onScroll,true);
window.addEventListener('resize',onScroll);
onBeforeUnmount(()=>{cancelClose();window.removeEventListener('keydown',onEscape);window.removeEventListener('pointerdown',onOutside);window.removeEventListener('scroll',onScroll,true);window.removeEventListener('resize',onScroll);});
</script>
<template>
  <span class="audio-overflow klm-audio-portal">
    <button ref="trigger" type="button" class="audio-overflow-trigger" :aria-expanded="visible" @mouseenter="follow" @mousemove="follow" @mouseleave="leave" @focus="focus" @blur="leave" @click.stop="toggle">{{label}} ({{items.length}}) <ChevronDown :size="13" aria-hidden="true"/></button>
    <Teleport to="body"><div v-if="visible" ref="panel" class="audio-overflow-popover klm-audio-popover-fixed" :style="{top:pos.top+'px',left:pos.left+'px'}" role="region" :aria-label="title" tabindex="0" @mouseenter="enterPanel" @mouseleave="leave" @focusin="cancelClose" @focusout="leave"><b>{{title}}</b><div v-for="item in items" :key="item.name"><span>{{audioFormatLabel(item.name)}}</span><strong>{{item.value}}</strong></div></div></Teleport>
  </span>
</template>
