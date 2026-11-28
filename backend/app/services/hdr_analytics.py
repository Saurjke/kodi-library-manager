"""Exclusive HDR classes for the Dashboard, using Kodi streamdetails metadata."""
import re


def hdr_bucket(hdr, detail=None):
    value = ' '.join(str(part or '') for part in (hdr, detail)).lower()
    is_dv = any(token in value for token in ('dolby vision', 'dolbyvision', 'dovi', 'dvhe', 'dvh1')) or bool(re.search(r'\bdv[ ._-]*p?[45789](?:[._]\d)?\b', value))
    if is_dv:
        # Dolby Vision may have an HDR10 fallback. DV takes precedence to avoid double counts.
        special = re.search(r'(?<!\d)(7fel|7mel)(?!\d)', value)
        if special:
            return 'Dolby Vision P7 ' + special.group(1)[1:].upper()
        match = re.search(r'(?:profile|профиль|dv|dovi|p)\s*[:#._ -]*\s*0?([45789])(?:[._]([124]))?(?!\d)', value)
        if match:
            suffix = '.' + match.group(2) if match.group(2) else ''
            return f'Dolby Vision P{match.group(1)}{suffix}'
        match = re.search(r'(?<!\d)(7fel|7mel|8[.]1|8[.]2|8[.]4)(?!\d)', value)
        if match:
            raw = match.group(1)
            if raw.startswith('7'):
                return 'Dolby Vision P7 ' + raw[1:].upper()
            return 'Dolby Vision P' + raw
        return 'Dolby Vision · профиль не указан'
    if any(token in value for token in ('hdr10+', 'hdr10plus', 'hdr10 plus')):
        return 'HDR10+'
    if 'hlg' in value:
        return 'HLG'
    if 'hdr10' in value or 'hdr' in value:
        return 'HDR10'
    return 'SDR / неизвестно'
