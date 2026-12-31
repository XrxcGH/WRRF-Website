"""Content WRITE side and staff-managed collections (the read side is app/content_store.py).

Blocks (app/content/*.py define them; content_blocks stores staff values)
    validate_block(key, value) -> clean value            raises ValidationError
    save_block(key, value, user_id) -> clean value       audit + cache invalidation
    save_blocks({key: value}, user_id) -> [changed keys] validates every value first, then writes atomically
    save_list(key, rows, user_id) -> clean rows          rows validated against the block's schema
    list_add_row / list_remove_row / list_move_row(key, index, direction, user_id)
    reset_block(key, user_id)                            back to the code default (and its _alt partner)
    block_rows(page=None, q=None) -> rows with label, type, value, default, last edited by/at

Collections (all validate, audit and invalidate):
    events, people, doc categories, documents, gallery photos, sponsors, custom pages, contact messages

Read helpers for public templates (also registered as Jinja globals by init_app):
    get_published_pages(footer_only=False), get_page(slug), get_gallery(section=None, limit=None),
    get_sponsors(kind=None, section=None), get_people(kind)
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import date

from flask import current_app, has_app_context

from . import content, content_store, db, media
from . import queries as _queries
from .data.conference_data import pacific_today
from .sanitize import clean_html, no_dashes, safe_https_url, safe_media_path, safe_url

MAX_LIST_ROWS = 100
TEXT_MAX = 500
TEXTAREA_MAX = 8000
LINK_MAX = 2048
HTML_MAX = 60000
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
SLUG_RE = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
_CTRL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f​-‏  ‪-‮⁦-⁩]')
_PLAIN_SPACE = re.compile(r'[ \t\r\n\f\v\u2000-\u200a\u2028\u2029\u205f\u3000]+')   # any space except the no-break ones
DASHES = re.compile(r'\s*[–—]\s*')

EVENT_KINDS = {'calgames': 'CalGames', 'conference': 'WRRF Conference', 'workshop': 'Workshop', 'meeting': 'Meeting',
               'other': 'Other'}
PEOPLE_KINDS = {'board': 'Board of Directors', 'lead': 'Event and Program Leads', 'intern': 'Interns'}
SECTIONS = {'general': 'WRRF (General)', 'calgames': 'CalGames', 'conference': 'WRRF Conference'}
# Document status (owner item #6). 'reference' is the default for a new upload and shows no chip; 'draft' always shows
# its chip; 'filed' shows a neutral chip. Existing rows keep whatever value they hold (app/migrations/110_doc_status.py).
DOC_STATUSES = {'reference': 'Reference (no public chip)', 'draft': 'Draft for Board Adoption', 'adopted': 'Adopted',
                'filed': 'Filed', 'superseded': 'Superseded'}
DOC_STATUS_DEFAULT = 'reference'
SPONSOR_KINDS = {'sponsor': 'Sponsor', 'partner': 'Partner'}
RESERVED_SLUGS = {'staff', 'admin', 'media', 'assets', 'files', 'search', 'p', 'api', 'login', 'logout'}


class ValidationError(ValueError):
    """A staff-facing message, optionally tied to a form field."""

    def __init__(self, message: str, field: str | None = None, errors: dict | None = None):
        super().__init__(message)
        self.message = message
        self.field = field
        self.errors = errors or ({field: message} if field else {})


class NotFound(LookupError):
    """The record no longer exists."""


# ------------------------------------------------------------------------- helpers
def _now() -> str:
    return db.now_iso()


def invalidate() -> None:
    """Drop every cache that depends on staff content (blocks, search index)."""
    content_store.invalidate()
    try:
        from . import search
        fn = getattr(search, 'invalidate', None) or getattr(search, 'invalidate_index', None)
        if callable(fn):
            fn()
    except Exception:  # search is optional for the write side
        if has_app_context():
            current_app.logger.debug('search index invalidation skipped', exc_info=True)


def clean_text(value, max_len: int | None = TEXT_MAX) -> str:
    """One line of plain text: control characters removed, whitespace collapsed. A no-break space is kept: defaults
    use one to hold a pair together ("AB 506" with U+00A0), and a save that turned it into a plain space would
    mark an untouched block as edited."""
    if value is None:
        return ''
    v = unicodedata.normalize('NFC', str(value))
    v = _CTRL.sub('', v)
    v = _PLAIN_SPACE.sub(' ', v)
    return v[:max_len].strip(' ')


def clean_multiline(value, max_len: int | None = TEXTAREA_MAX) -> str:
    if value is None:
        return ''
    v = unicodedata.normalize('NFC', str(value)).replace('\r\n', '\n').replace('\r', '\n')
    v = _CTRL.sub('', v)
    lines = [ln.rstrip() for ln in v.split('\n')]
    v = re.sub(r'\n{3,}', '\n\n', '\n'.join(lines)).strip()
    return v[:max_len]


def valid_email(value: str) -> bool:
    return bool(value) and len(value) <= 254 and bool(EMAIL_RE.match(value))


def clean_email(value, label: str = 'Email', field: str | None = None, required: bool = False) -> str:
    v = clean_text(value, 254).lower() if value else ''
    if not v:
        if required:
            raise ValidationError(f'{label} is required.', field)
        return ''
    if v.startswith('mailto:'):
        v = v[7:]
    if not valid_email(v):
        raise ValidationError(f'{label}: enter a full email address, like name@example.org.', field)
    return v


def clean_link(value, label: str = 'Link', field: str | None = None, https_only: bool = False) -> str:
    raw = clean_text(value, LINK_MAX)
    if not raw:
        return ''
    if re.match(r'^(www\.)?[a-z0-9-]+(\.[a-z0-9-]+)+(/|$)', raw, re.I):
        raw = 'https://' + raw  # "wrrf.org/page" typed without the scheme
    v = safe_https_url(raw) if https_only else safe_url(raw)
    if not v:
        need = 'https://' if https_only else 'https://, mailto:, tel:, or / (a page on this site)'
        raise ValidationError(f'{label}: start it with {need}.', field)   # "Link: start it with https://..."
    return v


def clean_image_path(value, label: str = 'Image', field: str | None = None) -> str:
    raw = clean_text(value, 300)
    if not raw:
        return ''
    v = safe_media_path(raw)
    if not v:
        raise ValidationError(f'{label}: upload an image, or use a path that starts with /media/ or /assets/.', field)
    return v


def clean_toggle(value) -> str:
    if isinstance(value, bool):
        return 'on' if value else 'off'
    return 'on' if str(value or '').strip().lower() in ('on', '1', 'true', 'yes') else 'off'


def clean_bool(value) -> int:
    return 1 if clean_toggle(value) == 'on' else 0


def clean_int(value, default: int = 0, lo: int = -100000, hi: int = 100000) -> int:
    try:
        n = int(str(value).strip())
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, n))


def clean_date(value, label: str, field: str) -> str | None:
    v = clean_text(value, 20)
    if not v:
        return None
    if not DATE_RE.match(v):
        raise ValidationError(f'{label}: use the date picker or the form YYYY-MM-DD.', field)
    try:
        date.fromisoformat(v)
    except ValueError:
        raise ValidationError(f'{label}: that date does not exist.', field)
    return v


def clean_choice(value, choices, default: str) -> str:
    v = clean_text(value, 40)
    return v if v in choices else default


def slugify(value: str, max_len: int = 60) -> str:
    v = unicodedata.normalize('NFKD', str(value or '')).encode('ascii', 'ignore').decode('ascii').lower()
    v = re.sub(r'[^a-z0-9]+', '-', v).strip('-')
    return v[:max_len].strip('-')


def page_slug(value: str, max_len: int = 60) -> str:
    """slugify() for a custom page address: a long title is cut at the last whole word that fits, never inside one
    ("...and-building-access", not "...and-building-access-no"). One very long word is still cut at the limit."""
    full = slugify(value, 10_000)
    if len(full) <= max_len:
        return full
    cut = full[:max_len]
    if full[max_len] != '-' and '-' in cut and cut.rindex('-') >= max_len // 2:
        cut = cut[:cut.rindex('-')]
    return cut.strip('-')


def is_email_key(key: str) -> bool:
    """True when the text block (or list field) named `key` holds an email address: the name ends in _email and,
    for a block, its code default is an address or empty. "maillists_form_error_email" is the message shown for a
    bad address, not an address; checking it as one made every save of its page group fail."""
    if not key.endswith('_email'):
        return False
    b = content.BY_KEY.get(key)
    if b is None:
        return True          # a list field
    default = str(b.get('value') or '').strip().lower()
    return b['type'] == 'text' and (not default or valid_email(default))


def is_link_key(key: str) -> bool:
    """True when the text block (or list field) named `key` holds a link: the name ends in _url or _href and, for a
    block, its code default is a link or empty. "layout_ui_field_url" is the message shown under an incomplete web
    address, not a link; the name alone must not decide."""
    if not key.endswith(('_url', '_href')):
        return False
    b = content.BY_KEY.get(key)
    if b is None:
        return True          # a list field
    if b['type'] != 'text':
        return False         # url blocks are checked by their type
    default = str(b.get('value') or '').strip()
    if not default:
        return True
    try:
        return bool(clean_link(default))
    except ValidationError:
        return False


def _fits(value: str, max_len: int, label: str, field: str | None) -> str:
    """`value`, or an error when it is over the limit: text is never cut without telling the person who wrote it."""
    if len(value) > max_len:
        raise ValidationError(f'{label} is too long ({len(value):,} characters; the limit is {max_len:,}).', field)
    return value


def validate_field(ftype: str, value, label: str, field: str | None = None, key: str = '') -> str:
    """Validate one value of a block or list field by type. Returns the stored string."""
    if ftype == 'text':
        v = _fits(clean_text(value, None), TEXT_MAX, label, field)
        if is_email_key(key):
            return clean_email(v, label, field)
        if is_link_key(key):
            return clean_link(v, label, field)
        return _fits(no_dashes(v), TEXT_MAX, label, field)  # brand rule: ranges read "to", other en/em dashes become commas
    if ftype == 'textarea':
        return _fits(no_dashes(clean_multiline(value, None)), TEXTAREA_MAX, label, field)
    if ftype == 'html':
        raw = '' if value is None else str(value)
        if len(raw) > HTML_MAX:
            raise ValidationError(f'{label} is too long (more than {HTML_MAX:,} characters).', field)
        return no_dashes(clean_html(raw).strip(), html=True)
    if ftype == 'url':
        return clean_link(_fits(clean_text(value, None), LINK_MAX, label, field), label, field)
    if ftype == 'image':
        return clean_image_path(value, label, field)
    if ftype == 'toggle':
        return clean_toggle(value)
    return clean_text(value)


def _special_block_rules(key: str, value: str, label: str, field: str) -> str:
    """Rules that depend on what a block is used for, not only its type."""
    if key == 'contact_email' and not value:
        raise ValidationError('The primary contact email cannot be blank: every page footer links to it.', field)
    if key.startswith('social_') and key.endswith('_url') and value:
        from .social import PLATFORMS, https_url
        for p in PLATFORMS:
            if key == p.get('url_key'):
                if not https_url(value, p['hosts']):
                    hosts = ', '.join(p['hosts'][:2])
                    raise ValidationError(f'{label}: use the full https:// link to the {p["name"]} page ({hosts}).', field)
                return value if value.startswith('https://') else 'https://' + value
            if key == p.get('feed_key'):
                from .social import FEED_PROVIDERS, feed_widget_url
                if not feed_widget_url(value):
                    raise ValidationError(f'{label}: use the https:// widget link from a supported feed service '
                                          f'({", ".join(FEED_PROVIDERS[:4])} and similar).', field)
    if key.endswith('_feed_id') and value and not re.fullmatch(r'[A-Za-z0-9_-]{10,64}', value):
        raise ValidationError(f'{label}: paste only the ID (letters, digits, - and _), not a whole link.', field)
    if key == 'social_feed_loading' and value not in ('click', 'auto'):
        raise ValidationError(f'{label}: use "click" or "auto".', field)
    return value


# ------------------------------------------------------------- html blocks for people
# Staff edit formatted (html) blocks as text, not as markup: entities show as the characters they stand for,
# and a block made only of plain paragraphs is shown as paragraphs separated by an empty line. Saving puts the
# <p> tags back. Blocks with lists, headings or tables are shown as cleaned HTML (still without entities).
_EDIT_BLOCK_TAGS = re.compile(r'<\s*(?:p|ul|ol|li|h[1-6]|table|thead|tbody|tr|td|th|blockquote|div|figure|pre|dl|dt|dd|hr)\b',
                              re.I)
_PLAIN_PARAS = re.compile(r'(?:\s*<p>(?:(?!</?p[\s>/]).)*?</p>)+\s*', re.S)


def _show_amp(html: str) -> str:
    """'&amp;' -> '&' unless that would turn the text into another entity ('&amp;lt;' stays)."""
    return re.sub(r'&amp;(?![#A-Za-z0-9]+;)', '&', html)


def html_for_editing(value, paragraphs: bool = True) -> tuple[str, bool]:
    """(text shown in the editor, shown as paragraphs). Pass the second value back to html_from_editing()."""
    clean = _show_amp(clean_html(value or '').strip())
    if paragraphs and clean and _PLAIN_PARAS.fullmatch(clean) \
            and not _EDIT_BLOCK_TAGS.search(re.sub(r'</?p>', '', clean)):
        paras = re.findall(r'<p>(.*?)</p>', clean, re.S)
        text = '\n\n'.join(re.sub(r'\s*<br\s*/?>\s*', '\n', re.sub(r'\s+', ' ', p).strip()) for p in paras)
        return text, True
    return clean, False


def html_from_editing(text, as_paragraphs: bool) -> str:
    """The HTML to validate for text from the editor. Paragraph mode wraps each paragraph (separated by an empty
    line) in <p> and keeps single line breaks as <br>, unless the person typed block markup themselves."""
    raw = '' if text is None else str(text).replace('\r\n', '\n').replace('\r', '\n')
    if not as_paragraphs or _EDIT_BLOCK_TAGS.search(raw):
        return raw
    paras = [p.strip() for p in re.split(r'\n[ \t]*\n', raw) if p.strip()]
    return ''.join('<p>' + re.sub(r'[ \t]*\n[ \t]*', '<br>', p) + '</p>' for p in paras)


def html_equivalent(a, b) -> bool:
    """True when two html values render the same (entities, whitespace between tags and runs of spaces aside)."""
    def norm(v) -> str:
        s = clean_html(v or '')
        s = re.sub(r'>\s+<', '><', s)
        return re.sub(r'\s+', ' ', s).strip()
    return norm(a) == norm(b)


# ---------------------------------------------------------------------- page groups
# The staff content groups follow the public navigation (Home, About, CalGames, Conference, Resources, Volunteer,
# Calendar, Merch, Contact), then the site-wide groups. Groups not named here keep their order at the end.
GROUP_ORDER = ('Home', 'About', 'CalGames', 'Conference', 'Resources', 'Volunteer', 'Calendar', 'Merch', 'Store',
               'Contact', 'Global', 'Social media', 'Privacy', 'Search and errors', 'Staff Sign-In', 'Custom Pages')


# Page-group names as staff read them (Title Case). The stored names stay as they are: they are keys.
GROUP_TITLES = {'Social media': 'Social Media', 'Search and errors': 'Search and Errors'}


def group_title(name) -> str:
    return GROUP_TITLES.get(name, name)


def ordered_groups(pages) -> list[str]:
    pages = list(dict.fromkeys(pages))
    rank = {name.lower(): i for i, name in enumerate(GROUP_ORDER)}
    return sorted(pages, key=lambda p: (rank.get(p.lower(), len(GROUP_ORDER)), pages.index(p)))


# ---------------------------------------------------------------------- block meta
def block_def(key: str) -> dict:
    b = content.BY_KEY.get(key)
    if b is None:
        raise ValidationError('That content block does not exist (it may have been removed in an update).')
    return b


def alt_key(key: str) -> str:
    return key + '_alt'


def is_alt_partner(key: str) -> bool:
    """True for '<image>_alt' text blocks: the editor shows them inside their image block."""
    if not key.endswith('_alt'):
        return False
    base = content.BY_KEY.get(key[:-4])
    return bool(base and base['type'] == 'image')


def validate_block(key: str, value) -> str:
    b = block_def(key)
    if b['type'] == 'list':
        raise ValidationError(f'{b["label"]} is a list; save it with save_list().')
    field = 'b.' + key
    v = validate_field(b['type'], value, b['label'], field, key)
    return _special_block_rules(key, v, b['label'], field)


def _current_raw(key: str) -> str | None:
    row = db.get('SELECT value FROM content_blocks WHERE key = ?', [key])
    return row['value'] if row else None


# Content that decides where safety messages go and which messages count as one: the safety address and its switch,
# the primary address and its switch (used until the safety address is live), and the topics of the contact form.
SAFETY_SETTINGS = ('contact_safety_email', 'safety_address_live', 'contact_email', 'emails_live', 'contact_form_topics')


def can_edit_block(key: str, role: str | None) -> bool:
    return key not in SAFETY_SETTINGS or role in SAFETY_READERS


def _check_block_access(key: str, user_id: int | None) -> None:
    """Every staff write of a block passes here. No user id means the site itself (upgrades, commands)."""
    if user_id and not can_edit_block(key, db.scalar('SELECT role FROM users WHERE id = ?', [user_id])):
        raise ValidationError(f'{content.BY_KEY[key]["label"]}: only administrators can change this, because it '
                              'decides who receives safety messages.', 'b.' + key)


def _write_block(key: str, stored: str, user_id: int | None) -> None:
    _check_block_access(key, user_id)
    b = content.BY_KEY[key]
    cur = db.run('UPDATE content_blocks SET value = ?, updated_at = ?, updated_by = ? WHERE key = ?',
                 [stored, _now(), user_id or 0, key])
    if cur.rowcount == 0:
        db.run('INSERT INTO content_blocks (key, page, label, type, value, hint, sort, updated_at, updated_by) '
               'VALUES (?,?,?,?,?,?,?,?,?)',
               [key, b['page'], b['label'], b['type'], stored, b.get('hint'), b.get('sort') or 0, _now(), user_id or 0])


# ------------------------------------------------------- two people editing at once
# Every form carries a short fingerprint of what it was filled with. On save it tells apart what this person changed,
# what somebody else changed in the meantime, and what both changed, so one save never undoes another in silence.
def _digest(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _canon_field(ftype: str, value, key: str) -> str:
    """The value as an untouched form field sends it back and a save would store it."""
    try:
        v = validate_field(ftype, value, '', None, key)
    except ValidationError:       # an old value today's rules refuse: compare the text itself
        v = str(value or '').strip()
    return re.sub(r'\s+', ' ', re.sub(r'>\s+<', '><', v)).strip() if ftype == 'html' else v


def _canon(key: str, value):
    b = block_def(key)
    if b['type'] != 'list':
        return _canon_field(b['type'], value, key)
    schema = b.get('schema') or []
    rows = [{f['name']: _canon_field(f.get('type') or 'text', r.get(f['name']), f['name']) for f in schema}
            for r in value or [] if isinstance(r, dict)]
    return [r for r in rows if any(v for k, v in r.items() if not _is_toggle(schema, k))]


def block_base(key: str, value) -> str:
    """The fingerprint of one block's value (the rows themselves for a list)."""
    return _digest(_canon(key, value))


