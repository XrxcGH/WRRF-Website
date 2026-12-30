"""Editable website content: aggregates every module in app/content/*.py.

A content module exports:

    BLOCKS = [
        ('key', 'Page group', 'Label shown to staff', 'type', 'default value'),          # compact tuple
        ('key', 'Page group', 'Label', 'type', 'default', 'hint for staff'),              # optional 6th item
        {'key': ..., 'page': ..., 'label': ..., 'type': ..., 'value': ...,                # full form
         'hint': ..., 'sort': ..., 'schema': [{'name', 'label', 'type'}, ...]},
    ]
    SUPERSEDED = {'key': ['older default', ...]}   # optional: old defaults that move to the current one

Types: text, textarea, html, url, image, list, toggle (see build-contract.md). A list block's value is
a Python list of dicts and its `schema` names the fields. Modules load in filename order; a key
defined twice is a bug (the first definition wins and the duplicate is reported by `PROBLEMS`), except
that a page module may redefine a key from core.py, which holds fallbacks: the page module's version wins.
"""
from __future__ import annotations

import importlib
import json
import logging
import pkgutil
from copy import deepcopy

log = logging.getLogger('wrrf.content')

TYPES = ('text', 'textarea', 'html', 'url', 'image', 'list', 'toggle')
FIELD_TYPES = ('text', 'textarea', 'html', 'url', 'image', 'toggle')

CONTENT_BLOCKS: list[dict] = []   # every block, normalised: key, page, label, type, value, hint, sort, schema
BY_KEY: dict[str, dict] = {}
DEFAULTS: dict[str, str] = {}     # non-list key -> default string
LISTS: dict[str, list] = {}       # list key -> default list of dicts
SCHEMAS: dict[str, list] = {}     # list key -> schema
SUPERSEDED: dict[str, list] = {}
PROBLEMS: list[str] = []          # load-time problems (duplicate keys, bad types); tests assert it is empty
MODULES: list[str] = []


def _normalise(row, module: str) -> dict | None:
    if isinstance(row, (tuple, list)):
        if len(row) < 5:
            PROBLEMS.append(f'{module}: block row too short: {row!r}')
            return None
        b = {'key': row[0], 'page': row[1], 'label': row[2], 'type': row[3], 'value': row[4]}
        if len(row) > 5:
            b['hint'] = row[5]
    elif isinstance(row, dict):
        b = dict(row)
    else:
        PROBLEMS.append(f'{module}: block is not a tuple or dict: {row!r}')
        return None
    key = b.get('key')
    if not isinstance(key, str) or not key or not key.replace('_', '').isalnum():
        PROBLEMS.append(f'{module}: bad key {key!r}')
        return None
    b['type'] = b.get('type') or 'text'
    if b['type'] not in TYPES:
        PROBLEMS.append(f'{module}: {key} has unknown type {b["type"]!r}')
        b['type'] = 'text'
    b['page'] = b.get('page') or 'Global'
    b['label'] = b.get('label') or key
    b['hint'] = b.get('hint') or None
    b['module'] = module
    if b['type'] == 'list':
        value = b.get('value')
        if isinstance(value, str):
            try:
                value = json.loads(value or '[]')
            except ValueError:
                PROBLEMS.append(f'{module}: {key} list value is not JSON')
                value = []
        if not isinstance(value, list):
            value = []
        b['value'] = [dict(item) for item in value if isinstance(item, dict)]
        schema = b.get('schema') or []
        if not schema and b['value']:
            schema = [{'name': n, 'label': n.replace('_', ' ').capitalize(), 'type': 'text'} for n in b['value'][0]]
        clean = []
        for f in schema:
            if not isinstance(f, dict) or not f.get('name'):
                PROBLEMS.append(f'{module}: {key} has a schema field without a name')
                continue
            ftype = f.get('type') or 'text'
            if ftype not in FIELD_TYPES:
                PROBLEMS.append(f'{module}: {key}.{f["name"]} has unknown field type {ftype!r}')
                ftype = 'text'
            clean.append({**f, 'type': ftype, 'label': f.get('label') or f['name']})
        b['schema'] = clean
        html_fields = [f['name'] for f in clean if f['type'] == 'html']
        for item in b['value']:
            for name in html_fields:
                if isinstance(item.get(name), str):
                    item[name] = normalise_html(item[name])
    else:
        value = b.get('value')
        b['value'] = '' if value is None else str(value)
        if b['type'] == 'html':
            b['value'] = normalise_html(b['value'])
        b['schema'] = None
    return b


