import type {ConnectionFields} from './KodiConnectionFields.vue';

export type SavedConnection = Partial<ConnectionFields> & {
 configured:boolean;
 has_password?:boolean;
 source?:'environment'|'settings';
};

const connectionMessages:Record<string,string>={
 kodi_settings_invalid:'Проверьте адрес, порт, имя базы и пользователя.',
 kodi_password_required:'Укажите пароль для этой учётной записи.',
 kodi_access_denied:'База данных отказала в доступе. Проверьте пользователя, пароль и права чтения.',
 kodi_host_denied:'MariaDB не разрешает подключение с адреса KLM. Проверьте права пользователя на сервере базы.',
 kodi_database_not_found:'Доступных баз MyVideos нет. Укажите точное имя базы и проверьте права чтения.',
 kodi_choose_database:'Найдено несколько баз. Выберите ту, которую использует Kodi, и подтвердите подключение.',
 cross_origin_write:'Запрос на изменение данных пришёл с другого сайта.',
 kodi_schema_invalid:'База Kodi не найдена или в ней нет нужных таблиц. Проверьте имя базы.',
 kodi_unavailable:'Сервер базы данных недоступен. Проверьте адрес, порт и сеть.',
 kodi_settings_write_failed:'Не удалось сохранить подключение на сервере KLM.',
 sync_in_progress:'Дождитесь завершения синхронизации и повторите попытку.',
};

type ConnectionResult<T> = {ok:true; data:T} | {ok:false; message:string; databases:string[]};

async function request<T>(fields:ConnectionFields,password:string|null,discover:boolean):Promise<ConnectionResult<T>> {
 const fallback=discover?'Не удалось получить список баз. Проверьте подключение и повторите попытку.':'Не удалось сохранить подключение на сервере KLM.';
 try{
  const response=await fetch('/api/system/connection'+(discover?'/databases':''),{
   method:discover?'POST':'PUT',
   headers:{'Content-Type':'application/json'},
   body:JSON.stringify({...fields,password}),
  });
  const data=await response.json();
  if(response.ok)return {ok:true,data};
  return {ok:false,message:connectionMessages[data.detail]??fallback,
   databases:data.detail==='kodi_choose_database'?data.databases:[]};
 }catch{
  return {ok:false,message:fallback,databases:[]};
 }
}

export const findDatabases=(fields:ConnectionFields,password:string)=>
 request<{databases:string[]}>({...fields,database:''},password,true);
export const saveKodiConnection=(fields:ConnectionFields,password:string|null)=>
 request<SavedConnection>(fields,password,false);
