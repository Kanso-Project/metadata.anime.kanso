# -*- coding: utf-8 -*-
import os
import sqlite3

from .utils import get_profile_path


def get_cache_db_path():
    profile_path = get_profile_path()
    os.makedirs(profile_path, exist_ok=True)
    return os.path.join(profile_path, 'cache.db')


def create_database_schema(db_path=None):
    target = db_path or get_cache_db_path()
    with sqlite3.connect(target) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS episodes (
                mal_id INTEGER,
                season INTEGER,
                episode INTEGER,
                title TEXT,
                plot TEXT,
                aired TEXT,
                image TEXT,
                rating REAL,
                filler_type TEXT,
                PRIMARY KEY (mal_id, season, episode)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS show_mappings (
                mal_id INTEGER PRIMARY KEY,
                anilist_id INTEGER,
                tvdb_id INTEGER,
                tmdb_id INTEGER,
                kitsu_id INTEGER,
                simkl_id INTEGER,
                imdb_id TEXT,
                last_updated INTEGER
            )
        ''')
        conn.commit()


class SQL:
    """Lazy-initialized SQLite wrapper for scraper episode/mapping cache."""

    def __init__(self, db_path=None):
        self._db_path = db_path
        self.connection = None
        self.cursor = None

    def _connect(self):
        if self.connection is not None:
            return
        db_path = self._db_path or get_cache_db_path()
        if not os.path.exists(db_path):
            create_database_schema(db_path)
        self.connection = sqlite3.connect(db_path)
        self.connection.row_factory = sqlite3.Row
        self.cursor = self.connection.cursor()

    def __enter__(self):
        self._connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def close(self):
        if self.connection is not None:
            try:
                self.connection.close()
            finally:
                self.connection = None
                self.cursor = None

    def fetchone(self, query, params=()):
        self._connect()
        self.cursor.execute(query, params)
        return self.cursor.fetchone()

    def fetchall(self, query, params=()):
        self._connect()
        self.cursor.execute(query, params)
        return self.cursor.fetchall()

    def execute(self, query, params=()):
        self._connect()
        self.cursor.execute(query, params)
        self.connection.commit()
