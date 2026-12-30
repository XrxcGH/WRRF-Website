"""Registry of the hidden-until-ready features, for the staff "Not published yet" panels.

Every feature that is built ahead of real content or a Board decision is switched by one `toggle` block that
defaults to 'off' (app/features.py explains the mechanism). This module lists them in one place so the staff
dashboard can show each one with its status, a preview link and a link to its switch, and so Staff > Website
content can flag every page group that still holds a switch that is off.

To register a feature, add a row to FEATURES: the exact toggle key, a short name staff recognise, the page to
preview it on (or None when there is nothing to look at, such as an email), and the content group where its
switch lives (used only until the block exists; after that the block's own group wins). A row whose block is not
declared yet shows as "Not built yet" with no links. Toggle blocks whose label starts with "Publish" count as
hidden features too, so a new one is flagged in Website content even before it is listed here.
"""
from __future__ import annotations

FEATURES: list[dict] = [
    {'key': 'emails_live', 'label': 'WRRF email addresses', 'preview_url': '/contact', 'group': 'Global',
     'note': 'Off: every address shows as plain text and email buttons open the contact form.'},
    {'key': 'safety_address_live', 'label': 'Dedicated safety address', 'preview_url': '/safety', 'group': 'Global',
     'note': 'Off: the primary contact address is used instead, or the contact form while WRRF addresses are not live.'},
    {'key': 'safety_policy_adopted', 'label': 'Youth Protection Policy marked adopted', 'preview_url': '/safety',
     'group': 'About', 'note': 'Off: the safety page calls it a summary of a draft policy.'},
    {'key': 'safety_show_standards', 'label': 'Safety standards strip', 'preview_url': '/safety', 'group': 'About'},
    {'key': 'donate_open', 'label': 'Donate page', 'preview_url': '/donate', 'group': 'Donate'},
    {'key': 'financials_open', 'label': 'Public Records page (financials and filings)', 'preview_url': '/records',
     'group': 'About'},
    {'key': 'presskit_open', 'label': 'Media kit on the press card', 'preview_url': '/contact#press',
     'group': 'Contact'},
    {'key': 'flyer_open', 'label': 'Printable volunteer flyer and sponsor one-pager', 'preview_url': '/volunteer/flyer',
     'group': 'Volunteer'},
    {'key': 'faq_show', 'label': 'Questions bands (shared FAQ)', 'preview_url': '/volunteer#faq', 'group': 'Global'},
    # (No 'awards_show': CalGames awards are live, read from the archive data in app/data/history.py, with no switch.)
    {'key': 'contact_confirm_email', 'label': 'Confirmation email after the Contact and Volunteer forms',
     'preview_url': None, 'group': 'Contact'},
    {'key': 'maillists_api_enabled', 'label': 'Automatic mailing-list sign-up (Google Groups)', 'preview_url': '/lists/join',
     'group': 'Global'},
    # Further switches built by the trust, sponsor, resources and CalGames packages (also "Publish ..." toggles).
    {'key': 'accessibility_policy_adopted', 'label': 'Non-Discrimination Policy marked adopted',
     'preview_url': '/accessibility', 'group': 'Privacy'},
    {'key': 'donate_registry_confirmed', 'label': 'Donate page: registry status confirmed', 'preview_url': '/donate',
     'group': 'Contact'},
    {'key': 'sponsor_levels_show', 'label': 'Sponsor levels table (proposed levels)', 'preview_url': '/contact/sponsor',
     'group': 'Contact'},
    {'key': 'sponsor_costs_show', 'label': 'Gift cost tiles', 'preview_url': '/contact/sponsor', 'group': 'Contact'},
    {'key': 'sponsor_commitments_show', 'label': 'Sponsor commitments (draft Prospectus)',
     'preview_url': '/contact/sponsor#promise', 'group': 'Contact',
     'note': 'Off until the Board adopts the Sponsorship Prospectus: no public promise of an impact report or limits.'},
    {'key': 'sponsor_why_show', 'label': 'Why robotics line', 'preview_url': '/contact/sponsor', 'group': 'Contact'},
    {'key': 'grants_show', 'label': 'Team grants proposal', 'preview_url': '/resources', 'group': 'Resources'},
    {'key': 'calgames_host_show', 'label': 'Host CalGames at your school band', 'preview_url': '/calgames',
     'group': 'CalGames'},
]
KEYS = tuple(f['key'] for f in FEATURES)


def _blocks() -> dict:
    try:
        from .content_store import get_blocks
        return get_blocks()
    except Exception:
        return {}


