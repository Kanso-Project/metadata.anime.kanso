"""Validation & DB connector/updater tests for metadata.anime.kanso."""
import hashlib
import io
import json
import lzma
import os
import sqlite3
import sys
import tempfile
import types
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import MagicMock, patch

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)


def _install_kodi_stubs(profile_dir, addon_dir, shared_map_path=''):
    xbmc = types.ModuleType('xbmc')
    xbmc.LOGINFO = 1
    xbmc.LOGWARNING = 3
    xbmc.LOGERROR = 4
    xbmc.LOGDEBUG = 0
    xbmc.log = MagicMock()

    xbmcaddon = types.ModuleType('xbmcaddon')

    class _FakeAddon:
        def __init__(self, _id=None):
            self._id = _id

        def getAddonInfo(self, key):
            if key == 'profile':
                return profile_dir
            if key == 'path':
                return addon_dir
            return 'metadata.anime.kanso'

        def getSetting(self, key):
            return 'true'

        def getSettingInt(self, key):
            return 1

    xbmcaddon.Addon = _FakeAddon

    xbmcvfs = types.ModuleType('xbmcvfs')

    def _translate(path):
        if path == 'special://profile/addon_data/plugin.video.kanso/mappings.db':
            return shared_map_path
        return path

    xbmcvfs.translatePath = _translate
    xbmcvfs.exists = os.path.exists
    xbmcvfs.mkdirs = lambda p: os.makedirs(p, exist_ok=True)
    return {'xbmc': xbmc, 'xbmcaddon': xbmcaddon, 'xbmcvfs': xbmcvfs}


def _make_sample_db(path):
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE anime (mal_id INTEGER PRIMARY KEY, anilist_id INTEGER, thetvdb_id INTEGER, mal_title TEXT)")
    conn.execute("CREATE TABLE filler_ranges (mal_id INTEGER, ep_start INTEGER, ep_end INTEGER, filler_type TEXT)")
    conn.execute("INSERT INTO anime VALUES (21, 21, 81797, 'One Piece')")
    conn.execute("INSERT INTO anime VALUES (52991, 154587, 424536, 'Frieren')")
    conn.execute("INSERT INTO anime VALUES (59978, 154587, 424536, 'Frieren S2')")
    conn.execute("INSERT INTO filler_ranges VALUES (21, 54, 60, 'Filler')")
    conn.commit()
    conn.close()


