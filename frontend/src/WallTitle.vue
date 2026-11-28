<script setup lang="ts">
import {ref,watch,onMounted,onBeforeUnmount,nextTick} from 'vue';
import {cursorTipAt,cursorTipFromMouse,titleTipPosition,type TitleTipPosition} from './cursorTooltip';
const props=defineProps<{title:string}>();
const label=ref<HTMLElement|null>(null);
const clipped=ref(false);
const hovered=ref(false);
const pos=ref<TitleTipPosition>({x:0,y:0,below:false});
let ro:ResizeObserver|undefined;
let card:HTMLElement|null=null;
function measure(){
 const el=label.value;
 if(!el)return;
 clipped.value=el.scrollHeight>el.clientHeight+1;
 if(!clipped.value)hovered.value=false;
}
function move(e:MouseEvent){if(!clipped.value)return;pos.value=titleTipPosition(cursorTipFromMouse(e,310));hovered.value=true}
function focus(){
 measure();
 if(!clipped.value||!card?.matches(':focus-visible'))return;
 const rect=card.getBoundingClientRect();
 if(rect.bottom<=0||rect.top>=window.innerHeight){hide();return;}
 pos.value=titleTipPosition(cursorTipAt(rect.left+rect.width/2,Math.max(0,rect.top),310));
 hovered.value=true;
}
function hide(){hovered.value=false}
function onScroll(){
 if(card?.matches(':focus-visible'))focus();
 else hide();
}
const tipStyle=()=>({left:pos.value.x+'px',top:pos.value.y+'px'});
onMounted(()=>{
 nextTick(measure);
 if(typeof ResizeObserver!=='undefined'&&label.value){ro=new ResizeObserver(measure);ro.observe(label.value)}
 document.fonts?.ready.then(measure);
 card=label.value?.closest('article[role="link"]')??null;
 card?.addEventListener('focus',focus);
 card?.addEventListener('blur',hide);
});
watch(hovered,visible=>{
 if(visible)window.addEventListener('scroll',onScroll,true);
 else window.removeEventListener('scroll',onScroll,true);
});
watch(()=>props.title,async()=>{hide();await nextTick();measure()});
onBeforeUnmount(()=>{
 ro?.disconnect();
 card?.removeEventListener('focus',focus);
 card?.removeEventListener('blur',hide);
 window.removeEventListener('scroll',onScroll,true);
});
</script>
<template>
 <span class="wall-title-wrap klm-wall-title" @mouseenter="move" @mousemove="move" @mouseleave="hide">
  <b ref="label" class="wall-title">{{title}}</b>
 </span>
 <Teleport to="body"><span v-if="clipped&&hovered" class="klm-wall-title-tip" :data-below="pos.below || undefined" role="tooltip" :style="tipStyle()">{{title}}</span></Teleport>
</template>
