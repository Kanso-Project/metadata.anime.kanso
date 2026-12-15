# -*- coding: utf-8 -*-
import json
import urllib.parse

import xbmcgui
import xbmcplugin

from . import data_utils, db_connector, metadata_engine, nfo, title_cleaner, updater
from .config import get_settings
from .debugger import debug_exception
from .providers import anilist, fanart, simkl, tmdb, tvdb
from .utils import logger

TV_FORMATS = ('TV', 'TV_SHORT', 'OVA', 'ONA', 'SPECIAL')
MOVIE_FORMATS = ('MOVIE',)


def parse_params(argstring):
    params = {}
    if not argstring:
        return params
    clean = argstring[1:] if argstring.startswith('?') else argstring
    for key, values in urllib.parse.parse_qs(clean).items():
        if values:
            params[key] = values[0]
    return params


def _resolve_ids_from_params(params):
    """Resolve mapped IDs from uniqueIDs JSON or scraper url token."""
    raw_uids = params.get('uniqueIDs')
    if raw_uids:
        try:
            uid_dict = json.loads(raw_uids) if isinstance(raw_uids, str) else raw_uids
        except Exception:
            uid_dict = {}
        for k in ('anilist', 'anilist_id', 'mal_id', 'mal', 'tmdb', 'tvdb', 'imdb', 'simkl_id'):
            val = uid_dict.get(k)
            if not val:
                continue
            db_key = nfo.UNIQUEID_TYPE_MAP.get(k, k)
            mapped = db_connector.get_mapping(db_key, val)
            if mapped:
                return mapped, mapped.get('anilist_id') or uid_dict.get('anilist')
            if db_key == 'anilist_id':
                return {'anilist_id': int(val)}, int(val)
            if db_key == 'mal_id':
                return {'mal_id': int(val)}, None
            if db_key == 'tmdb_id':
                return {'tmdb_id': int(val)}, None

    url_val = str(params.get('url') or '').strip()
    if not url_val:
        return {}, None
    if url_val.startswith('mal:'):
        mal_id = url_val.split(':', 1)[1]
        mapped = db_connector.get_mapping('mal_id', mal_id)
        return mapped or {'mal_id': int(mal_id)}, (mapped.get('anilist_id') if mapped else None)
    if url_val.startswith('tmdb:'):
        tmdb_id = url_val.split(':', 1)[1]
        mapped = db_connector.get_mapping('tmdb_id', tmdb_id)
        return mapped or {'tmdb_id': int(tmdb_id)}, (mapped.get('anilist_id') if mapped else None)

    mapped = db_connector.get_mapping('anilist_id', url_val)
    return mapped or {'anilist_id': int(url_val)}, int(url_val)


def find_media(handle, title, year, media_type, settings):
    title_language = settings.getSettingString('title_language', 'english')
    formats = MOVIE_FORMATS if media_type == 'movie' else TV_FORMATS
    hints = title_cleaner.detect_media_hints(title)

    if hints['is_ignored']:
        logger(f"Ignoring structural folder name in {media_type} find: '{title}'", level="DEBUG")
        xbmcplugin.endOfDirectory(handle)
        return
    if media_type == 'movie' and hints['has_tv_markers']:
        logger(f"Skipping TV-marked item in movie find: '{title}'", level="DEBUG")
        xbmcplugin.endOfDirectory(handle)
        return
    if media_type == 'tvshow' and hints['has_movie_markers']:
        logger(f"Skipping Movie-marked item in tvshow find: '{title}'", level="DEBUG")
        xbmcplugin.endOfDirectory(handle)
        return

    cleaned_title, detected_year = title_cleaner.clean_search_title(title, year)
    if not cleaned_title:
        xbmcplugin.endOfDirectory(handle)
        return

    logger(f"Finding {media_type}: '{cleaned_title}' (raw='{title}', year={detected_year})")
    results = anilist.search_anime(cleaned_title, year=detected_year, formats=formats)
    if not results and detected_year:
        results = anilist.search_anime(cleaned_title, formats=formats)
    if not results:
        results = db_connector.search_local_mappings(cleaned_title, year=detected_year, media_type=media_type)

    scored = []
    min_similarity = 0.75 if media_type == 'movie' else 0.0
    for res in results:
        tdict = res.get('title') or {}
        sim = title_cleaner.title_similarity(
            cleaned_title,
            [tdict.get('english'), tdict.get('romaji'), tdict.get('native')],
        )
        if sim < min_similarity:
            continue
        year_match = 1 if (detected_year and str(res.get('year') or '') == str(detected_year)) else 0
        scored.append((sim, year_match, res))

    scored.sort(key=lambda item: (item[0] >= 0.90, item[1], item[0]), reverse=True)

    for _, _, res in scored:
        display_title = data_utils.select_title(res.get('title'), title_language)
        item_year = res.get('year')
        if item_year:
            display_title = f"{display_title} ({item_year})"
        liz = xbmcgui.ListItem(display_title, offscreen=True)
        xbmcplugin.addDirectoryItem(
            handle=handle,
            url=str(res['id']),
            listitem=liz,
            isFolder=True,
        )
    xbmcplugin.endOfDirectory(handle)


