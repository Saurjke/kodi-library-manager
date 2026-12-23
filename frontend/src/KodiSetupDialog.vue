<script setup lang="ts">
import {computed,nextTick,onBeforeUnmount,onMounted,reactive,ref,watch} from 'vue';
import {ArrowRight,Check,CircleCheck,Database,Info,KeyRound,LoaderCircle,RefreshCw,Server} from '@lucide/vue';
import DialogHeading from './DialogHeading.vue';
import KodiConnectionFields from './KodiConnectionFields.vue';
import {findDatabases,saveKodiConnection} from './kodiConnection';
import {t} from './i18n';

const emit=defineEmits<{cancel:[]; connected:[]; sync:[]}>();
const dialog=ref<HTMLDialogElement>();
const form=ref<HTMLFormElement>();
const steps=[['Сервер',Server],['Доступ',KeyRound],['Видеобаза',Database]] as const;
// These standard schema names are hints only. Never infer the active database.
const versionHint:Record<string,string>={myvideos121:'Kodi 20',myvideos131:'Kodi 21',myvideos150:'Kodi 22'};
const step=ref<1|2|3>(1);
const fields=reactive({host:'',port:3306,username:'',database:''});
const password=ref('');
const databases=ref<string[]>([]);
const busy=ref(false);
const done=ref(false);
const error=ref('');
const action=computed(()=>busy.value?(step.value===2?'Ищем базы…':'Проверяем подключение…'):
 step.value===1?'Продолжить':step.value===2?'Найти базы':'Подключить');
watch([fields,password],()=>{error.value='';},{flush:'sync'});
function close(){if(!busy.value)emit('cancel');}
function focusStep(){
 form.value?.scrollTo(0,0);
 const target=step.value===3?'h3':'input';
 form.value?.querySelector<HTMLElement>(target)?.focus();
}
function back(){
 if(busy.value||done.value)return;
 error.value='';
 step.value=step.value===3?2:1;
 void nextTick(focusStep);
}
async function submit(){
 if(busy.value||done.value)return;
 error.value='';
 if(step.value===1){
  if(!/^[a-zA-Z0-9._:-]+$/.test(fields.host)||/^[^:]+:\d+$/.test(fields.host)){
   error.value='Введите IP-адрес или имя сервера без протокола и порта.';
   return;
  }
  step.value=2;
  await nextTick(focusStep);
  return;
 }
 if(step.value===2&&!fields.username){
  error.value='Укажите имя пользователя базы данных.';
  return;
 }
 if(step.value===3&&!fields.database)return;
 busy.value=true;
 try{
  if(step.value===2){
   const result=await findDatabases(fields,password.value);
   if(!result.ok){error.value=result.message;return;}
   const names=result.data.databases;
   databases.value=names;
   fields.database=names.length===1?names[0]:'';
   step.value=3;
  }else{
   const result=await saveKodiConnection(fields,password.value);
   if(!result.ok){error.value=result.message;return;}
   password.value='';
   done.value=true;
   emit('connected');
  }
 }finally{
  busy.value=false;
  await nextTick();
  if(error.value)form.value?.querySelector('[role=alert]')?.scrollIntoView({block:'nearest'});
  else focusStep();
 }
}
onMounted(()=>{dialog.value?.showModal();focusStep();});
onBeforeUnmount(()=>dialog.value?.close());
</script>

