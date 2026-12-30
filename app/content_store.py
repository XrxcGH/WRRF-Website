"""Content READ side: the blocks and lists every template receives.

    get_blocks() -> BlockMap   key -> string (defaults filled, database overrides applied)
    get_lists()  -> dict       key -> list of dicts (each item has every schema field, '' when missing)
    get_list(key), block(key), schema(key), invalidate()

Values are cached per database file and re-read when the content_blocks table changes (a cheap
COUNT/MAX(updated_at) stamp checked once per request), so edits from any process show at once.
The WRITE side (save, reset, collections) is app/cms_store.py; it calls invalidate() after writes.
"""
from __future__ import annotations

import json
import logging
import threading
from copy import deepcopy

from flask import current_app, g, has_app_context

from . import content
from . import db

log = logging.getLogger('wrrf.content')

_lock = threading.Lock()
_cache: dict[str, dict] = {}   # db path -> {'stamp':..., 'blocks':..., 'lists':...}


class BlockMap(dict):
    """A dict that answers '' for an unknown key instead of failing the page.

    In development an unknown key is logged once, so a template typo is easy to spot.
    """

    _warned: set = set()

    def __missing__(self, key):
        if key not in BlockMap._warned and not str(key).startswith('_'):
            BlockMap._warned.add(key)
            try:
                if has_app_context() and not current_app.config.get('WRRF_PRODUCTION'):
                    log.warning('template asked for unknown content block %r', key)
            except Exception:
                pass
        return ''


def _stamp() -> tuple:
    row = db.get('SELECT COUNT(*) AS n, MAX(updated_at) AS m, SUM(LENGTH(value)) AS s FROM content_blocks')
    return (row['n'], row['m'], row['s']) if row else (0, None, 0)


def _normalise_items(key: str, items) -> list[dict]:
    schema = content.SCHEMAS.get(key) or []
    names = [f['name'] for f in schema]
    out = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        clean = {}
        for name in names:
            v = item.get(name, '')
            clean[name] = '' if v is None else (v if isinstance(v, str) else str(v))
        for k, v in item.items():  # keep extra fields a newer schema may drop, as strings
            if k not in clean and isinstance(k, str):
                clean[k] = '' if v is None else (v if isinstance(v, str) else str(v))
        out.append(clean)
    return out


def _parse_list(key: str, raw: str | None) -> list[dict]:
    if raw is None:
        return _normalise_items(key, content.default_list(key))
    try:
        value = json.loads(raw) if raw.strip() else []
    except (ValueError, AttributeError):
        log.warning('content block %s holds invalid JSON; using the default list', key)
        return _normalise_items(key, content.default_list(key))
    if not isinstance(value, list):
        return _normalise_items(key, content.default_list(key))
    return _normalise_items(key, value)


def _build() -> dict:
    from .sanitize import render_markdown
    blocks = BlockMap(content.DEFAULTS)
    lists = {k: _parse_list(k, None) for k in content.LISTS}
    for r in db.all('SELECT key, value, type FROM content_blocks'):
        key, value = r['key'], r['value'] if r['value'] is not None else ''
        known = content.BY_KEY.get(key)
        if known is not None and known['type'] == 'list':
            lists[key] = _parse_list(key, value)
        elif known is None and r['type'] == 'list':
            continue
        elif r['type'] == 'markdown':  # Node-era type
            blocks[key] = render_markdown(value)
        else:
            blocks[key] = value
    return {'blocks': blocks, 'lists': lists}


def _current() -> dict:
    if has_app_context() and 'wrrf_content' in g:
        return g.wrrf_content
    path = current_app.config['DB_PATH']
    try:
        stamp = _stamp()
    except Exception:
        log.exception('could not read content_blocks; serving defaults')
        data = {'blocks': BlockMap(content.DEFAULTS),
                'lists': {k: _normalise_items(k, content.default_list(k)) for k in content.LISTS}}
        g.wrrf_content = data
        return data
    with _lock:
        entry = _cache.get(path)
        if entry is None or entry['stamp'] != stamp:
            entry = {'stamp': stamp, **_build()}
            _cache[path] = entry
    g.wrrf_content = entry
    return entry


def get_blocks() -> BlockMap:
    """All non-list blocks. Treat as read-only (it is shared between requests)."""
    return _current()['blocks']


def get_lists() -> dict[str, list[dict]]:
    """All list blocks. Treat as read-only; use get_list() for a copy you can change."""
    return _current()['lists']


def get_list(key: str) -> list[dict]:
    return deepcopy(get_lists().get(key, []))


def block(key: str, default: str = '') -> str:
    return get_blocks().get(key, default)


def schema(key: str) -> list[dict]:
    return content.SCHEMAS.get(key, [])


def invalidate() -> None:
    """Drop cached content (call after every write to content_blocks)."""
    with _lock:
        _cache.clear()
    if has_app_context():
        g.pop('wrrf_content', None)