def _route_exists(url: str | None) -> bool:
    """True when the path part of `url` answers GET on this site (gated pages count: staff can preview them)."""
    if not url:
        return False
    path = url.split('#', 1)[0].split('?', 1)[0] or '/'
    try:
        from flask import current_app
        current_app.url_map.bind('localhost').match(path, method='GET')
        return True
    except Exception:
        return False


def _toggle_url(key: str, group: str) -> str:
    """Staff > Website content opened on the group (and the tab, for groups split by page) that holds the switch."""
    from .cms_store import slugify
    sub = ''
    try:
        from .routes.admin_content import SUBPAGES, subpage_of
        tabs = SUBPAGES.get(group) or []
        name = subpage_of(group, key)
        if tabs and name and name != tabs[0][0]:
            sub = f'&sub={slugify(name)}'
    except Exception:
        pass
    return f'/staff/content?group={slugify(group)}{sub}#block-{key}'


def hidden_keys() -> list[str]:
    """Registered keys first, then any other toggle block labelled "Publish ..." (declared or not)."""
    from . import content
    keys = list(KEYS)
    for b in content.CONTENT_BLOCKS:
        if b['type'] == 'toggle' and b['key'] not in keys and str(b.get('label') or '').lower().startswith('publish'):
            keys.append(b['key'])
    return keys


def status(key: str, blocks: dict | None = None) -> dict:
    """One feature: key, label, note, declared, on, group, block_label, toggle_url, preview_url."""
    from . import content
    blocks = _blocks() if blocks is None else blocks
    row = next((f for f in FEATURES if f['key'] == key), None) or {}
    block = content.BY_KEY.get(key)
    declared = bool(block and block['type'] == 'toggle')
    group = (block or {}).get('page') or row.get('group') or 'Global'
    on = declared and str(blocks.get(key, 'off')).strip().lower() == 'on'
    preview = row.get('preview_url') if declared and _route_exists(row.get('preview_url')) else None
    return {'key': key, 'label': row.get('label') or (block or {}).get('label') or key, 'note': row.get('note') or '',
            'declared': declared, 'on': on, 'group': group, 'block_label': (block or {}).get('label') or '',
            'toggle_url': _toggle_url(key, group) if declared else None, 'preview_url': preview}


MAILLISTS_KEY = 'maillists'
MAILLISTS_HIDDEN_LABEL = 'Mailing lists: hidden until a group is added'
MAILLISTS_SHOWN_LABEL = 'Mailing lists: join buttons are showing'


def mailing_lists_status() -> dict:
    """The mailing lists as one row of the "Not published yet" panel. They have no switch: the join buttons on Home,
    the footer, Volunteer, Calendar, and CalGames stay hidden until a row of the list block `maillists` has a join
    link or a group address (app/routes/lists.py), and they show by themselves once one does. The row's link opens
    Staff > Mailing Lists (`action` is its link text, in place of "Switch it on")."""
    try:
        from .routes.lists import configured_lists
        shown = bool(configured_lists())
    except Exception:
        shown = False
    return {'key': MAILLISTS_KEY, 'label': MAILLISTS_SHOWN_LABEL if shown else MAILLISTS_HIDDEN_LABEL,
            'note': 'No join button shows on Home, the footer, Volunteer, Calendar, or CalGames until a list has a '
                    'join link or a group address.',
            'declared': True, 'on': shown, 'group': 'Global', 'block_label': 'Mailing lists (Google Groups)',
            'toggle_url': '/staff/lists', 'preview_url': None, 'action': 'Edit the lists' if shown else 'Add a group'}


def all_status() -> list[dict]:
    """Every hidden feature, off ones first (in registry order), then built-not-yet, then the ones already on.
    The mailing lists row (no switch: hidden until a group is added) sits just before the automated sign-up row."""
    blocks = _blocks()
    rows = [status(k, blocks) for k in hidden_keys()]
    rank = {k: i for i, k in enumerate(hidden_keys())}
    rank[MAILLISTS_KEY] = rank.get('maillists_api_enabled', len(rank)) - 0.5
    rows.append(mailing_lists_status())
    return sorted(rows, key=lambda r: (0 if (r['declared'] and not r['on']) else 1 if not r['declared'] else 2,
                                       rank[r['key']]))


def off_in_group(group: str | None) -> list[dict]:
    """The declared hidden features whose switch lives in `group` and is still off."""
    if not group:
        return []
    blocks = _blocks()
    return [s for s in (status(k, blocks) for k in hidden_keys())
            if s['declared'] and not s['on'] and s['group'] == group]


def off_counts() -> dict[str, int]:
    """Content group -> number of hidden features still off in it."""
    out: dict[str, int] = {}
    blocks = _blocks()
    for k in hidden_keys():
        s = status(k, blocks)
        if s['declared'] and not s['on']:
            out[s['group']] = out.get(s['group'], 0) + 1
    return out
