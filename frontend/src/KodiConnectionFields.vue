<script setup lang="ts">
import {ref, watch} from 'vue';
import {Eye, EyeOff} from '@lucide/vue';
import {t} from './i18n';

export type ConnectionFields = {
 host:string;
 port:number;
 database:string;
 username:string;
};

defineProps<{
 fields:ConnectionFields;
 passwordSaved:boolean;
 step:1|2|null;
 disabled?:boolean;
}>();
const password=defineModel<string>('password',{required:true});
const visible=ref(false);
watch(password,value=>{if(!value)visible.value=false;});
</script>

<template>
 <fieldset v-if="step!==2" class="connection-fields" :class="{'setup-server':step===1}" :disabled="disabled" :aria-label="t('Сервер Kodi')">
  <label class="connection-field">
   {{t('Адрес сервера')}}
   <input v-model.trim="fields.host" placeholder="192.168.1.10" autocomplete="off" spellcheck="false"
     autocapitalize="none" required maxlength="253">
  </label>
  <label class="connection-field">
   {{t('Порт')}}
   <input v-model.number="fields.port" type="number" inputmode="numeric" min="1" max="65535" required
    :aria-describedby="step===1?'setup-port-hint':undefined">
  </label>
  <div v-if="step===null" class="connection-field connection-wide">
   <label for="kodi-db-name">{{t('Имя базы данных')}}</label>
   <input id="kodi-db-name" v-model.trim="fields.database" :placeholder="t('Найти видеобазу автоматически')" autocomplete="off" spellcheck="false"
     maxlength="64" aria-describedby="kodi-db-hint">
   <small id="kodi-db-hint">{{t('Оставьте поле пустым для поиска MyVideos или укажите точное имя базы.')}}</small>
  </div>
 </fieldset>
 <fieldset v-if="step!==1" class="connection-fields connection-account" :disabled="disabled"
  :aria-label="t('Учётная запись базы данных')">
  <label class="connection-field">
   {{t('Пользователь')}}
   <input v-model.trim="fields.username" autocomplete="username" autocapitalize="none" required maxlength="128" spellcheck="false">
  </label>
  <div class="connection-field">
   <label for="kodi-db-password">{{t('Пароль')}}</label>
   <div class="connection-secret">
    <input id="kodi-db-password" name="password" v-model="password" :type="visible?'text':'password'"
      :autocomplete="passwordSaved?'new-password':'current-password'" autocapitalize="none"
      :placeholder="passwordSaved?'••••••••':undefined"
      :aria-describedby="passwordSaved?'kodi-password-hint':undefined" maxlength="1024" spellcheck="false">
    <button v-if="password" type="button" class="connection-eye" aria-controls="kodi-db-password"
      :aria-label="t(visible?'Скрыть пароль':'Показать пароль')" @click="visible=!visible">
     <component :is="visible?EyeOff:Eye" :size="17" aria-hidden="true"/>
    </button>
   </div>
   <small v-if="passwordSaved" id="kodi-password-hint">{{t('Введите новый пароль, если хотите заменить сохранённый.') }}</small>
  </div>
 </fieldset>
</template>

<style scoped>
.connection-fields {
 display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2fr);
 gap:12px;border:0;margin:0;padding:0;min-inline-size:0;
}
.connection-field {display:grid;gap:6px;align-content:start;min-width:0;font-size:13px}
.connection-field input {
 box-sizing:border-box;width:100%;min-width:0;min-height:40px;border:1px solid var(--secondary-action-border);
 border-radius:9px;background:var(--secondary-action-fill);color:inherit;font:inherit;padding:8px 10px;
}
.connection-wide {grid-column:1/-1}
.connection-account {grid-template-columns:repeat(2,minmax(0,1fr))}
.setup-server {grid-template-columns:minmax(0,1fr) 100px}
.connection-fields + .connection-account {margin-block-start:12px}
.connection-field small {font-size:12px;line-height:1.4;color:var(--chart-axis-label)}
.connection-secret {position:relative}
.connection-secret input {padding-inline-end:42px}
.connection-secret input::placeholder {color:var(--chart-axis-label);opacity:1}
.connection-secret input::-ms-reveal {display:none}
.connection-secret .connection-eye {
 position:absolute;inset-inline-end:4px;top:4px;width:32px;height:32px;
 display:grid;place-items:center;padding:0;border:0;border-radius:6px;
 background:transparent;color:var(--secondary-action-ink);
}
.connection-secret .connection-eye:hover {background:var(--secondary-action-hover-fill)}
@media(max-width:480px) {
 .connection-fields {grid-template-columns:minmax(0,1fr)}
 .setup-server {grid-template-columns:minmax(0,1fr) 80px}
}
</style>
