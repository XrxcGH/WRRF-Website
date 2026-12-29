"""Template context, filters and the render_page() helper.

Every template receives (context processor):
    blocks, lists, current_user, csrf_token(), site, request, nav_section, page_title, meta_description,
    canonical_url, og_image (+ og_image_width, og_image_height, og_image_alt, twitter_card), now, social, feed_loading,
    get_flashed_messages (Flask built-in)
Filters: rich, md, nl2br (these three italicise FIRST), brand_text, date_label, event_date_parts, file_size, initials, url_ok, media_ok, mailto, phone_href,
    email_link, email_label
Globals: asset(path), url_for, date_label, event_date_parts, phone_href, mailto, initials, file_size, emails_live(),
    email_link(address, cls=''), email_label(address), contact_form_url(address), staff_edit_url(path, page_slug)
    (the staff bar's "Edit This Page" target), feature_switch_url(key) (the switch that publishes a hidden feature)
Email addresses follow the 'emails_live' switch (see the block comment above mailto()).
"""
from __future__ import annotations

import os
import re
from datetime import date
from functools import lru_cache
from pathlib import Path

from flask import current_app, g, render_template, request
from markupsafe import Markup, escape

from .content_store import get_blocks, get_lists
from .data.conference_data import pacific_today
from .features import hide_documents_link, unlink_documents
from .sanitize import brand_markup, clean_html, render_markdown, safe_media_path, safe_url
from .security import current_user

SITE_NAME = 'Western Region Robotics Forum'
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December']
SECTION_PREFIXES = (
    ('/calgames', 'calgames'), ('/conference', 'conference'), ('/calendar', 'calendar'), ('/volunteer', 'volunteer'),
    ('/resources', 'resources'), ('/documents', 'resources'), ('/about', 'about'), ('/board', 'about'),
    ('/interns', 'about'), ('/merch', 'store'), ('/store', 'store'), ('/contact', 'contact'), ('/staff', 'staff'),
)


# ------------------------------------------------------------------------- helpers
def _parse_date(value) -> date | None:
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def event_date_parts(ev) -> dict:
    """Pieces for a date badge. Always returns every key, so templates never print None.

    month ('Oct'), month_long, day ('16'), end_day ('18' or ''), end_month ('' when same month), year ('2026' or ''),
    is_range, tba (no usable start date), label (e.g. 'Oct 16 to 18, 2026'), iso (start date or '')."""
    ev = ev or {}
    start = _parse_date(ev.get('starts_on'))
    end = _parse_date(ev.get('ends_on'))
    if start and end and end < start:
        start, end = end, start
    if not start:
        m = re.search(r'\b(20\d{2})\b', ev.get('date_label') or '') or re.search(r'\b(20\d{2})\b', ev.get('title') or '')
        return {'month': 'TBA', 'month_long': '', 'day': '', 'end_day': '', 'end_month': '', 'year': m.group(1) if m else '',
                'is_range': False, 'tba': True, 'label': ev.get('date_label') or 'Date to be announced', 'iso': ''}
    month = MONTHS[start.month - 1][:3]
    parts = {'month': month, 'month_long': MONTHS[start.month - 1], 'day': str(start.day), 'end_day': '',
             'end_month': '', 'year': str(start.year), 'is_range': False, 'tba': False, 'iso': start.isoformat()}
    if end and end != start:
        parts['is_range'] = True
        parts['end_day'] = str(end.day)
        if (end.year, end.month) != (start.year, start.month):
            parts['end_month'] = MONTHS[end.month - 1][:3]
    parts['label'] = _short_label(start, end)
    return parts


def _short_label(start: date, end: date | None) -> str:
    m = MONTHS[start.month - 1][:3]
    if not end or end == start:
        return f'{m} {start.day}, {start.year}'
    if end.year != start.year:
        return f'{m} {start.day}, {start.year} to {MONTHS[end.month - 1][:3]} {end.day}, {end.year}'
    if end.month != start.month:
        return f'{m} {start.day} to {MONTHS[end.month - 1][:3]} {end.day}, {start.year}'
    return f'{m} {start.day} to {end.day}, {start.year}'


