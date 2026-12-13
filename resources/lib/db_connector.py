# -*- coding: utf-8 -*-
import json
import os
import sqlite3
import urllib.parse
import urllib.request
import xbmcaddon
import xbmcvfs
from .utils import logger

_INT_ID_COLS = frozenset({
    'mal_id', 'anilist_id', 'kitsu_id', 'anidb_id',
    'simkl_id', 'thetvdb_id', 'themoviedb_id', 'trakt_id',
})
_ALLOWED_SOURCE_TYPES = _INT_ID_COLS | frozenset({'imdb_id'})
_ANIZIP_PARAM_MAP = {
    'mal_id': 'mal_id',
    'anilist_id': 'anilist_id',
    'kitsu_id': 'kitsu_id',
    'anidb_id': 'anidb_id',
    'thetvdb_id': 'thetvdb_id',
    'themoviedb_id': 'themoviedb_id',
    'imdb_id': 'imdb_id',
}


def get_db_path():
    """Locate the freshest local anime_mappings.db across profile, shared plugin.video.kanso, and bundled paths."""
    addon = xbmcaddon.Addon('metadata.anime.kanso')
    candidates = []
    try:
        profile_dir = xbmcvfs.translatePath(addon.getAddonInfo('profile'))
        if profile_dir:
            candidates.append(os.path.join(profile_dir, 'anime_mappings.db'))
    except Exception:
        pass
    try:
        shared_path = xbmcvfs.translatePath('special://profile/addon_data/plugin.video.kanso/mappings.db')
        if shared_path:
            candidates.append(shared_path)
    except Exception:
        pass
    try:
        addon_path = xbmcvfs.translatePath(addon.getAddonInfo('path'))
        if addon_path:
            candidates.append(os.path.join(addon_path, 'resources', 'lib', 'anime_mappings.db'))
    except Exception:
        pass

    existing = [p for p in candidates if p and os.path.isfile(p)]
    if not existing:
        return candidates[0] if candidates else ''
    # Prefer the most recently updated DB between profile_dir and shared plugin.video.kanso
    try:
        existing.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    except OSError:
        pass
    return existing[0]


def _anizip_api_fallback(source_id, source_type):
    """Live AniZip fallback when local anime_mappings.db is absent or lacks the requested ID."""
    param_key = _ANIZIP_PARAM_MAP.get(source_type)
    if not param_key or not source_id:
        return None
    cache_key = f"anizip_map_{param_key}_{source_id}"
    try:
        from .database import get_cache, set_cache
        cached = get_cache(cache_key)
        if cached is not None:
            return cached or None
    except Exception:
        get_cache = set_cache = None

    url = f"https://api.ani.zip/mappings?{urllib.parse.urlencode({param_key: str(source_id)})}"
    result = None
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Kanso-Metadata/1.0'})
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode('utf-8'))
        m = payload.get('mappings') if isinstance(payload, dict) else None
        if isinstance(m, dict) and m:
            result = {}
            for k in (
                'mal_id', 'anilist_id', 'kitsu_id', 'anidb_id',
                'simkl_id', 'thetvdb_id', 'themoviedb_id', 'imdb_id',
            ):
                if m.get(k) is not None:
                    result[k] = m[k]
    except Exception as e:
        logger(f"AniZip fallback lookup failed ({source_type}={source_id}): {e}", level="WARNING")

    if set_cache is not None:
        try:
            set_cache(cache_key, result or {}, expiry_hours=24 if result else 6)
        except Exception:
            pass
    return result


def get_mapping(source_id, source_type='anilist_id', allow_api_fallback=True):
    """Query anime_mappings.db (RO URI, deterministic ORDER BY mal_id ASC) with live AniZip fallback."""
    if not source_id or source_type not in _ALLOWED_SOURCE_TYPES:
        return None

    bind_val = str(source_id).strip()
    if source_type in _INT_ID_COLS:
        if not bind_val.isdigit():
            return None
        bind_val = int(bind_val)

    db_path = get_db_path()
    if db_path and os.path.isfile(db_path):
        conn = None
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=5.0)
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                f"SELECT * FROM anime WHERE {source_type} = ? ORDER BY mal_id ASC LIMIT 1",
                (bind_val,),
            ).fetchone()
            if row:
                return dict(row)
        except Exception as e:
            logger(f"Database Error: {e}", level="ERROR")
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    else:
        logger(f"Database missing at: {db_path}; using live API fallback", level="WARNING")

    if allow_api_fallback:
        return _anizip_api_fallback(source_id, source_type)
    return None


def get_filler_map(mal_id):
    """Return {ep_num: filler_type} from offline filler_ranges table, or {} if unavailable."""
    if not mal_id or not str(mal_id).strip().isdigit():
        return {}
    db_path = get_db_path()
    if not db_path or not os.path.isfile(db_path):
        return {}
    conn = None
    out = {}
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=5.0)
        has_tbl = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='filler_ranges'"
        ).fetchone()
        if not has_tbl:
            return {}
        for ep_s, ep_e, ftype in conn.execute(
            "SELECT ep_start, ep_end, filler_type FROM filler_ranges WHERE mal_id = ?",
            (int(str(mal_id).strip()),),
        ).fetchall():
            if ep_s and ep_e and ep_e >= ep_s and (ep_e - ep_s) <= 5000 and ftype:
                for ep in range(int(ep_s), int(ep_e) + 1):
                    out[ep] = str(ftype).strip()
    except Exception as e:
        logger(f"Filler DB Error: {e}", level="WARNING")
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
    return out