def _current_value(key: str):
    if block_def(key)['type'] == 'list':
        return _stored_list(key)
    raw = _current_raw(key)
    return content.stored_default(key) if raw is None else raw


def _conflict_text(key: str, current) -> str:
    b = content.BY_KEY[key]
    lead = f'{b["label"]}: someone else changed this after you opened the page.'
    if b['type'] in ('list', 'image'):
        return f'{lead} Your version is still here. Save again to replace theirs.'
    text = ' '.join(re.sub(r'<[^>]+>', ' ', str(current or '')).split())
    text = text[:120].rstrip() + ('...' if len(text) > 120 else '')
    now = f'It now reads "{text}".' if text else 'It is now empty.'
    return f'{lead} {now} Your version is still here. Save again to replace theirs.'


def concurrent_changes(values: dict, lists: dict, bases: dict) -> tuple[set[str], dict[str, str]]:
    """(keys somebody else changed since the form was opened, {field: message} for those this person changed too,
    to something else). A key without a fingerprint (a script, an old form) is never reported."""
    theirs: set[str] = set()
    conflicts: dict[str, str] = {}
    for key, value in [*values.items(), *lists.items()]:
        base = bases.get(key)
        if not base:
            continue
        current = _current_value(key)
        now = block_base(key, current)
        if now == base:
            continue
        theirs.add(key)
        mine = block_base(key, value)
        if mine not in (base, now):
            conflicts[('l.' if key in lists else 'b.') + key] = _conflict_text(key, current)
    return theirs, conflicts


