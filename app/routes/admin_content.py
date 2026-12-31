"""Staff > Website content: every block from app/content/*.py, grouped by page.

One form per group (so saving never drops unsaved edits elsewhere on the page). Every button in the
form submits the whole group: the handler validates and saves every change, then performs the
button's action (save, reset a block, add / remove / move a list item, remove an image) and comes
back to the block it was pressed on. Works without JavaScript; main.js adds live search, drag
reordering, the unsaved-changes guard and confirmation dialogs on top.

Form field names
    b.KEY                  value of a non-list block (b.KEY.present marks a toggle that was on the form)
    b.KEY.file             new image for an image block (alt text is the block KEY_alt: b.KEY_alt)
    base.KEY               fingerprint of the value the form was opened with (cms_store.block_base)
    l.KEY.present          the list was on the form
    l.KEY._row.ROWID       one marker per row, in order (ROWID is stable; JS-added rows get a fresh one)
    l.KEY.FIELD            one per row, in order
    l.KEY.FIELD.file.ROWID new image for an image field of the row with that id
    _action                save:KEY | reset:KEY | clear:KEY | add:KEY | remove:KEY:I | up:KEY:I | down:KEY:I
                           | clearrow:KEY:I:FIELD
"""
from __future__ import annotations

import re

from flask import Blueprint, current_app, flash, redirect, request, session, url_for

from .. import cms_store, content, media
from ..cms_store import ValidationError
from ..security import current_user
from .admin import guard, render_staff, uid

bp = Blueprint('admin_content', __name__, url_prefix='/staff/content')
guard(bp)

TYPE_LABELS = {'text': 'Text', 'textarea': 'Plain text, several lines', 'html': 'Formatted text', 'url': 'Link',
               'image': 'Image', 'list': 'List', 'toggle': 'On or off'}
