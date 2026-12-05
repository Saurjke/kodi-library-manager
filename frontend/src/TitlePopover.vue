<script setup lang="ts">
import { ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue';
import {cursorTipFromMouse,cursorTipFromKeyboardFocus,titleTipPosition} from './cursorTooltip';

defineOptions({inheritAttrs:false});
const props = defineProps<{ title: string; pointerOnly?: boolean }>();
const trigger = ref<HTMLElement | null>(null);
const truncated = ref(false);
const visible = ref(false);
const position = ref({ x: 0, y: 0, below: false });
let observer: ResizeObserver | undefined;

function measure() {
  const el = trigger.value;
  if (!el) return;
  // Only show the full title when CSS ellipsis actually hides part of it.
  truncated.value = el.scrollWidth > el.clientWidth + 1;
  if (!truncated.value) visible.value = false;
}
function followPointer(e:MouseEvent){
  measure();
  if(!truncated.value)return;
  position.value=titleTipPosition(cursorTipFromMouse(e,370));
  visible.value=true;
}
function showForKeyboard(e:FocusEvent){
  measure();
  if(!truncated.value)return;
  const p=cursorTipFromKeyboardFocus(e,370);
  if(!p)return; // A mouse click may focus the title; preserve pointer coordinates.
  position.value=titleTipPosition(p);
  visible.value=true;
}
function hide() { visible.value = false; }

onMounted(() => {
  measure();
  if (typeof ResizeObserver !== 'undefined' && trigger.value) {
    observer = new ResizeObserver(measure);
    observer.observe(trigger.value);
  }
  document.fonts?.ready.then(measure);
  window.addEventListener('scroll', hide, true);
});
watch(() => props.title, async () => { hide(); await nextTick(); measure(); });
onBeforeUnmount(() => {
  observer?.disconnect();
  window.removeEventListener('scroll', hide, true);
});
</script>

<template>
  <span ref="trigger" v-bind="$attrs" class="catalog-title-single title-popover-trigger"
        :class="{ 'is-truncated': truncated }"
        :tabindex="truncated&&!pointerOnly ? 0 : undefined"
        :aria-label="truncated ? title : undefined"
        @mouseenter="followPointer" @mousemove="followPointer" @mouseleave="hide" @focus="showForKeyboard" @blur="hide">{{ title }}</span>
  <Teleport to="body">
    <div v-if="visible && truncated" class="klm-floating-popover klm-title-tooltip klm-cursor-tooltip"
         role="tooltip" :data-below="position.below || undefined" :style="{ top: position.y + 'px', left: position.x + 'px' }">{{ title }}</div>
  </Teleport>
</template>
