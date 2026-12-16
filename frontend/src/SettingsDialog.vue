<script setup lang="ts">
import {computed, nextTick, onBeforeUnmount, onMounted, ref} from 'vue';
import {Moon,Sun,Monitor,Palette,Tag,House,Library,SlidersHorizontal,Info,RotateCcw,Check,ArrowUpRight,Database} from '@lucide/vue';
import DialogHeading from './DialogHeading.vue';
import SettingsToggle from './SettingsToggle.vue';
import KodiConnectionFields, {type ConnectionFields} from './KodiConnectionFields.vue';
import MediaQualityBadge from './MediaQualityBadge.vue';
import {t} from './i18n';
import {badgeOptionsByTheme,badgeUrl,defaultOptions,smartKeys,type Preferences,type SettingsSection} from './preferences';

const props=defineProps<{preferences:Preferences; initial:SettingsSection; version:string; setup?:boolean}>();
const emit=defineEmits<{apply:[value:Preferences]; cancel:[]; connected:[]}>();
const dialog=ref<HTMLDialogElement>();
const content=ref<HTMLElement>();
const page=ref(props.initial);
const sections=[
 ['appearance','Интерфейс',Palette],['badges','Бейджи',Tag],['dashboard','Главная',House],
 ['catalog','Каталог',Library],['smart','Умные фильтры',SlidersHorizontal],['connection','Подключение Kodi',Database],['about','О приложении',Info],
] as const;
const themes=[['light','Светлая',Sun],['dark','Тёмная',Moon],['system','Системная',Monitor]] as const;
const smartLabels={watching:'Смотрим',new:'Новинки',anime:'Аниме',cartoons:'Мультфильмы'};
const draft=ref<Preferences>({...props.preferences,options:{...props.preferences.options},badges:{...props.preferences.badges}});
const dirty=computed(()=>JSON.stringify(draft.value)!==JSON.stringify(props.preferences));
const system=matchMedia('(prefers-color-scheme: dark)');
const dark=ref(system.matches);
const badgeTheme=computed(()=>draft.value.theme==='system'?(dark.value?'dark':'light'):draft.value.theme);
const activeTitle=computed(()=>sections.find(([key])=>key===page.value)![1]);
type SavedConnection = Partial<ConnectionFields> & {configured:boolean; has_password?:boolean};
const server=ref<SavedConnection>();
const fields=ref<ConnectionFields>({host:'',port:3306,database:'',username:''});
const password=ref('');
const wizardStep=ref<1|2|3>(1);
const connectionLoading=ref(false);
const connectionSaving=ref(false);
const connectionError=ref('');
const connectionSaved=ref(false);
const keepsPassword=computed(()=>server.value?.configured &&
 fields.value.host===server.value.host && fields.value.port===server.value.port &&
 fields.value.username===server.value.username);
