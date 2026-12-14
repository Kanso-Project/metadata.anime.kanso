# -*- coding: utf-8 -*-
import json
import urllib.request

from ..utils import clean_html, logger

ANILIST_URL = 'https://graphql.anilist.co'


def _post_graphql(query_str, variables):
    req_data = json.dumps({'query': query_str, 'variables': variables}).encode('utf-8')
    req = urllib.request.Request(
        ANILIST_URL,
        data=req_data,
        headers={'Content-Type': 'application/json', 'User-Agent': 'Kanso-Metadata/2.0'},
    )
    with urllib.request.urlopen(req, timeout=10) as response:
        return json.loads(response.read().decode('utf-8'))


def search_anime(query, year=None, formats=None):
    """Search AniList for anime titles, optionally filtered by format_in and ranked by year."""
    if not query:
        return []

    query_str = '''
    query ($search: String, $formats: [MediaFormat]) {
      Page(page: 1, perPage: 15) {
        media(search: $search, type: ANIME, format_in: $formats) {
          id
          format
          startDate { year }
          title { romaji english native }
        }
      }
    }
    '''
    variables = {'search': query}
    if formats:
        variables['formats'] = list(formats)
    else:
        query_str = '''
        query ($search: String) {
          Page(page: 1, perPage: 15) {
            media(search: $search, type: ANIME) {
              id
              format
              startDate { year }
              title { romaji english native }
            }
          }
        }
        '''

    try:
        data = _post_graphql(query_str, variables)
        results = []
        for media in data.get('data', {}).get('Page', {}).get('media', []):
            start_year = (media.get('startDate') or {}).get('year')
            results.append({
                'id': media['id'],
                'title': media.get('title') or {},
                'format': media.get('format') or '',
                'year': start_year,
            })

        if year:
            try:
                target_year = int(year)
                results.sort(
                    key=lambda item: (
                        0 if item.get('year') == target_year else 1,
                        abs((item.get('year') or target_year) - target_year),
                    )
                )
            except (TypeError, ValueError):
                pass
        return results
    except Exception as exc:
        logger(f"AniList Search Error: {exc}", level="ERROR")
        return []


def get_anime_details(anilist_id):
    if not anilist_id:
        return {}

    query_str = '''
    query ($id: Int) {
      Media(id: $id, type: ANIME) {
        id
        format
        duration
        status
        title { romaji english native }
        description
        averageScore
        genres
        studios(isMain: true) {
          nodes { name }
        }
        coverImage {
          extraLarge
          large
          medium
        }
        bannerImage
        trailer { id site }
        characters(sort: ROLE, role: MAIN) {
          edges {
            role
            node {
              name { full }
            }
            voiceActors {
              languageV2
              name { full }
            }
          }
        }
        startDate {
          year
          month
          day
        }
      }
    }
    '''
    try:
        data = _post_graphql(query_str, {'id': int(anilist_id)})
        media = (data.get('data') or {}).get('Media') or {}
        if not media:
            return {}

        studios = (media.get('studios') or {}).get('nodes') or []
        studio_name = studios[0]['name'] if studios else ''

        start_date = media.get('startDate') or {}
        year = start_date.get('year') or ''
        month = start_date.get('month') or ''
        day = start_date.get('day') or ''
        premiered = ''
        if year and month and day:
            premiered = f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
        elif year:
            premiered = f"{int(year):04d}-01-01"

        cover_image = media.get('coverImage') or {}
        poster = cover_image.get('extraLarge') or cover_image.get('large') or cover_image.get('medium') or ''

        trailer = media.get('trailer') or {}
        trailer_id = trailer.get('id', '')
        trailer_site = trailer.get('site', '')

        characters = []
        for edge in (media.get('characters') or {}).get('edges') or []:
            char_name = ((edge.get('node') or {}).get('name') or {}).get('full')
            voice_actors = edge.get('voiceActors') or []
            added_va = False
            for va in voice_actors:
                lang = va.get('languageV2')
                actor_name = (va.get('name') or {}).get('full')
                if lang in ('English', 'Japanese') and actor_name:
                    characters.append({
                        'name': actor_name,
                        'role': f"{char_name} ({lang})" if char_name else lang,
                    })
                    added_va = True
            if char_name and not added_va:
                characters.append({
                    'name': char_name,
                    'role': edge.get('role', 'MAIN'),
                })

        return {
            'title': media.get('title') or {},
            'description': clean_html(media.get('description', '')),
            'genres': media.get('genres') or [],
            'studio': studio_name,
            'poster': poster,
            'banner': media.get('bannerImage') or '',
            'year': year,
            'premiered': premiered,
            'duration': media.get('duration') or 0,
            'status': media.get('status') or '',
            'format': media.get('format') or '',
            'trailer_id': trailer_id,
            'trailer_site': trailer_site,
            'characters': characters,
            'average_score': media.get('averageScore'),
        }
    except Exception as exc:
        logger(f"AniList Details Error: {exc}", level="ERROR")
        return {}
