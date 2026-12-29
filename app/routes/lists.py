"""Mailing lists on Google Groups: the join component's data, the automated sign-up, and the staff status page.

Join-link mode (default): `maillists(where)` (a Jinja global) returns the configured rows of the `maillists` list
block for a page, each with the link its button opens: the group's own page on Google Groups, or a
`group+subscribe@domain` email when only the address is known. Google handles confirmation and unsubscribing.

One source of truth: every join, subscribe-to-the-group, or group link on the site (Home, every footer, Volunteer,
Calendar, CalGames) comes from `maillists(where)`. While no row has a join link or a group address, it returns [],
and each of those places prints nothing: no button, no heading, no empty band. No other block stores a group link.

Automated mode (toggle `maillists_api_enabled`, off by default; also needs SMTP and the Google settings, see
app/groups.py): the buttons go to /lists/join, where a person enters an email. The site emails a signed link that
expires after CONFIRM_MAX_AGE; the confirmation page adds the person through the provider. Guards:

* every POST is checked against the site-wide CSRF rule; the honeypot field `leave_blank` must stay empty;
* per IP: SIGNUP_PER_IP sign-up requests and CONFIRM_PER_IP confirmations an hour (429 for that connection only);
* per address: SIGNUP_PER_ADDRESS emails a day, and SIGNUP_PER_DAY for the whole site, silently skipped;
* every accepted request ends on the same "check your inbox" page whatever happened (sent, capped, honeypot), so
  the site never reveals whether an address is known; nothing is looked up before the person confirms;
* no cookie is set by the buttons on Home or Volunteer: only the sign-up and confirmation pages carry a form;
* the confirmation token is sealed, not just signed, so the email address does not appear in server logs, and
  nothing about the person is stored by the site (the audit log records the list name only).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import re
import secrets
import threading
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

from flask import Blueprint, abort, current_app, flash, redirect, request, url_for
from itsdangerous import BadSignature, SignatureExpired, TimestampSigner

from .. import content, db, mailer
from ..content_store import get_blocks, get_lists
from ..features import gated, live
from ..groups import GroupsError, env_settings, get_provider, missing_packages
from ..sanitize import safe_url
from ..security import LIMITERS, RateLimiter, check_rate, client_ip, current_user, login_required, role_required
from ..views import absolute_url, render_page, valid_email

log = logging.getLogger('wrrf.lists')
bp = Blueprint('maillists', __name__)

TOGGLE = 'maillists_api_enabled'
JOIN_LABEL_KEY = 'layout_footer_join'    # the one label of every join button (app/content/lists.py)
CONFIRM_MAX_AGE = 3 * 24 * 3600          # the wording in maillists_sent_text and the email says "three days"
SIGNUP_PER_IP = 10                       # sign-up requests per IP per hour (429 beyond)
SIGNUP_PER_ADDRESS = 2                   # confirmation emails to one address per day (silently skipped beyond)
SIGNUP_PER_DAY = 200                     # confirmation emails for the whole site per day (silently skipped beyond)
CONFIRM_PER_IP = 30                      # confirmation clicks per IP per hour
# Every place a join button or link can appear. Each one prints nothing at all while no row is usable for it:
# home = the join band, footer = the join button, volunteer = the card beside the form, calendar = the button beside
# Subscribe, calgames = the line in Team Registration.
PLACES = ('home', 'volunteer', 'footer', 'calendar', 'calgames')
PLACE_LABELS = {'home': 'Home', 'volunteer': 'Volunteer', 'footer': 'Footer', 'calendar': 'Calendar',
                'calgames': 'CalGames'}
HONEYPOT = 'leave_blank'

LIMITERS.setdefault('lists_signup', RateLimiter('lists_signup', SIGNUP_PER_IP, 3600))
LIMITERS.setdefault('lists_address', RateLimiter('lists_address', SIGNUP_PER_ADDRESS, 24 * 3600))
LIMITERS.setdefault('lists_day', RateLimiter('lists_day', SIGNUP_PER_DAY, 24 * 3600))
LIMITERS.setdefault('lists_confirm', RateLimiter('lists_confirm', CONFIRM_PER_IP, 3600))
SLOW_DOWN = 'Too many sign-up requests from this connection. Please wait an hour and try again.'


# ------------------------------------------------------------------------------------------------ the list rows
def _places(value: str) -> set[str]:
    words = {w for w in re.split(r'[\s,;]+', (value or '').lower()) if w}
    return set(PLACES) if 'all' in words else words & set(PLACES)


def list_id(address: str) -> str:
    """A short, stable id for a group address (used in /lists/join?list=...; reveals nothing new)."""
    return hashlib.sha256(address.strip().lower().encode()).hexdigest()[:10]


def subscribe_mailto(address: str) -> str:
    local, _, domain = address.partition('@')
    return f'mailto:{local}+subscribe@{domain}?subject=subscribe'


def join_label() -> str:
    """The ONE label of every join button on the site ("Join the mailing list", owner, November 2026): the footer,
    Home, Volunteer, Calendar, and CalGames all print it. Staff edit it once (block layout_footer_join, Global group,
    Mailing lists). A blank save hides the footer button (footer.html); every other button keeps the shipped words,
    so a button is never printed without a name."""
    label = ' '.join((get_blocks().get(JOIN_LABEL_KEY) or '').split())
    return label or content.DEFAULTS[JOIN_LABEL_KEY]


def configured_lists() -> list[dict]:
    """Every usable row (a name plus a join link or a valid group address), with its derived fields."""
    button = join_label()
    out = []
    for row in get_lists().get('maillists') or []:
        label = ' '.join((row.get('label') or '').split())
        address = (row.get('group_address') or '').strip().lower()
        address = address if valid_email(address) else ''
        join = safe_url(row.get('join_url') or '', allow_relative=False)
        join = join if join.startswith(('https://', 'http://')) else ''
        if not label or not (join or address):
            continue
        out.append({'label': label, 'description': (row.get('description') or '').strip(),
                    'audience': (row.get('audience') or '').strip(), 'address': address, 'join_url': join,
                    'places': _places(row.get('show_on') or ''),
                    'button': button,      # one label everywhere; a row's old button text of its own is not read
                    'id': list_id(address) if address else ''})
    return out


def setup_problems() -> list[str]:
    """What stops the automated mode from working (the toggle itself is not counted)."""
    out = []
    settings = current_app.config.get('WRRF_SETTINGS')
    if not (settings and settings.mail_enabled and valid_email(settings.smtp_from or settings.smtp_user or '')):
        out.append('The server cannot send email: set SMTP_HOST and SMTP_FROM.')
    out += get_provider(current_app).problems()
    if not any(r['address'] for r in configured_lists()):
        out.append('No list row has a group email address yet.')
    return out


def api_ready() -> bool:
    return live(TOGGLE) and not setup_problems()


def maillists(where: str | None = None) -> list[dict]:
    """Rows for one place (home, volunteer, footer), or every row (None), each with mode, href and external."""
    rows = configured_lists()
    api = None
    out = []
    for r in rows:
        if where is not None and where not in r['places']:
            continue
        if r['address'] and (api if api is not None else (api := api_ready())):
            r.update(mode='api', href=url_for('maillists.join', list=r['id']) + '#signup', external=False)
        elif r['join_url']:
            r.update(mode='link', href=r['join_url'], external=True)
        elif r['address']:
            r.update(mode='mailto', href=subscribe_mailto(r['address']), external=False)
        else:   # pragma: no cover - configured_lists() never yields such a row
            continue
        out.append(r)
    return out


def maillists_note(rows: list[dict]) -> str:
    blocks = get_blocks()
    if rows and all(r['mode'] == 'api' for r in rows):
        return blocks.get('maillists_note_api', '')
    return blocks.get('maillists_note_google', '') if rows else ''


@bp.record_once
def _register_globals(state) -> None:
    state.app.jinja_env.globals.update(maillists=maillists, maillists_note=maillists_note)


# ------------------------------------------------------------------------------- sealed confirmation tokens
def _keys() -> tuple[bytes, str]:
    secret = current_app.secret_key
    secret = secret.encode() if isinstance(secret, str) else bytes(secret or b'')
    return hmac.new(secret, b'wrrf-maillists-seal', hashlib.sha256).digest(), 'wrrf-maillists-confirm'


def _stream(key: bytes, nonce: bytes, n: int) -> bytes:
    out = b''
    counter = 0
    while len(out) < n:
        out += hmac.new(key, nonce + counter.to_bytes(4, 'big'), hashlib.sha256).digest()
        counter += 1
    return out[:n]


def make_token(address: str, email: str) -> str:
    """Sign and seal {group, email}: HMAC-SHA256 keystream (stdlib) inside an itsdangerous timestamped signature."""
    key, salt = _keys()
    plain = json.dumps({'g': address, 'e': email}, separators=(',', ':')).encode()
    nonce = secrets.token_bytes(16)
    sealed = nonce + bytes(a ^ b for a, b in zip(plain, _stream(key, nonce, len(plain))))
    body = base64.urlsafe_b64encode(sealed).rstrip(b'=')
    return TimestampSigner(current_app.secret_key, salt=salt).sign(body).decode()


def read_token(token: str, max_age: int = CONFIRM_MAX_AGE) -> dict | None:
    """{'g': group, 'e': email}, or None when the token is broken, forged or older than max_age."""
    if not token or len(token) > 1024:
        return None
    key, salt = _keys()
    try:
        body = TimestampSigner(current_app.secret_key, salt=salt).unsign(token, max_age=max_age)
        sealed = base64.urlsafe_b64decode(body + b'=' * (-len(body) % 4))
    except (BadSignature, SignatureExpired, ValueError):
        return None
    if len(sealed) < 17:
        return None
    nonce, cipher = sealed[:16], sealed[16:]
    try:
        data = json.loads(bytes(a ^ b for a, b in zip(cipher, _stream(key, nonce, len(cipher)))))
    except ValueError:
        return None
    if not isinstance(data, dict) or not valid_email(str(data.get('g', ''))) or not valid_email(str(data.get('e', ''))):
        return None
    return {'g': str(data['g']).lower(), 'e': str(data['e']).lower()}


def _address_key(email: str) -> str:
    """Rate-limit key for an address: a keyed hash, so the limiter's memory holds no email addresses."""
    secret = current_app.secret_key
    secret = secret.encode() if isinstance(secret, str) else bytes(secret or b'')
    return hmac.new(secret, b'maillists-address:' + email.encode(), hashlib.sha256).hexdigest()


