# -*- coding: utf-8 -*-
import os
import sqlite3
from .utils import get_addon_path, get_profile_path, logger

try:
    import xbmcvfs
except ImportError:
    xbmcvfs = None

VALID_ID_KEYS = {
    'mal_id',
    'anilist_id',
    'tvdb_id',
    'tmdb_id',
    'tmdb_movie_id',
    'kitsu_id',
    'simkl_id',
    'imdb_id',
    'anidb_id',
}


def _shared_kanso_db(filename):
    if xbmcvfs is None:
        return None
    try:
        path = xbmcvfs.translatePath(f'special://profile/addon_data/plugin.video.kanso/{filename}')
        if path and os.path.exists(path):
            return path
    except Exception:
        pass
    return None


def get_db_path():
    """Resolve anime_mappings.db path across shared Kanso profile, addon profile, and bundled fallback."""
    shared = _shared_kanso_db('mappings.db')
    if shared:
        return shared

    profile_db = os.path.join(get_profile_path(), 'anime_mappings.db')
    if os.path.exists(profile_db):
        return profile_db

    bundled_data = os.path.join(get_addon_path(), 'resources', 'data', 'anime_mappings.db')
    if os.path.exists(bundled_data):
        return bundled_data

    return os.path.join(get_addon_path(), 'resources', 'lib', 'anime_mappings.db')


def get_metadata_db_path():
    """Resolve optional plugin.video.kanso anime_metadata.db if installed on the same Kodi profile."""
    return _shared_kanso_db('anime_metadata.db')


def get_mapping(id_type, id_value):
    """Look up cross-provider anime IDs from mappings.db by any supported ID column."""
    if not id_value or id_type not in VALID_ID_KEYS:
        return {}

    db_path = get_db_path()
    if not os.path.exists(db_path):
        logger(f"Mapping DB missing at {db_path}", level="WARNING")
        return {}

    conn = None
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute(f"SELECT * FROM anime WHERE {id_type} = ? LIMIT 1", (str(id_value),))
        row = cursor.fetchone()
        if not row:
            return {}

        result = dict(row)
        mal_id = result.get('mal_id')
        if mal_id:
            try:
                cursor.execute("SELECT * FROM tvdb_mappings WHERE mal_id = ? LIMIT 1", (mal_id,))
                tvdb_row = cursor.fetchone()
                if tvdb_row:
                    result['tvdb_mapping'] = dict(tvdb_row)
            except sqlite3.Error:
                pass
        return result
    except Exception as exc:
        logger(f"Mapping DB Query Error: {exc}", level="ERROR")
        return {}
    finally:
        if conn is not None:
            conn.close()


def search_local_mappings(query, year=None, media_type=None, limit=10):
    """Search local mappings.db anime table by title/English title as an offline fallback."""
    if not query:
        return []
    db_path = get_db_path()
    if not os.path.exists(db_path):
        return []

    conn = None
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cols = {r[1] for r in conn.execute("PRAGMA table_info(anime)").fetchall()}
        select_cols = ['anilist_id', 'mal_id']
        for col in ('title', 'title_eng', 'title_jp', 'media_type', 'format', 'start_date', 'year'):
            if col in cols:
                select_cols.append(col)

        like_pattern = f"%{query.strip()}%"
        where_parts = []
        params = []
        for col in ('title_eng', 'title', 'title_jp'):
            if col in cols:
                where_parts.append(f"{col} LIKE ?")
                params.append(like_pattern)
        if not where_parts:
            return []

        sql = f"SELECT {', '.join(select_cols)} FROM anime WHERE ({' OR '.join(where_parts)})"
        if 'anilist_id' in cols:
            sql += " AND anilist_id IS NOT NULL"
        if media_type == 'movie':
            if 'format' in cols:
                sql += " AND UPPER(COALESCE(format, '')) = 'MOVIE'"
            elif 'media_type' in cols:
                sql += " AND LOWER(COALESCE(media_type, '')) = 'movie'"
        elif media_type == 'tvshow':
            if 'format' in cols:
                sql += " AND UPPER(COALESCE(format, '')) != 'MOVIE'"
            elif 'media_type' in cols:
                sql += " AND LOWER(COALESCE(media_type, '')) != 'movie'"
        sql += " LIMIT ?"
        params.append(int(limit))

        results = []
        for row in conn.execute(sql, params).fetchall():
            d = dict(row)
            aid = d.get('anilist_id')
            if not aid:
                continue
            row_year = d.get('year')
            if not row_year and d.get('start_date'):
                sd = str(d['start_date'])[:4]
                row_year = int(sd) if sd.isdigit() else None
            results.append({
                'id': int(aid),
                'title': {
                    'english': d.get('title_eng') or '',
                    'romaji': d.get('title') or '',
                    'native': d.get('title_jp') or '',
                },
                'format': d.get('format') or d.get('media_type') or '',
                'year': row_year,
            })
        return results
    except Exception as exc:
        logger(f"Local mapping search error: {exc}", level="WARNING")
        return []
    finally:
        if conn is not None:
            conn.close()