GROUP_URLS = {
    'home': '/', 'about': '/about', 'board': '/board', 'interns': '/interns', 'calgames': '/calgames',
    'calgames 2026': '/calgames/2026', 'calgames 2025': '/calgames/2025', 'calgames archive': '/calgames/archive',
    'conference': '/conference', 'conference 2025': '/conference/2025', 'conference archive': '/conference/archive',
    'resources': '/resources', 'documents': '/documents', 'volunteer': '/volunteer', 'calendar': '/calendar',
    'merch': '/merch', 'store': '/merch', 'contact': '/contact', 'privacy': '/privacy', 'global': '/',
    'header and footer': '/', 'social media': '/', 'search and errors': '/search?q=calgames', 'search': '/search?q=calgames',
}
# Groups that hold the blocks of several public pages get a tab per page: (tab name, public address, key
# prefixes). The first tab takes every block no other tab claims.
SUBPAGES: dict[str, list[tuple[str, str | None, tuple[str, ...]]]] = {
    'CalGames': [('Overview', '/calgames', ()),
                 ('CalGames 2026', '/calgames/2026', ('calgames_2026_', 'meta_calgames_2026_')),
                 ('CalGames 2025', '/calgames/2025', ('calgames_2025_', 'meta_calgames_2025_')),
                 ('Both Recap Pages', '/calgames/2025', ('calgames_recap_',)),
                 ('Archive', '/calgames/archive', ('calgames_archive_', 'meta_calgames_archive_'))],
    'Conference': [('Overview', '/conference', ()),
                   ('Conference 2025', '/conference/2025', ('conference_2025_', 'meta_conference_2025_')),
                   ('Past Conferences', '/conference/archive', ('conference_archive_', 'meta_conference_archive_'))],
    'About': [('About', '/about', ()),
              ('Board', '/board', ('board_', 'meta_board_')),
              ('Interns', '/interns', ('interns_', 'meta_interns_'))],
    'Resources': [('Resources', '/resources', ()),
                  ('Document Library', '/documents', ('documents_', 'meta_documents_'))],
    'Search and errors': [('Search', '/search?q=calgames', ()),
                          ('Error Pages', None, ('error_', 'simple_'))],
}
# Blocks that show on a public page other than their group's own, in groups that have no tab for that page: (key
# prefixes, public address). A link block whose value is only "#anchor" is previewed on this page ("#ways" belongs
# to the Sponsor page, not to Contact). Keep it in step with the routes when a page moves.
BLOCK_PAGES: dict[str, list[tuple[tuple[str, ...], str]]] = {
    'Contact': [(('onepager_', 'meta_sponsor_one_pager_'), '/sponsor/one-pager'),   # before the Sponsor page's keys
                (('sponsor_', 'meta_sponsor_'), '/contact/sponsor'),
                (('donate_', 'meta_donate_'), '/donate')],
    'About': [(('safety_', 'meta_safety_'), '/safety'),
              (('records_', 'meta_records_'), '/records')],
    'Privacy': [(('accessibility_', 'meta_accessibility_'), '/accessibility')],
    'Volunteer': [(('flyer_', 'meta_volunteer_flyer_'), '/volunteer/flyer')],
}
SEO_SECTION = 'Search and Sharing'
# A content page holds hundreds of fields (the largest groups pass 700; a 100-row list adds more). The app-wide
# limits (200 parts, 1 MiB of form text) are right for every other form, so they are raised for this one only.
FORM_PARTS_MAX = 8000
FORM_MEMORY_MAX = 4 * 1024 * 1024
# Page-group names as staff read them (Title Case). The stored names stay as they are: they are keys.
GROUP_TITLES = cms_store.GROUP_TITLES
# Groups whose blocks show on every page, so "View on the site" opens the site, not a page of their own.
SITE_WIDE_GROUPS = {'global', 'header and footer', 'social media'}
# Blocks whose label carries no "Section: " prefix but that belong to a named section of their group.
EMAIL_SECTION = 'Email addresses'
EMAIL_LABEL_END = ': proposed address (not live yet)'
SECTION_OVERRIDES = {
    # Global
    'contact_address': 'Organization details', 'tax_id': 'Organization details',
    'faq_show': 'Questions band', 'faq_items': 'Questions band',
    'asof_label': 'Small labels', 'checked_label': 'Small labels', 'layout_back_to_top': 'Small labels',
    'layout_breadcrumb_label': 'Small labels',
    'layout_skip_link': 'Header', 'layout_nav_label': 'Header', 'layout_menu_open': 'Header',
    'layout_menu_close': 'Header', 'layout_search_button': 'Header', 'layout_current_section': 'Header',
    'layout_nav': 'Header', 'layout_logo_alt': 'Header', 'layout_home_label': 'Header',
    'layout_staff_login': 'Staff bar', 'layout_staff_area': 'Staff bar',
    'footer_tagline': 'Footer',
    'collateral_codes': 'Printable sheets', 'maillists': 'Mailing lists', 'maillists_back_label': 'Sign-up page',
    'security_policy_url': EMAIL_SECTION, 'safety_address_live': 'Safety address',
    # About, CalGames, Volunteer, Merch, Contact
    'about_mission': 'Mission', 'safety_link_label': 'Safety page', 'calgames_recap_link': 'Recaps',
    'volunteer_form_topics': 'Form', 'store_url': 'Page head',
    'contact_form_topics': 'Form', 'contact_success_message': 'After sending',
    'language_footer_link': 'Language help', 'language_footer_label': 'Language help',
    # Social Media, Search
    'social_facebook_url': 'Profiles and feeds', 'social_instagram_url': 'Profiles and feeds',
    'social_youtube_url': 'Profiles and feeds', 'social_youtube_feed_id': 'Profiles and feeds',
    'social_linkedin_url': 'Profiles and feeds', 'social_instagram_feed_url': 'Profiles and feeds',
    'social_linkedin_feed_url': 'Profiles and feeds', 'social_feed_loading': 'Profiles and feeds',
    'search_placeholder': 'Search page', 'search_intro': 'Search page',
}
# The name for blocks that carry no section at all and have no section before them to join.
FIRST_SECTION = {'Staff Sign-In': 'Sign-in page'}
# Where a block sits when its stored order would put it out of reading order: right after the named block. The
# stored order is the order blocks were first defined in, so a block that is older than its section (the hero
# heading, the mission statement, the first email addresses) would otherwise sort to the wrong end of it.
PLACE_AFTER = {
    'home_hero_title': 'home_hero_eyebrow', 'home_hero_text': 'home_hero_title_accent',
    'home_intro_html': 'home_about_title',
    'about_mission': 'about_mission_eyebrow',
    'volunteer_form_topics': 'volunteer_form_topic_empty', 'contact_form_topics': 'contact_form_topic_legend',
    'contact_success_message': 'contact_sent_title', 'store_url': 'merch_store_button',
    'footer_tagline': 'layout_footer_nav_label',
    'contact_email': 'emails_form_button', 'contact_calgames_email': 'contact_email',
    'contact_registration_email': 'contact_calgames_email', 'contact_volunteer_email': 'contact_registration_email',
    'contact_conference_email': 'contact_volunteer_email',
}
_SHOW_LEAD = re.compile(r'^(?:show|publish)\s+(?:the\s+)?', re.I)
_SHOWS = re.compile(r'(?:^|: )(?:show|publish) ', re.I)
ACTION_RE = re.compile(r'^(save|reset|clear|add|remove|up|down|clearrow)(?::([a-z0-9_]+))?(?::(\d+))?(?::([a-z0-9_]+))?$')


@bp.url_value_preprocessor
def _raise_form_limits(endpoint, _values):
    """Runs before every before_request hook, so before the CSRF check first reads the form (which parses the
    multipart body under whatever limits are set at that moment). Only for the save route and only when the
    request carries a signed-in session; everyone else keeps the app-wide limits."""
    if endpoint == 'admin_content.save' and request.method == 'POST' and session.get('uid'):
        request.max_form_parts = FORM_PARTS_MAX
        request.max_form_memory_size = FORM_MEMORY_MAX


