<script setup lang="ts">
import {genreLabel, t} from './i18n';
import {computed,ref,onBeforeUnmount} from 'vue';
const props=defineProps<{genres:string|null|undefined}>();
const displayGenres=computed(()=>genreLabel(props.genres));
const trigger=ref<HTMLElement|null>(null);
const popup=ref<{x:number,y:number}|null>(null);

// Same cursor anchoring used by the working Kodi file-path tooltip.
// Keep the entire popover inside the viewport without shifting on mouse focus.
function showAt(x:number,y:number){
 if(!props.genres)return;
 const viewportWidth=window.innerWidth;
 const width=Math.min(320,Math.max(110,((displayGenres.value??props.genres).length*6.5)+26),Math.max(0,viewportWidth-24));
 const half=width/2;
 popup.value={
  x:Math.min(viewportWidth-half-12,Math.max(half+12,x)),
  y:Math.max(12,y-14)
 };
}
function move(e:MouseEvent){showAt(e.clientX,e.clientY)}
function revealFocus(e:FocusEvent){
 // Clicking a genre also focuses it. Mouse focus must NOT replace cursor position.
 const el=e.currentTarget as HTMLElement;
 if(!el.matches(':focus-visible'))return;
 const r=el.getBoundingClientRect();
 showAt(r.left+r.width/2,r.top);
}
function hide(){popup.value=null}
window.addEventListener('scroll',hide,true);
onBeforeUnmount(()=>window.removeEventListener('scroll',hide,true));
</script>
<template><div ref="trigger" class="genre-cell-text" tabindex="0" :aria-label="t('Жанры: ')+(displayGenres||t('не указаны'))" @mouseenter="move" @mousemove="move" @mouseleave="hide" @focus="revealFocus" @blur="hide"><span>{{displayGenres||'—'}}</span><Teleport to="body"><div v-if="popup" class="klm-floating-popover klm-genre-cursor-tooltip" role="tooltip" :style="{top:popup.y+'px',left:popup.x+'px'}">{{displayGenres}}</div></Teleport></div></template>
