# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib'))

import xbmc  # noqa: E402
import xbmcgui  # noqa: E402
from kanso_scraper import updater  # noqa: E402
from kanso_scraper.utils import ADDON_ID  # noqa: E402


def main():
    status = updater.run_manual_sync()
    dialog = xbmcgui.Dialog()
    if status == 'updated':
        dialog.notification('Kanso Anime Information Provider', 'Mapping database synced successfully.', xbmcgui.NOTIFICATION_INFO, 3500)
    elif status == 'unchanged':
        dialog.notification('Kanso Anime Information Provider', 'Mapping database is already up to date.', xbmcgui.NOTIFICATION_INFO, 3500)
    else:
        dialog.notification('Kanso Anime Information Provider', 'Mapping database sync failed. Check Kodi log.', xbmcgui.NOTIFICATION_ERROR, 4000)
    xbmc.executebuiltin(f'Addon.OpenSettings({ADDON_ID})')


if __name__ == '__main__':
    main()