# What one record's edit form holds: the fields a stale save would overwrite, with the words staff know them by.
_VERSIONED = {
    'events': ('event', {'title': 'title', 'kind': 'kind', 'starts_on': 'start date', 'ends_on': 'end date',
                         'date_label': 'date text', 'location': 'venue', 'description': 'description', 'url': 'link',
                         'status': 'status', 'featured': 'featured', 'sort': 'order'}),
    'people': ('person', {'kind': 'group', 'name': 'name', 'role': 'role', 'bio': 'bio', 'email': 'email',
                          'is_lead': 'lead', 'sort': 'order', 'active': 'shown or hidden', 'photo': 'photo'}),
    'pages': ('page', {'title': 'title', 'slug': 'address', 'summary': 'summary', 'body': 'page text',
                       'hero_alt': 'image description', 'published': 'published', 'show_in_footer': 'footer link',
                       'sort': 'order', 'hero_image': 'header image'}),
    'sponsors': ('sponsor or partner', {'name': 'name', 'kind': 'kind', 'tier': 'level', 'section': 'section',
                                        'logo_alt': 'logo description', 'url': 'website', 'sort': 'order',
                                        'active': 'shown or hidden', 'logo': 'logo'}),
    'gallery_photos': ('photo', {'alt': 'description', 'caption': 'caption', 'credit': 'credit', 'section': 'section',
                                 'taken_on': 'date taken', 'sort': 'order', 'active': 'shown or hidden',
                                 'image': 'image'}),
    'documents': ('document', {'title': 'title', 'description': 'description', 'category_id': 'folder',
                               'visibility': 'who can see it', 'status': 'status', 'adopted_on': 'adoption date',
                               'original_name': 'file name', 'stored_name': 'file'}),
    'doc_categories': ('folder', {'name': 'name', 'description': 'description'}),
    'users': ('account', {'name': 'name', 'email': 'email', 'role': 'role', 'active': 'can sign in'}),
}


class StaleEdit(ValidationError):
    """The record changed after this person opened its form."""


def row_version(table: str, record_id) -> str:
    """The fingerprint an edit form carries as _version ('' for a record that does not exist yet)."""
    _noun, fields = _VERSIONED[table]
    row = db.get(f'SELECT {", ".join(fields)} FROM {table} WHERE id = ?', [clean_int(record_id, -1)])
    return _digest([row[f] for f in fields]) if row else ''


def check_version(table: str, record_id, form) -> None:
    """Refuse a save from a form that was opened before somebody else saved the record. A form without a fingerprint
    (a script, the one-click buttons) passes. Called again inside the write transaction, so two saves at the same
    moment cannot both pass."""
    sent = form.get('_version')
    if not sent or sent == row_version(table, record_id):
        return
    noun, fields = _VERSIONED[table]
    row = db.get(f'SELECT {", ".join(fields)} FROM {table} WHERE id = ?', [clean_int(record_id, -1)])
    if not row:
        raise NotFound(f'That {noun} no longer exists.')

    def same(name) -> bool:
        a, b = str(form.get(name) or '').split(), str(row[name] or '').split()
        return a == b or {''.join(a), ''.join(b)} <= {'', '0'} or (name in _FLAGS and clean_bool(form.get(name)) == clean_bool(row[name]))
    differ = [words for name, words in fields.items() if form.get(name) is not None and not same(name)]
    detail = f' Your version differs from theirs in: {", ".join(differ)}.' if differ else ''
    raise StaleEdit(f'Someone else saved this {noun} after you opened it, so nothing was saved.{detail} '
                    'Your version is still here. Save again to replace theirs, or open it again to see theirs.')


_FLAGS = ('featured', 'is_lead', 'active', 'published', 'show_in_footer')


def save_block(key: str, value, user_id: int | None) -> str:
    clean = validate_block(key, value)
    with db.transaction():
        _write_block(key, clean, user_id)
        db.audit(user_id, 'content_updated', key)
    invalidate()
    return clean


def save_blocks(values: dict, user_id: int | None, lists: dict | None = None, bases: dict | None = None,
                problems: dict | None = None) -> list[str]:
    """Validate every value (and list) first; write only the ones that changed, in one transaction.

    `bases` {key: block_base of the value the form was opened with}: checked again inside the transaction, so a change
    that lands between the caller's concurrent_changes() and the write is not overwritten either. `problems`: errors
    the caller already found, reported together with the ones found here.

    Returns the changed keys. Raises ValidationError with .errors {field: message} for every problem."""
    errors: dict[str, str] = dict(problems or {})
    clean: dict[str, str] = {}
    for key, value in values.items():
        try:
            clean[key] = validate_block(key, value)
        except ValidationError as exc:
            errors[exc.field or ('b.' + key)] = exc.message
    clean_lists: dict[str, list] = {}
    for key, rows in (lists or {}).items():
        try:
            clean_lists[key] = validate_list(key, rows)
        except ValidationError as exc:
            errors.update(exc.errors or {('l.' + key): exc.message})
    # image blocks need alt text when an image is set
    for key, v in clean.items():
        b = content.BY_KEY[key]
        if b['type'] == 'image' and v and alt_key(key) in content.BY_KEY:
            alt = clean.get(alt_key(key), None)
            if alt is None:
                alt = content_store.block(alt_key(key), '')
            if not alt:
                errors['b.' + alt_key(key)] = (f'{b["label"]}: describe the image in a few words for people who '
                                               'cannot see it.')
    for key, v in clean.items():
        if content.BY_KEY[key]['type'] == 'image' and _missing_media(v, _current_raw(key)):
            errors.setdefault('b.' + key, f'{content.BY_KEY[key]["label"]}: there is no picture at that address. '
                                          'Choose the picture again, or clear the address.')
    for key, rows in (lists or {}).items():
        for f in list_schema(key):
            if f.get('type') != 'image':
                continue
            for i, row in enumerate(rows):
                if _missing_media(str(row.get(f['name']) or '').strip(), _current_raw(key)):
                    errors.setdefault(f'l.{key}.{i}.{f["name"]}', f'{content.BY_KEY[key]["label"]}, item {i + 1}: there '
                                      'is no picture at that address. Press Remove image, then choose the picture again.')
    if errors:
        first = next(iter(errors.values()))
        raise ValidationError(first if len(errors) == 1 else f'{len(errors)} fields need attention. {first}',
                              next(iter(errors)), errors)
    changed: list[str] = []
    with db.transaction():
        if bases:
            theirs, late = concurrent_changes(clean, clean_lists, bases)
            if late:
                raise ValidationError(next(iter(late.values())), next(iter(late)), late)
            for key in theirs:       # changed by somebody else only: leave it as it is
                clean.pop(key, None)
                clean_lists.pop(key, None)
        for key, v in clean.items():
            current = _current_raw(key)
            is_html = content.BY_KEY[key]['type'] == 'html'
            if current is not None and (current == v or (is_html and html_equivalent(current, v))):
                continue   # unchanged: an untouched block keeps following its code default
            default = content.stored_default(key)
            if current is None and (v == default or (is_html and html_equivalent(default, v))):
                continue
            _write_block(key, v, user_id)
            changed.append(key)
        for key, rows in clean_lists.items():
            stored = json.dumps(rows, ensure_ascii=False)
            current = _current_raw(key)
            if current is None:
                current = content.stored_default(key)   # no row yet: the page shows the code default
            if _same_list(current, rows, list_schema(key)):
                continue   # unchanged: an untouched list keeps following its code default
            _write_block(key, stored, user_id)
            changed.append(key)
        for key in changed:
            db.audit(user_id, 'content_updated', key)
    if changed:
        invalidate()
    return changed


def _missing_media(path: str, stored) -> bool:
    """True for a new /media address with no file behind it. One already stored does not stop the other fields."""
    if not path.startswith('/media/') or path in str(stored or ''):
        return False
    name = media.name_from_path(path)
    return not name or not (media.media_dir() / name).is_file()


def _same_list(stored: str, rows: list, schema: list | None = None) -> bool:
    try:
        old = json.loads(stored or '[]')
    except ValueError:
        return False
    if old == rows:
        return True
    if not schema or not isinstance(old, list) or len(old) != len(rows):
        return False
    # Compare field by field through the schema. A default row may leave an optional field out ("as_of", "source")
    # while the form always sends it as an empty string: a missing field and an empty one are the same value, and
    # a missing on/off field is off. Without this, saving an untouched page "changed" such a list, marked it
    # staff-edited and stopped it from following later default updates.
    for a, b in zip(old, rows):
        if not isinstance(a, dict) or not isinstance(b, dict):
            return False
        for f in schema:
            name, ftype = f['name'], f.get('type') or 'text'
            va, vb = a.get(name), b.get(name)
            if ftype == 'toggle':
                va, vb = clean_toggle(va), clean_toggle(vb)
            else:
                va, vb = ('' if va is None else str(va)), ('' if vb is None else str(vb))
            if va != vb and not (ftype == 'html' and html_equivalent(va, vb)):
                return False
    return True


# --------------------------------------------------------------------------- lists
def list_schema(key: str) -> list[dict]:
    b = block_def(key)
    if b['type'] != 'list':
        raise ValidationError(f'{b["label"]} is not a list.')
    return b.get('schema') or []


