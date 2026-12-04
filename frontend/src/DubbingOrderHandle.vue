<script setup lang="ts">
import {onBeforeUnmount, ref} from 'vue';
import {GripVertical} from '@lucide/vue';
import {t} from './i18n';

const props = defineProps<{id:number; scope:string; label:string; disabled?:boolean}>();
const emit = defineEmits<{move:[from:number,to:number]; step:[id:number,direction:number]}>();
const grabbed = ref(false);
let pointer: number | null = null;
let originX = 0;
let originY = 0;
let target: HTMLElement | null = null;

function begin(event: PointerEvent) {
  if (props.disabled || event.button !== 0 || !event.isPrimary) return;
  pointer = event.pointerId;
  originX = event.clientX;
  originY = event.clientY;
  (event.currentTarget as HTMLElement).setPointerCapture(pointer);
}

function clear() {
  target?.removeAttribute('data-drop-target');
  target = null;
  pointer = null;
  grabbed.value = false;
}

function drag(event: PointerEvent) {
  if (event.pointerId !== pointer) return;
  if (!grabbed.value && Math.hypot(event.clientX - originX, event.clientY - originY) < 6) return;
  grabbed.value = true;
  let next = document.elementFromPoint(event.clientX, event.clientY)?.closest<HTMLElement>('[data-dubbing-handle]');
  if (next?.dataset.dubbingScope !== props.scope || Number(next?.dataset.dubbingHandle) === props.id) next = undefined;
  if (next === target) return;
  target?.removeAttribute('data-drop-target');
  target = next ?? null;
  target?.setAttribute('data-drop-target', '');
}

function drop(event: PointerEvent) {
  if (event.pointerId !== pointer) return;
  drag(event);
  const destination = target ? Number(target.dataset.dubbingHandle) : null;
  clear();
  if (destination !== null && !props.disabled) emit('move', props.id, destination);
}

function step(direction: number) {
  if (!props.disabled) emit('step', props.id, direction);
}

onBeforeUnmount(clear);
</script>

<template>
  <button type="button" class="season-dubbing-chip dubbing-order-handle" :class="{grabbed}"
    :data-dubbing-handle="id" :data-dubbing-scope="scope" :aria-disabled="disabled||undefined"
    :aria-label="t('Переместить {0}',label)" @pointerdown="begin" @pointermove="drag" @pointerup="drop"
    @pointercancel="clear" @lostpointercapture="clear"
    @keydown.left.prevent="step(-1)" @keydown.up.prevent="step(-1)"
    @keydown.right.prevent="step(1)" @keydown.down.prevent="step(1)">
    <GripVertical :size="14" aria-hidden="true"/>
    <slot>{{label}}</slot>
  </button>
</template>

<style scoped>
.dubbing-order-handle {
  gap: .3rem;
  padding: 0 .55rem;
  cursor: grab;
  touch-action: none;
  user-select: none;
}
.dubbing-order-handle.grabbed { cursor: grabbing; opacity: .65; }
.dubbing-order-handle[aria-disabled=true] { cursor: default; }
.dubbing-order-handle[data-drop-target] { outline: 2px solid var(--focus-outline); outline-offset: 1px; }
.dubbing-order-handle svg { flex: none; }
</style>