def handle_nfo_url(handle, nfo_content, media_type):
    resolved = nfo.resolve_nfo_url(nfo_content, media_type=media_type)
    if resolved:
        liz = xbmcgui.ListItem(resolved['title'], offscreen=True)
        xbmcplugin.addDirectoryItem(
            handle=handle,
            url=resolved['url'],
            listitem=liz,
            isFolder=True,
        )
    xbmcplugin.endOfDirectory(handle)


def get_details(handle, params, media_type, settings):
    ids, anilist_id = _resolve_ids_from_params(params)
    if not ids and not anilist_id:
        xbmcplugin.setResolvedUrl(handle=handle, succeeded=False, listitem=xbmcgui.ListItem(offscreen=True))
        return

    mal_id = ids.get('mal_id')
    tvdb_id = ids.get('tvdb_id')
    tmdb_id = ids.get('tmdb_movie_id') if media_type == 'movie' and ids.get('tmdb_movie_id') else ids.get('tmdb_id')
    simkl_id = ids.get('simkl_id')

    anilist_data = anilist.get_anime_details(anilist_id) if anilist_id else {}
    simkl_data = simkl.get_ratings(simkl_id, settings=settings) if simkl_id else {}
    enable_fanart_tv = settings.getSettingBool('enable_fanart_tv', True)

    liz = xbmcgui.ListItem(offscreen=True)
    if media_type == 'movie':
        tmdb_data = tmdb.get_movie_data(tmdb_id, settings=settings) if tmdb_id else {}
        fanart_data = fanart.get_art(tmdb_id=tmdb_id, mtype='movies', settings=settings) if enable_fanart_tv else {}
        data_utils.set_movie_info(liz, anilist_data, ids, tmdb_data, simkl_data, fanart_data, anilist_id, settings)
    else:
        tvdb_data = tvdb.get_series_details_api(tvdb_id) if tvdb_id else {}
        tmdb_data = tmdb.get_series_data(tmdb_id, settings=settings) if tmdb_id else {}
        fanart_data = fanart.get_art(tvdb_id=tvdb_id, tmdb_id=tmdb_id, mtype='tv', settings=settings) if enable_fanart_tv else {}
        data_utils.set_show_info(liz, anilist_data, ids, tvdb_data, tmdb_data, simkl_data, fanart_data, anilist_id, settings)
        if mal_id:
            try:
                metadata_engine.fetch_all_metadata(mal_id, settings=settings)
            except Exception as exc:
                logger(f"Episode pre-warm failed for MAL {mal_id}: {exc}", level="WARNING")

    xbmcplugin.setResolvedUrl(handle=handle, succeeded=True, listitem=liz)


def _extract_episode_guide_ids(guide_raw):
    if not guide_raw:
        return {}
    try:
        parsed = json.loads(guide_raw)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass
    if str(guide_raw).isdigit():
        return {'anilist': str(guide_raw)}
    return {}


