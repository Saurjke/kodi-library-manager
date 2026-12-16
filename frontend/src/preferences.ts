export const defaultOptions={
 themeSwitch:true, languageSwitch:true, customBadges:true, platform:true, replacements:true,
 groupMovies:true, dubbings:true, audioScan:true, smart:true, watching:true, new:true, anime:true, cartoons:true,
 releaseNotes:true,
};
export type Options=typeof defaultOptions;
export const optionsKey='klm_options_v1';
export type ThemeMode='light'|'dark'|'system';
export type SettingsSection='appearance'|'badges'|'dashboard'|'catalog'|'smart'|'connection'|'about';
export const smartKeys=['watching','new','anime','cartoons'] as const;
export function smartEnabled(options:Options,key:string){
 return options.smart && smartKeys.some(k=>k===key&&options[k]);
}
export function readOptions():Options{
 const flags={...defaultOptions};
 try{
  const saved=JSON.parse(localStorage.getItem(optionsKey)||'{}');
  for(const key of Object.keys(flags) as (keyof Options)[]){
   if(typeof saved?.[key]==='boolean')flags[key]=saved[key];
  }
 }catch{ /* Ignore incomplete preferences after an interrupted import. */ }
 return flags;
}
export type Preferences={
 options:Options;
 theme:ThemeMode;
 language:'ru'|'en';
 badges:Record<BadgeTheme,DetailBadgeStyle>;
};

const standardBadges={value:'standard',label:'Стандартные'} as const;
export const badgeOptionsByTheme={
 light:[standardBadges,{value:'black-white',label:'Black & White'},{value:'pastel',label:'Pastel'},{value:'light',label:'Light'}],
 dark:[standardBadges,{value:'icon-dark',label:'Icon Dark'},{value:'split',label:'Split'},{value:'minimal',label:'Minimal'}],
} as const;
export type BadgeTheme=keyof typeof badgeOptionsByTheme;
export type DetailBadgeStyle=(typeof badgeOptionsByTheme)[BadgeTheme][number]['value'];
export const badgePreferenceKeys={light:'klm_detail_badges_light',dark:'klm_detail_badges'};
export function readBadgeStyle(theme:BadgeTheme):DetailBadgeStyle{
 const stored=localStorage.getItem(badgePreferenceKeys[theme]);
 return badgeOptionsByTheme[theme].find(option=>option.value===stored)?.value??'standard';
}

// Only use actual FR-Badges filenames, with a standard chip for unmapped metadata.
const frBadgeFiles:Record<string,string>={
 '4K':'4k.png','FULL HD':'1080p.png','1080p':'1080p.png','720p':'720p.png','LC':'res-720p.png','OPEN MATTE':'edit-open-matte.png',
 'SDR':'sdr.png','HDR':'hdr.png','HDR10':'hdr10.png','HDR10+':'hdr10plus.png',
 'DV':'dolby-vision.png','DOLBY VISION':'dolby-vision.png',
 'DV 7FEL':'dv-p7.png','DV 7MEL':'dv-p7.png','DV 8.1':'dv-p8.png',
 'HEVC':'hevc.png','H.265':'hevc.png','H.264':'avc.png','AVC':'avc.png',
 'VC-1':'vc1.png','VP9':'vp9.png','XVID':'xvid.png','DIVX':'divx.png',
 'MKV':'mkv.png','MP4':'mp4.png','AVI':'avi.png',
 'BDVM':'src-bluray.png','BDMV':'src-bluray.png',
 'M2TS':'src-remux.png','TS':'src-remux.png',
 'BLU-RAY':'source-bluray.png','UHD BLU-RAY':'source-uhd-bluray.png',
 'WEB-DL':'source-webdl.png','WEBRIP':'source-webrip.png','REMUX':'source-remux.png'
};
function badgeFile(tag:string):string|undefined{
 const v=String(tag||'').trim().toUpperCase();
 if(v.startsWith('DV ')&&v.includes('P7'))return 'dv-p7.png';
 if(v.startsWith('DV ')&&v.includes('P8'))return 'dv-p8.png';
 return frBadgeFiles[v] || (v.startsWith('DOLBY VISION')?'dolby-vision.png':undefined);
}
export function badgeUrl(tag:string,style:DetailBadgeStyle):string{
 const file=badgeFile(tag);
 if(!file||style==='standard')return '';
 if (style==='black-white'||style==='pastel'||style==='light'){
  const dir={'black-white':'Badges-Black-White','pastel':'Badges-Pastel','light':'Badges-Light'}[style];
  const bundledFile=({
   'res-720p.png':'720p.png','edit-open-matte.png':'open-matte.png',
   'src-bluray.png':'source-bluray.png','src-remux.png':'source-remux.png',
  } as Record<string,string>)[file]??file;
  return `/badge-packs/${dir}/${bundledFile}`;
 }
 return `/badges/${{'icon-dark':'Badges-Icon-Dark','split':'Badges-Split','minimal':'Badges-Minimal'}[style]}/${file}`;
}
