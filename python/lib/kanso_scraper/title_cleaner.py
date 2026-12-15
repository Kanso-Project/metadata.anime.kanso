# -*- coding: utf-8 -*-
import difflib
import re
import unicodedata

# Structural subfolder names that Kodi may pass to find when scanning nested trees
IGNORED_STRUCTURAL_RE = re.compile(
    r'^(?:season\s*\d+|s\d{1,2}|part\s*\d+|cour\s*\d+|ovas?|onas?|specials?|extras?|movies?|films?|featurettes?|nced|ncop)$',
    re.IGNORECASE,
)

# TV / episode / season indicators (used to reject TV items from Movie find and strip from TV queries)
TV_MARKER_RE = re.compile(
    r'(?:'
    r'\bs\d{1,2}e\d{1,3}\b'
    r'|\bs\d{1,2}p\d{1,2}\b'
    r'|\bs\d{1,2}\s*\+\s*sp\b'
    r'|\bs\d{1,2}\b'
    r'|\bseason\s*\d+(?:\s*[-–]\s*\d+)?\b'
    r'|\bseasons\s*\d+\s*[-–]\s*\d+\b'
    r'|\b(?:ep|episode)\s*\d+\b'
    r'|\b(?:e|ep)\d{2,3}\b'
    r'|\bpart\s*\d+\b'
    r'|\bovas?\b'
    r'|\bonas?\b'
    r'|\bextras?\b'
    r')',
    re.IGNORECASE,
)

MOVIE_MARKER_RE = re.compile(
    r'(?:\bthe\s+movie\b|\bmovie\s*\d*\b|\bgekijouban\b)',
    re.IGNORECASE,
)

# Bracketed CRC32 hashes / release tags like [3B59B610], [BD 1080p], (Dual Audio)
BRACKET_TAG_RE = re.compile(r'\[[^\]]*\]')
YEAR_PAREN_RE = re.compile(r'[\(\[]((?:19|20)\d{2})[\)\]]')
TRAILING_YEAR_RE = re.compile(r'(?:^|\s)((?:19|20)\d{2})\s*$')

# Scene / codec / source / audio / release group tokens
SCENE_NOISE_RE = re.compile(
    r'(?:'
    r'\b(?:2160p|1080p|720p|480p|4k|uhd|fhd|hd)\b'
    r'|\b(?:bdrip|webrip|web-dl|webdl|bluray|blu-ray|dvdrip|hdtv|remux)\b'
    r'|\b(?:dual[\s._-]?audio|multi[\s._-]?audio|jpn|eng|subbed|dubbed)\b'
    r'|\b(?:10[\s._-]?bits?|8[\s._-]?bits?|hi10p?)\b'
    r'|\b(?:ddp?|dd\+|aac|flac|opus|ac3|dts(?:-hd)?|truehd|atmos)\b'
    r'|\b(?:x264|x265|h\.?264|h\.?265|hevc|avc|av1|vp9)\b'
    r'|\b(?:v2|v3|v4|repack|proper|uncensored|complete)\b'
    r')',
    re.IGNORECASE,
)
RELEASE_GROUP_SUFFIX_RE = re.compile(r'(?:^|\s)-[A-Za-z0-9_]{2,16}$')
TV_STRIP_FOR_QUERY_RE = re.compile(
    r'(?:'
    r'\bs\d{1,2}e\d{1,3}\b.*$'
    r'|\bs\d{1,2}p\d{1,2}\b.*$'
    r'|\bs\d{1,2}\s*\+\s*sp\b.*$'
    r'|\bs\d{1,2}\b.*$'
    r'|\(?\bseasons?\s*\d+(?:\s*[-–]\s*\d+)?(?:\s*\+\s*extras?)?\)?.*$'
    r'|\b(?:ep|episode)\s*\d+\b.*$'
    r')',
    re.IGNORECASE,
)


def detect_media_hints(raw_title):
    """Classify structural folders and TV/Movie markers from a Kodi scraper title."""
    text = (raw_title or '').strip()
    if not text:
        return {'is_ignored': True, 'has_tv_markers': False, 'has_movie_markers': False}

    normalized = re.sub(r'[._]+', ' ', text).strip()
    if IGNORED_STRUCTURAL_RE.match(normalized):
        return {'is_ignored': True, 'has_tv_markers': True, 'has_movie_markers': False}

    # Patterns like "Black Clover S1" or "Black Clover Extras" passed from nested folders
    if re.search(r'\b(?:extras?|specials?)\s*$', normalized, re.IGNORECASE):
        return {'is_ignored': True, 'has_tv_markers': True, 'has_movie_markers': False}

    has_tv = bool(TV_MARKER_RE.search(normalized))
    has_movie = bool(MOVIE_MARKER_RE.search(normalized))
    return {
        'is_ignored': False,
        'has_tv_markers': has_tv,
        'has_movie_markers': has_movie,
    }


def clean_search_title(raw_title, year=None):
    """Normalize dotted/underscored/scene-tagged anime titles and extract year."""
    text = (raw_title or '').strip()
    if not text:
        return '', year

    detected_year = year
    if not detected_year:
        ym = YEAR_PAREN_RE.search(text)
        if ym:
            detected_year = ym.group(1)

    # Remove bracketed hashes/tags and parenthesized years
    text = BRACKET_TAG_RE.sub(' ', text)
    text = YEAR_PAREN_RE.sub(' ', text)

    # Replace dots and underscores with spaces (preserving common "S01+SP" spacing)
    text = text.replace('_', ' ').replace('.', ' ')

    # Strip release group suffix like "-EMBER" before removing codec tokens
    text = RELEASE_GROUP_SUFFIX_RE.sub('', text)

    # Strip TV season/episode/release suffixes from the search query
    text = TV_STRIP_FOR_QUERY_RE.sub('', text)
    text = SCENE_NOISE_RE.sub(' ', text)

    # Collapse whitespace and trailing punctuation/hyphens
    text = re.sub(r'\s+', ' ', text).strip(' -–—_')

    if not detected_year:
        tym = TRAILING_YEAR_RE.search(text)
        if tym:
            detected_year = tym.group(1)
            text = TRAILING_YEAR_RE.sub('', text).strip(' -–—_')

    return text, detected_year


def _normalize_for_compare(text):
    text = unicodedata.normalize('NFKD', str(text or ''))
    text = ''.join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower()
    text = re.sub(r'\bthe\s+movie\b', ' ', text)
    text = re.sub(r'[^a-z0-9]+', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()


def title_similarity(query, candidate_titles):
    """Compute best normalized similarity [0.0, 1.0] across candidate title variants."""
    q_norm = _normalize_for_compare(query)
    if not q_norm:
        return 0.0

    best = 0.0
    q_tokens = set(q_norm.split())
    for cand in candidate_titles:
        c_norm = _normalize_for_compare(cand)
        if not c_norm:
            continue
        if q_norm == c_norm:
            return 1.0
        seq = difflib.SequenceMatcher(None, q_norm, c_norm).ratio()
        c_tokens = set(c_norm.split())
        jaccard = len(q_tokens & c_tokens) / max(1, len(q_tokens | c_tokens))
        score = max(seq, jaccard)
        if score > best:
            best = score
    return best
