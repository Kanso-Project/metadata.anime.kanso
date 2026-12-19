# `metadata.anime.kanso` Agent Rules (`AGENTS.md`)

> **Master Rules:** Follow [`../development.kanso/AGENTS.md`](../development.kanso/AGENTS.md) ([GitHub](https://github.com/Kanso-Project/development.kanso/blob/main/AGENTS.md)) and [`../development.kanso/docs/README.md`](../development.kanso/docs/README.md). Place optional machine-local notes in gitignored `AGENTS.local.md`.

## 1. Standalone Verification & Test Commands

```bash
ruff check --select E9,F63,F7,F82,F811,F405,F541 .
python3 -W default -m pytest tests -v
python3 -m compileall -q .
kodi-addon-checker . --branch omega --skip-dependency-checks  # optional if installed
```

## 2. Purpose & Extension Points (`addon.xml`)

- **Add-on ID:** `metadata.anime.kanso` (*Kanso Anime Information Provider*, `v2.1.0`, published to both `omega/` and `piers/` from `main`).
- **Extensions:**
  - `xbmc.metadata.scraper.tvshows` (`python/scraper_tvshows.py`, `cachepersistence="00:15"`, `<provides>tvshows episodes</provides>`)
  - `xbmc.metadata.scraper.movies` (`python/scraper_movies.py`, `cachepersistence="00:15"`, `<provides>movies</provides>`)
  - `<reuselanguageinvoker>true</reuselanguageinvoker>`

## 3. Dependency (`C-27`) & Data Contracts

- **`<requires>`:** Strictly `xbmc.metadata` (`2.1.0`) and `xbmc.python` (`3.0.1`).
- **Don't** add `<import addon="plugin.video.kanso"/>` or import `resources.*` from `plugin.video.kanso`.
- **Do** read `plugin.video.kanso`'s shared `mappings.db` read-only when present on disk, falling back to auto-synced `anime_mappings.db` (`database.anime.kanso` `latest` release, ETag + SHA-256 verified) and the bundled `resources/data/anime_mappings.db`. Align schema queries (`anime`, `anime_aliases`, `filler_ranges`, `tvdb_rules`, slim `v2.9` `anime_metadata.db`) with [`database.anime.kanso`](https://github.com/Kanso-Project/database.anime.kanso).

## 4. Key Entrypoints & Modules

- `python/scraper_tvshows.py` & `python/scraper_movies.py`: Kodi scraper CLI/invoker dispatchers.
- `python/sync_db.py`: Standalone/background `anime_mappings.db` updater helper.
- `python/lib/kanso_scraper/`: Core package (`actions.py`, `title_cleaner.py`, `db_connector.py`, `metadata_engine.py`, `nfo.py`, `config.py`, `cache.py`, `updater.py`, `providers/*`).

## 5. Repository Invariants (Don't / Do)

- **Kodi `InfoTagVideo` & `pathSettings`:** **Don't** call deprecated `ListItem.setInfo()`, `setUniqueIDs()`, or `addAvailableArtwork()`. **Do** use `li.getVideoInfoTag()` typed setters (`setAvailableFanart`, JSON `episodeguide`, `uniqueIDs` refresh) and `PathSpecificSettings` (`<settings version="1">` + `strings.po`).
- **Search Hygiene & Media Gating:** **Don't** leak scene tags, release groups, or mismatched TV/Movie formats into AniList/local search results. **Do** normalize queries through `title_cleaner.py`, enforce TV vs. Movie format gating, and query local `mappings.db` before remote lookups.
- **SQLite Read-Only & Filler Queries:** **Don't** query retired columns or open shared `mappings.db` read-write. **Do** query `filler_ranges` read-only and gate empty provider futures cleanly.
- **Manifest & Changelog Parity:** **Don't** bump `addon.xml` without updating both `CHANGELOG.md` and `changelog.txt` or omit `<website>https://kanso-project.github.io/</website>`. **Do** keep `addon.xml`, `CHANGELOG.md`, `changelog.txt` (LF, no BOM, `0644`), and `news.txt` (`<= 32`-char dividers) synchronized.
- **Git Signing:** Pass `--no-gpg-sign` on `git commit` and `--no-sign` on `git tag` in automated environments without GPG access.

See [README.md](README.md) and [docs/README.md](docs/README.md) for provider architecture and structure.