class TestMetadataAnimeKanso(unittest.TestCase):
    def test_addon_xml_and_entrypoints(self):
        root = ET.parse(os.path.join(REPO_ROOT, 'addon.xml')).getroot()
        self.assertEqual(root.attrib.get('id'), 'metadata.anime.kanso')
        self.assertTrue((root.attrib.get('version') or '').startswith('1.'))
        self.assertEqual(root.attrib.get('provider-name'), 'Kanso Project')
        self.assertIsNotNone(root.find("./extension[@point='xbmc.metadata.scraper.tvshows']"))
        self.assertIsNotNone(root.find("./extension[@point='xbmc.metadata.scraper.movies']"))
        self.assertIsNotNone(root.find("./extension[@point='kodi.context.item']"))
        for fn in ('scraper.py', 'scraper_movies.py', 'context_main.py', 'kanso_renamer.py', 'icon.png'):
            self.assertTrue(os.path.isfile(os.path.join(REPO_ROOT, fn)), fn)

    def test_updater_points_to_database_anime_kanso(self):
        with open(os.path.join(REPO_ROOT, 'resources', 'lib', 'updater.py'), 'r', encoding='utf-8') as f:
            txt = f.read()
        self.assertIn('https://github.com/Kanso-Project/database.anime.kanso/releases/download/latest/anime_mappings.db.xz', txt)

    def test_db_connector_reads_profile_and_shared_db_with_allowlist_and_anizip_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            prof_dir = os.path.join(td, 'profile')
            addon_dir = os.path.join(td, 'addon')
            shared_db = os.path.join(td, 'shared_mappings.db')
            os.makedirs(prof_dir, exist_ok=True)
            os.makedirs(addon_dir, exist_ok=True)
            _make_sample_db(shared_db)

            stubs = _install_kodi_stubs(prof_dir, addon_dir, shared_map_path=shared_db)
            with patch.dict(sys.modules, stubs):
                import importlib
                for mod in ('resources.lib.db_connector', 'resources.lib.updater'):
                    sys.modules.pop(mod, None)
                db_connector = importlib.import_module('resources.lib.db_connector')

                # 1. Discovers shared plugin.video.kanso mappings.db & resolves deterministically (ORDER BY mal_id ASC)
                self.assertEqual(db_connector.get_db_path(), shared_db)
                row = db_connector.get_mapping(154587, 'anilist_id')
                self.assertEqual(row['mal_id'], 52991)

                # 2. Rejects disallowed SQL identifier injection
                self.assertIsNone(db_connector.get_mapping(1, 'mal_id; DROP TABLE anime'))

                # 3. Reads offline filler_ranges cleanly
                fmap = db_connector.get_filler_map(21)
                self.assertEqual(fmap.get(54), 'Filler')
                self.assertEqual(fmap.get(60), 'Filler')
                self.assertNotIn(61, fmap)

                # 4. Falls back to live AniZip API when ID is absent from local DB
                az_bytes = json.dumps({'mappings': {'mal_id': 61111, 'anilist_id': 190001, 'thetvdb_id': 500001}}).encode('utf-8')

                class _FakeResp(io.BytesIO):
                    def __enter__(self):
                        return self

                    def __exit__(self, *a):
                        self.close()

                with patch.object(db_connector.urllib.request, 'urlopen', return_value=_FakeResp(az_bytes)):
                    fb = db_connector.get_mapping(61111, 'mal_id')
                    self.assertEqual(fb['anilist_id'], 190001)
                    self.assertEqual(fb['thetvdb_id'], 500001)

    def test_updater_downloads_xz_verifies_sha256_and_quick_check(self):
        with tempfile.TemporaryDirectory() as td:
            prof_dir = os.path.join(td, 'profile')
            addon_dir = os.path.join(td, 'addon')
            src_db = os.path.join(td, 'src.db')
            os.makedirs(prof_dir, exist_ok=True)
            os.makedirs(addon_dir, exist_ok=True)
            _make_sample_db(src_db)
            with open(src_db, 'rb') as rf:
                raw_bytes = rf.read()
            xz_bytes = lzma.compress(raw_bytes)
            raw_sha = hashlib.sha256(raw_bytes).hexdigest()

            stubs = _install_kodi_stubs(prof_dir, addon_dir, shared_map_path='')
            with patch.dict(sys.modules, stubs):
                import importlib
                sys.modules.pop('resources.lib.updater', None)
                updater = importlib.import_module('resources.lib.updater')

                class _FakeHttpResp(io.BytesIO):
                    def __init__(self, data, headers=None):
                        super().__init__(data)
                        self.headers = headers or {}

                    def __enter__(self):
                        return self

                    def __exit__(self, *a):
                        self.close()

                ts_file = os.path.join(prof_dir, 'last_update.txt')
                with patch.object(updater, '_fetch_manifest_raw_sha256', return_value=raw_sha), \
                     patch.object(updater.urllib.request, 'urlopen', return_value=_FakeHttpResp(xz_bytes, {'ETag': '"e1"'})):
                    self.assertTrue(updater._download_mappings(prof_dir, ts_file, 1700000000))
                self.assertTrue(os.path.isfile(os.path.join(prof_dir, 'anime_mappings.db')))
                self.assertTrue(updater._verify_sqlite_file(os.path.join(prof_dir, 'anime_mappings.db')))

                # Rejects SHA mismatch cleanly
                with patch.object(updater, '_fetch_manifest_raw_sha256', return_value='0' * 64), \
                     patch.object(updater.urllib.request, 'urlopen', return_value=_FakeHttpResp(xz_bytes)):
                    self.assertFalse(updater._download_mappings(prof_dir, ts_file, 1700000001))
