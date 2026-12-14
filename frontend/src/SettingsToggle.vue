<script setup lang="ts">
import {useId} from 'vue';
const value=defineModel<boolean>({required:true});
defineProps<{label:string; hint?:string; disabled?:boolean}>();
const id=useId();
</script>

<template>
 <label class="setting-row" :class="{inactive:disabled}">
  <span><span :id="id">{{label}}</span><small v-if="hint" :id="id+'-hint'">{{hint}}</small></span>
  <input type="checkbox" role="switch" v-model="value" :disabled="disabled"
    :aria-labelledby="id" :aria-describedby="hint?id+'-hint':undefined">
 </label>
</template>

<style scoped>
.setting-row {display:flex;align-items:center;justify-content:space-between;gap:18px;padding:17px 0;
 border-bottom:1px solid var(--surface-border);cursor:pointer;font-size:14px;font-weight:600;line-height:1.45}
.setting-row:last-child {border-bottom:none}
.setting-row small {display:block;margin-top:4px;font-size:12px;color:var(--chart-axis-label);font-weight:400;line-height:1.55}
.setting-row.inactive {opacity:.55;cursor:default}
.setting-row input {appearance:none;margin:0;flex:none;width:38px;height:22px;border-radius:20px;
 border:0;background:var(--switch-off);padding:3px;cursor:inherit;transition:background .16s}
.setting-row input::before {content:"";display:block;width:16px;height:16px;background:white;border-radius:50%;
 box-shadow:0 1px 3px #0003;transition:transform .16s}
.setting-row input:checked {background:var(--action-accent)}
.setting-row input:checked::before {transform:translateX(16px)}
</style>
