# -*- coding: utf-8 -*-
import hashlib
import json
import lzma
import os
import sqlite3
import time
import urllib.error
import urllib.request

from .config import AddonSettings
from .utils import get_addon, get_profile_path, logger

try:
    import xbmcvfs
except ImportError:
    xbmcvfs = None

MAPPINGS_XZ_URL = "https://github.com/Kanso-Project/database.anime.kanso/releases/download/latest/anime_mappings.db.xz"
MAPPINGS_MANIFEST_URL = "https://github.com/Kanso-Project/database.anime.kanso/releases/download/latest/manifest.json"
MAPPINGS_URL = "https://github.com/Kanso-Project/database.anime.kanso/releases/download/latest/anime_mappings.db"


def _fetch_manifest_raw_sha256():
    try:
        req = urllib.request.Request(MAPPINGS_MANIFEST_URL, headers={'User-Agent': 'Kanso-Metadata/2.0'})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        sha = ((data.get('files') or {}).get('raw') or {}).get('sha256')
        if sha and len(str(sha).strip()) == 64:
            return str(sha).strip().lower()
    except Exception:
        pass
    return None


def _verify_sqlite_file(path):
    conn = None
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5.0)
        res = conn.execute("PRAGMA quick_check(1)").fetchone()
        if not res or str(res[0]).lower() != 'ok':
            return False
        has_anime = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='anime'"
        ).fetchone()
        return bool(has_anime)
    except Exception:
        return False
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def _record_last_sync(timestamp, note=''):
    formatted = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(int(timestamp)))
    label = f"{formatted} ({note})" if note else formatted
    addon = get_addon()
    if addon is not None:
        try:
            addon.setSetting('db_last_sync', label)
        except Exception:
            pass
    return label


def run_sync_check():
    """Trigger periodic ETag/SHA-256 verified anime_mappings.db.xz sync into addon profile."""
    settings = AddonSettings()
    if not settings.getSettingBool('db_auto_update', True):
        return

    current_time = int(time.time())
    interval_days = max(1, settings.getSettingInt('db_update_interval', 1) or 1)
    interval_seconds = interval_days * 86400

    if xbmcvfs is not None:
        try:
            shared_db = xbmcvfs.translatePath('special://profile/addon_data/plugin.video.kanso/mappings.db')
            if shared_db and os.path.isfile(shared_db) and (current_time - int(os.path.getmtime(shared_db))) < interval_seconds:
                logger("Reusing fresh shared plugin.video.kanso mappings.db; skipping duplicate download.", level="DEBUG")
                _record_last_sync(int(os.path.getmtime(shared_db)), note='Shared Kanso DB')
                return
        except Exception:
            pass

    profile_dir = get_profile_path()
    os.makedirs(profile_dir, exist_ok=True)

    timestamp_file = os.path.join(profile_dir, 'last_update.txt')
    should_update = False
    if not os.path.exists(os.path.join(profile_dir, 'anime_mappings.db')):
        should_update = True
    elif os.path.exists(timestamp_file):
        try:
            with open(timestamp_file, 'r', encoding='utf-8') as f:
                last_update = int(f.read().strip())
            if (current_time - last_update) >= interval_seconds:
                should_update = True
        except (ValueError, OSError):
            should_update = True
    else:
        should_update = True

    if should_update:
        logger("Mapping database sync check triggered.")
        _download_mappings(profile_dir, timestamp_file, current_time)


def run_manual_sync():
    """Force an immediate mapping database sync check and update db_last_sync."""
    current_time = int(time.time())
    profile_dir = get_profile_path()
    os.makedirs(profile_dir, exist_ok=True)
    timestamp_file = os.path.join(profile_dir, 'last_update.txt')
    logger("Manual mapping database sync triggered.")
    return _download_mappings_status(profile_dir, timestamp_file, current_time)


def _download_mappings(target_dir, timestamp_file, current_time):
    return _download_mappings_status(target_dir, timestamp_file, current_time) in ('updated', 'unchanged')


def _download_mappings_status(target_dir, timestamp_file, current_time):
    temp_db_path = os.path.join(target_dir, 'anime_mappings.db.tmp')
    final_db_path = os.path.join(target_dir, 'anime_mappings.db')
    etag_path = os.path.join(target_dir, 'anime_mappings.etag')
    expected_sha = _fetch_manifest_raw_sha256()

    headers = {'User-Agent': 'Kanso-Metadata/2.0'}
    if os.path.isfile(final_db_path) and os.path.isfile(etag_path):
        try:
            with open(etag_path, 'r', encoding='utf-8') as ef:
                saved_etag = ef.read().strip()
            if saved_etag:
                headers['If-None-Match'] = saved_etag
        except OSError:
            pass

    for idx, url in enumerate((MAPPINGS_XZ_URL, MAPPINGS_URL)):
        req_headers = dict(headers) if idx == 0 else {'User-Agent': 'Kanso-Metadata/2.0'}
        try:
            req = urllib.request.Request(url, headers=req_headers)
            with urllib.request.urlopen(req, timeout=30) as response:
                hasher = hashlib.sha256()
                is_xz = url.lower().endswith('.xz')
                decomp = lzma.LZMADecompressor() if is_xz else None
                with open(temp_db_path, 'wb') as tf:
                    while True:
                        chunk = response.read(65536)
                        if not chunk:
                            break
                        out = decomp.decompress(chunk) if decomp is not None else chunk
                        if out:
                            hasher.update(out)
                            tf.write(out)
                    if decomp is not None and not decomp.eof:
                        raise lzma.LZMAError("Truncated .xz stream")
                actual_sha = hasher.hexdigest().lower()
                if expected_sha and actual_sha != expected_sha:
                    raise ValueError(f"SHA-256 mismatch: expected {expected_sha}, got {actual_sha}")
                if not _verify_sqlite_file(temp_db_path):
                    raise ValueError("Candidate anime_mappings.db failed quick_check/anime table validation")
                os.replace(temp_db_path, final_db_path)
                new_etag = response.headers.get('ETag') or response.headers.get('Etag') or ''
                if new_etag and idx == 0:
                    try:
                        with open(etag_path, 'w', encoding='utf-8') as ef:
                            ef.write(str(new_etag).strip())
                    except OSError:
                        pass
                with open(timestamp_file, 'w', encoding='utf-8') as f:
                    f.write(str(current_time))
                _record_last_sync(current_time)
                logger("Mapping database verified and swapped atomically into userdata profile.")
                return 'updated'
        except urllib.error.HTTPError as exc:
            if exc.code == 304:
                with open(timestamp_file, 'w', encoding='utf-8') as f:
                    f.write(str(current_time))
                _record_last_sync(current_time, note='Up to date')
                logger("Mapping database unchanged (HTTP 304 Not Modified).")
                return 'unchanged'
            logger(f"Mapping sync HTTP error from {url}: {exc}", level="WARNING")
        except Exception as exc:
            logger(f"Mapping sync error from {url}: {exc}", level="WARNING")
        finally:
            if os.path.exists(temp_db_path):
                try:
                    os.remove(temp_db_path)
                except OSError:
                    pass
    return 'failed'