const connectionMessages:Record<string,string>={
 kodi_settings_invalid:'Проверьте адрес, порт, имя базы и пользователя.',
 kodi_password_required:'Укажите пароль для этой учётной записи.',
 kodi_access_denied:'База данных отказала в доступе. Проверьте пользователя, пароль и права чтения.',
 kodi_schema_invalid:'База Kodi не найдена или в ней нет нужных таблиц. Проверьте имя базы.',
 kodi_unavailable:'Сервер базы данных недоступен. Проверьте адрес, порт и сеть.',
 kodi_settings_write_failed:'Не удалось сохранить подключение на сервере KLM.',
 sync_in_progress:'Дождитесь завершения синхронизации и повторите попытку.',
};
function close(){
 if(!connectionSaving.value)emit('cancel');
}
async function loadConnection(){
 if(connectionLoading.value||server.value)return;
 connectionLoading.value=true;
 connectionError.value='';
 try{
  const response=await fetch('/api/system/connection');
  if(!response.ok)throw new Error();
  const saved:SavedConnection=await response.json();
  server.value=saved;
  fields.value={host:saved.host??'',port:saved.port??3306,database:saved.database??'',username:saved.username??''};
 }catch{
  connectionError.value='Не удалось загрузить настройки подключения.';
 }finally{
  connectionLoading.value=false;
 }
}
async function advanceStep(step:1|2|3){
 wizardStep.value=step;
 await nextTick();
 content.value?.scrollTo(0,0);
 const focusTarget=content.value?.querySelector<HTMLElement>(step===3?'h3':'input');
 focusTarget?.focus();
}
async function saveConnection(){
 if(!server.value||connectionSaving.value)return;
 if(props.setup&&wizardStep.value===1){
  await advanceStep(2);
  return;
 }
 connectionSaving.value=true;
 connectionError.value='';
 connectionSaved.value=false;
 try{
  const response=await fetch('/api/system/connection',{
   method:'PUT',
   headers:{'Content-Type':'application/json'},
   body:JSON.stringify({
    ...fields.value,
    password:password.value || (keepsPassword.value?null:''),
   }),
  });
  if(!response.ok){
   const error=await response.json().catch(()=>null);
   connectionError.value=connectionMessages[error?.detail]??'Не удалось сохранить подключение на сервере KLM.';
   return;
  }
  server.value=await response.json();
  password.value='';
  connectionSaved.value=true;
  emit('connected');
  if(props.setup)await advanceStep(3);
 }catch{
  connectionError.value='Не удалось сохранить подключение на сервере KLM.';
 }finally{
  connectionSaving.value=false;
  await nextTick();
  content.value?.querySelector('.connection-result')?.scrollIntoView({block:'nearest'});
 }
}
function systemChanged(){dark.value=system.matches}
onMounted(()=>{
 system.addEventListener('change',systemChanged);
 dialog.value?.showModal();
 if(page.value==='connection')void loadConnection();
});
onBeforeUnmount(()=>{system.removeEventListener('change',systemChanged);dialog.value?.close()});
async function select(key:SettingsSection){
 page.value=key;
 if(key==='connection')void loadConnection();
 await nextTick();
 content.value?.scrollTo(0,0);
}
function reset(){
 draft.value={options:{...defaultOptions},theme:'system',language:props.preferences.language,
              badges:{light:'standard',dark:'standard'}};
}
</script>

