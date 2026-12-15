# -*- coding: utf-8 -*-
import json
import urllib.request

from ..utils import logger


def get_episodes(mal_id):
    if not mal_id:
        return []
    url = f'https://api.jikan.moe/v4/anime/{mal_id}/episodes'
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Kanso-Metadata/2.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            res = json.loads(response.read().decode('utf-8'))
            return res.get('data', [])
    except Exception as exc:
        logger(f"Jikan Error: {exc}", level="WARNING")
    return []
