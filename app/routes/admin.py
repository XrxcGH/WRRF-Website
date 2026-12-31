"""Staff area: dashboard, activity log and the helpers every admin_*.py module shares.

Every staff blueprint calls `guard(bp)` (sign-in required, optional roles) and renders through
`render_staff()`. The staff navigation is a Jinja global (`staff_nav()`) so the account page that
py-core's auth blueprint renders shows the same shell.
"""
from __future__ import annotations

import re
from urllib.parse import urlsplit

from flask import Blueprint, flash, redirect, request, url_for

from .. import cms_store, db, queries
from ..mailer import MAIL_FAILURE_KEY
from ..sanitize import safe_redirect_target
from ..security import current_user, require_staff
from ..views import render_page

bp = Blueprint('admin', __name__, url_prefix='/staff')

NAV = [
    # (endpoint, label, icon, admin_only, group)
    ('admin.dashboard', 'Dashboard', 'home', False, None),
    ('admin_content.index', 'Website Content', 'edit', False, 'Website'),
    ('admin_pages.index', 'Custom Pages', 'document', False, 'Website'),
    ('admin_gallery.index', 'Photos', 'image', False, 'Website'),
    ('maillists.staff', 'Mailing Lists', 'megaphone', False, 'Website'),
    ('collateral.print_codes', 'Print Codes', 'layers', False, 'Website'),
    ('admin_events.index', 'Events', 'calendar', False, 'Collections'),
    ('admin_people.index', 'People', 'users', False, 'Collections'),
    ('admin_documents.index', 'Documents', 'download', False, 'Collections'),
    ('admin_sponsors.index', 'Sponsors and Partners', 'star', False, 'Collections'),
    ('admin_messages.index', 'Messages', 'mail', False, 'Inbox'),
    ('admin_users.index', 'Staff Accounts', 'lock', True, 'Administration'),
    ('admin.activity', 'Activity Log', 'clock', True, 'Administration'),
    ('auth.account', 'My Account', 'user', False, 'Administration'),
]
SECTION_OF = {  # blueprint -> nav endpoint that should be marked current
    'admin': None, 'admin_content': 'admin_content.index', 'admin_pages': 'admin_pages.index',
    'admin_gallery': 'admin_gallery.index', 'admin_events': 'admin_events.index', 'admin_people': 'admin_people.index',
    'admin_documents': 'admin_documents.index', 'admin_sponsors': 'admin_sponsors.index',
    'admin_messages': 'admin_messages.index', 'admin_users': 'admin_users.index', 'auth': 'auth.account',
    'maillists': 'maillists.staff', 'collateral': 'collateral.print_codes',
}


def guard(blueprint: Blueprint, *roles: str) -> None:
    """Require a signed-in staff member (and one of `roles`) for every route of `blueprint`."""
    @blueprint.before_request
    def _staff_only():
        return require_staff(*roles)

    @blueprint.errorhandler(413)
    def _too_large(_error):
        flash(too_large_message(), 'error')
        return redirect(back_url())


FORM_TOO_LARGE = ('This page sent more fields or text than the site accepts in one save, so nothing was saved. '
                  'No file was too large. Save a smaller part of the page, or ask a site administrator to look.')


def too_large_message() -> str:
    """Why a staff request was refused with 413. Two different causes share the status: the whole request is bigger
    than the upload limit (a file is too large), or a form has more fields or more text than the form limits allow
    (no file involved). Staff need to know which, so each has its own message."""
    from flask import current_app
    limit = current_app.config.get('MAX_CONTENT_LENGTH') or 0
    size = request.content_length or 0      # the header only: reading the body could raise again
    if limit and size <= limit:
        return FORM_TOO_LARGE
    mb = 0
    try:
        from ..media import max_upload_bytes
        mb = max_upload_bytes() // (1024 * 1024)
    except Exception:
        pass
    return (f'That file is too large. Uploads can be up to {mb} MB; photos up to 15 MB.' if mb else
            'That file is too large.')