def view_on_site(group: str) -> str | None:
    url = GROUP_URLS.get(group.lower())
    if url:
        return url
    slug = cms_store.slugify(group)
    if not slug:
        return None
    try:
        adapter = current_app.url_map.bind('localhost')
        adapter.match('/' + slug, method='GET')
        return '/' + slug
    except Exception:
        return None


def groups_summary(edited_counts: dict) -> list[dict]:
    out = []
    for page in cms_store.ordered_groups(content.pages()):
        keys = [b['key'] for b in content.CONTENT_BLOCKS if b['page'] == page and not cms_store.is_alt_partner(b['key'])]
        out.append({'name': page, 'title': GROUP_TITLES.get(page, page), 'slug': cms_store.slugify(page),
                    'count': len(keys), 'edited': edited_counts.get(page, 0), 'url': view_on_site(page),
                    'site_wide': page.lower() in SITE_WIDE_GROUPS})
    return out


def subpage_of(group: str, key: str) -> str | None:
    tabs = SUBPAGES.get(group)
    if not tabs:
        return None
    for name, _url, prefixes in tabs[1:]:
        if key.startswith(prefixes):
            return name
    return tabs[0][0]


def subpages_summary(group: str | None, rows: list[dict]) -> list[dict]:
    """The tabs of a group that spans several public pages (empty for a one-page group)."""
    tabs = SUBPAGES.get(group or '')
    if not tabs:
        return []
    counts: dict[str, int] = {}
    for r in rows:
        if not cms_store.is_alt_partner(r['key']):
            sub = subpage_of(group, r['key'])
            counts[sub] = counts.get(sub, 0) + 1
    return [{'name': n, 'slug': cms_store.slugify(n), 'url': url, 'count': counts.get(n, 0)}
            for n, url, _p in tabs if counts.get(n)]


def _section_name(item: dict) -> str | None:
    key = item['key']
    if key.startswith('meta_'):
        return SEO_SECTION
    if key in SECTION_OVERRIDES:
        return SECTION_OVERRIDES[key]
    label = item.get('label') or ''
    if key.endswith('_email') and label.endswith(EMAIL_LABEL_END):
        return EMAIL_SECTION       # one section for every address, not one section per address
    return label.split(': ', 1)[0].strip() if ': ' in label else None


def _sort_of(item: dict) -> float:
    return _sort_key(item['key'], item.get('sort') or 0)


def _sort_key(key: str, stored: float = 0, depth: int = 0) -> float:
    anchor = PLACE_AFTER.get(key)
    b = content.BY_KEY.get(anchor) if anchor else None
    if b is None or depth > 12:
        return stored
    return _sort_key(anchor, b.get('sort') or 0, depth + 1) + 0.05


def _switch_section(label: str) -> str:
    """A section name for an on/off switch that stands alone: "Show the Follow WRRF band (recent posts)" files
    under "Follow WRRF band"."""
    name = re.sub(r'\s*\([^)]*\)\s*$', '', _SHOW_LEAD.sub('', label or '')).strip()
    return (name[:1].upper() + name[1:]) if name else 'General'


