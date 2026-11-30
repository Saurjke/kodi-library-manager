<script setup lang="ts">
import {t} from './i18n';
import {ref,onBeforeUnmount} from 'vue';
import {cursorTipFromMouse,cursorTipFromKeyboardFocus} from './cursorTooltip';
const props=defineProps<{label:string,names:string[]}>();
const emit=defineEmits<{open:[]}>();
const trigger=ref<HTMLElement|null>(null),visible=ref(false),pos=ref({top:0,left:0});
function follow(e:MouseEvent){if(!props.names.length)return;const p=cursorTipFromMouse(e,330);pos.value={top:p.y,left:p.x};visible.value=true}
function focus(e:FocusEvent){if(!props.names.length)return;const p=cursorTipFromKeyboardFocus(e,330);if(!p)return;pos.value={top:p.y,left:p.x};visible.value=true}
function hide(){visible.value=false}
window.addEventListener('scroll',hide,true);
onBeforeUnmount(()=>window.removeEventListener('scroll',hide,true));
</script>
<template><span class="dubbing-count-wrapper"><button ref="trigger" class="tech dubbing-count-trigger" :aria-label="t('Озвучки: ')+label" @click.stop="emit('open')" @mouseenter="follow" @mousemove="follow" @mouseleave="hide" @focus="focus" @blur="hide">{{label}}</button><Teleport to="body"><div v-if="visible&&names.length" class="dubbing-count-popover klm-cursor-tooltip" role="tooltip" :style="{top:pos.top+'px',left:pos.left+'px'}"><strong>{{ t('Озвучки по сезонам') }}</strong><div>{{names.join(' · ')}}</div></div></Teleport></span></template>