def validate_list(key: str, rows, keep_blank: bool = False) -> list[dict]:
    schema = list_schema(key)
    label = content.BY_KEY[key]['label']
    if not isinstance(rows, list):
        raise ValidationError(f'{label}: the list could not be read.', 'l.' + key)
    if len(rows) > MAX_LIST_ROWS:
        raise ValidationError(f'{label}: a list can hold at most {MAX_LIST_ROWS} items.', 'l.' + key)
    out: list[dict] = []
    errors: dict[str, str] = {}
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            continue
        clean_row = {}
        for f in schema:
            name, ftype = f['name'], f.get('type') or 'text'
            field = f'l.{key}.{i}.{name}'
            try:
                clean_row[name] = validate_field(ftype, row.get(name, ''), f'{label}, item {i + 1}, {f.get("label") or name}',
                                                 field, name)
            except ValidationError as exc:
                errors[field] = exc.message
                clean_row[name] = str(row.get(name, '') or '')
        # image fields need their alt partner (a field named <name>_alt) when one exists in the schema
        names = {f['name'] for f in schema}
        for f in schema:
            if f.get('type') == 'image' and clean_row.get(f['name']) and (f['name'] + '_alt') in names \
                    and not clean_row.get(f['name'] + '_alt'):
                errors[f'l.{key}.{i}.{f["name"]}_alt'] = (f'{label}, item {i + 1}: describe the image for people who '
                                                         'cannot see it.')
        if keep_blank or any(v for k, v in clean_row.items() if not _is_toggle(schema, k)):
            out.append(clean_row)  # rows with nothing filled in are dropped on save
    if errors:
        first = next(iter(errors.values()))
        raise ValidationError(first, next(iter(errors)), errors)
    return out


def _is_toggle(schema, name) -> bool:
    return any(f['name'] == name and f.get('type') == 'toggle' for f in schema)


def _stored_list(key: str) -> list[dict]:
    raw = _current_raw(key)
    if raw is None:
        return content.default_list(key)
    try:
        value = json.loads(raw or '[]')
    except ValueError:
        return content.default_list(key)
    return [r for r in value if isinstance(r, dict)] if isinstance(value, list) else content.default_list(key)


def save_list(key: str, rows, user_id: int | None) -> list[dict]:
    clean = validate_list(key, rows)
    with db.transaction():
        _write_block(key, json.dumps(clean, ensure_ascii=False), user_id)
        db.audit(user_id, 'content_updated', key)
    invalidate()
    return clean


def _blank_row(key: str) -> dict:
    return {f['name']: ('off' if f.get('type') == 'toggle' else '') for f in list_schema(key)}


def list_add_row(key: str, user_id: int | None, row: dict | None = None, rows: list | None = None) -> int:
    """Append a row (blank, or `row`). Blank rows are kept so staff can fill them in. Returns its index."""
    current = rows if rows is not None else _stored_list(key)
    if len(current) >= MAX_LIST_ROWS:
        raise ValidationError(f'A list can hold at most {MAX_LIST_ROWS} items.')
    new = dict(_blank_row(key))
    if row:
        new.update(row)
    clean = validate_list(key, list(current) + [new], keep_blank=True)
    with db.transaction():
        _write_block(key, json.dumps(clean, ensure_ascii=False), user_id)
        db.audit(user_id, 'content_list_row_added', key)
    invalidate()
    return len(clean) - 1


def list_remove_row(key: str, index: int, user_id: int | None, rows: list | None = None) -> dict:
    current = list(rows if rows is not None else _stored_list(key))
    if not 0 <= index < len(current):
        raise ValidationError('That item is no longer in the list. Reload the page.')
    removed = current.pop(index)
    with db.transaction():
        _write_block(key, json.dumps(current, ensure_ascii=False), user_id)
        db.audit(user_id, 'content_list_row_removed', f'{key} #{index + 1}')
    invalidate()
    return removed


def list_move_row(key: str, index: int, direction: str, user_id: int | None, rows: list | None = None) -> int:
    """Move a row up or down (also 'top'/'bottom'). Returns the new index."""
    current = list(rows if rows is not None else _stored_list(key))
    if not 0 <= index < len(current):
        raise ValidationError('That item is no longer in the list. Reload the page.')
    target = {'up': index - 1, 'down': index + 1, 'top': 0, 'bottom': len(current) - 1}.get(direction)
    if target is None:
        raise ValidationError('Unknown move.')
    target = max(0, min(len(current) - 1, target))
    if target == index:
        return index
    row = current.pop(index)
    current.insert(target, row)
    with db.transaction():
        _write_block(key, json.dumps(current, ensure_ascii=False), user_id)
        db.audit(user_id, 'content_list_reordered', key)
    invalidate()
    return target


def reset_block(key: str, user_id: int | None) -> list[str]:
    """Return a block (and an image's alt partner) to the code default. Marks it untouched again."""
    block_def(key)
    _check_block_access(key, user_id)
    keys = [key]
    if content.BY_KEY[key]['type'] == 'image' and alt_key(key) in content.BY_KEY:
        keys.append(alt_key(key))
    old_image = _current_raw(key) if content.BY_KEY[key]['type'] == 'image' else None
    with db.transaction():
        for k in keys:
            default = content.stored_default(k)
            cur = db.run('UPDATE content_blocks SET value = ?, updated_at = ?, updated_by = NULL WHERE key = ?',
                         [default, _now(), k])
            if cur.rowcount == 0:
                b = content.BY_KEY[k]
                db.run('INSERT INTO content_blocks (key, page, label, type, value, hint, sort, updated_at, updated_by) '
                       'VALUES (?,?,?,?,?,?,?,?,NULL)', [k, b['page'], b['label'], b['type'], default, b.get('hint'),
                                                         b.get('sort') or 0, _now()])
        db.audit(user_id, 'content_reset', key)
    invalidate()
    if old_image:
        media.delete_media(old_image)
    return keys


def set_block_image(key: str, file, alt: str | None, user_id: int | None) -> dict:
    """Upload an image for an image block (and set its alt text when given)."""
    b = block_def(key)
    if b['type'] != 'image':
        raise ValidationError(f'{b["label"]} is not an image.')
    alt_text = clean_text(alt, 300) if alt is not None else content_store.block(alt_key(key), '')
    if alt_key(key) in content.BY_KEY and not alt_text:
        raise ValidationError(f'{b["label"]}: describe the image in a few words for people who cannot see it.',
                              'b.' + alt_key(key))
    try:
        saved = media.save_image(file, alt=alt_text, purpose=key, user_id=user_id)
    except media.MediaError as exc:
        raise ValidationError(f'{b["label"]}: {exc}', 'b.' + key + '.file')
    old = _current_raw(key)
    with db.transaction():
        _write_block(key, saved['url'], user_id)
        if alt_key(key) in content.BY_KEY and alt is not None:
            _write_block(alt_key(key), alt_text, user_id)
        db.audit(user_id, 'content_image_uploaded', key)
    invalidate()
    if old and old != saved['url']:
        media.delete_media(old)
    return saved


def block_rows(page: str | None = None, q: str | None = None) -> list[dict]:
    """Block definitions merged with stored values and who edited them last (for the staff editor)."""
    stored = {r['key']: r for r in db.all(
        'SELECT b.key, b.value, b.updated_at, b.updated_by, u.name AS updated_by_name '
        'FROM content_blocks b LEFT JOIN users u ON u.id = b.updated_by')}
    needle = (q or '').strip().lower()
    out = []
    for b in content.CONTENT_BLOCKS:
        if page and b['page'] != page:
            continue
        row = stored.get(b['key']) or {}
        raw = row.get('value')
        if b['type'] == 'list':
            value = _stored_list(b['key'])
        else:
            value = raw if raw is not None else b['value']
        default = content.stored_default(b['key']) if b['type'] != 'list' else json.dumps(b['value'], ensure_ascii=False)
        stored_value = raw if raw is not None else default
        item = {
            'key': b['key'], 'page': b['page'], 'label': b['label'], 'type': b['type'], 'hint': b.get('hint'),
            'sort': b.get('sort') or 0,
            'schema': b.get('schema') or [], 'value': value, 'default': b['value'],
            'is_default': stored_value == default,
            'edited': bool(row.get('updated_by')),
            'updated_at': row.get('updated_at') if row.get('updated_by') else None,
            'updated_by_name': row.get('updated_by_name') if row.get('updated_by') else None,
        }
        if needle:
            hay = ' '.join([b['key'], b['label'], b['page'], b.get('hint') or '',
                            json.dumps(value, ensure_ascii=False) if b['type'] == 'list' else str(value)]).lower()
            if needle not in hay:
                continue
        out.append(item)
    return out


def block_rows_raw(keys) -> list[str]:
    """Stored raw values (JSON for lists) of the given keys; missing rows are skipped."""
    keys = [k for k in keys if k]
    if not keys:
        return []
    marks = ','.join('?' * len(keys))
    return [r['value'] or '' for r in db.all(f'SELECT value FROM content_blocks WHERE key IN ({marks})', keys)]


def edited_block_count() -> int:
    return int(db.scalar('SELECT COUNT(*) FROM content_blocks WHERE updated_by IS NOT NULL', default=0) or 0)


# ------------------------------------------------------------------------------ events
def _event_values(form) -> dict:
    errors = {}
    title = clean_text(form.get('title'), 200)
    if not title:
        errors['title'] = 'Give the event a title.'
    try:
        starts = clean_date(form.get('starts_on'), 'Start date', 'starts_on')
    except ValidationError as exc:
        errors[exc.field] = exc.message
        starts = None
    try:
        ends = clean_date(form.get('ends_on'), 'End date', 'ends_on')
    except ValidationError as exc:
        errors[exc.field] = exc.message
        ends = None
    if ends and not starts:
        errors['starts_on'] = 'Add a start date, or clear the end date.'
    if starts and ends and ends < starts:
        errors['ends_on'] = 'The end date is before the start date.'
    try:
        url = clean_link(form.get('url'), 'Link', 'url')
    except ValidationError as exc:
        errors[exc.field] = exc.message
        url = ''
    label = DASHES.sub(' to ', clean_text(form.get('date_label'), 120))
    if errors:
        first = next(iter(errors.values()))
        raise ValidationError(first, next(iter(errors)), errors)
    from .views import date_label as _label
    if starts and label == _label({'starts_on': starts, 'ends_on': ends}):
        label = ''          # automatic text is never stored: an empty box means "built from the dates"
    return {
        'title': title, 'kind': clean_choice(form.get('kind'), EVENT_KINDS, 'other'),
        'starts_on': starts, 'ends_on': ends if ends != starts else ends,
        'date_label': label, 'location': clean_text(form.get('location'), 200),
        'description': clean_multiline(form.get('description'), 2000), 'url': url,
        'status': 'past' if form.get('status') == 'past' else 'upcoming',
        'featured': clean_bool(form.get('featured')), 'sort': clean_int(form.get('sort')),
    }


