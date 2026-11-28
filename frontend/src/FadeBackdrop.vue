<script setup lang="ts">
import { ref, watch, onBeforeUnmount } from 'vue';
const props=defineProps<{src?:string|null}>();
const ready=ref(false);
const current=ref('');
let sequence=0;
let frame=0;
watch(()=>props.src,(value)=>{
  const request=++sequence;
  cancelAnimationFrame(frame);
  ready.value=false;
  current.value='';
  if(!value)return;
  const image=new Image();
  image.onload=()=>{
    if(request!==sequence)return;
    current.value=value;
    // Two paints ensure opacity:0 is committed before the visible state.
    frame=requestAnimationFrame(()=>{
      frame=requestAnimationFrame(()=>{if(request===sequence)ready.value=true;});
    });
  };
  image.onerror=()=>{if(request===sequence){current.value='';ready.value=false;}};
  image.src=value;
},{immediate:true});
onBeforeUnmount(()=>{sequence++;cancelAnimationFrame(frame)});
</script>
<template><div class="klm-fade-backdrop" :class="{'is-visible':ready}" :style="current?{backgroundImage:'url('+JSON.stringify(current)+')'}:{}" aria-hidden="true"></div></template>
