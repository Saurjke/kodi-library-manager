import {computed, ref, watch} from 'vue';
import english from './locales/en.json';

type Language = 'ru' | 'en';
const preference = ref<Language>(localStorage.getItem('klm_language') === 'en' ? 'en' : 'ru');
const translations: Record<string, string> = {...english};

export function registerHistoryTranslations(history: Record<string,string>) {
  Object.assign(translations, history, english);
}

const russianErrors: Readonly<Record<string, string>> = {
  'Movie not found': 'Фильм не найден',
  'Show not found': 'Сериал не найден',
  'Collection not found': 'Коллекция не найдена',
  'Unsupported type': 'Неподдерживаемый тип',
  'Unsupported media type': 'Неподдерживаемый тип медиа',
  'cross_origin_write': 'Запрос на изменение данных пришёл с другого сайта.',
  'sync_in_progress': 'Медиатека уже синхронизируется.',
  'sync_failed': 'Не удалось синхронизировать медиатеку. Повторите попытку.',
};
const englishSingular: Readonly<Record<string, string>> = {
  '{0} коллекций · минимум два фильма в каждой': '{0} collection · at least two movies',
  '{0} фильмов в медиатеке Kodi': '{0} movie in the Kodi library',
  '{0} сериалов в медиатеке Kodi': '{0} TV show in the Kodi library',
  '{0} год · {1} фильмов': '{0} · {1} movie',
  '{0} · {1} фильмов': '{0} · {1} movie',
};

export const language = computed(() => preference.value);
export const locale = computed(() => language.value === 'en' ? 'en-US' : 'ru-RU');

watch(language, value => {
  document.documentElement.lang = value;
}, {immediate: true, flush: 'sync'});

export function setLanguage(value: Language) {
  preference.value = value;
  localStorage.setItem('klm_language', value);
}

export function t(message: string, ...args: unknown[]): string {
  if (typeof message !== 'string') return String(message ?? '');
  const key = message.trim();
  const dictionary = language.value === 'en' ? translations : russianErrors;
  let translated = message;
  if (Object.prototype.hasOwnProperty.call(dictionary, key)) {
    const count = key.includes('{1}') ? args[1] : args[0];
    const value = language.value === 'en' && count === 1 && Object.prototype.hasOwnProperty.call(englishSingular, key)
      ? englishSingular[key]
      : dictionary[key];
    translated = message.replace(key, () => value);
  }
  return args.length ? translated.replace(/\{(\d+)\}/g, (token, index) => {
    const position = Number(index);
    return position < args.length ? String(args[position] ?? '') : token;
  }) : translated;
}

export function dubbingLabel(value: string): string {
  return value === 'Русская дорожка' ? t(value) : value;
}

const channelPlural = new Intl.PluralRules('ru');

export function audioFormatLabel(value: string): string {
  const channels = /^(\d+) каналов$/.exec(value);
  if (!channels) return t(value);
  const count = Number(channels[1]);
  if (language.value === 'en') return count + (count===1 ? ' channel' : ' channels');
  const form = channelPlural.select(count);
  return count + (form==='one' ? ' канал' : form==='few' ? ' канала' : ' каналов');
}

export function decadeLabel(value: string): string {
  return language.value === 'en' ? value.replace(/^(\d{4})-е$/, '$1s') : value;
}

export function genreLabel(value?: string | null): string {
  if (!value || language.value === 'ru') return value ?? '';
  return value.split(/([,/])/).map(genre => {
    const key = genre.trim().toLowerCase();
    return Object.prototype.hasOwnProperty.call(english, key) ? genre.replace(/\S.*\S|\S/, () => t(key)) : genre;
  }).join('');
}
