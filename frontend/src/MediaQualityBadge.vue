<script setup lang="ts">
import {computed, ref} from 'vue';

const props = defineProps<{label:string; image?:string}>();
const failed = ref('');
const showImage = computed(() => !!props.image && props.image !== failed.value);

function onImageError(event:Event) {
 const src = (event.currentTarget as HTMLImageElement).getAttribute('src');
 if (src === props.image) failed.value = src;
}
</script>

<template>
 <span class="media-quality-chip" :class="{'media-quality-low':label==='LC','quality-mixed':label==='MIXED','fr-badge-host':showImage}"
   :data-asset-missing="image && !showImage ? '' : undefined">
  <img v-if="showImage" :key="image" class="fr-badge-image" :src="image" :alt="label" @error="onImageError">
  <span v-else>{{label}}</span>
 </span>
</template>