def _allowed(limiter: str, key: str) -> bool:
    if current_app.config.get('RATELIMIT_DISABLED'):
        return True
    return LIMITERS[limiter].hit(key)[0]


# --------------------------------------------------------------------------------------- the confirmation email
def build_confirmation_email(row: dict, to_addr: str, link: str, from_addr: str) -> EmailMessage:
    blocks = get_blocks()
    em = EmailMessage()
    em['Subject'] = blocks.get('maillists_mail_subject', '') or 'Confirm your mailing list sign-up'
    em['From'] = formataddr(('Western Region Robotics Forum', from_addr))
    em['To'] = to_addr
    em['Date'] = formatdate(localtime=False)
    em['Message-ID'] = make_msgid(domain=from_addr.split('@')[-1] if '@' in from_addr else None)
    em['Auto-Submitted'] = 'auto-generated'
    em['X-Auto-Response-Suppress'] = 'All'
    lines = ['Hello,', '', blocks.get('maillists_mail_intro', ''), '', row['label'], '',
             blocks.get('maillists_mail_action', ''), link, '', blocks.get('maillists_mail_ignore', ''), '',
             blocks.get('maillists_mail_signoff', '')]
    footer = postal_footer(blocks)
    if footer:
        lines += ['', footer]
    em.set_content('\n'.join(lines).strip() + '\n')
    return em


