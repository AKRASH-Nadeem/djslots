"""ASGI config for isp_crm project."""

from __future__ import annotations

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "isp_crm.settings")

application = get_asgi_application()
