"""Managed-policy files: the durable, offline way to force or block extensions.

Both families read policy from root-owned paths, so tabwright prints the JSON and the
path instead of writing it. Chromium: ``ExtensionInstallForcelist`` / ``Blocklist``;
Firefox: ``ExtensionSettings`` in ``policies.json``.
"""

from __future__ import annotations

from tabwright.adapters import firefox

CHROMIUM_POLICY_DIRS = {
    "brave": "/etc/brave/policies/managed",
    "chrome": "/etc/opt/chrome/policies/managed",
    "chromium": "/etc/chromium/policies/managed",
    "edge": "/etc/opt/edge/policies/managed",
    "vivaldi": "/etc/vivaldi/policies/managed",
}
CHROME_UPDATE_URL = "https://clients2.google.com/service/update2/crx"
AMO_URL = "https://addons.mozilla.org/firefox/downloads/latest/{id}/latest.xpi"


def build(browser: str, force: list[str], block: list[str]) -> tuple[dict, str]:
    """Return (policy JSON, install path) for ``browser``."""
    if browser in firefox.BROWSERS:
        settings = {
            i: {"installation_mode": "force_installed", "install_url": AMO_URL.format(id=i)} for i in force
        }
        settings |= {i: {"installation_mode": "blocked"} for i in block}
        return {"policies": {"ExtensionSettings": settings}}, "/etc/firefox/policies/policies.json"
    pol = {}
    if force:
        pol["ExtensionInstallForcelist"] = [f"{i};{CHROME_UPDATE_URL}" for i in force]
    if block:
        pol["ExtensionInstallBlocklist"] = block
    return pol, f"{CHROMIUM_POLICY_DIRS[browser]}/tabwright.json"
