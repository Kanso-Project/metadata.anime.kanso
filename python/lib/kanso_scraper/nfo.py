# -*- coding: utf-8 -*-
import re

from . import db_connector
from .providers import anilist

UNIQUEID_RE = re.compile(
    r'<uniqueid[^>]*type=["\']([a-zA-Z0-9_-]+)["\'][^>]*>([^<]+)</uniqueid>',
    re.IGNORECASE,
)

PROVIDER_PATTERNS = (
    ('mal_id', re.compile(r'myanimelist\.net/anime/(\d+)', re.IGNORECASE)),
    ('anilist_id', re.compile(r'anilist\.co/anime/(\d+)', re.IGNORECASE)),
    ('tmdb_id', re.compile(r'themoviedb\.org/(?:tv|movie)/(\d+)', re.IGNORECASE)),
    ('tvdb_id', re.compile(r'thetvdb\.com/(?:series|movies|\?[^"\']*id=)(\d+)', re.IGNORECASE)),
    ('imdb_id', re.compile(r'imdb\.com/title/(tt\d+)', re.IGNORECASE)),
    ('simkl_id', re.compile(r'simkl\.com/anime/(\d+)', re.IGNORECASE)),
)

UNIQUEID_TYPE_MAP = {
    'mal': 'mal_id',
    'mal_id': 'mal_id',
    'anilist': 'anilist_id',
    'anilist_id': 'anilist_id',
    'tmdb': 'tmdb_id',
    'tmdb_id': 'tmdb_id',
    'tvdb': 'tvdb_id',
    'tvdb_id': 'tvdb_id',
    'imdb': 'imdb_id',
    'imdb_id': 'imdb_id',
    'simkl': 'simkl_id',
    'simkl_id': 'simkl_id',
}


def parse_nfo_content(nfo_content):
    """Extract provider IDs from NFO XML <uniqueid> tags or provider URLs."""
    if not nfo_content:
        return {}

    extracted = {}
    for raw_type, raw_val in UNIQUEID_RE.findall(nfo_content):
        mapped = UNIQUEID_TYPE_MAP.get(raw_type.strip().lower())
        if mapped and raw_val.strip():
            extracted[mapped] = raw_val.strip()

    for key, pattern in PROVIDER_PATTERNS:
        if key not in extracted:
            match = pattern.search(nfo_content)
            if match:
                extracted[key] = match.group(1)

    return extracted


def resolve_nfo_url(nfo_content, media_type='tvshow'):
    """Resolve NFO contents into a canonical Kanso scraper URL + title."""
    extracted = parse_nfo_content(nfo_content)
    if not extracted:
        return None

    for key in ('mal_id', 'anilist_id', 'tmdb_id', 'tvdb_id', 'imdb_id', 'simkl_id'):
        val = extracted.get(key)
        if not val:
            continue

        mapped = db_connector.get_mapping(key, val)
        if mapped:
            anilist_id = mapped.get('anilist_id') or extracted.get('anilist_id') or ''
            mal_id = mapped.get('mal_id') or extracted.get('mal_id') or ''
            title = mapped.get('title_eng') or mapped.get('title') or f"Anime {anilist_id or mal_id or val}"
            if anilist_id:
                return {'url': str(anilist_id), 'title': title, 'ids': mapped}
            if mal_id:
                return {'url': f"mal:{mal_id}", 'title': title, 'ids': mapped}

    # Direct AniList fallback when DB lacks the entry
    if extracted.get('anilist_id'):
        aid = extracted['anilist_id']
        details = anilist.get_anime_details(aid)
        titles = details.get('title') or {}
        title = titles.get('english') or titles.get('romaji') or f"AniList {aid}"
        return {'url': str(aid), 'title': title, 'ids': {'anilist_id': int(aid)}}

    # Direct MAL/TMDb fallback token when unmapped
    if extracted.get('mal_id'):
        mid = extracted['mal_id']
        return {'url': f"mal:{mid}", 'title': f"MAL {mid}", 'ids': {'mal_id': int(mid)}}
    if extracted.get('tmdb_id'):
        tid = extracted['tmdb_id']
        return {'url': f"tmdb:{tid}", 'title': f"TMDb {tid}", 'ids': {'tmdb_id': int(tid)}}
    return None