def get_episode_list(handle, params, settings):
    guide_ids = _extract_episode_guide_ids(params.get('url', ''))
    if guide_ids:
        ids, _ = _resolve_ids_from_params({'uniqueIDs': guide_ids})
    else:
        ids, _ = _resolve_ids_from_params(params)

    mal_id = ids.get('mal_id')
    if not mal_id:
        xbmcplugin.endOfDirectory(handle)
        return

    episodes = metadata_engine.fetch_all_metadata(mal_id, settings=settings)
    show_filler_tags = settings.getSettingBool('show_filler_tags', True)

    for (season, ep_num), ep_data in sorted(episodes.items()):
        ep_title = ep_data.get('title', f'Episode {ep_num}')
        ftype = ep_data.get('filler_type')
        if show_filler_tags and ftype in ('Filler', 'Recap'):
            ep_title = f"[{ftype}] {ep_title}"

        liz = xbmcgui.ListItem(ep_title, offscreen=True)
        vtag = liz.getVideoInfoTag()
        vtag.setTitle(ep_title)
        vtag.setSeason(int(season))
        vtag.setEpisode(int(ep_num))
        if ep_data.get('aired'):
            vtag.setFirstAired(ep_data['aired'])

        ep_url = f"ep://{mal_id}/{season}/{ep_num}"
        xbmcplugin.addDirectoryItem(handle=handle, url=ep_url, listitem=liz, isFolder=False)

    xbmcplugin.endOfDirectory(handle)


def get_episode_details(handle, params, settings):
    ep_url = params.get('url', '')
    if not ep_url.startswith('ep://'):
        xbmcplugin.setResolvedUrl(handle=handle, succeeded=False, listitem=xbmcgui.ListItem(offscreen=True))
        return

    parts = ep_url.replace('ep://', '').split('/')
    if len(parts) != 3:
        xbmcplugin.setResolvedUrl(handle=handle, succeeded=False, listitem=xbmcgui.ListItem(offscreen=True))
        return

    mal_id, season, ep_num = int(parts[0]), int(parts[1]), int(parts[2])
    ep_data = metadata_engine.get_cached_episode(mal_id, season, ep_num) or {}
    ep_title = ep_data.get('title', f'Episode {ep_num}')
    ftype = ep_data.get('filler_type')
    if settings.getSettingBool('show_filler_tags', True) and ftype in ('Filler', 'Recap'):
        ep_title = f"[{ftype}] {ep_title}"

    liz = xbmcgui.ListItem(ep_title, offscreen=True)
    data_utils.set_episode_info(
        liz,
        ep_title=ep_title,
        plot=ep_data.get('plot', ''),
        aired=ep_data.get('aired', ''),
        season=season,
        episode=ep_num,
        image=ep_data.get('image', ''),
        rating=ep_data.get('rating', 0.0),
        settings=settings,
    )
    xbmcplugin.setResolvedUrl(handle=handle, succeeded=True, listitem=liz)


def get_artwork(handle, params, media_type, settings):
    ids, _ = _resolve_ids_from_params(params)
    if not ids and params.get('id'):
        ids = db_connector.get_mapping('mal_id', params['id']) or db_connector.get_mapping('tmdb_id', params['id'])

    tvdb_id = ids.get('tvdb_id')
    tmdb_id = ids.get('tmdb_movie_id') if media_type == 'movie' and ids.get('tmdb_movie_id') else ids.get('tmdb_id')
    liz = xbmcgui.ListItem(offscreen=True)
    if settings.getSettingBool('enable_fanart_tv', True) and (tvdb_id or tmdb_id):
        mtype = 'movies' if media_type == 'movie' else 'tv'
        fanart_data = fanart.get_art(tvdb_id=tvdb_id, tmdb_id=tmdb_id, mtype=mtype, settings=settings)
        vtag = liz.getVideoInfoTag()
        data_utils._apply_artwork(liz, vtag, None, None, fanart_data, settings)
    xbmcplugin.setResolvedUrl(handle=handle, succeeded=True, listitem=liz)


def run(argv, media_type='tvshow'):
    handle = int(argv[1])
    params = parse_params(argv[2] if len(argv) > 2 else '')
    settings = get_settings(params)
    action = params.get('action', '')

    with debug_exception():
        if action in ('find', 'getdetails'):
            try:
                updater.run_sync_check()
            except Exception as exc:
                logger(f"Background sync check skipped: {exc}", level="WARNING")

        if action == 'find':
            find_media(handle, params.get('title', ''), params.get('year'), media_type, settings)
        elif action == 'NfoUrl':
            handle_nfo_url(handle, params.get('nfo', ''), media_type)
        elif action == 'getdetails':
            get_details(handle, params, media_type, settings)
        elif action == 'getepisodelist':
            get_episode_list(handle, params, settings)
        elif action == 'getepisodedetails':
            get_episode_details(handle, params, settings)
        elif action == 'getartwork':
            get_artwork(handle, params, media_type, settings)
        else:
            logger(f"Unknown scraper action: {action}", level="WARNING")
            xbmcplugin.endOfDirectory(handle)