def date_label(ev) -> str:
    """The event's date text: the staff-written label, else one built from the dates."""
    ev = ev or {}
    label = (ev.get('date_label') or '').strip()
    if label:
        return label
    start = _parse_date(ev.get('starts_on'))
    end = _parse_date(ev.get('ends_on'))
    if not start:
        return 'Date to be announced'
    if end and end < start:
        start, end = end, start
    if not end or end == start:
        return f'{MONTHS[start.month - 1]} {start.day}, {start.year}'
    if end.year != start.year:
        return f'{MONTHS[start.month - 1]} {start.day}, {start.year} to {MONTHS[end.month - 1]} {end.day}, {end.year}'
    if end.month != start.month:
        return f'{MONTHS[start.month - 1]} {start.day} to {MONTHS[end.month - 1]} {end.day}, {start.year}'
    return f'{MONTHS[start.month - 1]} {start.day} to {end.day}, {start.year}'


def _nth_sunday(year: int, month: int, n: int) -> date:
    first = date(year, month, 1)
    return date(year, month, 1 + (6 - first.weekday()) % 7 + 7 * (n - 1))


def pacific_offset(day: date) -> str:
    """UTC offset of California (where every WRRF event happens) on that day: daylight time from the second
    Sunday of March to the first Sunday of November. Written out so the site needs no time zone database
    (Windows has none without the tzdata package)."""
    return '-07:00' if _nth_sunday(day.year, 3, 2) <= day < _nth_sunday(day.year, 11, 1) else '-08:00'


def pacific_iso(day, clock: str = '00:00:00') -> str:
    """'2027-10-15T08:00:00-07:00' for data-countdown: a local California time with its offset, so a visitor
    in another time zone counts down to the right instant. '' for a missing or bad date."""
    d = _parse_date(day)
    return f'{d.isoformat()}T{clock}{pacific_offset(d)}' if d else ''


def event_countdown(ev, starts: str = '08:00:00', ends: str = '18:00:00') -> dict | None:
    """{'start', 'end'} instants for data-countdown / data-countdown-end, or None without a real start date."""
    start = _parse_date((ev or {}).get('starts_on'))
    if not start:
        return None
    end = _parse_date(ev.get('ends_on')) or start
    if end < start:
        start, end = end, start
    return {'start': pacific_iso(start, starts), 'end': pacific_iso(end, ends)}


def event_is_past(ev, today: date | None = None) -> bool:
    """An event is past when staff marked it so, or when its last day is before today."""
    if (ev.get('status') or '') == 'past':
        return True
    last = _parse_date(ev.get('ends_on')) or _parse_date(ev.get('starts_on'))
    return bool(last and last < (today or pacific_today()))


def file_size(n) -> str:
    try:
        n = int(n)
    except (TypeError, ValueError):
        return ''
    if n < 0:
        return ''
    if n < 1024:
        return f'{n} B'
    if n < 1024 * 1024:
        return f'{max(1, round(n / 1024))} KB'
    if n < 1024 ** 3:
        return f'{n / (1024 * 1024):.1f} MB'
    return f'{n / 1024 ** 3:.1f} GB'


def initials(name) -> str:
    if not isinstance(name, str) or not name.strip():
        return '?'
    base = re.sub(r',.*$', '', name)
    base = re.sub(r'\b(Ph\.?\s?D\.?|Dr\.?|Mr\.?|Ms\.?|Mrs\.?|Jr\.?|Sr\.?)', '', base, flags=re.I)
    parts = [p for p in re.split(r'\s+', base.strip()) if p and p[0].isalnum()]
    if not parts:
        return '?'
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


EMAIL_RE = re.compile(r'^[A-Za-z0-9._%+\'-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$')