EVENT_FIELDS = ('title', 'kind', 'starts_on', 'ends_on', 'date_label', 'location', 'description', 'url', 'status',
                'featured', 'sort')


def list_events() -> list[dict]:
    return db.all("SELECT * FROM events ORDER BY (status = 'past'), (starts_on IS NULL) ASC, "
                  "CASE WHEN status = 'past' THEN NULL ELSE starts_on END ASC, starts_on DESC, sort ASC, id ASC")


def get_event(event_id) -> dict:
    row = db.get('SELECT * FROM events WHERE id = ?', [clean_int(event_id, -1)])
    if not row:
        raise NotFound('That event no longer exists.')
    return row


def create_event(form, user_id) -> int:
    v = _event_values(form)
    cols = ', '.join(EVENT_FIELDS)
    with db.transaction():
        cur = db.run(f'INSERT INTO events ({cols}, updated_at, updated_by) VALUES ({", ".join("?" * len(EVENT_FIELDS))}, ?, ?)',
                     [v[c] for c in EVENT_FIELDS] + [_now(), user_id])
        db.audit(user_id, 'event_created', v['title'])
    invalidate()
    return cur.lastrowid


def update_event(event_id, form, user_id) -> dict:
    ev = get_event(event_id)
    check_version('events', ev['id'], form)
    v = _event_values(form)
    old_start, old_end = ev['starts_on'] or None, ev['ends_on'] or ev['starts_on'] or None
    if ((v['starts_on'], v['ends_on'] or v['starts_on']) != (old_start, old_end)
            and v['date_label'] == DASHES.sub(' to ', clean_text(ev['date_label'], 120))):
        v['date_label'] = ''      # new dates and text nobody edited: the old words would name the old dates
    sets = ', '.join(f'{c} = ?' for c in EVENT_FIELDS)
    with db.transaction():
        check_version('events', ev['id'], form)
        db.run(f'UPDATE events SET {sets}, updated_at = ?, updated_by = ? WHERE id = ?',
               [v[c] for c in EVENT_FIELDS] + [_now(), user_id, ev['id']])
        db.audit(user_id, 'event_updated', v['title'])
    invalidate()
    return v


def delete_event(event_id, user_id) -> dict:
    ev = get_event(event_id)
    with db.transaction():
        db.run('DELETE FROM events WHERE id = ?', [ev['id']])
        db.audit(user_id, 'event_deleted', ev['title'])
    invalidate()
    return ev


# ------------------------------------------------------------------------------ people
def _person_values(form) -> dict:
    errors = {}
    name = clean_text(form.get('name'), 120)
    if not name:
        errors['name'] = 'Enter the person\'s name.'
    try:
        email = clean_email(form.get('email'), 'Public email', 'email')
    except ValidationError as exc:
        errors[exc.field] = exc.message
        email = ''
    if errors:
        first = next(iter(errors.values()))
        raise ValidationError(first, next(iter(errors)), errors)
    return {
        'kind': clean_choice(form.get('kind'), PEOPLE_KINDS, 'board'), 'name': name,
        'role': clean_text(form.get('role'), 120), 'bio': clean_multiline(form.get('bio'), 1500), 'email': email,
        'is_lead': clean_bool(form.get('is_lead')), 'sort': clean_int(form.get('sort')),
        'active': clean_bool(form.get('active')),
    }


def _last_person_sort(kind: str) -> int:
    return int(db.scalar('SELECT COALESCE(MAX(sort), 0) + 10 FROM people WHERE kind = ?', [kind], 0) or 0)


PERSON_FIELDS = ('kind', 'name', 'role', 'bio', 'email', 'is_lead', 'sort', 'active')


def list_people(kind: str | None = None) -> list[dict]:
    if kind:
        return db.all('SELECT * FROM people WHERE kind = ? ORDER BY sort ASC, id ASC', [kind])
    return db.all('SELECT * FROM people ORDER BY kind ASC, sort ASC, id ASC')


def get_person(person_id) -> dict:
    row = db.get('SELECT * FROM people WHERE id = ?', [clean_int(person_id, -1)])
    if not row:
        raise NotFound('That person is no longer listed.')
    return row


def _photo_upload(file, name: str, user_id) -> str | None:
    if not media.has_file(file):
        return None
    try:
        return media.save_image(file, alt=name, purpose='person', user_id=user_id)['url']
    except media.MediaError as exc:
        raise ValidationError(f'Photo: {exc}', 'photo_file')


def create_person(form, files, user_id) -> int:
    v = _person_values(form)
    photo = _photo_upload(files.get('photo_file'), v['name'], user_id)
    if not form.get('sort'):
        v['sort'] = _last_person_sort(v['kind'])
    cols = ', '.join(PERSON_FIELDS)
    with db.transaction():
        cur = db.run(f'INSERT INTO people ({cols}, photo, updated_at, updated_by) '
                     f'VALUES ({", ".join("?" * len(PERSON_FIELDS))}, ?, ?, ?)',
                     [v[c] for c in PERSON_FIELDS] + [photo, _now(), user_id])
        db.audit(user_id, 'person_created', v['name'])
    invalidate()
    return cur.lastrowid


def update_person(person_id, form, files, user_id) -> dict:
    person = get_person(person_id)
    check_version('people', person['id'], form)
    v = _person_values(form)
    if not form.get('sort'):      # the form has no order field: keep the place, or go last in a new group
        v['sort'] = person['sort'] if v['kind'] == person['kind'] else _last_person_sort(v['kind'])
    new_photo = _photo_upload(files.get('photo_file'), v['name'], user_id)
    photo = person['photo']
    if new_photo:
        photo = new_photo
    elif clean_bool(form.get('remove_photo')):
        photo = None
    sets = ', '.join(f'{c} = ?' for c in PERSON_FIELDS)
    with db.transaction():
        check_version('people', person['id'], form)
        db.run(f'UPDATE people SET {sets}, photo = ?, updated_at = ?, updated_by = ? WHERE id = ?',
               [v[c] for c in PERSON_FIELDS] + [photo, _now(), user_id, person['id']])
        db.audit(user_id, 'person_updated', v['name'])
    invalidate()
    if person['photo'] and person['photo'] != photo:
        media.delete_media(person['photo'])
    return v


def delete_person(person_id, user_id) -> dict:
    person = get_person(person_id)
    with db.transaction():
        db.run('DELETE FROM people WHERE id = ?', [person['id']])
        db.audit(user_id, 'person_deleted', person['name'])
    invalidate()
    if person['photo']:
        media.delete_media(person['photo'])
    return person


# -------------------------------------------------------------- generic reordering
_ORDERABLE = {'people': 'kind', 'gallery_photos': 'section', 'sponsors': 'kind', 'pages': None, 'events': None,
              'doc_categories': None}
_LIST_ORDER = {'pages': 'sort ASC, title COLLATE NOCASE ASC', 'doc_categories': 'sort ASC, name ASC'}   # as listed


def move_record(table: str, record_id, direction: str, user_id) -> None:
    """Move a record one place up or down within its group, renumbering the group's sort values."""
    if table not in _ORDERABLE:
        raise ValueError('not orderable')
    group_col = _ORDERABLE[table]
    row = db.get(f'SELECT * FROM {table} WHERE id = ?', [clean_int(record_id, -1)])
    if not row:
        raise NotFound('That item no longer exists.')
    where, params = ('', [])
    if group_col:
        where, params = (f'WHERE {group_col} = ?', [row[group_col]])
    ids = [r['id'] for r in db.all(f'SELECT id FROM {table} {where} ORDER BY {_LIST_ORDER.get(table, "sort ASC, id ASC")}', params)]
    i = ids.index(row['id'])
    j = {'up': i - 1, 'down': i + 1, 'top': 0, 'bottom': len(ids) - 1}.get(direction, i)
    j = max(0, min(len(ids) - 1, j))
    if i == j:
        return
    ids.insert(j, ids.pop(i))
    with db.transaction():
        for n, rid in enumerate(ids):
            db.run(f'UPDATE {table} SET sort = ? WHERE id = ?', [n * 10, rid])
        db.audit(user_id, f'{table}_reordered', str(row.get('name') or row.get('title') or row['id']))
    invalidate()


# ------------------------------------------------------------------ document folders
def list_categories() -> list[dict]:
    return db.all('SELECT c.*, (SELECT COUNT(*) FROM documents d WHERE d.category_id = c.id) AS doc_count '
                  'FROM doc_categories c ORDER BY c.sort ASC, c.name ASC')


def get_category(cat_id) -> dict:
    row = db.get('SELECT * FROM doc_categories WHERE id = ?', [clean_int(cat_id, -1)])
    if not row:
        raise NotFound('That folder no longer exists.')
    return row


def _category_values(form, current_id=None) -> dict:
    name = clean_text(form.get('name'), 80)
    if not name:
        raise ValidationError('Give the folder a name.', 'name')
    slug = slugify(form.get('slug') or name)
    if not slug:
        raise ValidationError('The folder name needs at least one letter or digit.', 'name')
    clash = db.get('SELECT id FROM doc_categories WHERE (slug = ? OR lower(name) = lower(?)) AND id IS NOT ?',
                   [slug, name, current_id])
    if clash:
        raise ValidationError('A folder with that name already exists.', 'name')
    return {'name': name, 'slug': slug, 'description': clean_text(form.get('description'), 300)}


def create_category(form, user_id) -> int:
    v = _category_values(form)
    sort = int(db.scalar('SELECT COALESCE(MAX(sort), 0) + 1 FROM doc_categories', default=0) or 0)
    with db.transaction():
        cur = db.run('INSERT INTO doc_categories (name, slug, description, sort) VALUES (?,?,?,?)',
                     [v['name'], v['slug'], v['description'], sort])
        db.audit(user_id, 'category_created', v['name'])
    invalidate()
    return cur.lastrowid


