# -*- coding: utf-8 -*-
import json

try:
    import xbmc
except ImportError:
    class _StubActor:
        def __init__(self, name='', role='', order=-1, thumbnail=''):
            self.name = name
            self.role = role
            self.order = order
            self.thumbnail = thumbnail

    class _StubXBMC:
        Actor = _StubActor

    xbmc = _StubXBMC()


def select_title(title_dict, title_language='english'):
    eng = (title_dict or {}).get('english') or ''
    rom = (title_dict or {}).get('romaji') or ''
    nat = (title_dict or {}).get('native') or ''
    if str(title_language).lower() == 'romaji':
        return rom or eng or nat or 'Unknown Anime'
    return eng or rom or nat or 'Unknown Anime'


def build_unique_ids(ids, anilist_id=None, media_type='tvshow'):
    unique_ids = {}
    tvdb_id = ids.get('tvdb_id')
    imdb_id = ids.get('imdb_id')
    tmdb_id = ids.get('tmdb_movie_id') if media_type == 'movie' and ids.get('tmdb_movie_id') else ids.get('tmdb_id')
    mal_id = ids.get('mal_id')
    simkl_id = ids.get('simkl_id')
    al_id = anilist_id or ids.get('anilist_id')

    if tvdb_id:
        unique_ids['tvdb'] = str(tvdb_id)
    if imdb_id:
        unique_ids['imdb'] = str(imdb_id)
    if tmdb_id:
        unique_ids['tmdb'] = str(tmdb_id)
    if al_id:
        unique_ids['anilist'] = str(al_id)
    if mal_id:
        unique_ids['mal_id'] = str(mal_id)
    if simkl_id:
        unique_ids['simkl_id'] = str(simkl_id)

    default_key = 'mal_id' if 'mal_id' in unique_ids else next(iter(unique_ids), 'anilist')
    return unique_ids, default_key


def resolve_ratings(anilist_data, ids, tmdb_data, simkl_data, settings):
    rating_source = settings.getSettingString('rating_source', 'AniList')
    enable_anilist = settings.getSettingBool('enable_anilist_rating', True)
    enable_mal = settings.getSettingBool('enable_mal_rating', True)
    enable_tmdb = settings.getSettingBool('enable_tmdb_rating', True)
    enable_simkl = settings.getSettingBool('enable_simkl_rating', True)

    anilist_score = float((anilist_data or {}).get('average_score') or 0) / 10.0
    mal_score = float((ids or {}).get('mal_score') or 0.0)
    tmdb_score = float((tmdb_data or {}).get('siteRating') or 0.0)
    tmdb_votes = int((tmdb_data or {}).get('votes') or 0)
    simkl_node = (simkl_data or {}).get('simkl') or {}
    simkl_score = float(simkl_node.get('rating') or 0.0)
    simkl_votes = int(simkl_node.get('votes') or 0)

    candidates = {
        'AniList': ('anilist', anilist_score, 0, enable_anilist),
        'MyAnimeList': ('mal', mal_score, 0, enable_mal),
        'TMDb': ('tmdb', tmdb_score, tmdb_votes, enable_tmdb),
        'Simkl': ('simkl', simkl_score, simkl_votes, enable_simkl),
    }

    default_type = None
    pref = candidates.get(rating_source)
    if pref and pref[1] > 0:
        default_type = pref[0]
    else:
        for _, (rtype, score, _, _) in candidates.items():
            if score > 0:
                default_type = rtype
                break

    ratings = {}
    for _, (rtype, score, votes, enabled) in candidates.items():
        if score > 0 and (enabled or rtype == default_type):
            ratings[rtype] = (score, votes)
    return ratings, default_type