<template>
 <dialog ref="dialog" class="release-dialog preferences" aria-labelledby="prefs-title" @cancel.prevent="close">
  <DialogHeading title-id="prefs-title" :title="t(setup?'Подключение Kodi':'Настройки')"
   :close-disabled="connectionSaving" @close="close"/>
  <div class="settings-body" :class="{'settings-setup':setup}">
   <nav v-if="!setup" class="settings-nav" :aria-label="t('Разделы настроек')">
    <button v-for="[key,label,icon] in sections" :key="key" type="button" :data-section="key"
     :disabled="connectionSaving" :aria-current="page===key?'page':undefined" @click="select(key)">
     <component :is="icon" :size="18" aria-hidden="true"/>{{t(label)}}
    </button>
   </nav>
   <section ref="content" class="settings-content" aria-labelledby="settings-page">
    <template v-if="setup">
     <p class="setup-progress">{{t('Шаг {0} из 3',wizardStep)}}</p>
     <h3 id="settings-page" tabindex="-1">{{t(wizardStep===1?'Сервер Kodi':wizardStep===2?'Учётная запись базы данных':'Kodi подключен')}}</h3>
    </template>
    <h3 v-else id="settings-page">{{t(activeTitle)}}</h3>
    <template v-if="page==='appearance'">
     <h4>{{t('Тема интерфейса')}}</h4>
     <div class="pref-choices" role="group" :aria-label="t('Тема интерфейса')">
      <button v-for="[key,label,icon] in themes" :key="key" type="button" :aria-pressed="draft.theme===key" @click="draft.theme=key">
       <component :is="icon" :size="17" aria-hidden="true"/>{{t(label)}}
      </button>
     </div>
     <SettingsToggle v-model="draft.options.themeSwitch" :label="t('Переключатель темы в шапке')"/>
     <h4>{{t('Язык интерфейса')}}</h4>
     <div class="pref-choices" role="group" :aria-label="t('Язык интерфейса')">
      <button type="button" lang="ru" :aria-pressed="draft.language==='ru'" @click="draft.language='ru'">Русский</button>
      <button type="button" lang="en" :aria-pressed="draft.language==='en'" @click="draft.language='en'">English</button>
     </div>
     <SettingsToggle v-model="draft.options.languageSwitch" :label="t('Переключатель языка в шапке')"/>
    </template>
    <template v-else-if="page==='badges'">
     <SettingsToggle v-model="draft.options.customBadges" :label="t('Наборы FR Badges')"
       :hint="t('При отключении KLM показывает стандартные бейджи и запоминает выбранный набор.')"/>
     <template v-if="draft.options.customBadges">
      <h4>{{t(badgeTheme==='dark'?'Набор для тёмной темы':'Набор для светлой темы')}}</h4>
      <div class="pack-list" :data-theme="badgeTheme">
       <button v-for="pack in badgeOptionsByTheme[badgeTheme]" :key="pack.value" type="button"
        :aria-pressed="draft.badges[badgeTheme]===pack.value" :aria-label="t(pack.label)" @click="draft.badges[badgeTheme]=pack.value">
        <span>{{t(pack.label)}}</span>
        <span class="pack-preview" aria-hidden="true">
         <MediaQualityBadge v-for="tag in ['4K','HDR10','HEVC']" :key="tag" :label="tag" :image="badgeUrl(tag,pack.value)"/>
        </span>
        <Check :size="16" aria-hidden="true"/>
       </button>
      </div>
      <small class="pack-fallback">{{t('Если файл значка недоступен, показывается стандартный бейдж.')}}</small>
     </template>
    </template>
    <template v-else-if="page==='dashboard'">
     <SettingsToggle v-model="draft.options.platform" :label="t('Технологии и инфраструктура')"
      :hint="t('Показывать состав KLM и характеристики сервера под блоком синхронизации.')"/>
     <SettingsToggle v-model="draft.options.replacements" :label="t('Кандидаты на замену')"
      :hint="t('Показывать фильмы и сериалы, которые стоит проверить.')"/>
     <SettingsToggle v-model="draft.options.audioScan" :disabled="!draft.options.dubbings"
       :label="t('Сканирование озвучек')"
       :hint="t('Показывать на главной кнопку проверки озвучек и открывать раздел управления папками.')"/>
     <SettingsToggle v-model="draft.options.releaseNotes" :label="t('Что нового в KLM')"
      :hint="t('Открывать список изменений при первом запуске новой версии.')"/>
    </template>
    <template v-else-if="page==='catalog'">
     <SettingsToggle v-model="draft.options.groupMovies" :label="t('Группировать одинаковые фильмы')"
       :hint="t('Собирать отдельные записи с совпадающими IMDb или TMDB в одну карточку. В «Дубликатах» каждый файл виден отдельно.')"/>
     <SettingsToggle v-model="draft.options.dubbings" :label="t('Озвучки')"
       :hint="t('Показывать счётчики, сортировку, редактор, проверку озвучек и рейтинги студий. Сохранённые данные останутся в KLM.')"/>
     <p class="pref-note"><Info :size="16" aria-hidden="true"/>{{t('Версии, объединённые в самой Kodi, всегда остаются вместе.')}}</p>
    </template>
    <template v-else-if="page==='smart'">
     <SettingsToggle v-model="draft.options.smart" :label="t('Показывать умные фильтры')"
      :hint="t('Выберите разделы для бокового меню. При отключении списка выбор сохранится.')"/>
     <SettingsToggle v-for="key in smartKeys" :key="key" v-model="draft.options[key]"
       :label="t(smartLabels[key])" :disabled="!draft.options.smart"/>
    </template>
    <template v-else-if="page==='connection'">
     <p v-if="connectionLoading" role="status">{{t('Загружаем настройки…')}}</p>
     <p v-else-if="setup&&wizardStep===3">
      {{t('Перейдите на главную и запустите синхронизацию, чтобы загрузить медиатеку.')}}
     </p>
     <form v-else-if="server" id="kodi-connection-form" class="connection-form"
       :aria-busy="connectionSaving" @submit.prevent="saveConnection">
      <p v-if="setup&&wizardStep===1" class="connection-help">{{t('Укажите адрес сервера MariaDB или MySQL и имя видеобазы Kodi. Подключение можно настроить позже.')}}</p>
      <p v-else-if="!setup" class="connection-help">{{t('KLM проверит данные и применит подключение сразу после сохранения. Эти настройки действуют на весь сервер KLM.')}}</p>
      <KodiConnectionFields :fields="fields" :password-saved="!!(keepsPassword&&server.has_password)"
        :step="setup&&wizardStep!==3?wizardStep:null" :disabled="connectionSaving" v-model:password="password"/>
     </form>
     <p v-if="connectionError" role="alert" class="connection-result error">{{t(connectionError)}}</p>
     <p v-else-if="connectionSaved&&!setup" role="status" class="connection-result pref-note">
      <Check :size="16" aria-hidden="true"/>{{t('Подключение проверено и сохранено.')}}
     </p>
    </template>
    <template v-else>
     <div class="pref-brand"><img src="/klm-logo.png" alt="" width="58" height="58"><div><strong>Kodi Library Manager</strong><small>{{version}}</small></div></div>
     <a class="pref-link" href="https://lucide.dev/" target="_blank" rel="noopener noreferrer">{{t('Иконки: Lucide · ISC')}}<ArrowUpRight :size="16"/></a>
     <a class="pref-link" href="https://farizmohd70.github.io/FR-Badges/" target="_blank" rel="noopener noreferrer">FR Badges<ArrowUpRight :size="16"/></a>
     <p class="pref-note"><Info :size="16" aria-hidden="true"/>{{t('Настройки сохраняются в этом браузере и не меняют медиатеку Kodi.')}}</p>
    </template>
   </section>
  </div>
  <div v-if="page==='connection'" class="release-actions">
   <button v-if="setup&&wizardStep!==3" type="button" class="dialog-reset"
     :disabled="connectionSaving" @click="close">{{t('Настроить позже')}}</button>
   <button v-if="setup&&wizardStep===2" type="button" class="release-secondary"
     :disabled="connectionSaving" @click="advanceStep(1)">{{t('Назад')}}</button>
   <button v-if="!setup" type="button" class="release-secondary" :disabled="connectionSaving"
     @click="close">{{t('Закрыть')}}</button>
   <button v-if="setup&&wizardStep===3" type="button" class="primary" @click="close">{{t('Готово')}}</button>
   <button v-else-if="server" type="submit" form="kodi-connection-form" class="primary" :disabled="connectionSaving">
    {{t(connectionSaving?'Проверяем подключение…':setup&&wizardStep===1?'Продолжить':'Проверить и сохранить')}}
   </button>
   <button v-else-if="!connectionLoading" type="button" class="primary" @click="loadConnection">{{t('Повторить')}}</button>
  </div>
  <div v-else class="release-actions settings-footer">
   <button class="dialog-reset" type="button" @click="reset"><RotateCcw :size="15" aria-hidden="true"/>{{t('По умолчанию')}}</button>
   <button type="button" class="release-secondary" @click="emit('cancel')">{{t('Отмена')}}</button>
   <button type="button" class="primary" :disabled="!dirty" @click="emit('apply',draft)">{{t('Сохранить')}}</button>
  </div>
 </dialog>