def normalise_html(value: str) -> str:
    """An html default in exactly the form a staff save stores (sanitised: '&reg;' becomes '®', links get
    rel). Without this, saving an untouched form 'changed' every html block whose default had an entity,
    marking it staff-edited so it stopped following later default updates."""
    from ..sanitize import clean_html, no_dashes
    return no_dashes(clean_html(value).strip(), html=True)   # the same steps cms_store.validate_field applies


def _load() -> None:
    order = 0
    names = sorted(m.name for m in pkgutil.iter_modules(__path__) if not m.name.startswith('_'))
    # core first so legacy keys keep their historic sort position, then everything else alphabetically
    names.sort(key=lambda n: (n != 'core', n))
    for name in names:
        try:
            mod = importlib.import_module(f'{__name__}.{name}')
        except Exception as exc:  # a broken page module must not take the whole site down
            PROBLEMS.append(f'{name}: failed to import ({exc!r})')
            log.exception('content module %s failed to import', name)
            continue
        MODULES.append(name)
        for row in getattr(mod, 'BLOCKS', None) or []:
            b = _normalise(row, name)
            if b is None:
                continue
            if b['key'] in BY_KEY:
                first = BY_KEY[b['key']]
                if first['module'] == 'core' and name != 'core':
                    # core.py holds fallbacks (meta titles, errors, legacy keys); a page module may redefine one.
                    b['sort'] = first['sort'] if b.get('sort') is None else b['sort']
                    CONTENT_BLOCKS[CONTENT_BLOCKS.index(first)] = b
                    BY_KEY[b['key']] = b
                    continue
                PROBLEMS.append(f'{name}: duplicate key {b["key"]} (first defined in {first["module"]})')
                continue
            if b.get('sort') is None:
                b['sort'] = order
            order += 1
            CONTENT_BLOCKS.append(b)
            BY_KEY[b['key']] = b
        for k, olds in (getattr(mod, 'SUPERSEDED', None) or {}).items():
            vals = olds if isinstance(olds, (list, tuple)) else [olds]
            SUPERSEDED.setdefault(k, []).extend(v if isinstance(v, str) else json.dumps(v) for v in vals)
    for k, olds in SUPERSEDED.items():  # an old html default may be stored as typed or as a save stored it
        if k in BY_KEY and BY_KEY[k]['type'] == 'html':
            olds.extend(n for n in (normalise_html(v) for v in list(olds)) if n not in olds)
    for b in CONTENT_BLOCKS:
        if b['type'] == 'list':
            LISTS[b['key']] = b['value']
            SCHEMAS[b['key']] = b['schema']
        else:
            DEFAULTS[b['key']] = b['value']
    for k in list(SUPERSEDED):
        if k not in BY_KEY:
            PROBLEMS.append(f'SUPERSEDED names {k}, which no module defines')
    for p in PROBLEMS:
        log.warning('content: %s', p)


def stored_default(key: str) -> str:
    """The default as it is stored in content_blocks.value (lists as JSON)."""
    b = BY_KEY[key]
    if b['type'] == 'list':
        return json.dumps(b['value'], ensure_ascii=False)
    return b['value']


def default_list(key: str) -> list[dict]:
    return deepcopy(LISTS.get(key, []))


def pages() -> list[str]:
    """Staff UI groups in first-seen order."""
    seen: list[str] = []
    for b in CONTENT_BLOCKS:
        if b['page'] not in seen:
            seen.append(b['page'])
    return seen


_load()