def postal_footer(blocks) -> str:
    """The legal name and postal address on one line, from the single-source blocks: the Global 'Mailing address'
    block (which starts with the legal name), with the 'Legal Name' row of the About page's nonprofit facts put in
    front only when staff have written the address without it. So the name appears exactly once."""
    lines = [' '.join(x.split()) for x in re.split(r'\n|<br\s*/?>', blocks.get('contact_address', '') or '', flags=re.I)]
    lines = [x for x in lines if x]
    if not lines:
        return ''
    legal = next((str(r.get('text') or '').strip() for r in get_lists().get('about_legal_facts') or []
                  if str(r.get('term') or '').strip().lower() == 'legal name'), '')
    name = legal.rstrip('.').rsplit(',', 1)[0].strip().lower()     # "Western Region Robotics Forum"
    if legal and not (name and lines[0].lower().startswith(name)):
        lines.insert(0, legal)
    return ', '.join(lines)


def _send_confirmation(row: dict, email: str) -> None:
    settings = current_app.config.get('WRRF_SETTINGS')
    from_addr = (settings.smtp_from or settings.smtp_user) if settings else ''
    link = absolute_url(url_for('maillists.confirm', t=make_token(row['address'], email)))
    em = build_confirmation_email(row, email, link, from_addr)
    if current_app.config.get('TESTING'):
        mailer._send(settings, em, label='mailing list confirmation')
        return
    threading.Thread(target=mailer._send, args=(settings, em, 'mailing list confirmation'),
                     name='wrrf-mail-lists', daemon=True).start()


