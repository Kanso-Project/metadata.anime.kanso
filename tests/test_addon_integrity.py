# -*- coding: utf-8 -*-
import json
import os
import sys
import tempfile
import types
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch

ADDON_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
LIB_ROOT = os.path.join(ADDON_ROOT, 'python', 'lib')
if LIB_ROOT not in sys.path:
    sys.path.insert(0, LIB_ROOT)


class _FakeVideoInfoTag:
    def __init__(self):
        self.calls = []
        self.unique_ids = {}
        self.default_uid = None
        self.episode_guide = None
        self.ratings = []
        self.art = []
        self.fanart = []

    def setAvailableFanart(self, items):
        self.fanart.extend(items)

    def setMediaType(self, val):
        self.calls.append(('setMediaType', val))

    def setTitle(self, val):
        self.calls.append(('setTitle', val))

    def setTvShowTitle(self, val):
        self.calls.append(('setTvShowTitle', val))

    def setOriginalTitle(self, val):
        self.calls.append(('setOriginalTitle', val))

    def setPlot(self, val):
        self.calls.append(('setPlot', val))

    def setTagline(self, val):
        self.calls.append(('setTagline', val))

    def setGenres(self, val):
        self.calls.append(('setGenres', val))

    def setStudios(self, val):
        self.calls.append(('setStudios', val))

    def setDuration(self, val):
        self.calls.append(('setDuration', val))

    def setYear(self, val):
        self.calls.append(('setYear', val))

    def setPremiered(self, val):
        self.calls.append(('setPremiered', val))

    def setFirstAired(self, val):
        self.calls.append(('setFirstAired', val))

    def setSeason(self, val):
        self.calls.append(('setSeason', val))

    def setEpisode(self, val):
        self.calls.append(('setEpisode', val))

    def setTvShowStatus(self, val):
        self.calls.append(('setTvShowStatus', val))

    def setUniqueIDs(self, uids, default_key=''):
        self.unique_ids = dict(uids)
        self.default_uid = default_key

    def setEpisodeGuide(self, guide):
        self.episode_guide = guide

    def setRating(self, rating, votes=0, rtype='default', isdefault=False):
        self.ratings.append((rating, votes, rtype, isdefault))

    def setCast(self, cast):
        self.calls.append(('setCast', cast))

    def setTrailer(self, trailer):
        self.calls.append(('setTrailer', trailer))

    def addAvailableArtwork(self, url, arttype=''):
        self.art.append((url, arttype))


class _FakeListItem:
    def __init__(self, label='', offscreen=True):
        self.label = label
        self.offscreen = offscreen
        self.vtag = _FakeVideoInfoTag()
        self.fanart = []

    def setLabel(self, label):
        self.label = label

    def getVideoInfoTag(self):
        return self.vtag

    def setAvailableFanart(self, items):
        self.fanart.extend(items)


def _install_kodi_stubs():
    if 'xbmcplugin' in sys.modules and hasattr(sys.modules['xbmcplugin'], '_items'):
        return sys.modules['xbmcplugin']
    xbmc = types.ModuleType('xbmc')
    xbmc.LOGINFO = 1
    xbmc.LOGWARNING = 2
    xbmc.LOGERROR = 3
    xbmc.log = lambda *a, **kw: None

    class Actor:
        def __init__(self, name='', role='', order=-1, thumbnail=''):
            self.name = name
            self.role = role

    xbmc.Actor = Actor

    xbmcgui = types.ModuleType('xbmcgui')
    xbmcgui.ListItem = _FakeListItem

    xbmcplugin = types.ModuleType('xbmcplugin')
    xbmcplugin._items = []
    xbmcplugin._resolved = []
    xbmcplugin._ended = []

    def addDirectoryItem(handle, url, listitem, isFolder=False):
        xbmcplugin._items.append((handle, url, listitem, isFolder))

    def setResolvedUrl(handle, succeeded, listitem):
        xbmcplugin._resolved.append((handle, succeeded, listitem))

    def endOfDirectory(handle):
        xbmcplugin._ended.append(handle)

    xbmcplugin.addDirectoryItem = addDirectoryItem
    xbmcplugin.setResolvedUrl = setResolvedUrl
    xbmcplugin.endOfDirectory = endOfDirectory

    xbmcaddon = types.ModuleType('xbmcaddon')

    class _Addon:
        def __init__(self, *_a):
            pass

        def getAddonInfo(self, key):
            return ADDON_ROOT if key == 'path' else tempfile.gettempdir()

        def getSetting(self, _key):
            return ''

    xbmcaddon.Addon = _Addon

    xbmcvfs = types.ModuleType('xbmcvfs')
    xbmcvfs.translatePath = lambda p: p

    sys.modules['xbmc'] = xbmc
    sys.modules['xbmcgui'] = xbmcgui
    sys.modules['xbmcplugin'] = xbmcplugin
    sys.modules['xbmcaddon'] = xbmcaddon
    sys.modules['xbmcvfs'] = xbmcvfs
    return xbmcplugin


