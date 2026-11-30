<script setup lang="ts">
import {t} from './i18n';
import {ref,onBeforeUnmount} from 'vue';
import {cursorTipFromMouse,cursorTipFromKeyboardFocus} from './cursorTooltip';
const pos=ref<{x:number,y:number}|null>(null);
function move(e:MouseEvent){pos.value=cursorTipFromMouse(e,220)}
function focus(e:FocusEvent){const point=cursorTipFromKeyboardFocus(e,220);if(point)pos.value=point}
function hide(){pos.value=null}
window.addEventListener('scroll',hide,true);
onBeforeUnmount(()=>window.removeEventListener('scroll',hide,true));
</script>
<template><span class="season-count-heading" tabindex="0" :aria-label="t('Сезонов / серий')" @mouseenter="move" @mousemove="move" @mouseleave="hide" @focus="focus" @blur="hide">{{ t('Сез. / Сер.') }}<Teleport to="body"><span v-if="pos" class="klm-floating-popover klm-cursor-tooltip" role="tooltip" :style="{top:pos.y+'px',left:pos.x+'px'}">{{ t('Сезонов / серий') }}</span></Teleport></span></template>
