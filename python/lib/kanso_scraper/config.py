# -*- coding: utf-8 -*-
import json

try:
    import xbmcaddon
except ImportError:
    xbmcaddon = None

from .utils import ADDON_ID, logger


class AddonSettings:
    """Wrapper around xbmcaddon.Addon with safe fallbacks for non-Kodi tests."""

    def __init__(self, addon_id=ADDON_ID):
        self._addon = None
        if xbmcaddon is not None:
            try:
                self._addon = xbmcaddon.Addon(addon_id)
            except Exception as exc:
                logger(f"Unable to load addon settings: {exc}", level='WARNING')

    def getSettingBool(self, key, default=False):
        if self._addon is None:
            return default
        try:
            raw = self._addon.getSetting(key)
            if raw == '':
                return default
            return self._addon.getSettingBool(key)
        except Exception:
            return default

    def getSettingInt(self, key, default=0):
        if self._addon is None:
            return default
        try:
            raw = self._addon.getSetting(key)
            if raw == '':
                return default
            return self._addon.getSettingInt(key)
        except Exception:
            return default

    def getSettingNumber(self, key, default=0.0):
        if self._addon is None:
            return default
        try:
            raw = self._addon.getSetting(key)
            if raw == '':
                return default
            return self._addon.getSettingNumber(key)
        except Exception:
            return default

    def getSettingString(self, key, default=''):
        if self._addon is None:
            return default
        try:
            val = self._addon.getSettingString(key)
            return val if val != '' else default
        except Exception:
            try:
                val = self._addon.getSetting(key)
                return val if val != '' else default
            except Exception:
                return default


class PathSpecificSettings:
    """Wraps Kodi pathSettings JSON dictionary with the same API as AddonSettings."""

    def __init__(self, settings_dict, fallback=None):
        self.data = settings_dict if isinstance(settings_dict, dict) else {}
        self.fallback = fallback or AddonSettings()

    def getSettingBool(self, key, default=False):
        if key in self.data:
            val = self.data[key]
            if isinstance(val, bool):
                return val
            if isinstance(val, str):
                return val.strip().lower() in ('true', '1', 'yes')
            return bool(val)
        return self.fallback.getSettingBool(key, default)

    def getSettingInt(self, key, default=0):
        if key in self.data:
            try:
                return int(self.data[key])
            except (TypeError, ValueError):
                return default
        return self.fallback.getSettingInt(key, default)

    def getSettingNumber(self, key, default=0.0):
        if key in self.data:
            try:
                return float(self.data[key])
            except (TypeError, ValueError):
                return default
        return self.fallback.getSettingNumber(key, default)

    def getSettingString(self, key, default=''):
        if key in self.data and self.data[key] is not None:
            return str(self.data[key])
        return self.fallback.getSettingString(key, default)

    def getStringList(self, key):
        val = self.data.get(key)
        return [str(x) for x in val] if isinstance(val, list) else []


def get_settings(params=None):
    """Return PathSpecificSettings when pathSettings is passed, else AddonSettings."""
    fallback = AddonSettings()
    if params and 'pathSettings' in params:
        raw = params['pathSettings']
        if isinstance(raw, dict):
            return PathSpecificSettings(raw, fallback=fallback)
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return PathSpecificSettings(parsed, fallback=fallback)
        except Exception as exc:
            logger(f"Failed to parse pathSettings JSON: {exc}", level='WARNING')
    return fallback
