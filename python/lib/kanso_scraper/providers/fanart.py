# -*- coding: utf-8 -*-
import json
import urllib.error
import urllib.request

from ..config import AddonSettings
from ..utils import logger

BASE_URL = "https://webservice.fanart.tv/v3"


def get_art(tvdb_id=None, tmdb_id=None, mtype='tv', settings=None):
    """Fetch Fanart.tv artwork for TV shows ('tv') or movies ('movies')."""
    cfg = settings or AddonSettings()
    api_key = cfg.getSettingString('fanart_tv_api_key', '')
    if not api_key:
        return {}

    title_language = cfg.getSettingString('title_language', 'english').lower()
    language_pref = 'ja' if title_language == 'romaji' else 'en'

    target_id = tmdb_id if mtype == 'movies' else (tvdb_id or tmdb_id)
    if not target_id:
        return {}

    url = f"{BASE_URL}/{mtype}/{target_id}"
    req = urllib.request.Request(url, headers={'Api-Key': api_key, 'User-Agent': 'Kanso-Metadata/2.0'})

    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            logger(f"Fanart.tv HTTP Error {exc.code}: {exc.reason}", level="ERROR")
        return {}
    except Exception as exc:
        logger(f"Fanart.tv connection error: {exc}", level="ERROR")
        return {}

    art = {}
    lang_prefs = ('en', 'ja', '')

    def extract_items(data_key):
        items = data.get(data_key) or []
        return [item.get('url') for item in items if item.get('url') and item.get('lang', '') in lang_prefs]

    if mtype == 'movies':
        fanart_items = extract_items('moviebackground')
        if fanart_items:
            art['fanart'] = fanart_items
        thumb_items = extract_items('moviethumb')
        if thumb_items:
            art['thumb'] = thumb_items
        clearart_items = extract_items('hdmovieclearart') or extract_items('clearart')
        if clearart_items:
            art['clearart'] = clearart_items
        logos = data.get('hdmovielogo') or data.get('clearlogo') or []
    else:
        fanart_items = extract_items('showbackground')
        if fanart_items:
            art['fanart'] = fanart_items
        thumb_items = extract_items('tvthumb')
        if thumb_items:
            art['thumb'] = thumb_items
        clearart_items = extract_items('hdclearart') or extract_items('clearart')
        if clearart_items:
            art['clearart'] = clearart_items
        logos = data.get('hdtvlogo') or data.get('clearlogo') or []

    if logos:
        filtered = sorted(
            [item for item in logos if item.get('url') and item.get('lang', '') in lang_prefs],
            key=lambda x: int(x.get('id', 0) or 0),
            reverse=True,
        )
        preferred = [x['url'] for x in filtered if x.get('lang') == language_pref]
        fallback = [x['url'] for x in filtered if x.get('lang') != language_pref]
        logo_urls = preferred + fallback
        if logo_urls:
            art['clearlogo'] = logo_urls

    return art