class TestAddonStructure(unittest.TestCase):
    def test_addon_xml_and_entrypoints(self):
        tree = ET.parse(os.path.join(ADDON_ROOT, 'addon.xml'))
        root = tree.getroot()
        self.assertEqual(root.attrib['id'], 'metadata.anime.kanso')
        self.assertEqual(root.attrib['name'], 'Kanso Anime Information Provider')
        self.assertRegex(root.attrib['version'], r'^\d+\.\d+\.\d+$')

        requires = {imp.attrib['addon']: imp.attrib['version'] for imp in root.findall('./requires/import')}
        self.assertIn('xbmc.metadata', requires)
        self.assertIn('xbmc.python', requires)

        exts = {ext.attrib['point']: ext for ext in root.findall('./extension')}
        self.assertIn('xbmc.metadata.scraper.tvshows', exts)
        self.assertIn('xbmc.metadata.scraper.movies', exts)
        self.assertNotIn('kodi.context.item', exts)

        tv_lib = exts['xbmc.metadata.scraper.tvshows'].attrib['library']
        mv_lib = exts['xbmc.metadata.scraper.movies'].attrib['library']
        self.assertEqual(tv_lib, 'python/scraper_tvshows.py')
        self.assertEqual(mv_lib, 'python/scraper_movies.py')
        self.assertTrue(os.path.isfile(os.path.join(ADDON_ROOT, tv_lib)))
        self.assertTrue(os.path.isfile(os.path.join(ADDON_ROOT, mv_lib)))
        self.assertTrue(os.path.isfile(os.path.join(ADDON_ROOT, 'resources', 'icon.png')))
        self.assertTrue(os.path.isfile(os.path.join(ADDON_ROOT, 'resources', 'data', 'anime_mappings.db')))

    def test_legacy_renamer_files_removed(self):
        for legacy in ('kanso_renamer.py', 'context_main.py', 'debug_kodi.py', 'scraper.py', 'scraper_movies.py'):
            self.assertFalse(os.path.exists(os.path.join(ADDON_ROOT, legacy)), f"Legacy file remains: {legacy}")

    def test_settings_xml_and_strings_po(self):
        tree = ET.parse(os.path.join(ADDON_ROOT, 'resources', 'settings.xml'))
        root = tree.getroot()
        self.assertEqual(root.tag, 'settings')
        self.assertEqual(root.attrib.get('version'), '1')
        categories = [cat.attrib['id'] for cat in root.findall('.//category')]
        self.assertNotIn('renamer', categories)
        self.assertIn('general', categories)
        self.assertIn('ratings', categories)
        self.assertIn('artwork', categories)
        self.assertIn('api_and_database', categories)

        po_path = os.path.join(ADDON_ROOT, 'resources', 'language', 'resource.language.en_gb', 'strings.po')
        self.assertTrue(os.path.isfile(po_path))
        with open(po_path, 'r', encoding='utf-8') as f:
            po_text = f.read()
        for label_id in ('30000', '30010', '30020', '30030', '30040', '30047', '30048', '30049'):
            self.assertIn(f'#{label_id}', po_text)

        setting_ids = {s.attrib['id']: s for s in root.findall('.//setting')}
        self.assertIn('db_last_sync', setting_ids)
        self.assertIn('db_manual_sync', setting_ids)
        self.assertEqual(setting_ids['db_manual_sync'].attrib.get('type'), 'action')
        self.assertTrue(os.path.isfile(os.path.join(ADDON_ROOT, 'python', 'sync_db.py')))


