"""Quality gate: the editable-content registry (app/content/*.py) is complete and consistent.

Everything a visitor reads is a content block or list that staff can edit in Staff > Website content. This file
keeps that promise honest:

* the registry loads clean and no key collides (with another key, a Jinja attribute, or an image's alt text);
* every block has a staff-visible label and sits in a known page group;
* every toggle has an explicit on/off default, and every "Publish ..." toggle (a hidden-until-ready feature)
  defaults to off;
* every image block has an _alt text block, and every list block has a usable schema;
* templates (and routes) read only blocks and lists that are declared, with the right kind of access.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from app import cms_store, content

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = ROOT / 'app' / 'templates'
BLOCKS = content.CONTENT_BLOCKS
BY_KEY = content.BY_KEY


# ------------------------------------------------------------------------------------------ registry integrity
def test_registry_loads_without_problems():
    assert content.PROBLEMS == []
    assert len(BLOCKS) > 500


def test_every_content_module_loaded():
    import pkgutil
    expected = {m.name for m in pkgutil.iter_modules(content.__path__) if not m.name.startswith('_')}
    assert expected <= set(content.MODULES), expected - set(content.MODULES)


def test_keys_are_clean_and_unique():
    keys = [b['key'] for b in BLOCKS]
    assert len(keys) == len(set(keys))
    bad = [k for k in keys if not re.fullmatch(r'[a-z][a-z0-9_]*', k)]
    assert not bad, f'keys must be lower-case snake_case: {bad}'
    lowered = {}
    for k in keys:
        lowered.setdefault(k.lower(), []).append(k)
    assert not [v for v in lowered.values() if len(v) > 1]


def test_keys_do_not_shadow_jinja_dict_attributes():
    """`blocks.items` in a template means the dict method, not a block: a key like that would silently never show."""
    clash = [k for k in BY_KEY if hasattr(dict, k)]
    assert not clash, clash


# Alt text for the fixed, shipped logo files in the header and sub-brand bars. They are not image blocks (staff
# cannot swap the logos), so these `_alt` keys have no image parent by design.
LOGO_ALT_BLOCKS = {'layout_logo_alt', 'layout_subbrand_calgames_alt', 'layout_subbrand_conference_alt'}


def test_no_key_hides_behind_another_blocks_alt_text():
    """`<x>_alt` belongs to the image block <x>. A text or list block of that name with no image parent is a collision."""
    stray = [b['key'] for b in BLOCKS if b['key'].endswith('_alt') and b['key'][:-4] not in BY_KEY
             and b['key'] not in LOGO_ALT_BLOCKS]
    assert not stray, f'alt blocks without an image block: {stray}'
    wrong = [b['key'] for b in BLOCKS if b['key'].endswith('_alt') and b['key'][:-4] in BY_KEY
             and BY_KEY[b['key'][:-4]]['type'] != 'image']
    assert not wrong, f'_alt blocks whose parent is not an image: {wrong}'


# ---------------------------------------------------------------------------------- labels and page groups
def test_every_block_has_a_staff_visible_label():
    problems = []
    for b in BLOCKS:
        label = (b['label'] or '').strip()
        if not label or label == b['key'] or '_' in label:
            problems.append(f"{b['key']}: label {label!r}")
        elif not label[0].isalnum():
            problems.append(f"{b['key']}: label {label!r} should start with a letter or number")
        elif len(label) > 140:
            problems.append(f"{b['key']}: label is {len(label)} characters long")
    assert not problems, '\n'.join(problems)


def test_every_block_has_a_known_page_group():
    ranked = {g.lower() for g in cms_store.GROUP_ORDER}
    unknown = sorted({b['page'] for b in BLOCKS if b['page'].lower() not in ranked})
    assert not unknown, (f'page groups missing from cms_store.GROUP_ORDER (they would sort after everything else '
                         f'in the staff editor): {unknown}')
    assert all((b['page'] or '').strip() for b in BLOCKS)


def test_every_group_in_the_staff_tab_order_has_blocks_or_is_a_known_extra():
    """GROUP_ORDER may name a group that holds no blocks yet (Store, Merch aliases), but not a typo of a real one."""
    used = {b['page'].lower() for b in BLOCKS}
    unused = [g for g in cms_store.GROUP_ORDER if g.lower() not in used]
    assert len(unused) <= 2, f'GROUP_ORDER names groups with no blocks: {unused}'


def test_labels_are_not_duplicated_inside_one_group_without_a_reason():
    """Two blocks with the same label in the same group cannot be told apart by staff. A hint that differs is
    accepted as the reason."""
    seen: dict[tuple, dict] = {}
    clashes = []
    for b in BLOCKS:
        # Staff edit one page at a time (the first word of the key names the page: resources_, documents_ ...), so
        # the same label on two different pages of one group is not ambiguous.
        ident = (b['page'], b['key'].split('_')[0], b['label'].strip().lower())
        if ident in seen and (seen[ident].get('hint') or '') == (b.get('hint') or ''):
            clashes.append(f"{b['page']} / {b['label']}: {seen[ident]['key']} and {b['key']}")
        seen[ident] = b
    assert not clashes, '\n'.join(clashes)


# ---------------------------------------------------------------------------------------------------- toggles
def test_every_toggle_has_an_explicit_default():
    bad = [(b['key'], b['value']) for b in BLOCKS if b['type'] == 'toggle' and b['value'] not in ('on', 'off')]
    assert not bad, bad


def test_toggle_fields_inside_lists_have_an_on_off_or_blank_default():
    bad = []
    for b in BLOCKS:
        if b['type'] != 'list':
            continue
        toggles = [f['name'] for f in b['schema'] if f['type'] == 'toggle']
        for i, row in enumerate(b['value']):
            for name in toggles:
                if str(row.get(name, '')).lower() not in ('on', 'off', ''):
                    bad.append(f"{b['key']}[{i}].{name} = {row.get(name)!r}")
    assert not bad, bad


def test_publish_toggles_default_to_off():
    """A 'Publish ...' toggle switches a hidden-until-ready feature on. Shipping one on by default would publish
    content the Board has not approved. A toggle whose label starts with 'Publish' must therefore default to off."""
    publish = [b for b in BLOCKS if b['type'] == 'toggle' and b['label'].lower().startswith('publish')]
    wrong = [b['key'] for b in publish if b['value'] != 'off']
    assert not wrong, wrong


def test_safety_address_is_not_live_by_default():
    """safety@wrrf.org is a proposal for the Board. The toggle (when the safety pages exist) must default to off."""
    if 'safety_address_live' in BY_KEY:
        assert BY_KEY['safety_address_live']['type'] == 'toggle' and BY_KEY['safety_address_live']['value'] == 'off'
        assert BY_KEY.get('safety_email', {}).get('value', 'safety@wrrf.org') == 'safety@wrrf.org'
    if 'security_contact_email' in BY_KEY:
        assert BY_KEY['security_contact_email']['value'] == ''   # blank until a group exists


def test_every_feature_toggle_read_by_code_exists():
    """feature_on('x'), live('x') and gated('x') must name a declared toggle block."""
    pattern = re.compile(r"""(?:feature_on|previewing|live|gated)\(\s*['"]([a-z0-9_]+)['"]""")
    problems = []
    for path in [*TEMPLATE_DIR.rglob('*.html'), *(ROOT / 'app').rglob('*.py')]:
        if 'content' in path.parts and path.suffix == '.py':
            continue
        if path.name == 'features.py':   # its docstring shows example keys (donate_open) that are not real blocks
            continue
        for key in pattern.findall(path.read_text(encoding='utf-8')):
            if key not in BY_KEY:
                problems.append(f'{path.relative_to(ROOT).as_posix()}: {key} is not a block')
            elif BY_KEY[key]['type'] != 'toggle':
                problems.append(f'{path.relative_to(ROOT).as_posix()}: {key} is a {BY_KEY[key]["type"]}, not a toggle')
    assert not problems, '\n'.join(problems)


# ---------------------------------------------------------------------------------------- images and lists
def test_every_image_block_has_alt_text_block():
    problems = []
    for b in BLOCKS:
        if b['type'] != 'image':
            continue
        alt = BY_KEY.get(b['key'] + '_alt')
        if alt is None:
            problems.append(f"{b['key']}: no {b['key']}_alt block")
        elif alt['type'] != 'text':
            problems.append(f"{alt['key']} must be a text block, not {alt['type']}")
        elif alt['page'] != b['page']:
            problems.append(f"{alt['key']} sits in {alt['page']!r}, its image in {b['page']!r}")
    assert not problems, '\n'.join(problems)


def test_image_defaults_are_empty_or_point_at_a_shipped_file():
    """Empty means 'show the brand art'. A default path must be a real file, never a dead link."""
    bad = []
    for b in BLOCKS:
        if b['type'] == 'image' and b['value']:
            path = b['value']
            if path.startswith('/assets/'):
                if not (ROOT / 'public' / path.lstrip('/')).is_file():
                    bad.append(f"{b['key']}: {path}")
            elif not path.startswith('/media/'):
                bad.append(f"{b['key']}: {path}")
    assert not bad, bad


def test_every_list_block_has_a_usable_schema():
    problems = []
    for b in BLOCKS:
        if b['type'] != 'list':
            continue
        names = [f['name'] for f in b['schema']]
        if not names:
            problems.append(f"{b['key']}: no schema")
        if len(names) != len(set(names)):
            problems.append(f"{b['key']}: duplicate field names {names}")
        for f in b['schema']:
            label = (f.get('label') or '').strip()
            if not label or label == f['name'] or '_' in label:
                problems.append(f"{b['key']}.{f['name']}: label {label!r}")
        for i, row in enumerate(b['value']):
            extra = set(row) - set(names)
            if extra:
                problems.append(f"{b['key']}[{i}] has fields outside the schema: {sorted(extra)}")
        if any(f['type'] == 'image' for f in b['schema']):
            for f in b['schema']:
                if f['type'] == 'image' and f['name'] + '_alt' not in names and 'alt' not in names:
                    problems.append(f"{b['key']}.{f['name']}: an image field in a list needs an alt field")
    assert not problems, '\n'.join(problems)


# -------------------------------------------------------------------- templates and routes read declared keys
# `blocks.x`, `blocks['x']`, `blocks.get('x')`, `_lists.get('x')`, `lists.x` ...
EXACT = re.compile(r"""(?<![-/])\b(?P<kind>blocks|_blocks|lists|_lists)\s*(?:\.get\(\s*['"](?P<g>[a-z0-9_]+)['"]|"""
                   r"""\[\s*['"](?P<i>[a-z0-9_]+)['"]\s*\]|\.(?P<a>[a-z][a-z0-9_]*)\b(?!\s*\())""")
PREFIX = re.compile(r"""\b(?P<kind>blocks|lists)\s*\[\s*['"](?P<p>[a-z0-9_]+)['"]\s*~""")
SUFFIX = re.compile(r"""\b(?P<kind>blocks|lists)\s*\[\s*[a-z_][a-z0-9_.]*\s*~\s*['"](?P<s>_[a-z0-9_]+)['"]\s*\]""")
DICT_METHODS = set(dir(dict))


def _is_list_kind(kind: str) -> bool:
    return kind in ('lists', '_lists')


def _template_reads():
    for path in sorted(TEMPLATE_DIR.rglob('*.html')):
        text = re.sub(r'(?s)\{#.*?#\}', '', path.read_text(encoding='utf-8'))   # notes in {# ... #} read nothing
        rel = path.relative_to(TEMPLATE_DIR).as_posix()
        yield rel, text


def test_templates_read_only_declared_blocks_and_lists():
    problems = []
    for rel, text in _template_reads():
        for m in EXACT.finditer(text):
            key = m.group('g') or m.group('i') or m.group('a')
            if key in DICT_METHODS:      # blocks.get(...), lists.items(): the dict API, not a key
                continue
            is_list = _is_list_kind(m.group('kind'))
            b = BY_KEY.get(key)
            if b is None:
                problems.append(f'{rel}: {m.group("kind")}.{key} is not declared in app/content')
            elif is_list and b['type'] != 'list':
                problems.append(f'{rel}: lists.{key} but {key} is a {b["type"]} block')
            elif not is_list and b['type'] == 'list':
                problems.append(f'{rel}: blocks.{key} but {key} is a list (read it from lists)')
    assert not problems, '\n'.join(sorted(set(problems)))


def test_templates_with_computed_keys_have_a_declared_family():
    """blocks['home_' ~ x] and blocks[p ~ '_title'] cannot be resolved statically, but at least one declared key
    must match each prefix or suffix, or the whole family is a typo."""
    problems = []
    for rel, text in _template_reads():
        for m in PREFIX.finditer(text):
            if not any(k.startswith(m.group('p')) for k in BY_KEY):
                problems.append(f'{rel}: no declared key starts with {m.group("p")!r}')
        for m in SUFFIX.finditer(text):
            if not any(k.endswith(m.group('s')) for k in BY_KEY):
                problems.append(f'{rel}: no declared key ends with {m.group("s")!r}')
    assert not problems, '\n'.join(problems)


PY_READ = re.compile(r"""(?:get_blocks\(\)|\bblocks|\bget_block)\s*(?:\.get\(|\(|\[)\s*['"]([a-z][a-z0-9_]+)['"]""")
PY_LIST = re.compile(r"""(?:get_lists\(\)|\blists)\s*(?:\.get\(|\[)\s*['"]([a-z][a-z0-9_]+)['"]""")


# Read by app/views.py with a built-in fallback, but not yet editable: the share-image blocks (item #8, staff
# side) have not been added to app/content. Delete an entry as soon as its block is declared; the test below
# fails when an entry goes stale, so this list cannot outlive the gap it records.
PENDING_BLOCKS: set[str] = set()   # og_* share images: declared in app/content/og.py (cms)


def test_pending_block_list_is_current():
    stale = sorted(k for k in PENDING_BLOCKS if k in BY_KEY)
    assert not stale, f'declared now: remove from PENDING_BLOCKS: {stale}'


def test_python_reads_only_declared_blocks_and_lists():
    problems = []
    for path in sorted((ROOT / 'app').rglob('*.py')):
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith('app/content/') or rel.startswith('app/migrations/') or rel == 'app/seed.py':
            continue
        text = path.read_text(encoding='utf-8')
        for key in PY_READ.findall(text):
            if key not in BY_KEY:
                if key not in PENDING_BLOCKS:
                    problems.append(f'{rel}: block {key!r} is not declared')
            elif BY_KEY[key]['type'] == 'list':
                problems.append(f'{rel}: {key!r} is a list but is read as a block')
        for key in PY_LIST.findall(text):
            if key not in BY_KEY:
                problems.append(f'{rel}: list {key!r} is not declared')
            elif BY_KEY[key]['type'] != 'list':
                problems.append(f'{rel}: {key!r} is a {BY_KEY[key]["type"]} block but is read as a list')
    assert not problems, '\n'.join(sorted(set(problems)))


def test_every_page_template_meta_keys_exist():
    """render_page(title_key=...) fills the title and description from meta_<slug>_title / _description."""
    problems = []
    # Staff pages, the style guide and custom pages (titled by their own record) pass a fallback title instead.
    skip = ('admin', 'auth', 'custom_pages')
    for path in sorted((ROOT / 'app' / 'routes').glob('*.py')):
        if path.stem.startswith(skip):
            continue
        for slug in re.findall(r"""title_key\s*=\s*['"]([a-z0-9_]+)['"](?![^)]*noindex)""",
                               path.read_text(encoding='utf-8')):
            for suffix in ('title', 'description'):
                if f'meta_{slug}_{suffix}' not in BY_KEY:
                    problems.append(f'{path.name}: meta_{slug}_{suffix} is not declared')
    assert not problems, '\n'.join(problems)


@pytest.mark.parametrize('suffix', ['title', 'description'])
def test_every_public_page_has_editable_meta_text(suffix):
    from app.routes.resources import PUBLIC_PATHS
    from app.search import URL_SLUGS
    missing = []
    for url in PUBLIC_PATHS:
        slug = URL_SLUGS.get(url, url.strip('/').replace('/', '_'))
        if f'meta_{slug}_{suffix}' not in BY_KEY:
            missing.append(f'meta_{slug}_{suffix}')
    assert not missing, missing