def back_url(default: str | None = None) -> str:
    """Where to send staff after an action that cannot render: the page they came from on this site."""
    default = default or _nearest_get_page(request.path) or url_for('admin.dashboard')
    ref = request.referrer or ''
    if not ref:
        return default
    try:
        parts = urlsplit(ref)
    except ValueError:
        return default
    if parts.netloc and parts.netloc.lower() != request.host.lower():
        return default
    target = parts.path + (('?' + parts.query) if parts.query else '')
    target = safe_redirect_target(target, default)
    return target if target.startswith('/staff') else default


def _nearest_get_page(path: str) -> str | None:
    """The closest staff page above `path` that answers GET (/staff/documents/5 -> /staff/documents)."""
    from flask import current_app
    adapter = current_app.url_map.bind('localhost')
    parts = path.rstrip('/').split('/')
    while len(parts) > 1:
        candidate = '/'.join(parts)
        if candidate.startswith('/staff'):
            try:
                adapter.match(candidate, method='GET')
                return candidate
            except Exception:
                pass
        parts.pop()
    return None


def nav_items() -> list[dict]:
    user = current_user()
    if not user:
        return []
    try:
        from .. import cms_store
        unread = cms_store.message_counts(reads_safety())['unread']
    except Exception:
        unread = 0
    current = SECTION_OF.get(request.blueprint or '', None)
    if request.endpoint == 'admin.activity':
        current = 'admin.activity'
    elif request.endpoint == 'admin.dashboard':
        current = 'admin.dashboard'
    items = []
    for endpoint, label, icon, admin_only, group in NAV:
        if admin_only and user['role'] != 'admin':
            continue
        try:
            href = url_for(endpoint)
        except Exception:
            continue  # module not loaded
        items.append({'href': href, 'label': label, 'icon': icon, 'group': group, 'current': endpoint == current,
                      'badge': unread if endpoint == 'admin_messages.index' and unread else None})
    return items


def render_staff(template: str, title: str, **ctx):
    ctx.setdefault('section', 'staff')
    ctx.setdefault('noindex', True)
    return render_page(template, title_key='staff_' + template.rsplit('/', 1)[-1].removesuffix('.html').replace('-', '_'),
                       page_title=title, **ctx)


def form_value(name: str, limit: int = 100000) -> str:
    values = request.form.getlist(name)
    v = values[0] if values else ''
    return v[:limit] if isinstance(v, str) else ''


def form_dict(*names: str) -> dict:
    """First value of each named field (repeated fields never crash a handler)."""
    return {n: form_value(n) for n in names}


def uid() -> int | None:
    user = current_user()
    return user['id'] if user else None


def is_admin() -> bool:
    user = current_user()
    return bool(user and user['role'] == 'admin')


def reads_safety() -> bool:
    """True when this account may open safety messages (cms_store.SAFETY_READERS)."""
    from .. import cms_store
    user = current_user()
    return bool(user and user['role'] in cms_store.SAFETY_READERS)


guard(bp)


@bp.record_once
def _row_version_global(state):
    """The staff form macros are imported without context, so what they call has to be a template global."""
    from .. import cms_store
    state.app.jinja_env.globals['row_version'] = cms_store.row_version


@bp.record_once
def _register_globals(state) -> None:
    state.app.jinja_env.globals.update(staff_nav=nav_items)
    cms_store.init_app(state.app)


# Sign-in and account events: for administrators only, like the whole Activity Log.
ACCOUNT_ACTIONS = ('login', 'logout', 'login_failed', 'login_locked', 'password_changed', 'user_created', 'user_updated',
                   'user_deleted', 'user_password_reset', 'cli_admin_reset', 'cli_admin_created', 'cli_user_created',
                   'cli_user_updated', 'seed_admin_created')


def _dashboard_activity() -> list[dict]:
    if is_admin():
        return cms_store.recent_activity(10)
    marks = ','.join('?' for _ in ACCOUNT_ACTIONS)
    return db.all('SELECT a.*, u.name AS user_name FROM audit_log a LEFT JOIN users u ON u.id = a.user_id '
                  f'WHERE a.action NOT IN ({marks}) ORDER BY a.id DESC LIMIT 10', list(ACCOUNT_ACTIONS))


