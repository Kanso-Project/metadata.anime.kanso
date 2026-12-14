# -*- coding: utf-8 -*-
import json
import urllib.request

from ..config import AddonSettings
from ..utils import logger

DEFAULT_KEY = "af3a53eb387d57fc935e9128468b1899"
BASE_URL = "https://api.themoviedb.org/3"


def get_api_key(settings=None):
    """Retrieve TMDb API key from settings, falling back to bundled default."""
    cfg = settings or AddonSettings()
    custom_key = cfg.getSettingString('tmdb_api_key', '')
    return custom_key or DEFAULT_KEY


def get_series_data(tmdb_id, settings=None):
    """Fetch TV series metadata from TMDb."""
    if not tmdb_id:
        return {}
    logger(f"TMDb API: Fetching TV show details for ID {tmdb_id}")
    api_key = get_api_key(settings)
    try:
        url = f"{BASE_URL}/tv/{tmdb_id}?api_key={api_key}&language=en-US"
        req = urllib.request.Request(url, headers={'User-Agent': 'Kanso-Metadata/2.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode('utf-8'))
            genres = [g.get('name') for g in data.get('genres', []) if g.get('name')]
            poster_path = data.get('poster_path', '')
            backdrop_path = data.get('backdrop_path', '')
            return {
                'seriesName': data.get('name', 'Unknown Title'),
                'overview': data.get('overview', ''),
                'genre': genres,
                'siteRating': data.get('vote_average', 0.0),
                'votes': data.get('vote_count', 0),
                'first_air_date': data.get('first_air_date', ''),
                'status': data.get('status', ''),
                'poster': f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else '',
                'fanart': f"https://image.tmdb.org/t/p/original{backdrop_path}" if backdrop_path else '',
            }
    except Exception as exc:
        logger(f"TMDb Series parsing fault: {exc}", level="ERROR")
    return {}


def get_all_episodes(tmdb_id, settings=None):
    """Fetch full season/episode list for a TMDb TV show."""
    if not tmdb_id:
        return []
    logger(f"TMDb API: Fetching full season layout for ID {tmdb_id}")
    api_key = get_api_key(settings)
    results = []
    try:
        url = f"{BASE_URL}/tv/{tmdb_id}?api_key={api_key}&language=en-US"
        req = urllib.request.Request(url, headers={'User-Agent': 'Kanso-Metadata/2.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            seasons = json.loads(response.read().decode('utf-8')).get('seasons', [])

        for season in seasons:
            season_num = season.get('season_number', 0)
            season_url = f"{BASE_URL}/tv/{tmdb_id}/season/{season_num}?api_key={api_key}&language=en-US"
            s_req = urllib.request.Request(season_url, headers={'User-Agent': 'Kanso-Metadata/2.0'})
            try:
                with urllib.request.urlopen(s_req, timeout=10) as s_response:
                    episodes = json.loads(s_response.read().decode('utf-8')).get('episodes', [])
                    for ep in episodes:
                        results.append({
                            'id': ep.get('id'),
                            'title': ep.get('name', f"Episode {ep.get('episode_number')}"),
                            'season': season_num,
                            'episode': ep.get('episode_number', 1),
                        })
            except Exception as exc:
                logger(f"TMDb index season {season_num} failure: {exc}", level="ERROR")
        return results
    except Exception as exc:
        logger(f"TMDb indexing loop failure: {exc}", level="ERROR")
    return []


def get_episode_data(tmdb_id, season_num, episode_num, settings=None):
    """Fetch individual episode details from TMDb."""
    if not tmdb_id:
        return {}
    api_key = get_api_key(settings)
    try:
        url = f"{BASE_URL}/tv/{tmdb_id}/season/{season_num}/episode/{episode_num}?api_key={api_key}&language=en-US"
        req = urllib.request.Request(url, headers={'User-Agent': 'Kanso-Metadata/2.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode('utf-8'))
            still_path = data.get('still_path', '')
            return {
                'title': data.get('name', ''),
                'overview': data.get('overview', ''),
                'firstAired': data.get('air_date', ''),
                'runtime': data.get('runtime') or 0,
                'siteRating': data.get('vote_average', 0.0),
                'votes': data.get('vote_count', 0),
                'image': f"https://image.tmdb.org/t/p/w500{still_path}" if still_path else '',
            }
    except Exception as exc:
        logger(f"TMDb episode node lookup failure: {exc}", level="ERROR")
    return {}


def get_movie_data(tmdb_id, settings=None):
    """Fetch movie-specific metadata from TMDb."""
    if not tmdb_id:
        return {}
    logger(f"TMDb API: Fetching Movie details for ID {tmdb_id}")
    api_key = get_api_key(settings)
    try:
        url = f"{BASE_URL}/movie/{tmdb_id}?api_key={api_key}&language=en-US"
        req = urllib.request.Request(url, headers={'User-Agent': 'Kanso-Metadata/2.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode('utf-8'))
            genres = [g.get('name') for g in data.get('genres', []) if g.get('name')]
            poster_path = data.get('poster_path', '')
            backdrop_path = data.get('backdrop_path', '')
            return {
                'title': data.get('title', 'Unknown Title'),
                'tagline': data.get('tagline', ''),
                'overview': data.get('overview', ''),
                'genre': genres,
                'runtime': data.get('runtime') or 0,
                'siteRating': data.get('vote_average', 0.0),
                'votes': data.get('vote_count', 0),
                'first_air_date': data.get('release_date', ''),
                'poster': f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else '',
                'fanart': f"https://image.tmdb.org/t/p/original{backdrop_path}" if backdrop_path else '',
            }
    except Exception as exc:
        logger(f"TMDb Movie parsing fault: {exc}", level="ERROR")
    return {}