def valid_email(value) -> bool:
    return isinstance(value, str) and len(value) <= 254 and bool(EMAIL_RE.match(value.strip()))


# ------------------------------------------------------------------ email addresses
# No WRRF address delivers mail yet (owner, 2026-11-11: Google Workspace is still being set up), so every address is
# a proposal. One toggle, 'emails_live' (Global group, default off), decides how addresses render everywhere:
#   off: an address prints as plain text, and every email button or link leads to the Contact form (with the
#        matching topic picked) instead of opening a mail program;
#   on:  normal mailto: links.
# Templates use the `mailto` filter for button targets, `email_link(address)` where the address itself is shown, and
# `email_label(address)` for a button whose text is the address, `role_email(address, name)` on a person card (never a
# personal address), and `|email_tokens` to fill [email:<block>] placeholders in formatted text (the privacy policy).
# Formatted text (`rich`, `md`) and link blocks
# (`url_ok`) follow the same switch, so a mailto: typed into content obeys it too.
TOPIC_BY_BLOCK = {   # address block -> Contact form topic key (used only when that topic exists in the list)
    'contact_email': 'general', 'contact_calgames_email': 'calgames', 'contact_registration_email': 'registration',
    'contact_volunteer_email': 'volunteer', 'contact_conference_email': 'conference',
    'contact_sponsor_email': 'sponsor', 'contact_media_email': 'press', 'contact_safety_email': 'safety',
    'safety_email': 'safety', 'accessibility_email': 'accessibility',
}
_MAILTO_LINK = re.compile(r'<a\b[^>]*\bhref\s*=\s*["\']mailto:[^"\']*["\'][^>]*>(.*?)</a>', re.I | re.S)


def emails_live() -> bool:
    """True when staff have switched on 'WRRF email addresses are live'. Outside a request it is True (plain)."""
    try:
        return str(get_blocks().get('emails_live', 'off')).strip().lower() == 'on'
    except RuntimeError:
        return True


def _topic_for(address: str) -> str:
    a = (address or '').strip().lower()
    if not a:
        return ''
    try:
        blocks, topics = get_blocks(), get_lists().get('contact_form_topics') or []
    except RuntimeError:
        return ''
    keys = {str(t.get('key') or '').strip().lower() for t in topics if t.get('label')}
    for t in topics:
        key = str(t.get('key') or '').strip().lower()
        if key and key in keys and str(t.get('email') or '').strip().lower() == a:
            return key
    for block, topic in TOPIC_BY_BLOCK.items():
        if topic in keys and str(blocks.get(block) or '').strip().lower() == a:
            return topic
    return ''


def contact_form_url(address: str = '') -> str:
    """The Contact form, with the topic that matches `address` picked when there is one."""
    from urllib.parse import quote
    topic = _topic_for(address)
    return '/contact' + (f'?topic={quote(topic)}' if topic else '') + '#message'


def mailto(address, subject: str = '') -> str:
    """Link target for an email button: 'mailto:x@y' while addresses are live, the Contact form while they are not,
    '' for a missing or invalid address (so templates can hide the link)."""
    if not valid_email(address):
        return ''
    if not emails_live():
        return contact_form_url(address)
    href = 'mailto:' + address.strip()
    if subject:
        from urllib.parse import quote
        href += '?subject=' + quote(subject)
    return href


def email_link(address, label=None, cls: str = '') -> Markup:
    """An address shown on the page: a mailto: link while addresses are live, plain text while they are not."""
    if not valid_email(address):
        return Markup('')
    address = address.strip()
    css = f' class="{escape(cls)}"' if cls else ''
    if emails_live():
        return Markup(f'<a{css} href="{escape("mailto:" + address)}">{escape(label or address)}</a>')
    return Markup(f'<span class="email-pending{(" " + str(escape(cls))) if cls else ""}">{escape(address)}</span>')


