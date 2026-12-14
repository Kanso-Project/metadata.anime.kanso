# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib'))

from kanso_scraper.actions import run  # noqa: E402

if __name__ == '__main__':
    run(sys.argv, media_type='tvshow')