class TestScraperLogic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.xbmcplugin = _install_kodi_stubs()

    def setUp(self):
        self.xbmcplugin._items.clear()
        self.xbmcplugin._resolved.clear()
        self.xbmcplugin._ended.clear()

    def test_path_specific_settings(self):
        from kanso_scraper.config import get_settings

        settings = get_settings({
            'pathSettings': json.dumps({
                'title_language': 'romaji',
                'enable_fanart_tv': False,
                'db_update_interval': '7',
            })
        })
        self.assertEqual(settings.getSettingString('title_language'), 'romaji')
        self.assertFalse(settings.getSettingBool('enable_fanart_tv', True))
        self.assertEqual(settings.getSettingInt('db_update_interval'), 7)

    def test_nfo_multi_provider_parsing(self):
        from kanso_scraper import nfo

        sample = """
        <tvshow>
            <uniqueid type="tmdb">37854</uniqueid>
            <uniqueid type="mal_id">21</uniqueid>
            https://anilist.co/anime/21
            https://www.imdb.com/title/tt0388629/
        </tvshow>
        """
        parsed = nfo.parse_nfo_content(sample)
        self.assertEqual(parsed['tmdb_id'], '37854')
        self.assertEqual(parsed['mal_id'], '21')
        self.assertEqual(parsed['anilist_id'], '21')
        self.assertEqual(parsed['imdb_id'], 'tt0388629')

    def test_db_connector_bundled_lookup(self):
        from kanso_scraper import db_connector

        row = db_connector.get_mapping('mal_id', 1)
        self.assertTrue(isinstance(row, dict))
        if row:
            self.assertEqual(int(row['mal_id']), 1)
        self.assertIsInstance(db_connector.get_filler_map(1), dict)

    def test_data_utils_pure_infotag(self):
        from kanso_scraper import config, data_utils

        liz = _FakeListItem()
        settings = config.PathSpecificSettings({'title_language': 'english', 'rating_source': 'AniList'})
        anilist_data = {
            'title': {'english': 'Cowboy Bebop', 'romaji': 'Cowboy Bebop', 'native': 'カウボーイビバップ'},
            'description': 'See you <i>space</i> cowboy.<br>Bang.',
            'genres': ['Action', 'Sci-Fi'],
            'studio': 'Sunrise',
            'year': 1998,
            'premiered': '1998-04-03',
            'average_score': 86,
            'poster': 'https://img/poster.jpg',
            'banner': 'https://img/banner.jpg',
            'characters': [{'name': 'Steve Blum', 'role': 'Spike Spiegel (English)'}],
            'trailer_site': 'youtube',
            'trailer_id': 'abc123',
        }
        ids = {'mal_id': 1, 'anilist_id': 1, 'tmdb_id': 30991, 'tvdb_id': 76885}
        data_utils.set_show_info(liz, anilist_data, ids, {}, {}, {}, {}, 1, settings)
        self.assertEqual(liz.vtag.unique_ids['mal_id'], '1')
        self.assertEqual(json.loads(liz.vtag.episode_guide)['tmdb'], '30991')
        self.assertIn(('setTitle', 'Cowboy Bebop'), liz.vtag.calls)
        self.assertIn(('https://img/poster.jpg', 'poster'), liz.vtag.art)

    def test_actions_find_and_getdetails_with_unique_ids(self):
        from kanso_scraper import actions

        with patch('kanso_scraper.updater.run_sync_check'), \
             patch('kanso_scraper.providers.anilist.search_anime', return_value=[
                 {'id': 1, 'title': {'english': 'Cowboy Bebop', 'romaji': 'Cowboy Bebop'}, 'year': 1998}
             ]) as mock_search:
            actions.run(['scraper', '1', '?action=find&title=Cowboy+Bebop&year=1998'], media_type='tvshow')
            mock_search.assert_called_once()
            self.assertEqual(len(self.xbmcplugin._items), 1)
            self.assertEqual(self.xbmcplugin._items[0][1], '1')

        self.xbmcplugin._resolved.clear()
        with patch('kanso_scraper.updater.run_sync_check'), \
             patch('kanso_scraper.db_connector.get_mapping', return_value={'mal_id': 1, 'anilist_id': 1, 'tmdb_id': 30991}), \
             patch('kanso_scraper.providers.anilist.get_anime_details', return_value={
                 'title': {'english': 'Cowboy Bebop'}, 'description': 'Classic', 'genres': ['Action'], 'year': 1998
             }), \
             patch('kanso_scraper.providers.tmdb.get_series_data', return_value={}), \
             patch('kanso_scraper.providers.tvdb.get_series_details_api', return_value={}), \
             patch('kanso_scraper.metadata_engine.fetch_all_metadata', return_value={}):
            uid_json = json.dumps({'mal_id': '1'})
            actions.run(['scraper', '2', f'?action=getdetails&uniqueIDs={uid_json}'], media_type='tvshow')
            self.assertEqual(len(self.xbmcplugin._resolved), 1)
            self.assertTrue(self.xbmcplugin._resolved[0][1])

    def test_updater_verify_sqlite_file(self):
        from kanso_scraper.updater import _record_last_sync, _verify_sqlite_file, run_manual_sync
        from kanso_scraper.db_connector import get_db_path

        self.assertTrue(_verify_sqlite_file(get_db_path()))
        recorded = _record_last_sync(1700000000, note='Up to date')
        self.assertIn('Up to date', recorded)
        with patch('kanso_scraper.updater._download_mappings_status', return_value='unchanged') as mock_dl:
            self.assertEqual(run_manual_sync(), 'unchanged')
            mock_dl.assert_called_once()


if __name__ == '__main__':
    unittest.main()