</template>

<style scoped>
dialog.preferences {
 --switch-off:#52667d;
 width:min(846px,calc(100vw - 32px));height:min(588px,calc(100dvh - 40px));
 max-height:calc(100dvh - 40px);padding:0;overflow:hidden;font-size:14px;
}
:global(:root[data-theme="light"] dialog.preferences) {--switch-off:#8093aa}
.settings-body {flex:1;display:grid;grid-template-columns:215px minmax(0,1fr);min-height:0}
.settings-nav,.settings-content {overflow:auto;overscroll-behavior:contain;scrollbar-width:thin}
.settings-nav {padding:20px 12px;border-right:1px solid var(--surface-border);background:color-mix(in srgb,var(--secondary-action-fill) 60%,transparent);display:flex;flex-direction:column;gap:4px}
.settings-nav button,.pref-choices button,.pack-list button {
 display:flex;align-items:center;gap:10px;justify-content:flex-start;padding:10px 12px;border:1px solid transparent;
 border-radius:10px;font-weight:550;font-size:14px;line-height:1.35;color:inherit;cursor:pointer;background:transparent;
}
.settings-nav button {flex:none;min-height:44px;white-space:nowrap}
.settings-nav svg {color:var(--secondary-action-ink)}
.settings-nav button:hover,.pref-choices button:hover,.pack-list button:hover {background:var(--secondary-action-hover-fill)}
.settings-nav button[aria-current] {background:var(--action-accent);color:white}
.settings-nav button[aria-current] svg {color:inherit}
.settings-content {padding:25px 30px}
.settings-setup {grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(0,1fr)}
.preferences:has(.settings-setup) {width:min(560px,calc(100vw - 32px));height:fit-content}
.settings-content .setup-progress {margin:0 0 6px;color:var(--chart-axis-label);font-size:12px}
.connection-form {margin-top:12px}
.preferences .connection-form .connection-help {
 font-size:13px;
 font-weight:400;
 line-height:1.5;
 color:var(--chart-axis-label);
}
.connection-form + .error {margin-top:12px}
.settings-content h3 {font-size:18px;margin:0 0 6px;line-height:1.4}
.settings-content h4 {font-size:13px;font-weight:500;margin:21px 0 10px;color:var(--chart-axis-label)}
.pref-choices {display:flex;gap:8px;flex-wrap:wrap}
.pref-choices button {flex:1;justify-content:center;gap:6px;min-height:43px}
.pref-choices button,.pack-list button {background:var(--secondary-action-fill);border-color:var(--surface-border)}
.pref-choices button[aria-pressed=true],.pack-list button[aria-pressed=true] {
 border-color:var(--action-accent);background:color-mix(in srgb,var(--action-accent) 15%,transparent);
 box-shadow:inset 0 0 0 .4px var(--action-accent)
}
.pack-list {display:grid;gap:7px}
.pack-fallback {display:none;margin-top:8px;color:var(--chart-axis-label);font-size:12px;line-height:1.45}
.pack-list:has([data-asset-missing]) + .pack-fallback {display:block}
.pack-list button {width:100%;display:grid;grid-template-columns:1fr auto 18px;text-align:left;min-height:48px}
.pack-list button svg {visibility:hidden;color:var(--action-accent)}
.pack-list button[aria-pressed=true] svg {visibility:visible}
.pack-preview {display:flex;gap:6px;align-items:center}
.pack-preview :deep(.fr-badge-host) {background:none;border:0;padding:0}
.pack-preview :deep(img) {display:block;max-width:60px;height:24px;object-fit:contain}
.pref-note {display:flex;align-items:flex-start;gap:9px;margin:20px 0 0;font-size:13px;line-height:1.5}
.pref-note svg {flex:none;margin-top:2px;color:var(--secondary-action-ink)}
.pref-brand,.pref-link {display:flex;align-items:center;gap:14px;padding:17px 0;border-bottom:1px solid var(--surface-border)}
.pref-brand small {display:block;color:var(--chart-axis-label);margin-top:5px}
.pref-link {text-decoration:none;color:var(--secondary-action-ink);justify-content:space-between}
.pref-link:hover {text-decoration:underline}
@media(max-width:740px){
 .settings-body {grid-template-columns:minmax(0,1fr);grid-template-rows:auto minmax(0,1fr)}
 .settings-body.settings-setup {grid-template-rows:minmax(0,1fr)}
 .settings-nav {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border:0;
  border-bottom:1px solid var(--surface-border);padding:8px 12px}
 .settings-nav button {white-space:normal;justify-content:center;line-height:1.15;gap:5px}
 .settings-nav button svg {flex:none}
 .settings-content {padding:16px}
 .settings-nav button,.pref-choices button,.pack-list button {padding:8px;font-size:13px}
 .pack-preview :deep(.media-quality-chip:nth-child(3)) {display:none}
}
@media(max-width:550px){
 .settings-nav button svg {display:none}
 .settings-nav button {padding:5px 3px}
}
@media(max-width:460px){
 dialog.preferences {height:min(700px,calc(100dvh - 24px));max-height:calc(100dvh - 24px)}
 .pref-choices button {flex-direction:column;gap:5px}
 .pack-list button {gap:5px}
}
@media(max-width:370px){
 .settings-nav button {font-size:12px}
 .pref-choices {gap:4px}
 .pref-choices button {padding:8px 3px;font-size:12px}
 .pack-preview :deep(.media-quality-chip:nth-child(2)) {display:none}
}
@media(max-height:500px){
 .settings-nav {padding-block:4px}
 .settings-nav button {min-height:32px;padding-block:4px}
}
</style>
