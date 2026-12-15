# Kanso Anime Information Provider (`metadata.anime.kanso`)

Addon still in Alpha Testing Phase, not recommended for normal use.

Kodi metadata scraper for anime **TV Shows**, **Episodes**, and **Movies**, modeled after Team Kodi's TMDB Python scrapers and powered by Kanso's cross-provider anime ecosystem.

## Features

- **Dual Scraper Entrypoints (`xbmc.metadata.scraper.tvshows` & `xbmc.metadata.scraper.movies`)**: Scrapes both anime series/episodes and anime movies from a shared `python/lib/kanso_scraper/` package.
- **Kodi 20+ / 21+ `InfoTagVideo` Compliance**: Uses `ListItem.getVideoInfoTag()` exclusively for titles, plots, ratings, cast, trailers, unique IDs, JSON `episodeguide`, and available artwork.
- **Path-Specific Settings (`pathSettings`) & Modern Settings Schema (`<settings version="1">`)**: Supports per-source Kodi scraper settings overrides and localized `strings.po` labels.
- **Cross-Provider ID Mapping (`database.anime.kanso`)**: Resolves MAL, AniList, TMDb, TVDB, IMDb, Simkl, and AniZip IDs using `plugin.video.kanso`'s shared `mappings.db` when present, or auto-synced `anime_mappings.db` (ETag + SHA-256 verified) with bundled fallback.
- **Multi-Provider Enrichment**:
  - **AniList** (search with year ranking & format filtering, titles, descriptions, genres, studios, voice actor cast, trailers, posters, banners)
  - **TMDb & TVDB** (localized overviews, release dates, episode manifests, stills, ratings)
  - **Simkl & MyAnimeList** (ratings and episode descriptions)
  - **AniZip & Jikan** (episode titles, air dates, ratings, and filler metadata)
  - **Fanart.tv** (clearlogos, clearart, thumbs, and fanart)
  - **AnimeFillerList** (optional `[Filler]` / `[Recap]` episode title tags)
- **Multi-Provider NFO Support**: Recognizes `<uniqueid>` XML tags and URLs from MyAnimeList, AniList, TMDb, TVDB, IMDb, and Simkl.

## Structure

```text
metadata.anime.kanso/
├── addon.xml
├── python/
│   ├── scraper_tvshows.py
│   ├── scraper_movies.py
│   └── lib/kanso_scraper/
│       ├── actions.py
│       ├── cache.py
│       ├── config.py
│       ├── data_utils.py
│       ├── db_connector.py
│       ├── debugger.py
│       ├── metadata_engine.py
│       ├── nfo.py
│       ├── updater.py
│       ├── utils.py
│       └── providers/
├── resources/
│   ├── data/anime_mappings.db
│   ├── icon.png
│   ├── language/resource.language.en_gb/strings.po
│   └── settings.xml
└── tests/
```

## License

GPL-3.0-or-later
