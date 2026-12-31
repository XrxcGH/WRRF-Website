"""Contact page and the contact/volunteer form handler.

POST /contact accepts both forms (hidden field form=contact|volunteer). Every field is read as one
string (repeated or missing fields never raise), cleaned, length-checked and validated. A filled
honeypot is accepted silently and stored nowhere. Messages are always stored; the email
notification runs in a background thread with timeouts, and nothing about mail can fail the request.
An expired form or a rate limit shows the form again with the typed text; nothing is processed then.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from flask import Blueprint, current_app, flash, redirect, request, url_for

from .. import db
from ..content_store import get_blocks, get_lists
from ..db import now_iso
from ..errors import render_error
from ..language_help import prefill_subject
from ..mailer import notify_contact, queue_confirmation
from ..security import LIMITERS, CrossSiteError, CSRFError, RateLimited, RateLimiter, check_rate, client_ip
from ..views import render_page, valid_email
from .trust import safety_contact

bp = Blueprint('contact', __name__)

FIELDS = {  # name -> (max length, multi-line)
    'name': (120, False),
    'email': (254, False),
    'team': (150, False),
    'topic': (80, False),
    'subject': (150, False),
    'message': (5000, True),
}
HONEYPOT = 'leave_blank'
# Only forms that are accepted and stored count against LIMITERS['contact'] (6 per 10 minutes). A visitor who is
# fixing validation errors is counted here instead, with a far larger allowance, so correcting a form never locks
# them out while a script that posts nothing but junk is still slowed down.
LIMITERS.setdefault('contact_invalid', RateLimiter('contact_invalid', 40, 10 * 60))
SLOW_DOWN = 'Too many messages from this connection. Please wait a few minutes and try again.'
_CTRL_LINE = re.compile(r'[\x00-\x1f\x7f  ‪-‮⁦-⁩]')
_CTRL_MULTI = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f‪-‮⁦-⁩]')


# The sentences a visitor sees when a field is wrong. Each is an editable block (app/content/contact.py), printed on the
# inputs as well, so the check in the browser (main.js) and this one use the same words.
ERROR_DEFAULTS = {
    'name': 'Enter your name.',
    'email': 'Enter a valid email address, like name@example.org.',
    'topic': 'Choose a topic from the list.',
    'message': 'Write a message.',
}


class FieldError(str):
    """A validation sentence that remembers which field it is about, so the page can link it to the input."""
    field = ''

    def __new__(cls, text: str, field: str = ''):
        obj = super().__new__(cls, text)
        obj.field = field
        return obj


def error_text(name: str, which: str = 'contact') -> FieldError:
    """The editable sentence for one field (block contact_error_<name>), with the built-in wording as the fallback.
    The Volunteer sign-up form may word a field its own way (block volunteer_error_<name>: its menu is not a list of
    topics and its message box asks about availability, so "Choose a topic" and "Write a message." do not fit); a
    blank or missing block falls back to the shared one."""
    try:
        blocks = get_blocks()
        own = str(blocks.get(f'volunteer_error_{name}') or '').strip() if which == 'volunteer' else ''
        text = own or str(blocks.get(f'contact_error_{name}') or '').strip()
    except Exception:
        text = ''
    return FieldError(text or ERROR_DEFAULTS[name], name)


def blank_form() -> dict:
    return {k: '' for k in FIELDS}


def field(name: str) -> str:
    """The first submitted value of a form field as a string ('' when missing)."""
    values = request.form.getlist(name)
    value = values[0] if values else ''
    return value if isinstance(value, str) else ''


def clean(value: str, multiline: bool) -> str:
    if multiline:
        value = _CTRL_MULTI.sub('', value.replace('\r\n', '\n').replace('\r', '\n'))
        value = re.sub(r'\n{4,}', '\n\n\n', value)
        return value.strip()
    return ' '.join(_CTRL_LINE.sub(' ', value).split())


def read_form() -> tuple[dict, list[str], str]:
    """Returns (values, errors, which_form)."""
    which = 'volunteer' if field('form') == 'volunteer' else 'contact'
    values, errors = {}, []
    for name, (limit, multi) in FIELDS.items():
        raw = field(name)
        if len(raw) > limit * 2 + 100:  # far too long: do not even clean it
            raw = raw[: limit * 2 + 100]
        value = clean(raw, multi)
        if len(value) > limit:
            errors.append(FieldError(f'The {name} is too long ({len(value)} characters; the limit is {limit}).', name))
            value = value[:limit]
        values[name] = value
    values['email'] = values['email'].lower() if valid_email(values['email']) else values['email']
    if not values['name']:
        errors.append(error_text('name'))
    if not valid_email(values['email']):
        errors.append(error_text('email'))
    lists = get_lists()
    key = 'volunteer_form_topics' if which == 'volunteer' else 'contact_form_topics'
    allowed = [t.get('label', '') for t in lists.get(key, []) if t.get('label')]
    if allowed and values['topic'] not in allowed:
        errors.append(error_text('topic', which))
    if not values['message']:
        errors.append(error_text('message', which))
    return values, errors, which


def success_message(which: str) -> str:
    """The sentence shown once after a send: sign-up wording for the volunteer form, message wording for Contact."""
    blocks = get_blocks()
    if which == 'volunteer':
        return blocks.get('volunteer_success_message') or 'Thank you, we received your sign-up. We will be in touch soon.'
    return blocks.get('contact_success_message') or 'Thank you, your message has been sent. We will be in touch soon.'


def _reshow(text: str, status: int, headers: dict | None = None):
    """The form again with what was typed and one sentence about why it was not sent."""
    values, _errors, which = read_form()
    template = 'pages/volunteer.html' if which == 'volunteer' else 'pages/contact.html'
    html = render_page(template, section=which, form=values, form_errors=[text])
    return html, status, {'Cache-Control': 'no-store', **(headers or {})}


@bp.errorhandler(CSRFError)
def _expired(error):
    if isinstance(error, CrossSiteError):   # never put another website's text into our form, with a fresh token
        return render_error(403, error)
    had_cookie = current_app.config['SESSION_COOKIE_NAME'] in request.cookies
    key = 'contact_form_expired' if had_cookie else 'contact_form_cookies'
    return _reshow(get_blocks().get(key) or error.description, 403)


@bp.errorhandler(RateLimited)
def _too_many(error):
    minutes = max(1, (error.retry_after + 59) // 60)
    wait = '1 minute' if minutes == 1 else f'{minutes} minutes'
    text = str(get_blocks().get('contact_form_wait') or SLOW_DOWN).replace('{wait}', wait)
    return _reshow(text, 429, {'Retry-After': str(error.retry_after)})


def is_safety_topic(topic: str) -> bool:
    return any(row.get('label') == topic and (row.get('key') or topic).strip().lower() in ('safety', 'safety concern')
               for row in get_lists().get('contact_form_topics', []))


def is_safety_message(values: dict) -> bool:
    """Whether staff access is limited (cms_store.SAFETY_READERS): the Safety topic, or "safety" in the topic or
    subject, because the site has told people to put it there."""
    return is_safety_topic(values['topic']) or 'safety' in f"{values['topic']} {values['subject']}".lower()


def safety_recipient(topic: str) -> str:
    """The dedicated safety address for a message with the Safety topic while it is live, else ''."""
    contact = safety_contact() if is_safety_topic(topic) else None
    return contact['email'] if contact and contact['dedicated'] else ''


@bp.get('/contact')
def index():
    form = blank_form()
    wanted = request.args.get('topic', '')[:80].strip().lower()  # /contact?topic=sponsor preselects a topic
    if wanted:
        for t in get_lists().get('contact_form_topics', []):
            if wanted in ((t.get('label') or '').lower(), (t.get('key') or '').lower()) and t.get('label'):
                form['topic'] = t['label']
                break
    # /contact?topic=language&page=/calgames names the page the visitor was reading (validated, never stored).
    form['subject'] = prefill_subject(request.args.get('page', ''), form['topic'])
    return render_page('pages/contact.html', section='contact', form=form, form_errors=[])


@bp.post('/contact')
def submit():
    which = 'volunteer' if field('form') == 'volunteer' else 'contact'
    back = url_for('volunteer.index' if which == 'volunteer' else 'contact.index') + '#form-sent'

    if field(HONEYPOT).strip():
        check_rate('contact', description=SLOW_DOWN)
        current_app.logger.info('contact form honeypot filled; message discarded (%s)', client_ip())
        flash(success_message(which), 'success')
        return redirect(back)

    values, errors, which = read_form()
    if errors:
        check_rate('contact_invalid', description=SLOW_DOWN)
        template = 'pages/volunteer.html' if which == 'volunteer' else 'pages/contact.html'
        return render_page(template, section=which, form=values, form_errors=errors), 400
    check_rate('contact', description=SLOW_DOWN)
    # Filled in only now, so a form shown again with errors keeps an empty subject when the topic is changed.
    values['subject'] = values['subject'] or ('Volunteer interest' if which == 'volunteer'
                                              else values['topic'] or 'Website message')

    # A double click or a resubmitted page should not store (or email) the same message twice.
    since = (datetime.now(timezone.utc) - timedelta(minutes=10)).strftime('%Y-%m-%dT%H:%M:%S')
    duplicate = db.get('SELECT id FROM contact_messages WHERE email = ? AND message = ? AND name = ? AND team = ? '
                       'AND topic = ? AND subject = ? AND created_at >= ?',
                       [values['email'], values['message'], values['name'], values['team'], values['topic'],
                        values['subject'], since])
    if not duplicate:
        db.run('INSERT INTO contact_messages (name, email, team, topic, subject, message, ip, user_agent, created_at, safety) '
               'VALUES (?,?,?,?,?,?,?,?,?,?)',
               [values['name'], values['email'], values['team'], values['topic'], values['subject'], values['message'],
                client_ip(), clean(request.headers.get('User-Agent', ''), False)[:300], now_iso(),
                int(is_safety_message(values))])
        try:
            notify_contact(current_app.config['WRRF_SETTINGS'], values, fallback_to=get_blocks().get('contact_email', ''),
                           to=safety_recipient(values['topic']))
        except Exception:
            current_app.logger.exception('contact notification could not be queued')
        # Optional confirmation to the sender (toggle contact_confirm_email, off by default; capped; see app/mailer.py).
        try:
            queue_confirmation(current_app._get_current_object(), current_app.config['WRRF_SETTINGS'],
                               email=values['email'], form=which, ip=client_ip(), blocks=get_blocks(), lists=get_lists())
        except Exception:
            current_app.logger.exception('confirmation email could not be queued')
    flash(success_message(which), 'success')
    return redirect(back)
