"""Browser adapters. ``get(name)`` returns the adapter module for a browser name.

Every adapter exposes ``read(path, browser)``, ``read_profile(browser, profile, data_dir)``,
``write_file(session, path)``, ``apply(session, browser, profile, data_dir) -> Path`` (offline
write; browser stopped),
``pids``, ``stop`` and ``start``.
"""

from __future__ import annotations

from tabwright.adapters import chromium, firefox

BROWSERS = {name: chromium for name in chromium.BROWSERS} | {name: firefox for name in firefox.BROWSERS}


def get(name: str):
    try:
        return BROWSERS[name]
    except KeyError:
        raise SystemExit(f"unknown browser {name!r}; known: {', '.join(sorted(BROWSERS))}") from None