def build_sections(items: list[dict], by_page: bool = False) -> list[dict]:
    """Blocks grouped into the sections of the page they belong to, in page order.

    A block's section is the part of its label before ': ' ("Registration: heading" is in Registration). An on/off
    switch without one ("Show the next events strip") opens the section of the block right after it, because it
    switches that section; any other label without one joins the section before it. Email addresses share one
    section. Sections follow the page (the median order of their blocks); inside a section the blocks keep their
    order, and blocks far older than the rest of their section (legacy blocks) go last. Meta titles and
    descriptions sit in a final "Search and Sharing" section. by_page groups search results by page group instead."""
    groups: dict[str, list[dict]] = {}
    if by_page:
        for it in items:
            groups.setdefault(it['page'], []).append(it)
        names = cms_store.ordered_groups(list(groups))
    else:
        ordered = sorted(items, key=_sort_of)
        own = [_section_name(it) for it in ordered]
        last = None
        for i, it in enumerate(ordered):
            name = own[i]
            if name is None and it.get('type') == 'toggle':
                ahead = next((n for n in own[i + 1:] if n != SEO_SECTION), None)   # the block right after it
                name = ahead or _switch_section(it.get('label') or '')
            name = name or last or FIRST_SECTION.get(it.get('page') or '', 'General')
            if name != SEO_SECTION:
                last = name
            groups.setdefault(name, []).append(it)

        def median(rows: list[dict]) -> float:
            values = sorted(_sort_of(r) for r in rows)
            return values[len(values) // 2]
        names = sorted((n for n in groups if n != SEO_SECTION), key=lambda n: median(groups[n]))
        if SEO_SECTION in groups:
            names.append(SEO_SECTION)
        for n in names:
            mid = median(groups[n])
            groups[n] = sorted(groups[n], key=lambda r: (_sort_of(r) < mid - 100, _sort_of(r)))
    out, taken = [], set()
    for n in names:
        sid = base = 'sec-' + (cms_store.slugify(n) or 'blocks')
        i = 2
        while sid in taken:
            sid, i = f'{base}-{i}', i + 1
        taken.add(sid)
        out.append({'name': GROUP_TITLES.get(n, n) if by_page else n, 'id': sid, 'blocks': groups[n],
                    'seo': n == SEO_SECTION and not by_page})
    return out


def _group_from_slug(slug: str | None) -> str | None:
    for page in content.pages():
        if cms_store.slugify(page) == (slug or ''):
            return page
    return None


def _items(rows: list[dict], submitted: dict | None = None) -> list[dict]:
    """Rows for the template: alt partners folded into their image block, submitted values applied."""
    by_key = {r['key']: r for r in cms_store.block_rows()} if any(r['type'] == 'image' for r in rows) else {}
    items = []
    for r in rows:
        if cms_store.is_alt_partner(r['key']):
            continue
        item = dict(r)
        item['base'] = cms_store.block_base(r['key'], r['value'])     # the stored value, never the submitted one
        item['locked'] = not cms_store.can_edit_block(r['key'], (current_user() or {}).get('role'))
        item['type_label'] = TYPE_LABELS.get(r['type'], r['type'])
        item['is_email'] = r['type'] == 'text' and cms_store.is_email_key(r['key'])
        item['is_link'] = r['type'] == 'text' and cms_store.is_link_key(r['key'])
        if r['type'] == 'image':
            alt = by_key.get(cms_store.alt_key(r['key']))
            item['alt_key'] = cms_store.alt_key(r['key']) if alt else None
            item['alt_value'] = alt['value'] if alt else ''
            item['alt_base'] = cms_store.block_base(alt['key'], alt['value']) if alt else ''
        if submitted:
            if r['type'] == 'list' and r['key'] in submitted.get('lists', {}):
                item['value'] = submitted['lists'][r['key']]
            elif r['key'] in submitted.get('values', {}):
                item['value'] = submitted['values'][r['key']]
            if item.get('alt_key') and item['alt_key'] in submitted.get('values', {}):
                item['alt_value'] = submitted['values'][item['alt_key']]
        if r['type'] == 'image':     # a description longer than the box wraps and grows, like any other sentence
            item['alt_grow'] = len(str(item.get('alt_value') or '')) > GROW_TEXT
        if r['type'] == 'html':
            item['edit_value'], item['as_paragraphs'] = cms_store.html_for_editing(item['value'])
        if r['type'] == 'list':
            html_fields = [f['name'] for f in item.get('schema') or [] if f.get('type') == 'html']
            item['rows'] = []
            for i, row in enumerate(item['value'] or []):
                row = {'id': str(i), **row}
                for f in html_fields:
                    row[f] = cms_store.html_for_editing(row.get(f, ''), paragraphs=False)[0]
                item['rows'].append(row)
            item['schema'] = _list_fields(item.get('schema') or [], item['rows'])
            item['cols'] = _list_cols(item['schema'])
        elif r['type'] == 'text':
            # a sentence in a one-line box is cut off at the box edge, so staff cannot read what they edit: it
            # gets a box that wraps and grows instead (addresses and links stay one line)
            plain = not item['is_email'] and not item['is_link']
            size = len(str(item['value'] or ''))
            item['grow'] = plain and size > GROW_TEXT
            item['long'] = plain and size > LONG_TEXT
        elif r['type'] == 'url':
            item['opens'] = _opens(str(item['value'] or ''), r)
        elif r['type'] == 'toggle':
            # "On: shown on the site" is true of a switch that shows or publishes something; any other switch
            # ("Registration: open now", "Safety address is live") reads plain On and Off
            item['shows'] = bool(_SHOWS.search(r.get('label') or ''))
        items.append(item)
    return items


GROW_TEXT = 28      # characters: a longer value does not fit a one-line box on a phone, so the box wraps
LONG_TEXT = 60      # characters: a longer value is a sentence and takes the full row
LIST_GROW = 18      # characters: a longer value does not fit the narrowest list column (220px)
WIDE_LINK = 34      # characters: a longer link does not fit a list column
LONG_HINT = 120     # characters: a longer hint runs seven lines deep under a list column, so the field takes the row
_LABEL_NOTE = re.compile(r'^(?P<name>[^()]{2,28}?)\s+\((?P<note>[^()]{12,})\)$')


def _list_fields(schema: list[dict], rows: list[dict]) -> list[dict]:
    """The fields of a list block as the editor shows them. The stored schema is not changed.

    short / hint: "As of (optional date, for example March 2026; shown under the number)" reads as the label
    "As of" with the guidance as the hint under the box, so the labels of one row are the same height and the
    boxes line up. grow / full: a column that holds a sentence gets boxes that wrap and span the row, and a column
    of long links spans the row, so the value can be read."""
    out = []
    for f in schema:
        f = dict(f)
        ftype = f.get('type') or 'text'
        label = str(f.get('label') or f['name'])
        m = _LABEL_NOTE.match(label)
        if m and len(label) > 30:
            note = m.group('note').strip()
            hint = (f.get('hint') or '').strip()
            lead = hint.split(': ', 1)[0] + ': ' if ': ' in hint else ''
            if lead and note.lower().startswith(lead.lower()):
                note = note[len(lead):].strip()        # "Staff only: ..." is said once, by the hint that follows
            f['short'] = m.group('name').strip()
            if hint and note.lower().rstrip('.') in hint.lower():
                f['hint'] = hint                       # the hint already says what the label's note says
            else:
                note = note[:1].upper() + note[1:] + ('' if note.endswith(('.', '?', '!')) else '.')
                f['hint'] = note if not hint or hint.lower() in note.lower() else f'{note} {hint}'
        longest = max((len(str(r.get(f['name']) or '')) for r in rows), default=0)
        is_link = ftype == 'url' or f['name'].endswith('url') or f['name'] == 'href'
        f['is_link'] = is_link
        f['grow'] = ftype == 'text' and not is_link and longest > LIST_GROW
        f['full'] = (ftype in ('textarea', 'html', 'image') or (f['grow'] and longest > LONG_TEXT)
                     or (is_link and longest > WIDE_LINK) or len(f.get('hint') or '') > LONG_HINT)
        out.append(f)
    # a wrapping box that would sit alone on its line (full-width fields before and after it) takes the line too,
    # instead of wrapping its text in one narrow column beside an empty row
    run: list[dict] = []
    for f in out + [None]:
        if f is not None and not f['full']:
            run.append(f)
            continue
        if len(run) == 1 and run[0]['grow']:
            run[0]['full'] = True
        run = []
    return out


MAX_LIST_COLS = 6   # the list grid has a rule for one to six columns; a longer run keeps the automatic columns


def _list_cols(fields: list[dict]) -> int:
    """The longest run of short fields (fields that do not take the whole row) in a list row: the most columns the
    row ever needs. The editor prints it as data-cols so the grid never makes more columns than that. A full-width
    field spans every column, so the automatic columns cannot close the empty ones: on a wide screen three boxes
    sat in five narrow columns beside an empty stretch of the row, and a value wrapped with room to spare.
    0: no short field, or a run longer than the grid has a rule for."""
    longest = run = 0
    for f in fields:
        run = 0 if f.get('full') else run + 1
        longest = max(longest, run)
    return longest if longest <= MAX_LIST_COLS else 0


def block_page_url(row: dict) -> str:
    """The public page a block shows on. A group can hold the blocks of more than one page: the Contact group holds
    the Sponsor and Donate pages, About holds Safety and Reporting, Privacy holds Accessibility. The key says which
    (BLOCK_PAGES), then the group's tab (SUBPAGES), then the group's own page."""
    page, key = row.get('page') or '', row.get('key') or ''
    own = next((url for prefixes, url in BLOCK_PAGES.get(page, ()) if key.startswith(prefixes)), None)
    sub = next((url for name, url, _p in SUBPAGES.get(page, []) if name == subpage_of(page, key) and url), None)
    return own or sub or GROUP_URLS.get(page.lower()) or '/'


def _opens(value: str, row: dict) -> str:
    """Where the "Opens:" preview of a link block goes. A value that is only "#anchor" names a place on the block's
    own public page ("#next" on the home page, "#ways" on the Sponsor page); on the staff page that anchor does not
    exist, so the preview opens the public page the block shows on, at the anchor."""
    if not value.startswith('#'):
        return value
    return block_page_url(row).split('#')[0] + value


def _mark_spans(items: list[dict]) -> None:
    """Which blocks may sit two to a row on very wide screens (staff.css, from 1920px): one-line boxes and switches.
    A run of them with an odd count ends on a full-width block, so no row is left half empty."""
    run: list[dict] = []
    for it in items + [None]:
        half = bool(it) and it['type'] in ('text', 'url', 'toggle') and not it.get('long')
        if it:
            it['half'] = half
        if half:
            run.append(it)
            continue
        if len(run) % 2:
            run[-1]['half'] = False
        run = []


def _style_notes(items: list[dict], opened=()) -> int:
    """Attach the copy standards notes (app/copycheck.py) to every staff-edited block on the page, so they stay
    with the block until the text is changed instead of flashing past in a timed message. Returns how many blocks
    in `opened` (the ones just saved) carry a note. Never raises: a broken checker never breaks the editor."""
    try:
        from ..copycheck import check_value, staff_notice
    except Exception:
        current_app.logger.exception('style check unavailable')
        return 0
    flagged = 0
    for it in items:
        if not it.get('edited') or it['type'] not in ('text', 'textarea', 'html', 'list'):
            continue
        try:
            found = check_value(it['value'], it['type'], it['key'], it['label'], content.BY_KEY[it['key']].get('schema'))
            notes = sorted(((issue.severity != 'error', staff_notice(where, issue, it['label'])) for where, issue in found),
                           key=lambda n: n[0])          # definite fixes first, "worth a look" notes after
        except Exception:
            current_app.logger.exception('style check failed for %s', it['key'])
            continue
        if not notes:
            continue
        it['style_notes'] = [text for _, text in notes[:STYLE_NOTES_MAX]]
        it['style_more'] = max(0, len(notes) - STYLE_NOTES_MAX)
        it['style_open'] = it['key'] in opened
        flagged += it['style_open']
    return flagged


def _edited_counts() -> dict:
    from .. import db
    return {r['page']: r['n'] for r in db.all(
        'SELECT page, COUNT(*) AS n FROM content_blocks WHERE updated_by IS NOT NULL GROUP BY page')}


def _sub_from_slug(group: str | None, slug: str | None) -> str | None:
    for name, _url, _p in SUBPAGES.get(group or '', []):
        if cms_store.slugify(name) == (slug or ''):
            return name
    return None


def _hidden_summary(group: str | None) -> tuple[list[dict], dict]:
    """(hidden features still off in `group`, {group: count of hidden features still off}). Never raises."""
    try:
        from .. import hidden_features
        return hidden_features.off_in_group(group), hidden_features.off_counts()
    except Exception:
        return [], {}


def _render(group: str | None, q: str, submitted: dict | None = None, errors: dict | None = None, status: int = 200,
            sub: str | None = None):
    edited = _edited_counts()
    groups = groups_summary(edited)
    if not group and not q and groups:
        group = groups[0]['name']
    rows = cms_store.block_rows(q=q) if q else cms_store.block_rows(page=group)
    subpages = [] if q else subpages_summary(group, rows)
    current_sub = None
    if subpages:
        current_sub = next((t for t in subpages if t['name'] == sub), subpages[0])
        rows = [r for r in rows if subpage_of(group, r['key'][:-4] if cms_store.is_alt_partner(r['key']) else r['key'])
                == current_sub['name']]
    items = _items(rows, submitted)
    errors = errors or {}
    saved = request.args.get('saved', '')
    just_saved = [k for k in (session.pop('content_saved', None) or []) if isinstance(k, str)]
    if not submitted:
        flagged = _style_notes(items, set(just_saved) | {saved})
        if flagged and just_saved:
            flash('Copy standards: 1 saved block has a note. It is listed under the block.' if flagged == 1 else
                  f'Copy standards: {flagged} saved blocks have notes. Each note is listed under its block.', 'info')
    sections = build_sections(items, by_page=bool(q))
    for sec in sections:   # the collapsed section opens when it holds a problem or the block just saved
        _mark_spans(sec['blocks'])
        keys ={b['key'] for b in sec['blocks']} | {b['alt_key'] for b in sec['blocks'] if b.get('alt_key')}
        sec['open'] = not sec['seo'] or saved in keys or any(f.split('.')[1] in keys for f in errors if '.' in f)
    current = next((g for g in groups if g['name'] == group), None)
    if current and current_sub:
        current = {**current, 'url': current_sub['url']}
    hidden_off, hidden_counts = _hidden_summary(current['name'] if current and not q else None)
    html = render_staff('admin/content.html', 'Website Content', groups=groups, group=current, q=q, items=items,
                        sections=sections, subpages=subpages, sub=current_sub,
                        errors=errors, saved=saved, limits=media.limits_text(),
                        total=len(content.CONTENT_BLOCKS), hidden_off=hidden_off, hidden_counts=hidden_counts)
    return (html, status) if status != 200 else html


@bp.get('/')
@bp.get('')
def index():
    q = (request.args.get('q') or '').strip()[:100]
    group = _group_from_slug(request.args.get('group'))
    return _render(group, q, sub=_sub_from_slug(group, request.args.get('sub')))


# ---------------------------------------------------------------------- form reading
def _read_submission() -> tuple[dict, dict, dict, list]:
    """Returns (values, lists, files, uploaded_paths). Uploads are stored right away; the caller deletes
    them again if validation fails."""
    form, files = request.form, request.files
    values: dict = {}
    lists: dict = {}
    uploads: dict = {}
    for name in form.keys():
        if name.startswith('b.') and not name.endswith('.present'):
            key = name[2:]
            if key in content.BY_KEY and content.BY_KEY[key]['type'] != 'list':
                v = form.getlist(name)
                values[key] = v[-1] if content.BY_KEY[key]['type'] == 'toggle' else (v[0] if v else '')
        elif name.startswith('b.') and name.endswith('.present'):
            key = name[2:-8]
            if key in content.BY_KEY and content.BY_KEY[key]['type'] == 'toggle' and ('b.' + key) not in form:
                values[key] = 'off'
        elif name.startswith('l.') and name.endswith('.present'):
            key = name[2:-8]
            if key in content.BY_KEY and content.BY_KEY[key]['type'] == 'list':
                lists[key] = _read_list(key)
    for key in list(values):   # formatted text shown as plain paragraphs gets its <p> tags back
        if content.BY_KEY[key]['type'] == 'html':
            values[key] = cms_store.html_from_editing(values[key], form.get(f'b.{key}.paras') == '1')
    for name in files.keys():
        f = files.get(name)
        if not media.has_file(f):
            continue
        if name.startswith('b.') and name.endswith('.file'):
            key = name[2:-5]
            if key in content.BY_KEY and content.BY_KEY[key]['type'] == 'image':
                uploads[name] = (key, None, None, f)
        elif name.startswith('l.') and '.file.' in name:
            head, _, rowid = name.rpartition('.file.')
            parts = head.split('.')
            if len(parts) == 3 and parts[1] in content.BY_KEY:
                uploads[name] = (parts[1], rowid, parts[2], f)
    return values, lists, uploads, []


def _read_list(key: str) -> list[dict]:
    schema = cms_store.list_schema(key)
    form = request.form
    marker = f'l.{key}._row.'
    ids = [name[len(marker):] for name in form.keys() if name.startswith(marker)]   # DOM order
    cols = {f['name']: form.getlist(f'l.{key}.{f["name"]}') for f in schema}
    rows = []
    for i, rid in enumerate(ids[: cms_store.MAX_LIST_ROWS + 1]):
        row = {'_id': rid}
        for f in schema:
            col = cols[f['name']]
            row[f['name']] = col[i] if i < len(col) else ''
        rows.append(row)
    return rows


def _apply_uploads(values: dict, lists: dict, uploads: dict) -> tuple[list[str], dict, list]:
    """Store uploaded images and put their /media paths into the submission. Returns (paths, errors, replaced),
    where replaced is [(dict, name, previous value, block key, row field or None)] so a failed save can undo it."""
    saved, errors, replaced = [], {}, []
    for field, (key, rowid, fname, f) in uploads.items():
        label = content.BY_KEY[key]['label']
        try:
            if rowid is None:
                alt = values.get(cms_store.alt_key(key))
                info = media.save_image(f, alt=alt or '', purpose=key, user_id=uid())
                replaced.append((values, key, values.get(key, ''), key, None))
                values[key] = info['url']
            else:
                rows = lists.get(key)
                row = next((r for r in rows or [] if r.get('_id') == rowid), None)
                if row is None:
                    continue
                info = media.save_image(f, alt=row.get(fname + '_alt', ''), purpose=key, user_id=uid())
                replaced.append((row, fname, row.get(fname, ''), key, fname))
                row[fname] = info['url']
            saved.append(info['url'])
        except media.MediaError as exc:
            errors[field] = f'{label}: {exc}'
    return saved, errors, replaced


def _strip_ids(rows: list[dict]) -> list[dict]:
    return [{k: v for k, v in r.items() if k != '_id'} for r in rows]


@bp.post('/')
@bp.post('')
def save():
    # the form limits for this route are raised in _raise_form_limits, before the CSRF check first reads the form
    group =_group_from_slug(request.form.get('_group'))
    q = (request.form.get('_q') or '').strip()[:100]
    sub = _sub_from_slug(group, request.form.get('_sub'))
    action = request.form.get('_action') or 'save'
    m = ACTION_RE.match(action)
    if not m:
        action, akey, aidx, afield = 'save', None, None, None
    else:
        action, akey, aidx, afield = m.group(1), m.group(2), m.group(3), m.group(4)
    aidx = int(aidx) if aidx is not None else None
    if not group and not q and akey in content.BY_KEY:
        group = content.BY_KEY[akey]['page']   # come back to the page the button belongs to

    values, lists, uploads, _ = _read_submission()
    new_paths, upload_errors, replaced = _apply_uploads(values, lists, uploads)
    # Row-level actions work on the submitted order (what the person sees), not the stored one.
    if akey in lists and action in ('remove', 'up', 'down', 'clearrow', 'add') and akey in content.BY_KEY:
        rows = lists[akey]
        if action == 'remove' and aidx is not None and 0 <= aidx < len(rows):
            rows.pop(aidx)
        elif action in ('up', 'down') and aidx is not None and 0 <= aidx < len(rows):
            j = aidx - 1 if action == 'up' else aidx + 1
            if 0 <= j < len(rows):
                rows[aidx], rows[j] = rows[j], rows[aidx]
                aidx = j
        elif action == 'clearrow' and aidx is not None and 0 <= aidx < len(rows) and afield:
            rows[aidx][afield] = ''
    if action == 'clear' and akey in values:
        values[akey] = ''

    # Somebody else may have saved this page since the form was opened. What only they changed is left alone (and shown
    # as it is now); what both changed is reported and nothing is saved, with this person's text still in the fields.
    bases = {name[5:]: v for name, v in request.form.items() if name.startswith('base.') and name[5:] in content.BY_KEY}
    theirs, conflicts = cms_store.concurrent_changes(values, {k: _strip_ids(v) for k, v in lists.items()}, bases)
    if action == 'reset' and akey in theirs:
        conflicts.setdefault(('l.' if akey in lists else 'b.') + akey, f'{content.BY_KEY[akey]["label"]}: someone else '
                             'changed this after you opened the page. Press Reset again to replace their version.')
    for key in theirs:
        if 'b.' + key not in conflicts and 'l.' + key not in conflicts:
            values.pop(key, None)
            lists.pop(key, None)

    submitted = {'values': values, 'lists': {k: _strip_ids(v) for k, v in lists.items()}}
    old_paths = _media_paths(cms_store.block_rows_raw([k for k in values if content.BY_KEY[k]['type'] == 'image']
                                                      + list(lists)))
    try:
        clean_lists = {k: _strip_ids(v) for k, v in lists.items()}
        changed = cms_store.save_blocks(values, uid(), clean_lists, bases, {**upload_errors, **conflicts})
    except ValidationError as exc:
        for p in new_paths:
            media.delete_media(p)
        errs = dict(exc.errors or {exc.field or '_': exc.message})
        for target, name, previous, key, fname in replaced:
            if fname is None:
                if key not in values:      # someone else's newer picture is shown as it is
                    continue
                field = f'b.{key}.file'
            elif target in lists.get(key, []):
                field = f'l.{key}.{fname}.file.{lists[key].index(target)}'
            else:
                continue
            target[name] = previous        # the new file is deleted: the form must not point at it
            errs.setdefault(field, f'{content.BY_KEY[key]["label"]}: choose the picture again. It was not saved.')
        submitted = {'values': values, 'lists': {k: _strip_ids(v) for k, v in lists.items()}}
        flash(exc.message if len(errs) == 1 else f'{len(errs)} fields need attention. Nothing was saved.', 'error')
        return _render(group, q, submitted, errs, 400, sub=sub)

    anchor = akey or ''
    msg = None
    try:
        if action == 'reset' and akey:
            cms_store.reset_block(akey, uid())
            msg = f'"{content.BY_KEY[akey]["label"]}" is back to its default text.'
        elif action == 'add' and akey:
            idx = cms_store.list_add_row(akey, uid())
            anchor = f'{akey}-row-{idx}'
            msg = f'Added an item to "{content.BY_KEY[akey]["label"]}". Fill it in, then save.'
        elif action in ('remove', 'up', 'down') and akey:
            msg = {'remove': 'Item removed.', 'up': 'Item moved up.', 'down': 'Item moved down.'}[action]
            if action != 'remove' and aidx is not None:
                anchor = f'{akey}-row-{aidx}'
        elif action == 'clear' and akey:
            msg = f'Image removed from "{content.BY_KEY[akey]["label"]}". The page shows brand artwork instead.'
    except ValidationError as exc:
        flash(exc.message, 'error')
        return redirect(_back(group, q, anchor, sub=sub))
    new_paths_now = _media_paths(cms_store.block_rows_raw([k for k in values if content.BY_KEY[k]['type'] == 'image']
                                                          + list(lists)))
    for p in old_paths - new_paths_now:
        media.delete_media(p)  # only removes files that nothing else uses
    if msg:
        if changed and action not in ('remove', 'up', 'down', 'clear'):
            msg += f' Also saved {len(changed)} other change{"s" if len(changed) != 1 else ""}.'
        flash(msg, 'success')
    elif changed:
        names = [content.BY_KEY[k]['label'] for k in changed]
        flash(f'Saved "{names[0]}".' if len(names) == 1 else f'Saved {len(names)} changes: ' + ', '.join(names[:4]) +
              ('.' if len(names) <= 4 else ', and more.'), 'success')
    else:
        flash('No changes to save.', 'info')
    if changed:   # copy standards: the notes show under each saved block (see _style_notes), never block a save
        session['content_saved'] = [k for k in changed][:STYLE_SAVED_MAX]
    saved_key = akey if action == 'save' and akey in changed else (changed[0] if len(changed) == 1 else '')
    return redirect(_back(group, q, anchor or saved_key, saved_key, sub=sub))


STYLE_NOTES_MAX = 6     # notes shown under one block; a "N more notes" line follows when there are more
STYLE_SAVED_MAX = 12    # blocks of one save whose notes open on the next page


_MEDIA_RE = re.compile(r'/media/[0-9a-f]{32}\.(?:jpg|png|webp|gif)')


def _media_paths(raw_values: list[str]) -> set[str]:
    out: set[str] = set()
    for v in raw_values:
        out.update(_MEDIA_RE.findall(v or ''))
    return out


def _back(group: str | None, q: str, anchor: str = '', saved: str = '', sub: str | None = None) -> str:
    args = {}
    if q:
        args['q'] = q
    elif group:
        args['group'] = cms_store.slugify(group)
        if sub is None and anchor and SUBPAGES.get(group):
            sub = subpage_of(group, anchor.split('-row-')[0])   # come back to the tab of the block
        if sub and SUBPAGES.get(group) and sub != SUBPAGES[group][0][0]:
            args['sub'] = cms_store.slugify(sub)
    if saved:
        args['saved'] = saved
    url = url_for('admin_content.index', **args)
    return url + (f'#block-{anchor}' if anchor and '-row-' not in anchor else (f'#{anchor}' if anchor else ''))
