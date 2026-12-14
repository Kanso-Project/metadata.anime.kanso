# -*- coding: utf-8 -*-
from ..utils import logger


def get_series_details_api(tvdb_id):
    logger(f"TVDB Series Details Request for {tvdb_id}")
    if not tvdb_id:
        return {}
    return {
        'seriesName': f"Show {tvdb_id}",
        'overview': '',
        'poster': '',
        'fanart': '',
        'status': '',
        'firstAired': '',
    }


def get_series_episodes_api(tvdb_id):
    logger(f"TVDB Series Episodes Request for {tvdb_id}")
    if not tvdb_id:
        return []
    return []


def get_episode_details_api(ep_id):
    logger(f"TVDB Episode Details Request for {ep_id}")
    if not ep_id:
        return {}
    return {}