def email_label(address) -> str:
    """Text for a button whose label is an address: the address while live, else the contact form wording."""
    if emails_live():
        return (address or '').strip()
    try:
        return get_blocks().get('emails_form_button') or 'Use the contact form'
    except RuntimeError:
        return 'Use the contact form'


_PERSONAL_LOCAL = re.compile(r'[._+-]')   # first.last@, first_last@ and the like name a person, not a role


def role_email(address, name: str = '') -> str:
    """A person card's address, or '' when it must not show: nothing while addresses are not live, and never a
    personal address (a local part with a dot, underscore, plus or hyphen, or one equal to the person's first or
    last name). Only a single-word role address (president@wrrf.org) passes."""
    if not emails_live() or not valid_email(address):
        return ''
    address = address.strip()
    local = address.split('@', 1)[0].lower()
    names = {n for n in re.split(r'[^a-z]+', (name or '').lower()) if n}
    if _PERSONAL_LOCAL.search(local) or local in names:
        return ''
    return address


_EMAIL_TOKEN = re.compile(r'\[(?:email:([a-z0-9_]{1,80})|(safety-email)|(safety-note))\]')


def email_tokens(value) -> str:
    """Formatted staff text with address placeholders filled in from the one block that holds each address, so no
    address is typed twice. Apply it before `rich` (which re-sanitizes and, while addresses are not live, turns
    mailto: links into plain text):
        [email:<block key>]  that block's address (for example [email:contact_email]);
        [safety-email]       the safety address safety_contact() picks (the primary address until the dedicated
                             one is live);
        [safety-note]        while the dedicated safety address is not live, its "being set up" note ('' once live).
    An unknown key or an invalid address prints nothing."""
    text = '' if value is None else str(value)
    if '[' not in text:
        return text
    try:
        blocks = get_blocks()
    except RuntimeError:
        return text
    sc = None

    def safety():
        nonlocal sc
        if sc is None:
            from .routes.trust import safety_contact   # trust imports this module, so import late
            sc = safety_contact()
        return sc

    def link(address: str) -> str:
        if not valid_email(address):
            return ''
        a = str(escape(address.strip()))
        return f'<a href="mailto:{a}">{a}</a>'

    def fill(m):
        if m.group(1):
            return link(str(blocks.get(m.group(1)) or ''))
        s = safety()
        if m.group(2):
            return link(s.get('email') or '')
        if s.get('dedicated'):
            return ''
        note = s.get('note') or ''
        if not emails_live():
            note = blocks.get('safety_address_pending_form') or note
        return str(escape(note))

    return _EMAIL_TOKEN.sub(fill, text)


def unlink_mailto(html: str) -> str:
    """Formatted text with every mailto: link turned into plain text (the address stays readable)."""
    return _MAILTO_LINK.sub(r'<span class="email-pending">\1</span>', html)


def url_ok(value, allow_relative: bool = True) -> str:
    """safe_url() for link blocks, plus the email switch: a mailto: link leads to the Contact form while off."""
    v = safe_url(value, allow_relative)
    if v[:7].lower() == 'mailto:' and not emails_live():
        from urllib.parse import unquote
        return contact_form_url(unquote(v[7:].split('?', 1)[0]))
    if v and hide_documents_link(v):   # no public documents: the Document Library has no link anywhere (app/features.py)
        return ''
    return v


def phone_href(number) -> str:
    if not isinstance(number, str):
        return ''
    digits = re.sub(r'[^\d+]', '', number)
    bare = re.sub(r'\D', '', digits)
    # Three-digit service codes (911, 988, 211, 311...) dial as they are; anything else needs a full number.
    if len(bare) == 3 and re.fullmatch(r'[2-9]11|988', bare) and digits == bare:
        return 'tel:' + bare
    if len(bare) < 7 or len(bare) > 15:
        return ''
    return 'tel:' + digits


def brand_text(value) -> Markup:
    """Escape plain staff text (a bio, an event description, a list item) and italicise FIRST.
    `{{ person.bio|brand_text }}`. Only for element content, never inside an attribute."""
    if value is None:
        return Markup('')
    html = value.__html__() if hasattr(value, '__html__') else str(escape(value))
    return Markup(brand_markup(html))


