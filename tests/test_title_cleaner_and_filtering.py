# -*- coding: utf-8 -*-
import os
import sys
import unittest
from unittest.mock import patch

ADDON_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
LIB_ROOT = os.path.join(ADDON_ROOT, 'python', 'lib')
if LIB_ROOT not in sys.path:
    sys.path.insert(0, LIB_ROOT)

from test_addon_integrity import _install_kodi_stubs  # noqa: E402


class TestTitleCleanerAndFiltering(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.xbmcplugin = _install_kodi_stubs()

    def setUp(self):
        self.xbmcplugin._items.clear()
        self.xbmcplugin._resolved.clear()
        self.xbmcplugin._ended.clear()

    def test_clean_dotted_underscored_and_scene_titles(self):
        from kanso_scraper.title_cleaner import clean_search_title

        cases = [
            ('Black.Clover', None, ('Black Clover', None)),
            ('Hunter.x.Hunter_(2011)', None, ('Hunter x Hunter', '2011')),
            (
                'Code.Geass-Hangyaku.no.Lelouch-Lelouch.of.the.Rebellion',
                None,
                ('Code Geass-Hangyaku no Lelouch-Lelouch of the Rebellion', None),
            ),
            (
                'Mushoku Tensei S01+SP 1080p Dual Audio BDRip 10 bits DDP x265-EMBER',
                None,
                ('Mushoku Tensei', None),
            ),
            (
                'Nukitashi the Animation S01 1080p WEBRip AAC x265-EMBER',
                None,
                ('Nukitashi the Animation', None),
            ),
            (
                'Steins;Gate - Load Region of Déjà Vu (2013)',
                None,
                ('Steins;Gate - Load Region of Déjà Vu', '2013'),
            ),
            (
                'Black.Clover-Sword.of.the.Wizard.King',
                None,
                ('Black Clover-Sword of the Wizard King', None),
            ),
        ]
        for raw, yr, expected in cases:
            self.assertEqual(clean_search_title(raw, yr), expected)

    def test_detect_media_hints_structural_and_tv_markers(self):
        from kanso_scraper.title_cleaner import detect_media_hints

        for ignored in ('Season 1', 'OVAs', 'Extras', 'Movies', 'Black Clover Extras'):
            self.assertTrue(detect_media_hints(ignored)['is_ignored'], ignored)

        for tv_item in (
            'Mushoku Tensei S01+SP 1080p Dual Audio BDRip 10 bits DDP x265-EMBER',
            'Nukitashi the Animation S01 1080p WEBRip AAC x265-EMBER',
            'Attack on Titan S01E01 - To You, 2000 Years in the Future',
            'Black Clover (Seasons 1-4 + Extras)',
            'S01E09-A Chance Encounter V2 [3B59B610]',
        ):
            hints = detect_media_hints(tv_item)
            self.assertFalse(hints['is_ignored'], tv_item)
            self.assertTrue(hints['has_tv_markers'], tv_item)

        movie_hints = detect_media_hints('Steins-Gate - The Movie - Load Region of Deja Vu')
        self.assertTrue(movie_hints['has_movie_markers'])
        self.assertFalse(movie_hints['has_tv_markers'])

    def test_find_media_rejects_cross_type_and_low_similarity_movies(self):
        from kanso_scraper import actions

        # 1. TV-marked folder in movie find -> rejected without calling AniList
        with patch('kanso_scraper.updater.run_sync_check'), \
             patch('kanso_scraper.providers.anilist.search_anime') as mock_search:
            actions.run(
                ['scraper', '1', '?action=find&title=Mushoku+Tensei+S01+SP+1080p+x265-EMBER'],
                media_type='movie',
            )
            mock_search.assert_not_called()
            self.assertEqual(self.xbmcplugin._items, [])

        # 2. Structural folder in tvshow find -> rejected without calling AniList
        with patch('kanso_scraper.updater.run_sync_check'), \
             patch('kanso_scraper.providers.anilist.search_anime') as mock_search:
            actions.run(['scraper', '2', '?action=find&title=OVAs'], media_type='tvshow')
            mock_search.assert_not_called()
            self.assertEqual(self.xbmcplugin._items, [])

        # 3. Movie find rejects loose spinoff/compilation movie match (< 0.75 similarity)
        with patch('kanso_scraper.updater.run_sync_check'), \
             patch('kanso_scraper.providers.anilist.search_anime', return_value=[
                 {
                     'id': 999,
                     'title': {'english': 'Attack on Titan: Crimson Bow and Arrow', 'romaji': 'Shingeki no Kyojin Movie 1'},
                     'year': 2014,
                 }
             ]):
            actions.run(['scraper', '3', '?action=find&title=Attack+on+Titan'], media_type='movie')
            self.assertEqual(self.xbmcplugin._items, [])

        # 4. Movie find accepts exact movie match
        with patch('kanso_scraper.updater.run_sync_check'), \
             patch('kanso_scraper.providers.anilist.search_anime', return_value=[
                 {
                     'id': 11577,
                     'title': {
                         'english': 'Steins;Gate: The Movie - Load Region of Déjà Vu',
                         'romaji': 'Steins;Gate Movie: Fuka Ryouiki no Déjà vu',
                     },
                     'year': 2013,
                 }
             ]):
            actions.run(
                ['scraper', '4', '?action=find&title=Steins%3BGate+-+Load+Region+of+D%C3%A9j%C3%A0+Vu+%282013%29'],
                media_type='movie',
            )
            self.assertEqual(len(self.xbmcplugin._items), 1)
            self.assertEqual(self.xbmcplugin._items[0][1], '11577')

    def test_search_local_mappings_offline_fallback(self):
        from kanso_scraper import db_connector

        results = db_connector.search_local_mappings('Cowboy Bebop', media_type='tvshow')
        self.assertIsInstance(results, list)


if __name__ == '__main__':
    unittest.main()