def update_category(cat_id, form, user_id) -> dict:
    cat = get_category(cat_id)
    check_version('doc_categories', cat['id'], form)
    v = _category_values(form, cat['id'])
    with db.transaction():
        check_version('doc_categories', cat['id'], form)
        db.run('UPDATE doc_categories SET name = ?, slug = ?, description = ? WHERE id = ?',
               [v['name'], v['slug'], v['description'], cat['id']])
        db.audit(user_id, 'category_updated', v['name'])
    invalidate()
    return v


def delete_category(cat_id, user_id) -> dict:
    cat = get_category(cat_id)
    n = db.scalar('SELECT COUNT(*) FROM documents WHERE category_id = ?', [cat['id']], 0)
    if n:
        raise ValidationError(f'Move or delete the {n} document{"s" if n != 1 else ""} in "{cat["name"]}" first.')
    with db.transaction():
        db.run('DELETE FROM doc_categories WHERE id = ?', [cat['id']])
        db.audit(user_id, 'category_deleted', cat['name'])
    invalidate()
    return cat


# --------------------------------------------------------------------------- documents
def list_documents(category_id=None) -> list[dict]:
    sql = ('SELECT d.*, c.name AS category_name, u.name AS uploaded_by_name FROM documents d '
           'LEFT JOIN doc_categories c ON c.id = d.category_id LEFT JOIN users u ON u.id = d.uploaded_by ')
    if category_id:
        return db.all(sql + 'WHERE d.category_id = ? ORDER BY d.uploaded_at DESC', [category_id])
    return db.all(sql + 'ORDER BY c.sort ASC, d.title COLLATE NOCASE ASC')


def get_document(doc_id) -> dict:
    row = db.get('SELECT * FROM documents WHERE id = ?', [clean_int(doc_id, -1)])
    if not row:
        raise NotFound('That document no longer exists.')
    return row


def _document_meta(form, fallback_title: str, current: dict | None = None) -> dict:
    cat = clean_int(form.get('category_id'), 0)
    if cat and not db.get('SELECT 1 AS x FROM doc_categories WHERE id = ?', [cat]):
        raise ValidationError('That folder no longer exists. Pick another.', 'category_id')
    title = clean_text(form.get('title'), 200) or fallback_title
    if not title:
        raise ValidationError('Give the document a title.', 'title')
    status, adopted_on = _document_status(form, current)
    return {'category_id': cat or None, 'title': title, 'description': clean_text(form.get('description'), 400),
            'visibility': 'public' if form.get('visibility') == 'public' else 'staff',
            'status': status, 'adopted_on': adopted_on}


def _document_status(form, current: dict | None = None) -> tuple[str, str | None]:
    """(status, adopted_on). A missing or unknown status on an upload is 'reference' (no chip); 'adopted' needs the
    date the Board adopted it. An edit that does not send a status (an older form, a script) keeps the document's
    current status and date (an unreadable stored value is read as a draft, the safe reading)."""
    if current is not None and not clean_text(form.get('status'), 40):
        return clean_choice(current.get('status'), DOC_STATUSES, 'draft'), current.get('adopted_on') or None
    status = clean_choice(form.get('status'), DOC_STATUSES, DOC_STATUS_DEFAULT)
    adopted_on = clean_date(form.get('adopted_on'), 'Adopted on', 'adopted_on')
    if status == 'adopted' and not adopted_on:
        raise ValidationError('Adopted documents need the date the Board adopted them.', 'adopted_on')
    if adopted_on and adopted_on > pacific_today().isoformat():
        raise ValidationError('Adopted on: that date is in the future.', 'adopted_on')
    if status in ('draft', 'reference', 'filed'):
        adopted_on = None   # only an adopted file has an adoption date; a superseded file keeps the date it was adopted
    return status, adopted_on


def _status_note(meta: dict) -> str:
    """'draft', 'adopted 2026-06-01', 'superseded' for the audit log."""
    return meta['status'] + (f" {meta['adopted_on']}" if meta['status'] == 'adopted' and meta.get('adopted_on') else '')


def _title_from_filename(name: str) -> str:
    stem = name.rsplit('.', 1)[0] if '.' in name else name
    return clean_text(re.sub(r'[_]+', ' ', stem), 200)


def create_document(form, files, user_id) -> int:
    file = files.get('file')
    if not media.has_file(file):
        raise ValidationError('Choose a file to upload.', 'file')
    meta = _document_meta(form, _title_from_filename(media.display_name(file.filename)))
    try:
        saved = media.save_document_file(file)
    except media.MediaError as exc:
        raise ValidationError(str(exc), 'file')
    try:
        with db.transaction():
            cur = db.run('INSERT INTO documents (category_id, title, description, stored_name, original_name, mime, size, '
                         'visibility, uploaded_by, uploaded_at, status, adopted_on) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                         [meta['category_id'], meta['title'], meta['description'], saved['stored_name'],
                          saved['original_name'], saved['mime'], saved['size'], meta['visibility'], user_id, _now(),
                          meta['status'], meta['adopted_on']])
            db.audit(user_id, 'document_uploaded', f"{meta['title']} ({_status_note(meta)})")
    except Exception:
        media.delete_document_file(saved['stored_name'])
        raise
    invalidate()
    return cur.lastrowid


def update_document(doc_id, form, files, user_id) -> dict:
    doc = get_document(doc_id)
    check_version('documents', doc['id'], form)
    meta = _document_meta(form, doc['title'], doc)
    file = files.get('file') if files else None
    saved = None
    if media.has_file(file):
        try:
            saved = media.save_document_file(file)
        except media.MediaError as exc:
            raise ValidationError(str(exc), 'file')
    original = doc['original_name']
    rename = clean_text(form.get('original_name'), 120)
    if saved:
        original = saved['original_name']
    elif rename and rename != doc['original_name']:
        ext = '.' + doc['original_name'].rsplit('.', 1)[-1] if '.' in doc['original_name'] else ''
        base = media.display_name(rename)
        original = base if (not ext or base.lower().endswith(ext.lower())) else base + ext
    try:
        with db.transaction():
            check_version('documents', doc['id'], form)
            db.run('UPDATE documents SET category_id = ?, title = ?, description = ?, visibility = ?, stored_name = ?, '
                   'original_name = ?, mime = ?, size = ?, updated_at = ?, status = ?, adopted_on = ? WHERE id = ?',
                   [meta['category_id'], meta['title'], meta['description'], meta['visibility'],
                    saved['stored_name'] if saved else doc['stored_name'], original,
                    saved['mime'] if saved else doc['mime'], saved['size'] if saved else doc['size'], _now(),
                    meta['status'], meta['adopted_on'], doc['id']])
            detail = meta['title']
            if (doc.get('status') or 'draft') != meta['status'] or (doc.get('adopted_on') or None) != meta['adopted_on']:
                detail += f' (status: {_status_note(meta)})'
            db.audit(user_id, 'document_replaced' if saved else 'document_updated', detail)
    except Exception:
        if saved:
            media.delete_document_file(saved['stored_name'])
        raise
    if saved:  # only after the database points at the new file
        media.delete_document_file(doc['stored_name'])
    invalidate()
    return meta


def delete_document(doc_id, user_id) -> dict:
    doc = get_document(doc_id)
    with db.transaction():
        db.run('DELETE FROM documents WHERE id = ?', [doc['id']])
        db.audit(user_id, 'document_deleted', doc['title'])
    media.delete_document_file(doc['stored_name'])
    invalidate()
    return doc


# ------------------------------------------------------------------------- gallery
def _gallery_values(form, require_alt: bool, errors: dict | None = None) -> dict:
    """The photo's text fields. With `errors` (a dict) every problem is collected there instead of raising at the
    first one, so one save reports the missing description, the missing file and the unticked release together
    (a file input cannot be refilled by the server: staff should not have to choose the file three times)."""
    alt = clean_text(form.get('alt'), 300)
    if require_alt and not alt:
        if errors is None:
            raise ValidationError(PHOTO_MESSAGES['alt'], 'alt')
        errors['alt'] = PHOTO_MESSAGES['alt']
    try:
        taken = clean_date(form.get('taken_on'), 'Date taken', 'taken_on')
    except ValidationError as exc:
        if errors is None:
            raise
        errors[exc.field] = exc.message
        taken = None
    return {'alt': alt, 'caption': clean_text(form.get('caption'), 300), 'credit': clean_text(form.get('credit'), 120),
            'section': clean_choice(form.get('section'), SECTIONS, 'general'), 'taken_on': taken,
            'sort': clean_int(form.get('sort')), 'active': clean_bool(form.get('active'))}


def _raise_all(errors: dict) -> None:
    """One ValidationError for every collected problem, in the order of the form's fields."""
    if errors:
        raise ValidationError(next(iter(errors.values())), next(iter(errors)), errors)


GALLERY_FIELDS = ('alt', 'caption', 'credit', 'section', 'taken_on', 'sort', 'active')


def list_gallery_admin() -> list[dict]:
    return db.all('SELECT g.*, u.name AS release_confirmed_by_name FROM gallery_photos g '
                  'LEFT JOIN users u ON u.id = g.release_confirmed_by ORDER BY g.section ASC, g.sort ASC, g.id ASC')


def get_photo(photo_id) -> dict:
    row = db.get('SELECT * FROM gallery_photos WHERE id = ?', [clean_int(photo_id, -1)])
    if not row:
        raise NotFound('That photo no longer exists.')
    return row


RELEASE_MISSING = ('Confirm the media release first: no consent on file means no photo. Post only photos from the '
                   'Approved for Publication folder.')
# The words for the three things an upload needs. The staff form prints the same sentences for its browser check
# (admin/gallery.html), so the page says one thing whether the browser or the server caught the problem.
PHOTO_MESSAGES = {'image_file': 'Choose a photo to upload.',
                  'alt': 'Describe the photo in a few words for people who cannot see it.',
                  'release_confirmed': RELEASE_MISSING}