@lru_cache(maxsize=2048)
def _clean_cached(value: str) -> str:
    return brand_markup(clean_html(value))


def rich(value) -> Markup:
    """Re-sanitise staff HTML and mark it safe. The only way to print an html block. FIRST comes out italic.
    While WRRF email addresses are not live, mailto: links in the text print as plain text."""
    if value is None or value == '':
        return Markup('')
    html = _clean_cached(str(value))
    if 'mailto:' in html.lower() and not emails_live():
        html = unlink_mailto(html)
    return Markup(unlink_documents(html))


def md(value) -> Markup:
    html = brand_markup(render_markdown(value))
    if 'mailto:' in html.lower() and not emails_live():
        html = unlink_mailto(html)
    return Markup(unlink_documents(html))


def nl2br(value) -> Markup:
    if value is None:
        return Markup('')
    text = str(escape(value)).replace('\r\n', '\n').replace('\r', '\n')
    return Markup(brand_markup(text.strip('\n').replace('\n', '<br>\n')))


_asset_mtimes: dict[str, int] = {}


def asset(path: str) -> str:
    """URL of a file in public/assets with a ?v=<mtime> cache-buster."""
    path = (path or '').lstrip('/')
    if path.startswith('assets/'):
        path = path[7:]
    static = Path(current_app.static_folder)
    mtime = None if current_app.config.get('WRRF_PRODUCTION') is False else _asset_mtimes.get(path)
    if mtime is None:
        try:
            mtime = int(os.stat(static / path).st_mtime)
        except OSError:
            mtime = 0
        _asset_mtimes[path] = mtime
    base = current_app.static_url_path.rstrip('/') + '/' + path
    return f'{base}?v={mtime}' if mtime else base


def section_for(path: str) -> str | None:
    p = (path or '/').lower()
    for prefix, name in SECTION_PREFIXES:
        if p == prefix or p.startswith(prefix + '/'):
            return name
    return None


# ---------------------------------------------------------------- staff shortcuts on public pages
# Section of the site -> the Website Content group that holds its text (used when a page has no group of its own).
_SECTION_GROUPS = {'calgames': 'CalGames', 'conference': 'Conference', 'calendar': 'Calendar', 'volunteer': 'Volunteer',
                   'resources': 'Resources', 'about': 'About', 'store': 'Merch', 'contact': 'Contact'}


def _content_url(group: str, key: str = '', sub: str = '') -> str:
    """Staff > Website Content opened on `group` (and on the tab that holds block `key`, or the tab named `sub`)."""
    from .cms_store import slugify
    tab = ''
    try:
        from .routes.admin_content import SUBPAGES, subpage_of
        tabs = SUBPAGES.get(group) or []
        name = sub or (subpage_of(group, key) if key else '')
        if tabs and name and name != tabs[0][0]:
            tab = f'&sub={slugify(name)}'
    except Exception:
        pass
    return f'/staff/content?group={slugify(group)}{tab}'


def staff_edit_url(path, page_slug: str = '') -> str:
    """Where signed-in staff edit the public page at `path`: Staff > Website Content opened on the group (and tab)
    that holds the page's text, the custom pages list for /p/<slug>, '' for a staff page or a page with no group.
    The staff bar prints it as "Edit This Page" (partials/staffbar.html)."""
    p = '/' + str(path or '/').split('?', 1)[0].strip('/')
    if p == '/staff' or p.startswith('/staff/'):
        return ''
    if p.startswith('/p/'):
        return '/staff/pages'
    try:
        from . import content
        from .routes.admin_content import GROUP_URLS, SITE_WIDE_GROUPS, SUBPAGES
        for group, tabs in SUBPAGES.items():          # a group that spans several pages: the page's own tab
            for name, url, _prefixes in tabs:
                if url and url.split('?', 1)[0] == p:
                    return _content_url(group, sub=name)
        for suffix in ('description', 'title'):       # the group that holds the page's search description
            key = f'meta_{page_slug}_{suffix}' if page_slug else ''
            block = content.BY_KEY.get(key)
            if block and block.get('page'):
                return _content_url(block['page'], key=key)
        names = {str(b['page']).lower(): b['page'] for b in content.CONTENT_BLOCKS}
        for group, url in GROUP_URLS.items():
            if group not in SITE_WIDE_GROUPS and url.split('?', 1)[0] == p and group in names:
                return _content_url(names[group])
        group = _SECTION_GROUPS.get(section_for(p) or '')
        return _content_url(group) if group else ''
    except Exception:
        return ''