def _apply_artwork(liz, vtag, poster, banner, fanart_data, settings):
    enable_posters = settings.getSettingBool('enable_posters', True)
    enable_banners = settings.getSettingBool('enable_banners', True)
    enable_fanart = settings.getSettingBool('enable_fanart', True)
    enable_fanart_tv = settings.getSettingBool('enable_fanart_tv', True)
    enable_clearlogos = settings.getSettingBool('enable_clearlogos', True)
    enable_clearart = settings.getSettingBool('enable_clearart', True)

    if poster and enable_posters:
        vtag.addAvailableArtwork(poster, 'poster')
    if banner:
        if enable_banners:
            vtag.addAvailableArtwork(banner, 'banner')
        if enable_fanart:
            vtag.setAvailableFanart([{'image': banner}])

    if enable_fanart_tv and fanart_data:
        if enable_clearlogos:
            for logo in fanart_data.get('clearlogo', []):
                vtag.addAvailableArtwork(logo, 'clearlogo')
        if enable_clearart:
            for cart in fanart_data.get('clearart', []):
                vtag.addAvailableArtwork(cart, 'clearart')
        if enable_fanart and fanart_data.get('fanart'):
            vtag.setAvailableFanart([{'image': img} for img in fanart_data['fanart']])
        if enable_posters:
            for thumb in fanart_data.get('thumb', []):
                vtag.addAvailableArtwork(thumb, 'thumb')


def set_show_info(liz, anilist_data, ids, tvdb_data, tmdb_data, simkl_data, fanart_data, anilist_id, settings):
    """Populate a TV show ListItem using pure Kodi 20+ InfoTagVideo setters."""
    title_language = settings.getSettingString('title_language', 'english')
    title = select_title(anilist_data.get('title'), title_language)
    orig_title = (anilist_data.get('title') or {}).get('native') or (anilist_data.get('title') or {}).get('romaji') or ''
    liz.setLabel(title)

    plot_source = settings.getSettingString('plot_source', 'AniList')
    plot = anilist_data.get('description', '')
    if plot_source == 'TMDb' and tmdb_data.get('overview'):
        plot = tmdb_data['overview']
    elif plot_source == 'TVDB' and tvdb_data.get('overview'):
        plot = tvdb_data['overview']

    date_source = settings.getSettingString('release_date_source', 'AniList')
    premiered = anilist_data.get('premiered', '')
    if date_source == 'TMDb' and tmdb_data.get('first_air_date'):
        premiered = tmdb_data['first_air_date']
    elif date_source == 'TVDB' and tvdb_data.get('firstAired'):
        premiered = tvdb_data['firstAired']

    vtag = liz.getVideoInfoTag()
    vtag.setMediaType('tvshow')
    vtag.setTitle(title)
    vtag.setTvShowTitle(title)
    if orig_title:
        vtag.setOriginalTitle(orig_title)
    vtag.setPlot(plot)
    vtag.setGenres(anilist_data.get('genres') or [])
    if anilist_data.get('studio'):
        vtag.setStudios([anilist_data['studio']])
    if anilist_data.get('year'):
        vtag.setYear(int(anilist_data['year']))
    if premiered:
        vtag.setPremiered(premiered)
    status = tmdb_data.get('status') or tvdb_data.get('status') or anilist_data.get('status') or ''
    if status:
        vtag.setTvShowStatus(status)

    unique_ids, default_key = build_unique_ids(ids, anilist_id=anilist_id, media_type='tvshow')
    vtag.setUniqueIDs(unique_ids, default_key)
    vtag.setEpisodeGuide(json.dumps(unique_ids))

    ratings, default_type = resolve_ratings(anilist_data, ids, tmdb_data, simkl_data, settings)
    for rtype, (score, votes) in ratings.items():
        vtag.setRating(score, votes, rtype, rtype == default_type)

    if settings.getSettingBool('fetch_cast', True) and anilist_data.get('characters'):
        vtag.setCast([xbmc.Actor(c['name'], c['role']) for c in anilist_data['characters']])

    if (
        settings.getSettingBool('fetch_trailers', True)
        and anilist_data.get('trailer_site') == 'youtube'
        and anilist_data.get('trailer_id')
    ):
        vtag.setTrailer(f"plugin://plugin.video.youtube/play/?video_id={anilist_data['trailer_id']}")

    _apply_artwork(liz, vtag, anilist_data.get('poster'), anilist_data.get('banner'), fanart_data, settings)


