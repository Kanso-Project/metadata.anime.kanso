# -*- coding: utf-8 -*-
import concurrent.futures

from . import db_connector
from .cache import SQL
from .providers import anime_filler, anizip, jikan, simkl, tmdb, tvdb
from .utils import logger


def get_cached_episode(mal_id, season, episode, db_path=None):
    with SQL(db_path=db_path) as db:
        row = db.fetchone(
            "SELECT * FROM episodes WHERE mal_id = ? AND season = ? AND episode = ?",
            (int(mal_id), int(season), int(episode)),
        )
        return dict(row) if row else None


def get_cached_show_episodes(mal_id, db_path=None):
    with SQL(db_path=db_path) as db:
        rows = db.fetchall(
            "SELECT * FROM episodes WHERE mal_id = ? ORDER BY season, episode",
            (int(mal_id),),
        )
        return {(int(r['season']), int(r['episode'])): dict(r) for r in rows}


def save_episodes_to_cache(mal_id, episodes_dict, db_path=None):
    with SQL(db_path=db_path) as db:
        for (season, ep_num), data in episodes_dict.items():
            db.execute(
                '''
                INSERT OR REPLACE INTO episodes
                (mal_id, season, episode, title, plot, aired, image, rating, filler_type)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    int(mal_id),
                    int(season),
                    int(ep_num),
                    data.get('title', f'Episode {ep_num}'),
                    data.get('plot', ''),
                    data.get('aired', ''),
                    data.get('image', ''),
                    float(data.get('rating') or 0.0),
                    data.get('filler_type', ''),
                ),
            )


def fetch_all_metadata(mal_id, settings=None, db_path=None, force=False):
    """Concurrently fetch episode metadata from mapped providers, merge, and cache."""
    if not force:
        cached = get_cached_show_episodes(mal_id, db_path=db_path)
        if cached:
            return cached

    logger(f"Metadata Engine: Triggering sync for MAL ID {mal_id}")
    ids = db_connector.get_mapping('mal_id', mal_id)
    if not ids:
        ids = {'mal_id': mal_id}

    tvdb_id = ids.get('tvdb_id')
    tmdb_id = ids.get('tmdb_id')
    simkl_id = ids.get('simkl_id')
    title_eng = ids.get('title_eng') or ids.get('title') or ''

    episodes = {}
    filler_map = db_connector.get_filler_map(mal_id)

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
        futures = {
            executor.submit(anizip.get_mappings, mal_id): 'anizip',
            executor.submit(jikan.get_episodes, mal_id): 'jikan',
        }
        if tvdb_id:
            futures[executor.submit(tvdb.get_series_episodes_api, tvdb_id)] = 'tvdb'
        if simkl_id:
            futures[executor.submit(simkl.get_episodes, simkl_id, settings)] = 'simkl'
        if tmdb_id:
            futures[executor.submit(tmdb.get_all_episodes, tmdb_id, settings)] = 'tmdb'
        if title_eng and not filler_map:
            futures[executor.submit(anime_filler.get_filler_data, title_eng)] = 'filler'

        results = {}
        for future in concurrent.futures.as_completed(futures):
            name = futures[future]
            try:
                results[name] = future.result()
            except Exception as exc:
                logger(f"Provider {name} thread crashed: {exc}", level="ERROR")
                results[name] = None

    anizip_data = results.get('anizip') or {}
    if isinstance(anizip_data, dict) and 'episodes' in anizip_data:
        for ep_key, ep_info in anizip_data['episodes'].items():
            if not ep_key.isdigit():
                continue
            ep_num = int(ep_key)
            season = int(ep_info.get('seasonNumber', 1) or 1)
            key = (season, ep_num)
            ep_title = (
                (ep_info.get('title') or {}).get('en')
                or (ep_info.get('title') or {}).get('x-jat')
                or f"Episode {ep_num}"
            )
            episodes[key] = {
                'season': season,
                'episode': ep_num,
                'title': ep_title,
                'plot': ep_info.get('overview', ''),
                'aired': ep_info.get('airDate', ''),
                'image': ep_info.get('image', ''),
                'rating': float(ep_info.get('rating') or 0.0),
                'filler_type': filler_map.get(ep_num, ''),
            }

    for ep in results.get('tmdb') or []:
        season = int(ep.get('season', 1) or 1)
        ep_num = int(ep.get('episode', 1) or 1)
        key = (season, ep_num)
        if key not in episodes:
            episodes[key] = {
                'season': season,
                'episode': ep_num,
                'title': ep.get('title', f'Episode {ep_num}'),
                'plot': '',
                'aired': '',
                'image': '',
                'rating': 0.0,
                'filler_type': filler_map.get(ep_num, ''),
            }
        elif not episodes[key].get('title') and ep.get('title'):
            episodes[key]['title'] = ep['title']

    for ep in results.get('tvdb') or []:
        season = int(ep.get('airedSeason', 1) or 1)
        ep_num = int(ep.get('airedEpisodeNumber', 1) or 1)
        key = (season, ep_num)
        if key not in episodes:
            episodes[key] = {
                'season': season,
                'episode': ep_num,
                'title': ep.get('episodeName', f'Episode {ep_num}'),
                'plot': '',
                'aired': ep.get('firstAired', ''),
                'image': '',
                'rating': 0.0,
                'filler_type': filler_map.get(ep_num, ''),
            }

    for ep in results.get('jikan') or []:
        ep_num = int(ep.get('mal_id', 0) or 0)
        if ep_num <= 0:
            continue
        key = (1, ep_num)
        if key not in episodes:
            episodes[key] = {
                'season': 1,
                'episode': ep_num,
                'title': ep.get('title') or ep.get('title_romanji') or f"Episode {ep_num}",
                'plot': ep.get('synopsis', ''),
                'aired': (ep.get('aired') or '')[:10],
                'image': '',
                'rating': float(ep.get('score') or 0.0),
                'filler_type': filler_map.get(ep_num, ''),
            }
        elif not episodes[key].get('plot') and ep.get('synopsis'):
            episodes[key]['plot'] = ep['synopsis']

    for ep in results.get('simkl') or []:
        if ep.get('type') != 'episode':
            continue
        ep_num = int(ep.get('episode', 0) or 0)
        if ep_num <= 0:
            continue
        key = (1, ep_num)
        if key in episodes:
            if not episodes[key].get('plot') and ep.get('description'):
                episodes[key]['plot'] = ep['description']
            if not episodes[key].get('image') and ep.get('img'):
                episodes[key]['image'] = f"https://simkl.in/episodes/{ep['img']}_c.jpg"

    filler_list = results.get('filler') or []
    for idx, f_type in enumerate(filler_list, start=1):
        for season in (1, 0):
            key = (season, idx)
            if key in episodes and not episodes[key].get('filler_type'):
                episodes[key]['filler_type'] = f_type

    if episodes:
        save_episodes_to_cache(mal_id, episodes, db_path=db_path)

    return episodes