def feature_switch_url(key) -> str:
    """Staff > Website Content opened on the switch that publishes the hidden feature `key` (a toggle block), so a
    "preview, not published" note can link straight to it. Falls back to the Website Content page."""
    try:
        from .hidden_features import status
        return status(str(key or '')).get('toggle_url') or '/staff/content'
    except Exception:
        return '/staff/content'


def absolute_url(path: str) -> str:
    base = current_app.config.get('SITE_URL') or request.host_url.rstrip('/')
    if path.startswith(('http://', 'https://')):
        return path
    return base.rstrip('/') + '/' + path.lstrip('/')


# --------------------------------------------------------------------- render_page
def _slug(template: str) -> str:
    name = template.rsplit('/', 1)[-1]
    if name.endswith('.html'):
        name = name[:-5]
    return re.sub(r'[^a-z0-9]+', '_', name.lower()).strip('_')


def render_page(template: str, title_key: str | None = None, **ctx):
    """render_template plus page_title/meta_description from blocks meta_<slug>_title/_description.

    slug = title_key, or the template file name with '-' as '_' (pages/calgames-2026.html -> calgames_2026).
    Explicit page_title= / meta_description= in ctx win. `section=` sets nav_section."""
    blocks = get_blocks()
    slug = title_key or _slug(template)
    if not ctx.get('page_title'):
        ctx['page_title'] = blocks.get(f'meta_{slug}_title') or ctx.get('fallback_title') or SITE_NAME
    if not ctx.get('meta_description'):
        ctx['meta_description'] = blocks.get(f'meta_{slug}_description') or blocks.get('meta_default_description') or ''
    if 'section' in ctx and 'nav_section' not in ctx:
        ctx['nav_section'] = ctx['section']
    ctx.setdefault('page_slug', slug)
    return render_template(template, **ctx)


# ------------------------------------------------------------------ link previews
# Per section: (image block, built-in card). The block (app/content/og.py) holds the staff's choice; the built-in
# card is used when the block is empty, unsafe, or names a file that does not exist.
SHARE_IMAGES = {
    'calgames': ('og_calgames_image', '/assets/img/og/og-calgames.png'),
    'conference': ('og_conference_image', '/assets/img/og/og-conference.png'),
    None: ('og_default_image', '/assets/img/og/og-wrrf.png'),
}
LAST_RESORT_IMAGE = '/assets/img/social-avatar.png'


def _image_file(path: str) -> Path | None:
    """The file behind a site path under /assets/ or /media/, or None."""
    path = safe_media_path(path)
    if not path:
        return None
    try:
        if path.startswith('/media/'):
            from .media import media_dir
            return media_dir() / path[len('/media/'):].split('?', 1)[0]
        return Path(current_app.static_folder) / path[len('/assets/'):].split('?', 1)[0]
    except Exception:
        return None


@lru_cache(maxsize=64)
def _image_size_cached(file: str, mtime: float) -> tuple[int, int] | None:
    try:
        from PIL import Image
        with Image.open(file) as im:
            return int(im.size[0]), int(im.size[1])
    except Exception:
        return None


