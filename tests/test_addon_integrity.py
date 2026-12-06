"""Validation tests for metadata.anime.kanso."""
import os
import unittest
import xml.etree.ElementTree as ET

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))


class TestMetadataAnimeKanso(unittest.TestCase):
    def test_addon_xml_and_entrypoints(self):
        root = ET.parse(os.path.join(REPO_ROOT, 'addon.xml')).getroot()
        self.assertEqual(root.attrib.get('id'), 'metadata.anime.kanso')
        self.assertEqual(root.attrib.get('version'), '1.0.0')
        self.assertEqual(root.attrib.get('provider-name'), 'Kanso Project')
        self.assertIsNotNone(root.find("./extension[@point='xbmc.metadata.scraper.tvshows']"))
        self.assertIsNotNone(root.find("./extension[@point='xbmc.metadata.scraper.movies']"))
        self.assertIsNotNone(root.find("./extension[@point='kodi.context.item']"))
        for fn in ('scraper.py', 'scraper_movies.py', 'context_main.py', 'kanso_renamer.py', 'icon.png'):
            self.assertTrue(os.path.isfile(os.path.join(REPO_ROOT, fn)), fn)

    def test_updater_points_to_database_anime_kanso(self):
        with open(os.path.join(REPO_ROOT, 'resources', 'lib', 'updater.py'), 'r', encoding='utf-8') as f:
            txt = f.read()
        self.assertIn('https://github.com/Kanso-Project/database.anime.kanso/releases/download/latest/anime_mappings.db', txt)