# ---------------------------------------------------------------------------------------------- public pages
def _staff_preview_allowed() -> bool:
    return live(TOGGLE) or current_user() is not None


@bp.get('/lists/join')
@gated(TOGGLE)
def join():
    ready = not setup_problems()
    rows = maillists(None)
    form_rows = [r for r in configured_lists() if r['address']] if ready else []
    chosen = (request.args.get('list') or '')[:20]
    return render_page('pages/lists-join.html', title_key='lists_join', section='contact', rows=rows,
                       form_rows=form_rows, ready=ready, sent=request.args.get('sent') == '1',
                       form={'email': '', 'list': chosen}, form_errors=[])


@bp.post('/lists/join')
def join_post():
    if not _staff_preview_allowed():
        abort(404)
    if setup_problems():
        if current_user() is not None:
            flash('Automated sign-up is not set up yet. Staff > Mailing Lists shows what is missing.', 'error')
            return redirect(url_for('maillists.staff'))
        abort(404)
    check_rate('lists_signup', description=SLOW_DOWN)
    blocks = get_blocks()
    raw_email = (request.form.getlist('email') or [''])[0]
    email = ' '.join(str(raw_email).split())[:254].lower()
    chosen = str((request.form.getlist('list') or [''])[0])[:20]
    rows = [r for r in configured_lists() if r['address']]
    row = next((r for r in rows if r['id'] == chosen), None)
    if row is None and len(rows) == 1 and not chosen:
        row = rows[0]
    errors = []
    if not valid_email(email):
        errors.append(blocks.get('maillists_form_error_email', ''))
    if row is None:
        errors.append(blocks.get('maillists_form_error_list', ''))
    if (request.form.getlist(HONEYPOT) or [''])[0]:
        errors = []                       # a bot: no email, the same answer as everyone else
    elif errors:
        return render_page('pages/lists-join.html', title_key='lists_join', section='contact',
                           rows=maillists(None), form_rows=rows, ready=True, sent=False,
                           form={'email': email if len(email) < 255 else '', 'list': chosen},
                           form_errors=[e for e in errors if e]), 400
    else:
        if _allowed('lists_address', _address_key(email)) and _allowed('lists_day', 'site'):
            try:
                _send_confirmation(row, email)
            except Exception as exc:   # never reveal a failure that depends on the address
                log.error('mailing list confirmation not sent: %s', exc.__class__.__name__)
        else:
            log.info('mailing list confirmation skipped (cap reached)')
    return redirect(url_for('maillists.join', sent='1') + '#signup', code=303)


def _confirm_page(state: str, row: dict | None = None, token: str = '', status: int = 200):
    blocks = get_blocks()
    titles = {'confirm': 'maillists_confirm_title', 'done': 'maillists_done_title',
              'expired': 'maillists_expired_title', 'failed': 'maillists_failed_title'}
    texts = {'confirm': 'maillists_confirm_text', 'done': 'maillists_done_text',
             'expired': 'maillists_expired_text', 'failed': 'maillists_failed_text'}
    return render_page('pages/lists-confirm.html', title_key='lists_confirm', section='contact', noindex=True,
                       state=state, heading=blocks.get(titles[state], ''), text=blocks.get(texts[state], ''),
                       row=row, token=token), status


def _row_for(address: str) -> dict | None:
    return next((r for r in configured_lists() if r['address'] == address), None)


@bp.get('/lists/confirm')
@gated(TOGGLE)
def confirm():
    token = (request.args.get('t') or '')[:1024]
    data = read_token(token)
    row = _row_for(data['g']) if data else None
    if not data or row is None:
        return _confirm_page('expired')
    return _confirm_page('confirm', row=row, token=token)


