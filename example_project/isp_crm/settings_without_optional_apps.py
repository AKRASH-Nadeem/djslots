"""Example deployment settings with optional extension apps removed."""

from isp_crm.settings import *  # noqa: F403

INSTALLED_APPS = [
    app
    for app in INSTALLED_APPS  # noqa: F405
    if app not in {"tickets", "monitoring"}
]