@bp.get('/')
@bp.get('')
def dashboard():
    counts = cms_store.dashboard_counts(reads_safety())
    recent_messages = cms_store.list_messages(include_safety=reads_safety())[0][:5]
    from .admin_messages import typed_subject   # the same title as in Messages
    for m in recent_messages:
        m['title'] = typed_subject(m)
    activity = _dashboard_activity()
    mail_failure = db.get('SELECT value, updated_at FROM wrrf_meta WHERE key = ?', [MAIL_FAILURE_KEY])
    # the public rule (app/queries.py): an event whose last day has passed is over, even before staff mark it past
    upcoming = db.all("SELECT id, title, starts_on, ends_on, date_label, status FROM events WHERE status = 'upcoming' "
                      f'AND ({queries._LAST_DAY} IS NULL OR {queries._LAST_DAY} >= ?) '
                      'ORDER BY (starts_on IS NULL), starts_on ASC, sort ASC LIMIT 4', [queries._today()])
    return render_staff('admin/dashboard.html', 'Staff Dashboard', counts=counts, recent_messages=recent_messages,
                        activity=activity, upcoming=upcoming, groups=_group_summary(), hidden=_hidden_features(),
                        backup=backup_card(), retention=retention_card(), mail_failure=mail_failure)


def _hidden_features() -> list[dict]:
    try:
        from .. import hidden_features
        role = (current_user() or {}).get('role')
        return [{**f, 'locked': not cms_store.can_edit_block(f['key'], role)} for f in hidden_features.all_status()]
    except Exception:
        return []


def backup_card() -> dict:
    """The dashboard's "Last backup" card. state: ok | warn (stale, unverified or none). Never raises."""
    info = None
    try:
        from .. import verify
        info = verify.latest_backup_info()
    except Exception:
        info = None
    stale_after = 35
    try:
        from ..verify import stale_days
        stale_after = stale_days()
    except Exception:
        pass
    if not info:
        return {'state': 'warn', 'found': False, 'stale_after': stale_after,
                'title': 'No backup found', 'note': 'Run python -m app backup on the server before the next deploy.'}
    age = info.get('age_days')
    try:
        age = float(age)
    except (TypeError, ValueError):
        age = None
    stale = bool(info.get('stale')) or (age is not None and age > stale_after)
    verified = bool(info.get('verified'))
    days = int(age) if age is not None else None
    when = ('today' if days == 0 else '1 day ago' if days == 1 else f'{days} days ago') if days is not None else ''
    problems = [str(p) for p in (info.get('problems') or [])][:3]
    if stale:
        note = f'Older than {info.get("stale_after_days") or stale_after} days. Run a backup and copy it off the server.'
    elif not verified:
        note = 'The last backup did not pass its checks. Run python -m app verify-backup on it, or make a new one.'
    else:
        note = 'Verified. A backup runs before every deploy and weekly; the newest 12 are kept.'
    return {'state': 'warn' if (stale or not verified) else 'ok', 'found': True, 'stale_after': stale_after,
            'title': when or 'Date unknown', 'created_at': info.get('created_at') or '', 'verified': verified,
            'stale': stale, 'problems': problems, 'note': note}


def retention_card() -> dict:
    """The dashboard's "Data retention" card: rows past their retention period (dry run only). Never raises."""
    try:
        from .. import retention
        rows = retention.plan(db.get_db())
    except Exception:
        return {'available': False, 'rows': [], 'total': 0}
    rows = [{'label': r.get('label') or r.get('key'), 'years': r.get('years'), 'count': int(r.get('count') or 0),
             'cutoff': r.get('cutoff') or ''} for r in rows]
    return {'available': True, 'rows': rows, 'total': sum(r['count'] for r in rows)}