def get_anime_metadata_row(mal_id):
    """Fetch pre-merged rich metadata row from plugin.video.kanso's anime_metadata.db when available."""
    if not mal_id:
        return {}
    db_path = get_metadata_db_path()
    if not db_path:
        return {}
    conn = None
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=3.0)
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM anime_metadata WHERE mal_id = ? LIMIT 1", (int(mal_id),)).fetchone()
        return dict(row) if row else {}
    except Exception:
        return {}
    finally:
        if conn is not None:
            conn.close()


def _parse_anizip_filler(anizip_data):
    filler_map = {}
    if not anizip_data or 'episodes' not in anizip_data:
        return filler_map

    for ep_key, ep_data in anizip_data['episodes'].items():
        if not ep_key.isdigit():
            continue
        ep_num = int(ep_key)
        is_filler = ep_data.get('isFiller', False)
        is_recap = ep_data.get('isRecap', False)
        if is_filler:
            filler_map[ep_num] = 'Filler'
        elif is_recap:
            filler_map[ep_num] = 'Recap'
        else:
            filler_map[ep_num] = 'Canon'
    return filler_map


def get_filler_map(mal_id):
    """Retrieve episode-level Canon/Filler/Recap classification from mappings.db with AniZip fallback."""
    if not mal_id:
        return {}

    filler_map = {}
    db_path = get_db_path()
    if os.path.exists(db_path):
        conn = None
        try:
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            tables = {
                r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }
            if 'filler_ranges' in tables:
                rows = conn.execute(
                    "SELECT ep_start, ep_end, filler_type FROM filler_ranges WHERE mal_id = ?",
                    (int(mal_id),),
                ).fetchall()
                for row in rows:
                    for ep_num in range(int(row['ep_start']), int(row['ep_end']) + 1):
                        filler_map[ep_num] = row['filler_type']
            elif 'filler_episodes' in tables:
                rows = conn.execute(
                    "SELECT start_ep, end_ep, filler_type FROM filler_episodes WHERE mal_id = ?",
                    (int(mal_id),),
                ).fetchall()
                for row in rows:
                    for ep_num in range(int(row['start_ep']), int(row['end_ep']) + 1):
                        filler_map[ep_num] = row['filler_type']
        except Exception as exc:
            logger(f"Filler DB Query Error: {exc}", level="ERROR")
        finally:
            if conn is not None:
                conn.close()

    if not filler_map:
        try:
            from .providers import anizip
            anizip_data = anizip.get_mappings(mal_id)
            filler_map = _parse_anizip_filler(anizip_data)
        except Exception as exc:
            logger(f"AniZip Filler Fallback Error: {exc}", level="ERROR")

    return filler_map
