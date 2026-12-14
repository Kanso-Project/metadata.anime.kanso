# -*- coding: utf-8 -*-
import sys
import traceback
from contextlib import contextmanager
from .utils import logger


@contextmanager
def debug_exception():
    """Log unhandled scraper exceptions cleanly before re-raising."""
    try:
        yield
    except Exception:
        exc_type, exc_value, exc_traceback = sys.exc_info()
        logger("--- UNHANDLED SCRAPER EXCEPTION TRACE ---", level="ERROR")
        logger(f"Fault Context: {exc_type.__name__} - {exc_value}", level="ERROR")
        for line in traceback.format_exception(exc_type, exc_value, exc_traceback):
            logger(line.rstrip('\n'), level="ERROR")
        logger("---------------------------------------", level="ERROR")
        raise