def set_movie_info(liz, anilist_data, ids, tmdb_data, simkl_data, fanart_data, anilist_id, settings):
    """Populate a Movie ListItem using pure Kodi 20+ InfoTagVideo setters."""
    title_language = settings.getSettingString('title_language', 'english')
    title = select_title(anilist_data.get('title'), title_language)
    orig_title = (anilist_data.get('title') or {}).get('native') or (anilist_data.get('title') or {}).get('romaji') or ''
    liz.setLabel(title)

    plot_source = settings.getSettingString('plot_source', 'AniList')
    plot = anilist_data.get('description', '')
    if plot_source == 'TMDb' and tmdb_data.get('overview'):
        plot = tmdb_data['overview']

    date_source = settings.getSettingString('release_date_source', 'AniList')
    premiered = anilist_data.get('premiered', '')
    if date_source == 'TMDb' and tmdb_data.get('first_air_date'):
        premiered = tmdb_data['first_air_date']

    vtag = liz.getVideoInfoTag()
    vtag.setMediaType('movie')
    vtag.setTitle(title)
    if orig_title:
        vtag.setOriginalTitle(orig_title)
    vtag.setPlot(plot)
    if tmdb_data.get('tagline'):
        vtag.setTagline(tmdb_data['tagline'])
    vtag.setGenres(anilist_data.get('genres') or [])
    if anilist_data.get('studio'):
        vtag.setStudios([anilist_data['studio']])
    runtime_min = tmdb_data.get('runtime') or anilist_data.get('duration') or 0
    if runtime_min:
        vtag.setDuration(int(runtime_min) * 60)
    if anilist_data.get('year'):
        vtag.setYear(int(anilist_data['year']))
    if premiered:
        vtag.setPremiered(premiered)

    unique_ids, default_key = build_unique_ids(ids, anilist_id=anilist_id, media_type='movie')
    vtag.setUniqueIDs(unique_ids, default_key)

    ratings, default_type = resolve_ratings(anilist_data, ids, tmdb_data, simkl_data, settings)
    for rtype, (score, votes) in ratings.items():
        vtag.setRating(score, votes, rtype, rtype == default_type)

    if settings.getSettingBool('fetch_cast', True) and anilist_data.get('characters'):
        vtag.setCast([xbmc.Actor(c['name'], c['role']) for c in anilist_data['characters']])

    if (
        settings.getSettingBool('fetch_trailers', True)
        and anilist_data.get('trailer_site') == 'youtube'
        and anilist_data.get('trailer_id')
    ):
        vtag.setTrailer(f"plugin://plugin.video.youtube/play/?video_id={anilist_data['trailer_id']}")

    _apply_artwork(liz, vtag, anilist_data.get('poster'), anilist_data.get('banner'), fanart_data, settings)


def set_episode_info(liz, ep_title, plot, aired, season, episode, image, rating, settings):
    """Populate an Episode ListItem using pure Kodi 20+ InfoTagVideo setters."""
    liz.setLabel(ep_title)
    vtag = liz.getVideoInfoTag()
    vtag.setMediaType('episode')
    vtag.setTitle(ep_title)
    vtag.setPlot(plot or '')
    vtag.setSeason(int(season))
    vtag.setEpisode(int(episode))
    if aired:
        vtag.setFirstAired(aired)
    if rating:
        vtag.setRating(float(rating), 0, 'default', True)
    if image and settings.getSettingBool('enable_episode_thumbs', True):
        vtag.addAvailableArtwork(image, 'thumb')