def _group_summary() -> list[dict]:
    from .. import content
    edited = {r['page']: r['n'] for r in db.all(
        'SELECT page, COUNT(*) AS n FROM content_blocks WHERE updated_by IS NOT NULL GROUP BY page')}
    out = []
    for page in cms_store.ordered_groups(content.pages()):
        n = sum(1 for b in content.CONTENT_BLOCKS if b['page'] == page and not cms_store.is_alt_partner(b['key']))
        out.append({'name': page, 'title': cms_store.group_title(page), 'slug': cms_store.slugify(page), 'count': n,
                    'edited': edited.get(page, 0)})
    return out


ACTION_LABELS = {
    'login': 'Signed in', 'logout': 'Signed out', 'login_failed': 'Failed sign-in', 'password_changed': 'Changed own password',
    'content_updated': 'Edited content', 'content_reset': 'Reset content to default', 'content_image_uploaded': 'Uploaded an image',
    'content_list_row_added': 'Added a list item', 'content_list_row_removed': 'Removed a list item',
    'content_list_reordered': 'Reordered a list',
    'event_created': 'Added an event', 'event_updated': 'Edited an event', 'event_deleted': 'Deleted an event',
    'person_created': 'Added a person', 'person_updated': 'Edited a person', 'person_deleted': 'Removed a person',
    'document_uploaded': 'Uploaded a document', 'document_updated': 'Edited a document',
    'document_replaced': 'Replaced a document file', 'document_deleted': 'Deleted a document',
    'category_created': 'Added a folder', 'category_updated': 'Renamed a folder', 'category_deleted': 'Deleted a folder',
    'photo_added': 'Added a photo', 'photo_updated': 'Edited a photo', 'photo_deleted': 'Deleted a photo',
    'photo_release_confirmed': 'Confirmed a media release',
    'sponsor_created': 'Added a sponsor', 'sponsor_updated': 'Edited a sponsor', 'sponsor_deleted': 'Removed a sponsor',
    'page_created': 'Created a page', 'page_updated': 'Edited a page', 'page_deleted': 'Deleted a page',
    'message_archived': 'Archived a message', 'message_restored': 'Moved a message to the inbox',
    'message_deleted': 'Deleted a message', 'message_unread': 'Marked a message unread',
    'user_created': 'Created a staff account', 'user_updated': 'Edited a staff account',
    'user_password_reset': 'Reset a password', 'migration_content_defaults': 'Site update refreshed default text',
    'people_reordered': 'Reordered people', 'gallery_photos_reordered': 'Reordered photos',
    'sponsors_reordered': 'Reordered sponsors', 'pages_reordered': 'Reordered pages', 'events_reordered': 'Reordered events',
    'maillist_connection_checked': 'Checked the Google connection', 'maillist_signup_confirmed': 'Mailing list sign-up confirmed',
    'maillist_signup_failed': 'Mailing list sign-up failed',
    'login_locked': 'Sign-in paused after failed attempts', 'cli_admin_reset': 'Admin reset from the server',
    'cli_admin_created': 'Admin created from the server',
    'cli_user_created': 'Account created from the server', 'cli_user_updated': 'Account changed from the server',
    'seed_admin_created': 'Admin created at setup', 'user_deleted': 'Deleted a staff account',
    'backup': 'Made a backup', 'backup_failed': 'Backup failed its checks', 'retention': 'Cleared old records',
}


def audit_action(action) -> str:
    """The Activity Log's words for an action. A site update's own step (migration_*) reads "Site update" and its
    detail says what changed; nothing shows a raw key such as "Cli user created" or "Migration person bio marks"."""
    action = str(action or '')
    if action in ACTION_LABELS:
        return ACTION_LABELS[action]
    if action.startswith('migration_'):
        return 'Site update'
    return action.replace('_', ' ').capitalize()


def audit_detail(a) -> str:
    """An audit row's detail for people: a content block key becomes 'Page: label' (the name staff see in
    Website content), so the feed never shows internal keys such as home_hero_image."""
    detail = str((a or {}).get('detail') or '')
    if str((a or {}).get('action') or '').startswith('content_') and detail:
        from .. import content
        key, sep, rest = detail.partition(' ')
        b = content.BY_KEY.get(key)
        if b:
            return f"{b['page']}: {b['label']}" + (f' {rest}' if rest else '')
    # rows written before the counts were pluralized: "1 untouched blocks", "1 group(s)"
    detail = re.sub(r'^1 untouched blocks\b', '1 untouched block', detail)
    detail = re.sub(r'^(\d+) group\(s\)$', lambda m: f"{m.group(1)} group{'' if m.group(1) == '1' else 's'}", detail)
    return detail


