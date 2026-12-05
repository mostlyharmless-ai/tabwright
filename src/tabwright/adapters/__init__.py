"""Browser adapters. ``get(name)`` returns the adapter module for a browser name."""

from __future__ import annotations

from tabwright.adapters import chromium

BROWSERS = {name: chromium for name in chromium.BROWSERS}


def get(name: str):
    try:
        return BROWSERS[name]
    except KeyError:
        raise SystemExit(f"unknown browser {name!r}; known: {', '.join(sorted(BROWSERS))}") from None