def release_confirmed(form) -> bool:
    """The upload form's "media release confirmed" box (Media Consent and Opt-Out Procedure, SOP-007)."""
    return clean_toggle((form or {}).get('release_confirmed')) == 'on'


def create_photo(form, files, user_id) -> int:
    errors: dict = {}
    file = files.get('image_file')
    if not media.has_file(file):
        errors['image_file'] = PHOTO_MESSAGES['image_file']
    v = _gallery_values(form, True, errors)
    if not release_confirmed(form):
        errors['release_confirmed'] = RELEASE_MISSING
    _raise_all(errors)      # every problem at once: the file, the description, the date, the release
    try:
        image = media.save_image(file, alt=v['alt'], purpose='gallery', user_id=user_id)['url']
    except media.MediaError as exc:
        raise ValidationError(f'Photo: {exc}', 'image_file')
    if not form.get('sort'):
        v['sort'] = int(db.scalar('SELECT COALESCE(MAX(sort), 0) + 10 FROM gallery_photos WHERE section = ?',
                                  [v['section']], 0) or 0)
    with db.transaction():
        cur = db.run(f'INSERT INTO gallery_photos (image, {", ".join(GALLERY_FIELDS)}, created_at, updated_at, updated_by, '
                     f'release_confirmed_at, release_confirmed_by) '
                     f'VALUES (?, {", ".join("?" * len(GALLERY_FIELDS))}, ?, ?, ?, ?, ?)',
                     [image] + [v[c] for c in GALLERY_FIELDS] + [_now(), _now(), user_id, _now(), user_id])
        db.audit(user_id, 'photo_added', v['alt'][:80])
        db.audit(user_id, 'photo_release_confirmed', v['alt'][:80])
    invalidate()
    return cur.lastrowid


def update_photo(photo_id, form, files, user_id) -> dict:
    photo = get_photo(photo_id)
    check_version('gallery_photos', photo['id'], form)
    errors: dict = {}
    v = _gallery_values(form, True, errors)
    image = photo['image']
    file = files.get('image_file') if files else None
    confirmed = release_confirmed(form)
    if media.has_file(file) and not confirmed:
        errors['release_confirmed'] = RELEASE_MISSING + ' A new photo needs a new confirmation.'
    _raise_all(errors)
    if media.has_file(file):
        try:
            image = media.save_image(file, alt=v['alt'], purpose='gallery', user_id=user_id)['url']
        except media.MediaError as exc:
            raise ValidationError(f'Photo: {exc}', 'image_file')
    sets = ', '.join(f'{c} = ?' for c in GALLERY_FIELDS)
    with db.transaction():
        check_version('gallery_photos', photo['id'], form)
        db.run(f'UPDATE gallery_photos SET image = ?, {sets}, updated_at = ?, updated_by = ? WHERE id = ?',
               [image] + [v[c] for c in GALLERY_FIELDS] + [_now(), user_id, photo['id']])
        db.audit(user_id, 'photo_updated', v['alt'][:80])
        if confirmed:   # recorded on a new photo, or the first time an older photo is confirmed
            db.run('UPDATE gallery_photos SET release_confirmed_at = ?, release_confirmed_by = ? WHERE id = ?',
                   [_now(), user_id, photo['id']])
            db.audit(user_id, 'photo_release_confirmed', v['alt'][:80])
    invalidate()
    if image != photo['image']:
        media.delete_media(photo['image'])
    return v


def delete_photo(photo_id, user_id) -> dict:
    photo = get_photo(photo_id)
    with db.transaction():
        db.run('DELETE FROM gallery_photos WHERE id = ?', [photo['id']])
        db.audit(user_id, 'photo_deleted', photo['alt'][:80])
    invalidate()
    media.delete_media(photo['image'])
    return photo


# ------------------------------------------------------------------------ sponsors
def _sponsor_values(form) -> dict:
    errors = {}
    name = clean_text(form.get('name'), 120)
    if not name:
        errors['name'] = 'Enter the organization\'s name.'
    try:
        url = clean_link(form.get('url'), 'Website', 'url')
        if url and not url.startswith(('https://', 'http://')):
            raise ValidationError('Website: use the full address, starting with https://.', 'url')
    except ValidationError as exc:
        errors[exc.field] = exc.message
        url = ''
    if errors:
        first = next(iter(errors.values()))
        raise ValidationError(first, next(iter(errors)), errors)
    return {'name': name, 'kind': clean_choice(form.get('kind'), SPONSOR_KINDS, 'sponsor'),
            'tier': clean_text(form.get('tier'), 60), 'section': clean_choice(form.get('section'), SECTIONS, 'general'),
            'logo_alt': clean_text(form.get('logo_alt'), 200) or f'{name} logo', 'url': url,
            'sort': clean_int(form.get('sort')), 'active': clean_bool(form.get('active'))}


SPONSOR_FIELDS = ('name', 'kind', 'tier', 'section', 'logo_alt', 'url', 'sort', 'active')


def list_sponsors_admin() -> list[dict]:
    return db.all('SELECT * FROM sponsors ORDER BY kind DESC, sort ASC, id ASC')


def get_sponsor(sponsor_id) -> dict:
    row = db.get('SELECT * FROM sponsors WHERE id = ?', [clean_int(sponsor_id, -1)])
    if not row:
        raise NotFound('That sponsor or partner no longer exists.')
    return row


def _logo_upload(file, alt, user_id) -> str | None:
    if not media.has_file(file):
        return None
    try:
        return media.save_image(file, alt=alt, purpose='sponsor', user_id=user_id)['url']
    except media.MediaError as exc:
        raise ValidationError(f'Logo: {exc}', 'logo_file')


def create_sponsor(form, files, user_id) -> int:
    v = _sponsor_values(form)
    logo = _logo_upload(files.get('logo_file'), v['logo_alt'], user_id)
    if not form.get('sort'):
        v['sort'] = int(db.scalar('SELECT COALESCE(MAX(sort), 0) + 10 FROM sponsors WHERE kind = ?', [v['kind']], 0) or 0)
    with db.transaction():
        cur = db.run(f'INSERT INTO sponsors ({", ".join(SPONSOR_FIELDS)}, logo, created_at, updated_at, updated_by) '
                     f'VALUES ({", ".join("?" * len(SPONSOR_FIELDS))}, ?, ?, ?, ?)',
                     [v[c] for c in SPONSOR_FIELDS] + [logo, _now(), _now(), user_id])
        db.audit(user_id, 'sponsor_created', v['name'])
    invalidate()
    return cur.lastrowid


def update_sponsor(sponsor_id, form, files, user_id) -> dict:
    sp = get_sponsor(sponsor_id)
    check_version('sponsors', sp['id'], form)
    v = _sponsor_values(form)
    logo = _logo_upload(files.get('logo_file') if files else None, v['logo_alt'], user_id) or sp['logo']
    if clean_bool(form.get('remove_logo')) and not (files and media.has_file(files.get('logo_file'))):
        logo = None
    sets = ', '.join(f'{c} = ?' for c in SPONSOR_FIELDS)
    with db.transaction():
        check_version('sponsors', sp['id'], form)
        db.run(f'UPDATE sponsors SET {sets}, logo = ?, updated_at = ?, updated_by = ? WHERE id = ?',
               [v[c] for c in SPONSOR_FIELDS] + [logo, _now(), user_id, sp['id']])
        db.audit(user_id, 'sponsor_updated', v['name'])
    invalidate()
    if sp['logo'] and sp['logo'] != logo:
        media.delete_media(sp['logo'])
    return v


def delete_sponsor(sponsor_id, user_id) -> dict:
    sp = get_sponsor(sponsor_id)
    with db.transaction():
        db.run('DELETE FROM sponsors WHERE id = ?', [sp['id']])
        db.audit(user_id, 'sponsor_deleted', sp['name'])
    invalidate()
    if sp['logo']:
        media.delete_media(sp['logo'])
    return sp


# --------------------------------------------------------------------------- pages
def _reserved_slug(slug: str) -> bool:
    if slug in RESERVED_SLUGS:
        return True
    return False


def _page_values(form, current_id=None) -> dict:
    errors = {}
    title = clean_text(form.get('title'), 160)
    if not title:
        errors['title'] = 'Give the page a title.'
    raw_slug = clean_text(form.get('slug'), 80)
    slug = slugify(raw_slug) if raw_slug else page_slug(title)   # an address made from a long title ends on a whole word
    if raw_slug and slug != raw_slug.lower():
        pass  # normalised silently; the form shows the result
    if not slug:
        errors.setdefault('slug', 'The address needs at least one letter or digit.')
    elif _reserved_slug(slug):
        errors['slug'] = f'"{slug}" is reserved. Choose another address.'
    elif db.get('SELECT id FROM pages WHERE slug = ? AND id IS NOT ?', [slug, current_id]):
        errors['slug'] = f'Another page already uses /p/{slug}. Choose another address.'
    body = form.get('body') or ''
    if len(body) > HTML_MAX:
        errors['body'] = f'The page text is too long (more than {HTML_MAX:,} characters).'
    if errors:
        first = next(iter(errors.values()))
        raise ValidationError(first, next(iter(errors)), errors)
    return {'title': title, 'slug': slug, 'summary': clean_multiline(form.get('summary'), 400),
            'body': clean_html(body).strip(), 'hero_alt': clean_text(form.get('hero_alt'), 300),
            'published': clean_bool(form.get('published')), 'show_in_footer': clean_bool(form.get('show_in_footer')),
            'sort': clean_int(form.get('sort'))}


PAGE_FIELDS = ('title', 'slug', 'summary', 'body', 'hero_alt', 'published', 'show_in_footer', 'sort')


def list_pages_admin() -> list[dict]:
    return db.all('SELECT p.*, u.name AS updated_by_name FROM pages p LEFT JOIN users u ON u.id = p.updated_by '
                  'ORDER BY p.sort ASC, p.title COLLATE NOCASE ASC')


def get_page_by_id(page_id) -> dict:
    row = db.get('SELECT * FROM pages WHERE id = ?', [clean_int(page_id, -1)])
    if not row:
        raise NotFound('That page no longer exists.')
    return row


