# -*- coding: utf-8 -*-
import json
import urllib.request

from ..utils import logger


def get_episodes(kitsu_id):
    if not kitsu_id:
        return []
    url = f'https://kitsu.io/api/edge/anime/{kitsu_id}/episodes?page[limit]=20'
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Kanso-Metadata/2.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            return json.loads(response.read().decode('utf-8')).get('data', [])
    except Exception as exc:
        logger(f"Kitsu Error: {exc}", level="ERROR")
    return []
