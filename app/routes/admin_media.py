"""Registers the /media/<name> route (defined in app/media.py) through the route auto-loader."""
from __future__ import annotations

from ..media import bp  # noqa: F401  (create_app registers every app/routes/*.py that has `bp`)