def _hero_upload(files, alt, user_id) -> str | None:
    file = files.get('hero_file') if files else None
    if not media.has_file(file):
        return None
    if not alt:
        raise ValidationError('Describe the header image for people who cannot see it.', 'hero_alt')
    try:
        return media.save_image(file, alt=alt, purpose='page', user_id=user_id)['url']
    except media.MediaError as exc:
        raise ValidationError(f'Header image: {exc}', 'hero_file')


def create_page(form, files, user_id) -> int:
    v = _page_values(form)
    hero = _hero_upload(files, v['hero_alt'], user_id)
    with db.transaction():
        cur = db.run(f'INSERT INTO pages ({", ".join(PAGE_FIELDS)}, hero_image, created_at, updated_at, updated_by) '
                     f'VALUES ({", ".join("?" * len(PAGE_FIELDS))}, ?, ?, ?, ?)',
                     [v[c] for c in PAGE_FIELDS] + [hero, _now(), _now(), user_id])
        db.audit(user_id, 'page_created', v['slug'])
    invalidate()
    return cur.lastrowid


def update_page(page_id, form, files, user_id) -> dict:
    page = get_page_by_id(page_id)
    check_version('pages', page['id'], form)
    v = _page_values(form, page['id'])
    hero = _hero_upload(files, v['hero_alt'], user_id) or page['hero_image']
    if clean_bool(form.get('remove_hero')) and not (files and media.has_file(files.get('hero_file'))):
        hero = None
    if hero and not v['hero_alt']:
        raise ValidationError('Describe the header image for people who cannot see it.', 'hero_alt')
    sets = ', '.join(f'{c} = ?' for c in PAGE_FIELDS)
    with db.transaction():
        check_version('pages', page['id'], form)
        db.run(f'UPDATE pages SET {sets}, hero_image = ?, updated_at = ?, updated_by = ? WHERE id = ?',
               [v[c] for c in PAGE_FIELDS] + [hero, _now(), user_id, page['id']])
        db.audit(user_id, 'page_updated', v['slug'])
    invalidate()
    if page['hero_image'] and page['hero_image'] != hero:
        media.delete_media(page['hero_image'])
    return v


def delete_page(page_id, user_id) -> dict:
    page = get_page_by_id(page_id)
    with db.transaction():
        db.run('DELETE FROM pages WHERE id = ?', [page['id']])
        db.audit(user_id, 'page_deleted', page['slug'])
    invalidate()
    if page['hero_image']:
        media.delete_media(page['hero_image'])
    return page


# ------------------------------------------------------------------------ messages
MESSAGES_PER_PAGE = 20
# Roles that may open safety messages. To let editors read them too, add 'editor'.
SAFETY_READERS = ('admin',)


def _message_scope(include_safety: bool) -> str:
    return '' if include_safety else ' AND safety = 0'


def list_messages(view: str = 'inbox', page: int = 1, include_safety: bool = False) -> tuple[list[dict], int]:
    where = {'inbox': 'is_archived = 0', 'unread': 'is_archived = 0 AND is_read = 0',
             'archived': 'is_archived = 1'}.get(view, 'is_archived = 0') + _message_scope(include_safety)
    total = int(db.scalar(f'SELECT COUNT(*) FROM contact_messages WHERE {where}', default=0) or 0)
    page = max(1, page)
    rows = db.all(f'SELECT * FROM contact_messages WHERE {where} ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?',
                  [MESSAGES_PER_PAGE, (page - 1) * MESSAGES_PER_PAGE])
    return rows, total


def message_counts(include_safety: bool = False) -> dict:
    row = db.get('SELECT SUM(CASE WHEN is_archived = 0 THEN 1 ELSE 0 END) AS inbox, '
                 'SUM(CASE WHEN is_archived = 0 AND is_read = 0 THEN 1 ELSE 0 END) AS unread, '
                 'SUM(CASE WHEN is_archived = 1 THEN 1 ELSE 0 END) AS archived FROM contact_messages WHERE 1 = 1'
                 + _message_scope(include_safety)) or {}
    return {k: int(row.get(k) or 0) for k in ('inbox', 'unread', 'archived')}


def get_message(msg_id) -> dict:
    row = db.get('SELECT * FROM contact_messages WHERE id = ?', [clean_int(msg_id, -1)])
    if not row:
        raise NotFound('That message no longer exists.')
    return row


def set_message_flags(msg_id, user_id, read: bool | None = None, archived: bool | None = None) -> dict:
    msg = get_message(msg_id)
    sets, params, actions = [], [], []
    if read is not None:
        sets.append('is_read = ?')
        params.append(1 if read else 0)
        actions.append('message_read' if read else 'message_unread')
    if archived is not None:
        sets.append('is_archived = ?')
        params.append(1 if archived else 0)
        if archived:
            sets.append('is_read = 1')
        actions.append('message_archived' if archived else 'message_restored')
    if not sets:
        return msg
    with db.transaction():
        db.run(f'UPDATE contact_messages SET {", ".join(sets)} WHERE id = ?', params + [msg['id']])
        for a in actions:
            if a != 'message_read':
                db.audit(user_id, a, str(msg['id']))
    return msg


def delete_message(msg_id, user_id) -> dict:
    msg = get_message(msg_id)
    with db.transaction():
        db.run('DELETE FROM contact_messages WHERE id = ?', [msg['id']])
        db.audit(user_id, 'message_deleted', str(msg['id']))
    return msg


# ----------------------------------------------------------------- dashboard data
def dashboard_counts(include_safety: bool = False) -> dict:
    messages = message_counts(include_safety)
    q = lambda sql: int(db.scalar(sql, default=0) or 0)  # noqa: E731
    return {
        'blocks': len(content.CONTENT_BLOCKS), 'blocks_edited': edited_block_count(),
        'groups': len(content.pages()),
        'events': q('SELECT COUNT(*) FROM events'),
        # the same rule the public pages use: a day that has passed is no longer upcoming (app/queries.py)
        'events_upcoming': int(db.scalar(
            "SELECT COUNT(*) FROM events WHERE status = 'upcoming' AND "
            f'({_queries._LAST_DAY} IS NULL OR {_queries._LAST_DAY} >= ?)', [_queries._today()], default=0) or 0),
        'people': q('SELECT COUNT(*) FROM people WHERE active = 1'),
        'people_hidden': q('SELECT COUNT(*) FROM people WHERE active = 0'),
        'documents': q('SELECT COUNT(*) FROM documents'),
        'documents_public': q("SELECT COUNT(*) FROM documents WHERE visibility = 'public'"),
        'photos': q('SELECT COUNT(*) FROM gallery_photos WHERE active = 1'),
        'sponsors': q('SELECT COUNT(*) FROM sponsors WHERE active = 1'),
        'pages': q('SELECT COUNT(*) FROM pages'),
        'pages_published': q('SELECT COUNT(*) FROM pages WHERE published = 1'),
        'unread': messages['unread'],
        'inbox': messages['inbox'],
        'users': q('SELECT COUNT(*) FROM users WHERE active = 1'),
    }


def recent_activity(limit: int = 12, offset: int = 0) -> list[dict]:
    return db.all('SELECT a.*, u.name AS user_name FROM audit_log a LEFT JOIN users u ON u.id = a.user_id '
                  'ORDER BY a.id DESC LIMIT ? OFFSET ?', [limit, offset])


# ------------------------------------------------------------- public read helpers
def get_published_pages(footer_only: bool = False) -> list[dict]:
    """Published custom pages (id, slug, title, summary, url), in staff order."""
    try:
        sql = 'SELECT id, slug, title, summary, show_in_footer FROM pages WHERE published = 1'
        if footer_only:
            sql += ' AND show_in_footer = 1'
        rows = db.all(sql + ' ORDER BY sort ASC, title COLLATE NOCASE ASC')
    except Exception:
        return []
    for r in rows:
        r['url'] = '/p/' + r['slug']
    return rows


def get_page(slug: str, include_drafts: bool = False) -> dict | None:
    if not isinstance(slug, str) or not SLUG_RE.match(slug):
        return None
    row = db.get('SELECT p.*, u.name AS updated_by_name FROM pages p LEFT JOIN users u ON u.id = p.updated_by '
                 'WHERE p.slug = ?', [slug])
    if not row or (not row['published'] and not include_drafts):
        return None
    return row


def get_gallery(section: str | None = None, limit: int | None = None) -> list[dict]:
    """Active "From the Field" photos: image, alt, caption, credit, section, taken_on. Newest staff order first."""
    try:
        sql = 'SELECT id, image, alt, caption, credit, section, taken_on FROM gallery_photos WHERE active = 1'
        params: list = []
        if section:
            sql += ' AND section = ?'
            params.append(section)
        sql += ' ORDER BY sort ASC, id DESC'
        if limit:
            sql += ' LIMIT ?'
            params.append(int(limit))
        rows = db.all(sql, params)
    except Exception:
        return []
    return [r for r in rows if safe_media_path(r['image'])]


def get_sponsors(kind: str | None = None, section: str | None = None) -> list[dict]:
    """Active sponsors/partners: name, kind, tier, section, logo (or None), logo_alt, url (or '')."""
    try:
        sql = 'SELECT id, name, kind, tier, section, logo, logo_alt, url FROM sponsors WHERE active = 1'
        params: list = []
        if kind:
            sql += ' AND kind = ?'
            params.append(kind)
        if section:
            sql += " AND (section = ? OR section = 'general')"
            params.append(section)
        rows = db.all(sql + ' ORDER BY sort ASC, name COLLATE NOCASE ASC', params)
    except Exception:
        return []
    for r in rows:
        r['logo'] = safe_media_path(r['logo']) or None
        r['url'] = safe_url(r['url'], allow_relative=False) or ''
    return rows


def get_people(kind: str, include_hidden: bool = False) -> list[dict]:
    try:
        sql = 'SELECT * FROM people WHERE kind = ?' + ('' if include_hidden else ' AND active = 1')
        return db.all(sql + ' ORDER BY sort ASC, id ASC', [kind])
    except Exception:
        return []


def init_app(app) -> None:
    """Expose the read helpers to every template (optional; templates may also get them from routes)."""
    app.jinja_env.globals.update(get_published_pages=get_published_pages, get_gallery=get_gallery,
                                 get_sponsors=get_sponsors, get_people=get_people)