def image_size(path: str) -> tuple[int, int] | None:
    """(width, height) of an image on this site, or None when it is missing or unreadable."""
    file = _image_file(path)
    try:
        if file is None or not file.is_file():
            return None
        return _image_size_cached(str(file), file.stat().st_mtime)
    except OSError:
        return None


def share_image(blocks: dict, section: str | None) -> dict:
    """The link preview picture for a page: {'path', 'width', 'height', 'alt', 'card'}. Never fails: a missing file
    falls back to the built-in card for the section, then the WRRF card, then the square social avatar."""
    from . import content
    key, builtin = SHARE_IMAGES.get(section) or SHARE_IMAGES[None]
    candidates = []
    chosen = safe_media_path(blocks.get(key) or '')
    if chosen:
        candidates.append((chosen, blocks.get(key + '_alt') or ''))
    default_alt = content.DEFAULTS.get(key + '_alt', '')
    candidates.append((builtin, default_alt))
    if key != SHARE_IMAGES[None][0]:
        candidates.append((SHARE_IMAGES[None][1], content.DEFAULTS.get(SHARE_IMAGES[None][0] + '_alt', '')))
    for path, alt in candidates:
        size = image_size(path)
        if size:
            w, h = size
            wide = w >= 600 and h > 0 and w / h >= 1.4
            return {'path': path, 'width': w, 'height': h, 'alt': alt, 'card': 'summary_large_image' if wide else 'summary'}
    size = image_size(LAST_RESORT_IMAGE)
    return {'path': LAST_RESORT_IMAGE, 'width': size[0] if size else None, 'height': size[1] if size else None,
            'alt': f'{SITE_NAME} logo', 'card': 'summary'}


# ----------------------------------------------------------------- context processor
def inject_context() -> dict:
    today = pacific_today()
    blocks = get_blocks()
    from .social import feed_loading, social_accounts
    section = g.get('section') or section_for(request.path if request else '/')
    og = share_image(blocks, section)
    settings = current_app.config.get('WRRF_SETTINGS')
    return {
        'blocks': blocks,
        'lists': get_lists(),
        'current_user': current_user(),
        'site': {'name': SITE_NAME, 'short_name': 'WRRF', 'url': current_app.config.get('SITE_URL', ''),
                 'env': settings.env if settings else 'development'},
        'nav_section': section,
        'page_title': SITE_NAME,
        'meta_description': blocks.get('meta_default_description') or '',
        'canonical_url': absolute_url(request.path) if request else '',
        'og_image': absolute_url(og['path']),
        'og_image_width': og['width'],
        'og_image_height': og['height'],
        'og_image_alt': og['alt'],
        'twitter_card': og['card'],
        'now': today,          # templates read only the year
        'today': today,
        'social': social_accounts(blocks),
        'feed_loading': feed_loading(blocks),
    }


def init_app(app) -> None:
    app.context_processor(inject_context)
    env = app.jinja_env
    env.filters.update({
        'rich': rich, 'md': md, 'nl2br': nl2br, 'date_label': date_label, 'event_date_parts': event_date_parts,
        'file_size': file_size, 'initials': initials, 'url_ok': url_ok, 'media_ok': safe_media_path,
        'mailto': mailto, 'phone_href': phone_href, 'is_past': event_is_past, 'brand_text': brand_text,
        'email_link': email_link, 'email_label': email_label, 'email_tokens': email_tokens,
    })
    env.globals.update({
        'asset': asset, 'date_label': date_label, 'event_date_parts': event_date_parts, 'file_size': file_size,
        'initials': initials, 'phone_href': phone_href, 'mailto': mailto, 'safe_url': url_ok,
        'event_is_past': event_is_past, 'section_for': section_for, 'emails_live': emails_live,
        'email_link': email_link, 'email_label': email_label, 'contact_form_url': contact_form_url,
        'role_email': role_email, 'staff_edit_url': staff_edit_url, 'feature_switch_url': feature_switch_url,
    })
    env.trim_blocks = True
    env.lstrip_blocks = True
