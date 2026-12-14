# -*- coding: utf-8 -*-
import json
import urllib.request

from ..config import AddonSettings
from ..utils import logger


def get_episodes(simkl_id, settings=None):
    if not simkl_id:
        return []
    cfg = settings or AddonSettings()
    client_id = cfg.getSettingString('simkl_api_key', '')
    if not client_id:
        return []

    url = f'https://api.simkl.com/anime/episodes/{simkl_id}?extended=full&client_id={client_id}'
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Kanso-Metadata/2.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            return json.loads(response.read().decode('utf-8'))
    except Exception as exc:
        logger(f"Simkl Error: {exc}", level="ERROR")
    return []


def get_ratings(simkl_id, settings=None):
    if not simkl_id:
        return {}
    cfg = settings or AddonSettings()
    client_id = cfg.getSettingString('simkl_api_key', '')
    if not client_id:
        return {}

    url = f'https://api.simkl.com/ratings?simkl={simkl_id}&client_id={client_id}'
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Kanso-Metadata/2.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            return json.loads(response.read().decode('utf-8'))
    except Exception as exc:
        logger(f"Simkl Ratings Error: {exc}", level="ERROR")
    return {}