@bp.post('/lists/confirm')
def confirm_post():
    if not _staff_preview_allowed():
        abort(404)
    check_rate('lists_confirm', description=SLOW_DOWN)
    token = str((request.form.getlist('t') or [''])[0])[:1024]
    data = read_token(token)
    row = _row_for(data['g']) if data else None
    if not data or row is None:
        return _confirm_page('expired', status=400)
    try:
        result = get_provider(current_app).add_member(row['address'], data['e'])
    except GroupsError as exc:
        log.error('mailing list sign-up failed for %s: %s', row['label'], str(exc)[:200])
        db.audit(None, 'maillist_signup_failed', f"{row['label']}: {str(exc)[:200]}")
        return _confirm_page('failed', row=row, status=503)
    db.audit(None, 'maillist_signup_confirmed', f"{row['label']} ({'already a member' if result == 'exists' else 'added'})")
    return _confirm_page('done', row=row)


# ---------------------------------------------------------------------------------------------- staff status
def _recent_events(limit: int = 12) -> list[dict]:
    try:
        return db.all("SELECT action, detail, created_at FROM audit_log WHERE action LIKE 'maillist_%' "
                      'ORDER BY id DESC LIMIT ?', [limit])
    except Exception:
        return []


def status() -> dict:
    """Everything the staff status panel shows. Never includes secret values or member addresses."""
    settings = current_app.config.get('WRRF_SETTINGS')
    env = env_settings(current_app.config)
    provider = get_provider(current_app)
    mail_ok = bool(settings and settings.mail_enabled and valid_email(settings.smtp_from or settings.smtp_user or ''))
    rows = configured_lists()
    all_rows = get_lists().get('maillists') or []
    problems = setup_problems()
    toggle = live(TOGGLE)
    checks = [
        ('Automated mode switched on (Website Content, Global)', toggle),
        ('Server can send email (SMTP_HOST, SMTP_FROM)', mail_ok),
        ('GOOGLE_GROUPS_SERVICE_ACCOUNT_FILE set and readable', bool(env['key_file'])
         and not any('SERVICE_ACCOUNT_FILE' in p for p in provider.problems())),
        ('GOOGLE_GROUPS_ADMIN_EMAIL set', '@' in env['admin_email'] or getattr(provider, 'name', '') == 'Test provider'),
        ('Optional packages installed (requirements-optional.txt)',
         not missing_packages() or getattr(provider, 'name', '') == 'Test provider'),
        ('At least one list has a group address', any(r['address'] for r in rows)),
    ]
    mode = 'Automated sign-up' if toggle and not problems else 'Join links (Google Groups pages)'
    return {'mode': mode, 'toggle': toggle, 'ready': not problems, 'problems': problems, 'checks': checks,
            'provider': getattr(provider, 'name', 'Provider'), 'hidden': len(all_rows) - len(rows),
            # "Shows On" names the places as staff read them (Home, Volunteer, Footer), in page order, never the raw keys
            'rows': [dict(r, shows_on=', '.join(PLACE_LABELS[p] for p in PLACES if p in r['places']))
                     for r in maillists(None)],
            'events': _recent_events()}


@bp.get('/staff/lists')
@login_required
def staff():
    from .admin import render_staff
    return render_staff('admin/maillists.html', 'Mailing Lists', info=status())


@bp.post('/staff/lists/check')
@role_required('admin')
def staff_check():
    """Ask Google for each group (groups.get): proves the key, the delegation and the group address."""
    provider = get_provider(current_app)
    problems = provider.problems()
    if problems:
        # one short sentence: the page's own "Missing for Automated Mode" box already lists every missing setting
        flash('Not set up yet. See what is missing under Mode in Use.', 'error')
        return redirect(url_for('maillists.staff'))
    rows = [r for r in configured_lists() if r['address']]
    if not rows:
        flash('No list row has a group address to check.', 'info')
        return redirect(url_for('maillists.staff'))
    for r in rows:
        try:
            g = provider.get_group(r['address'])
            flash(f"{r['label']}: connected to {g['email']}.", 'success')
        except GroupsError as exc:
            flash(f"{r['label']}: {exc}", 'error')
    db.audit(current_user()['id'], 'maillist_connection_checked', f"{len(rows)} group{'' if len(rows) == 1 else 's'}")
    return redirect(url_for('maillists.staff'))
