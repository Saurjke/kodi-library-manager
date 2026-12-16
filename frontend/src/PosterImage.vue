<script setup lang="ts">
import {computed,onBeforeUnmount,ref,watch} from 'vue';
import { Film } from '@lucide/vue';
const props=defineProps<{src?:string|null;alt:string;eager?:boolean}>();
const source=computed(()=>props.src?.trim()||'');
const poster=ref<HTMLImageElement|null>(null);
const loaded=ref(false),failed=ref(false);
const attempt=ref(0);
const delays=[2000,16000];
let timer:number|undefined;

function stopRetry(){
 window.clearTimeout(timer);
 window.removeEventListener('online',retry);
}
function retry(){
 stopRetry();
 failed.value=false;
 attempt.value++;
}
function posterError(image:HTMLImageElement){
 if(poster.value!==image)return;
 failed.value=true;
 if(!source.value.startsWith('/api/artwork/'))return;
 // A slow NAS may finish populating the cache after the browser's fallback failed.
 stopRetry();
 window.addEventListener('online',retry,{once:true});
 if(attempt.value<delays.length)timer=window.setTimeout(retry,delays[attempt.value]);
}
watch(source,()=>{stopRetry();attempt.value=0;loaded.value=false;failed.value=false});
onBeforeUnmount(stopRetry);

async function showPoster(event:Event){
 const image=event.currentTarget as HTMLImageElement;
 try {
  await image.decode?.();
  if(poster.value===image)loaded.value=true;
 } catch {
  posterError(image);
 }
}
</script>
<template>
  <span class="klm-poster-image" :class="{'klm-poster-loaded':loaded,'klm-poster-failed':failed}">
    <span v-if="source&&!loaded&&!failed" class="klm-poster-loader" aria-hidden="true"><Film :size="25" :stroke-width="1.6"/><span class="klm-poster-loader-ring"></span></span>
    <img v-if="source&&!failed" :key="source+':'+attempt" ref="poster" :src="source" :alt="alt" :loading="eager?'eager':'lazy'" decoding="async" @load="showPoster" @error="posterError($event.currentTarget as HTMLImageElement)" />
    <Film v-else class="klm-poster-fallback" :size="28" aria-hidden="true"/>
  </span>
</template>