<template>
 <dialog ref="dialog" class="release-dialog kodi-setup" aria-labelledby="setup-title" @cancel.prevent="close">
  <DialogHeading title-id="setup-title" :title="t('Подключение Kodi')" :close-disabled="busy" @close="close"/>
  <form ref="form" id="kodi-setup" class="dialog-body" :aria-busy="busy" @submit.prevent="submit">
   <ol class="steps" :aria-label="t('Этапы подключения')">
    <li v-for="([label,icon],i) in steps" :key="label" :class="{complete:done||i+1<step}"
     :aria-current="!done&&step===i+1?'step':undefined">
     <span><component :is="done||i+1<step?Check:icon" :size="18" aria-hidden="true"/></span>{{t(label)}}
    </li>
   </ol>
   <div v-if="done" class="success" role="status">
    <h3 tabindex="-1"><CircleCheck :size="21" aria-hidden="true"/>{{t('Kodi подключен')}}</h3>
    <p>{{t('База {0} подключена. Синхронизируйте медиатеку, чтобы загрузить фильмы и сериалы в KLM.',fields.database)}}</p>
   </div>
   <template v-else>
    <h3 tabindex="-1"><span class="sr-only">{{t('Шаг {0} из 3',step)}}. </span>{{t(step===1?'Где хранится база Kodi?':step===2?'Учётная запись базы данных':'Выбор видеобазы')}}</h3>
    <template v-if="step!==3">
     <p>{{step===1?t('Укажите IP-адрес или имя сервера, на котором работает MariaDB или MySQL.'):
       t('Для доступа к {0} достаточно прав на чтение.',fields.host+':'+fields.port)}}</p>
     <KodiConnectionFields :key="step" :fields="fields" :step="step" :password-saved="false" :disabled="busy" v-model:password="password"/>
     <p v-if="step===1" id="setup-port-hint" class="hint" aria-live="polite">
      <Info :size="16" aria-hidden="true"/>
      {{t(fields.port===8080?'8080 обычно используется для сайта KLM. Проверьте порт базы данных. Чаще всего это 3306.':'По умолчанию MariaDB и MySQL используют порт 3306.')}}
     </p>
     <p v-else class="hint"><Info :size="16" aria-hidden="true"/>{{t('На следующем шаге выберите базу из списка или введите её имя.')}}</p>
    </template>
    <template v-else>
     <p>{{t(databases.length?'Выберите найденную базу или введите её имя вручную.':'Базы MyVideos не найдены. Укажите точное имя базы или проверьте права пользователя.')}}</p>
     <fieldset v-if="databases.length" class="choices" :disabled="busy" :aria-label="t('Найденные базы')">
      <button v-for="name in databases" :key="name" type="button" :aria-pressed="fields.database===name" @click="fields.database=name">
       <span>{{name}}<small v-if="versionHint[name.toLowerCase()]">{{versionHint[name.toLowerCase()]}}</small></span>
       <Check v-if="fields.database===name" :size="17" aria-hidden="true"/>
      </button>
     </fieldset>
     <label class="custom">{{t('Имя базы данных')}}
      <input v-model.trim="fields.database" :placeholder="t('Например, MyKodiLibrary131')" autocomplete="off"
       autocapitalize="none" spellcheck="false" required maxlength="64" :disabled="busy">
     </label>
    </template>
    <p v-if="error" class="error" role="alert">{{t(error)}}</p>
   </template>
  </form>
  <div v-if="done" class="release-actions">
   <button type="button" class="release-secondary" @click="close">{{t('Позже')}}</button>
   <button type="button" class="primary" @click="emit('sync')"><RefreshCw :size="16" aria-hidden="true"/>{{t('Синхронизировать')}}</button>
  </div>
  <div v-else class="release-actions">
   <button v-if="step===1" type="button" class="dialog-reset" @click="close">{{t('Настроить позже')}}</button>
   <button v-else type="button" class="release-secondary" :disabled="busy" @click="back">{{t('Назад')}}</button>
   <button type="submit" form="kodi-setup" class="primary" :disabled="busy||(step===3&&!fields.database)">
    <LoaderCircle v-if="busy" class="spinner" :size="16" aria-hidden="true"/>{{t(action)}}
    <ArrowRight v-if="!busy&&step!==3" :size="16" aria-hidden="true"/>
   </button>
  </div>
 </dialog>
</template>

<style scoped>
dialog.kodi-setup {width:min(560px,calc(100vw - 32px));font-size:14px;--success:var(--chart-rating-series)}
:global(:root[data-theme="light"] dialog.kodi-setup) {--success:var(--dashboard-success-light)}
.steps {display:flex;list-style:none;padding:0;margin:0 0 24px}
.sr-only {position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.steps li {display:grid;justify-items:center;gap:7px;position:relative;flex:1;font-size:13px;font-weight:600;color:var(--chart-axis-label)}
.steps span {display:grid;place-items:center;width:36px;height:36px;border-radius:50%;border:1px solid var(--secondary-action-border);background:var(--secondary-action-fill)}
.steps li+li::before {content:"";position:absolute;top:17px;right:calc(50% + 24px);width:calc(100% - 48px);height:2px;background:var(--surface-border)}
.steps li[aria-current],.steps li.complete {color:inherit}
.steps [aria-current] span {background:var(--action-accent);color:white;border-color:var(--action-accent)}
.steps .complete span {color:var(--success);border-color:currentColor;background:color-mix(in srgb,currentColor 10%,transparent)}
.steps .complete + li::before {background:var(--success)}
h3 {font-size:18px;margin:0 0 6px;line-height:1.35;outline:none}
.kodi-setup p:not(.error) {color:var(--chart-axis-label);font-size:13px;line-height:1.5;margin:0 0 18px}
.kodi-setup p.hint,.kodi-setup p.error {margin:14px 0 0}
.hint,.success h3,.primary,.choices button {display:flex;align-items:center;gap:8px}
.hint {align-items:flex-start}
.hint svg {flex:none;margin-top:2px}
.success svg {color:var(--success)}
.kodi-setup .success p {margin:0}
.choices {display:grid;grid-template-columns:repeat(auto-fit,minmax(158px,1fr));gap:8px;margin:0;padding:0;min-width:0;border:0}
.choices button,.custom input {min-height:40px;padding:9px 12px;border-radius:9px;border:1px solid var(--secondary-action-border);background:var(--secondary-action-fill);color:inherit;font:inherit}
.choices button {justify-content:space-between;cursor:pointer;text-align:left;font-size:13px;font-weight:600;line-height:1.4}
.choices button:hover {background:var(--secondary-action-hover-fill)}
.choices button[aria-pressed=true] {border-color:var(--action-accent);background:color-mix(in srgb,var(--action-accent) 12%,transparent)}
.choices small {display:block;margin-top:2px;color:var(--chart-axis-label);font-size:12px;font-weight:400}
.choices svg {flex:none;color:var(--secondary-action-ink)}
.custom {display:grid;gap:6px;margin-top:18px;font-size:13px}
.custom input {min-width:0;width:100%}
.primary {justify-content:center}
@media(prefers-reduced-motion:no-preference){.spinner {animation:turn 1s linear infinite}}
@keyframes turn {to{transform:rotate(360deg)}}
@media(max-width:460px){
 .choices {grid-template-columns:1fr}
 .choices button span {display:flex;align-items:center;gap:12px}
 .choices small {margin:0}
 .steps li{font-size:12px}
 .kodi-setup .release-actions:has(.dialog-reset){display:flex;justify-content:space-between}
 .kodi-setup .release-actions button{padding-inline:6px}
}
</style>
