# -*- coding: utf-8 -*-
import html
import os
import re

try:
    import xbmc
    import xbmcaddon
    import xbmcvfs
    IS_KODI = True
except ImportError:
    IS_KODI = False

ADDON_ID = 'metadata.anime.kanso'


def get_addon():
    if not IS_KODI:
        return None
    return xbmcaddon.Addon(ADDON_ID)


def get_addon_path():
    if IS_KODI:
        addon = get_addon()
        if addon:
            return xbmcvfs.translatePath(addon.getAddonInfo('path'))
    return os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))


def get_profile_path():
    if IS_KODI:
        addon = get_addon()
        if addon:
            return xbmcvfs.translatePath(addon.getAddonInfo('profile'))
    return os.path.join(get_addon_path(), 'profile')


def get_setting(setting_id, default=''):
    if IS_KODI:
        try:
            val = get_addon().getSetting(setting_id)
            return val if val != '' else default
        except Exception:
            return default
    return default


def clean_html(text):
    """Strip basic HTML tags and unescape entities from provider descriptions."""
    if not text:
        return ''
    text = re.sub(r'<br\s*/?>', '\n', str(text), flags=re.IGNORECASE)
    text = re.sub(r'<[^>]+>', '', text)
    return html.unescape(text).strip()


def logger(msg, level='INFO'):
    prefix = f"[{ADDON_ID}] "
    if IS_KODI:
        lvl = getattr(xbmc, f'LOG{level.upper()}', xbmc.LOGINFO)
        xbmc.log(prefix + str(msg), lvl)
    else:
        print(f"{level}: {prefix}{msg}")