@bp.record_once
def _register_filters(state) -> None:
    state.app.jinja_env.filters['audit_action'] = audit_action
    state.app.jinja_env.filters['audit_detail'] = audit_detail
    state.app.jinja_env.filters['staff_time'] = staff_time
    state.app.jinja_env.filters['staff_date'] = staff_date
    state.app.jinja_env.filters['group_title'] = cms_store.group_title
    state.app.jinja_env.filters['staff_commands'] = staff_commands


STAFF_COMMANDS = ('python -m app verify-backup', 'python -m app backup')


def staff_commands(text):
    """A staff note with the server commands it names set as code ("Run <code>python -m app backup</code> ..."), so
    a command reads as something to type, not as part of the sentence. Everything else is escaped."""
    from markupsafe import Markup, escape
    out = escape(text or '')
    for cmd in STAFF_COMMANDS:
        out = Markup(str(out).replace(str(escape(cmd)), f'<code>{escape(cmd)}</code>'))
    return out


def _parse_iso(value):
    from datetime import datetime, timezone
    if not value or not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _pacific(dt):
    """UTC -> Pacific time. Uses zoneinfo when the system has time zone data (Windows often does not),
    otherwise the US rule: daylight time from the second Sunday of March to the first Sunday of November."""
    from datetime import datetime, timedelta, timezone
    try:
        from zoneinfo import ZoneInfo
        return dt.astimezone(ZoneInfo('America/Los_Angeles')), 'PT'
    except Exception:
        pass
    utc = dt.astimezone(timezone.utc)

    def nth_sunday(year, month, n):
        d = datetime(year, month, 1, tzinfo=timezone.utc)
        d += timedelta(days=(6 - d.weekday()) % 7)
        return d + timedelta(weeks=n - 1)
    y = utc.year
    dst_start = nth_sunday(y, 3, 2) + timedelta(hours=10)    # 2 a.m. PST = 10:00 UTC
    dst_end = nth_sunday(y, 11, 1) + timedelta(hours=9)      # 2 a.m. PDT = 09:00 UTC
    offset = -7 if dst_start <= utc < dst_end else -8
    return utc.astimezone(timezone(timedelta(hours=offset))), 'PT'


def staff_time(value) -> str:
    """'November 11, 2026, 3:20 p.m. PT' (stored timestamps are UTC)."""
    dt = _parse_iso(value)
    if not dt:
        return ''
    local, zone = _pacific(dt)
    hour = local.hour % 12 or 12
    ampm = 'a.m.' if local.hour < 12 else 'p.m.'
    # non-breaking spaces keep "4:56 a.m. PT" together when the stamp wraps on a phone
    clock = f'{hour}:{local.minute:02d}' if local.minute else str(hour)    # "7 a.m.", never "7:00 a.m."
    return f'{local.strftime("%B")} {local.day}, {local.year}, {clock}\u00a0{ampm}\u00a0{zone}'


def staff_date(value) -> str:
    dt = _parse_iso(value)
    if not dt:
        return ''
    local, _zone = _pacific(dt)
    return f'{local.strftime("%B")} {local.day}, {local.year}'


@bp.get('/activity')
def activity():
    if not is_admin():
        from flask import abort
        abort(403)
    try:
        page = max(1, int(request.args.get('page', '1')))
    except ValueError:
        page = 1
    per = 50
    total = int(db.scalar('SELECT COUNT(*) FROM audit_log', default=0) or 0)
    rows = cms_store.recent_activity(per, (page - 1) * per)
    pages = max(1, (total + per - 1) // per)
    return render_staff('admin/activity.html', 'Activity Log', rows=rows, page=page, pages=pages, total=total,
                        page_base=url_for('admin.activity'))
