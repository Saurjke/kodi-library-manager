<script setup lang="ts">
import {computed,ref,watch} from 'vue';
import { Film } from '@lucide/vue';
const props=defineProps<{src?:string|null;alt:string;eager?:boolean}>();
const source=computed(()=>props.src?.trim()||'');
const poster=ref<HTMLImageElement|null>(null);
const loaded=ref(false),failed=ref(false);
watch(source,()=>{loaded.value=false;failed.value=false});

async function showPoster(event:Event){
 const image=event.currentTarget as HTMLImageElement;
 try {
  await image.decode?.();
  if(poster.value===image)loaded.value=true;
 } catch {
  if(poster.value===image)failed.value=true;
 }
}
</script>
<template>
  <span class="klm-poster-image" :class="{'klm-poster-loaded':loaded,'klm-poster-failed':failed}">
    <span v-if="source&&!loaded&&!failed" class="klm-poster-loader" aria-hidden="true"><Film :size="25" :stroke-width="1.6"/><span class="klm-poster-loader-ring"></span></span>
    <img v-if="source&&!failed" :key="source" ref="poster" :src="source" :alt="alt" :loading="eager?'eager':'lazy'" decoding="async" @load="showPoster" @error="failed=true" />
    <Film v-else class="klm-poster-fallback" :size="28" aria-hidden="true"/>
  </span>
</template>
