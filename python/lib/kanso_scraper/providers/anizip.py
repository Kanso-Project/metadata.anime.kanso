# -*- coding: utf-8 -*-
import json
import urllib.request

from ..utils import logger


def get_mappings(mal_id):
    if not mal_id:
        return None
    url = f'https://api.ani.zip/mappings?mal_id={mal_id}'
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Kanso-Metadata/2.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            return json.loads(response.read().decode('utf-8'))
    except Exception as exc:
        logger(f"AniZip Error: {exc}", level="ERROR")
    return None
