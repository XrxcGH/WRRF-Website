"""Email delivery with smtplib, in a background thread so a slow mail server never holds a request.

If SMTP_HOST is not set, nothing is sent and a line is logged: every contact message is stored in
the database first, so nothing is lost either way. Recipient: CONTACT_TO, else the 'Primary contact
email' block. STARTTLS is required on port 587 style servers (SMTP_SECURITY=starttls, the default),
implicit TLS on 465 (SMTP_SECURITY=ssl).

The second kind of mail is the optional confirmation to the person who wrote (queue_confirmation, further down).
It is off until staff turn on the `contact_confirm_email` toggle, needs SMTP, is sent only after the message is
stored, and is capped per address, per IP and per day. It never repeats anything the sender typed.
"""
from __future__ import annotations

import html as _html
import logging
import re
import smtplib
import sqlite3
import ssl
import threading
import time
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

log = logging.getLogger('wrrf.mailer')
MAIL_FAILURE_KEY = 'mail:last_failure'   # wrrf_meta: the failure class and time, shown on the staff dashboard
TIMEOUT = 15  # seconds per SMTP operation
EMAIL_RE = re.compile(r'^[A-Za-z0-9._%+\'-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$')


def _one_line(value: str, limit: int = 200) -> str:
    return ' '.join((value or '').split())[:limit]


def build_contact_message(msg: dict, to_addr: str, from_addr: str) -> EmailMessage:
    topic = _one_line(msg.get('topic') or 'Message', 60)
    subject = _one_line(msg.get('subject') or 'New message', 150)
    em = EmailMessage()
    em['Subject'] = f'[Website: {topic}] {subject}'
    em['From'] = formataddr(('WRRF website', from_addr))
    em['To'] = to_addr
    if EMAIL_RE.match(msg.get('email') or ''):
        em['Reply-To'] = formataddr((_one_line(msg.get('name') or '', 80), msg['email']))
    em['Message-ID'] = make_msgid(domain=from_addr.split('@')[-1] if '@' in from_addr else None)
    lines = ['New message from the WRRF website contact form:', '',
             f"Name: {_one_line(msg.get('name') or '', 120)}",
             f"Email: {_one_line(msg.get('email') or '', 254)}"]
    if msg.get('team'):
        lines.append(f"Team or organization: {_one_line(msg['team'], 150)}")
    lines += [f'Topic: {topic}', '', (msg.get('message') or '').replace('\r\n', '\n')]
    em.set_content('\n'.join(lines) + '\n')
    return em


def _record_notification(app, failure: str) -> None:
    """Keep the last staff-notification failure (class and time only, no addresses or text); '' clears it."""
    if app is None:
        return
    try:
        with app.app_context():   # its own connection, so this works from the mail thread
            from . import db
            if failure:
                db.run('INSERT INTO wrrf_meta (key, value, updated_at) VALUES (?,?,?) '
                       'ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at',
                       [MAIL_FAILURE_KEY, failure, db.now_iso()])
            else:
                db.run('DELETE FROM wrrf_meta WHERE key = ?', [MAIL_FAILURE_KEY])
    except Exception as exc:
        log.error('mail status could not be saved: %s', exc.__class__.__name__)


def _send(settings, em: EmailMessage, label: str = 'contact notification', app=None) -> bool:
    """Send one message. The log names the recipient only for staff notifications: a visitor's address (a
    confirmation or a mailing-list link) never reaches the application log, which the privacy policy relies on."""
    to = str(em['To'] or '')
    shown = to if label == 'contact notification' else 'the requester'
    try:
        context = ssl.create_default_context()
        if settings.smtp_security == 'ssl':
            server = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=TIMEOUT, context=context)
        else:
            server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=TIMEOUT)
        with server:
            if settings.smtp_security != 'ssl':
                server.ehlo()
                if settings.smtp_security != 'none':
                    server.starttls(context=context)  # required: refuses to continue without TLS
                    server.ehlo()
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_pass)
            server.send_message(em)
        log.info('%s sent to %s', label, shown)
        _record_notification(app, '')
        return True
    except Exception as exc:  # never crash a request or the worker thread
        detail = str(exc)[:200]
        if to and shown != to:
            detail = detail.replace(to, shown)
        log.error('%s failed: %s', label, exc.__class__.__name__ + ': ' + detail)
        _record_notification(app, exc.__class__.__name__)
        return False


def notify_contact(settings, msg: dict, fallback_to: str = '', wait: bool = False, to: str = '') -> bool:
    """Queue the notification. Returns False when mail is disabled or no recipient is valid. `to`, when given,
    replaces the usual recipient (the dedicated safety address)."""
    from flask import current_app, has_app_context
    app = current_app._get_current_object() if has_app_context() else None
    to_addr = to or (settings.contact_to if EMAIL_RE.match(settings.contact_to or '') else fallback_to)
    if not settings.mail_enabled:
        log.info('SMTP not configured; contact message stored only (would have emailed %s)', to_addr or 'nobody')
        return False
    if not EMAIL_RE.match(to_addr or ''):
        log.error('no valid recipient for contact notifications: set CONTACT_TO')
        _record_notification(app, 'NoValidRecipient')
        return False
    from_addr = settings.smtp_from or settings.smtp_user
    if not EMAIL_RE.match(from_addr or ''):
        log.error('SMTP_FROM is not a valid address; notification not sent')
        _record_notification(app, 'InvalidSender')
        return False
    em = build_contact_message(msg, to_addr, from_addr)
    t = threading.Thread(target=_send, args=(settings, em), kwargs={'app': app}, name='wrrf-mail', daemon=True)
    t.start()
    if wait:
        t.join(TIMEOUT * 4)
    return True


# ---------------------------------------------------------------------------------------------------------------
# Confirmation to the person who sent the Contact or Volunteer form.
#
# Backscatter is the risk: the address was typed by a stranger and could belong to somebody else. So the mail is
# short, never echoes the message or the name, goes to one address only (no CC, no BCC), is capped hard, and is
# never sent to role or no-reply style addresses or to WRRF's own domain. Everything is logged in the table
# confirmation_log (migration 164); rows older than CONFIRM_KEEP_DAYS are removed as new ones are written and
# hourly while the site gets any request (prune_confirmations), because the Privacy page promises 90 days.
# ---------------------------------------------------------------------------------------------------------------
CONFIRM_PER_ADDRESS = 1       # confirmations to one address in 24 hours
CONFIRM_PER_IP = 5            # confirmations triggered from one IP address in 24 hours
CONFIRM_PER_DAY = 100         # confirmations for the whole site in 24 hours (a hard ceiling)
CONFIRM_WINDOW = timedelta(hours=24)
CONFIRM_KEEP_DAYS = 90
COUNTED = ('queued', 'sent', 'failed')   # statuses that use up an allowance (skips do not)

ROLE_LOCALS = frozenset({
    'abuse', 'admin', 'administrator', 'alerts', 'billing', 'bounce', 'bounces', 'contact', 'donotreply', 'enquiries',
    'enquiry', 'feedback', 'hello', 'help', 'helpdesk', 'hostmaster', 'hr', 'info', 'junk', 'list', 'listserv', 'mail',
    'mailer', 'mailer-daemon', 'marketing', 'news', 'newsletter', 'noc', 'noreply', 'notifications', 'office', 'orders',
    'postmaster', 'press', 'privacy', 'root', 'sales', 'security', 'service', 'spam', 'support', 'team', 'webmaster',
    'www',
})
_NO_REPLY = re.compile(r'^(no[-_.]?reply|do[-_.]?not[-_.]?reply|mailer[-_.]?daemon|bounces?[-_.=]|postmaster)')


def is_role_address(address: str) -> bool:
    """True for addresses nobody reads personally: no-reply, postmaster, info@, support@ and similar."""
    local = (address or '').rsplit('@', 1)[0].strip().lower().split('+', 1)[0]
    return local in ROLE_LOCALS or bool(_NO_REPLY.match(local))


def _domain(address: str) -> str:
    return (address or '').rsplit('@', 1)[-1].strip().lower() if '@' in (address or '') else ''


def confirmation_skip_reason(address: str, own: list[str]) -> str | None:
    """Why no confirmation may go to this address (None when it may). `own` lists WRRF's own addresses."""
    if not EMAIL_RE.match(address or '') or len(address) > 254 or '..' in address:
        return 'address'
    if is_role_address(address):
        return 'role-address'
    own_domains = {_domain(a) for a in own if EMAIL_RE.match(a or '')}
    if address.lower() in {a.lower() for a in own} or _domain(address) in own_domains:
        return 'own-address'   # never answer ourselves (a loop) or a colleague's mailbox with an automatic mail
    return None


def replies_live(blocks) -> bool:
    """True when WRRF email addresses are live ('emails_live', Global group). While they are not, the confirmation
    carries no Reply-To and its "how to add something" line points to the Contact form, never to a mailbox."""
    return str(blocks.get('emails_live', 'off') or 'off').strip().lower() == 'on'


def confirmation_parts(blocks, lists, form: str) -> dict:
    """The wording, from the content blocks. The response promise is the 'Replies' row of the Contact page's
    response facts, so the promise is written once; with no such row, no promise is made."""
    which = 'volunteer' if form == 'volunteer' else 'contact'
    promise = ''
    for row in (lists.get('contact_facts') or []):
        if (row.get('term') or '').strip().lower() == 'replies':
            promise = (row.get('text') or '').strip()
            break
    more_key = 'mail_confirm_more' if replies_live(blocks) else 'mail_confirm_more_form'
    return {
        'subject': _one_line(blocks.get(f'mail_confirm_subject_{which}', ''), 120),
        'intro': (blocks.get(f'mail_confirm_intro_{which}', '') or '').strip(),
        'promise': promise,
        'next': (blocks.get('mail_confirm_next', '') or '').strip(),
        'more': (blocks.get(more_key, '') or '').strip(),
        'ignore': (blocks.get('mail_confirm_ignore', '') or '').strip(),
        'signoff': (blocks.get('mail_confirm_signoff', '') or '').strip(),
        'org': (blocks.get('mail_confirm_org', '') or '').strip(),
    }


def _text_body(p: dict) -> str:
    middle = ' '.join(x for x in (p['promise'], p['next']) if x)
    paras = ['Hello,', p['intro'], middle, p['more'], '\n'.join(x for x in (p['signoff'], p['org']) if x)]
    text = '\n\n'.join(x for x in paras if x)
    if p['ignore']:
        text += '\n\n--\n' + p['ignore']
    return text + '\n'


def _html_body(p: dict) -> str:
    """One narrow column, solid brand colors, no images, no links, no tracking."""
    e = _html.escape
    middle = ' '.join(x for x in (p['promise'], p['next']) if x)
    font = 'font-family:Barlow,Arial,Helvetica,sans-serif;'

    def para(text: str) -> str:
        if not text:
            return ''
        return f'<p style="{font}margin:0 0 16px 0;font-size:16px;line-height:1.5;color:#1E1726;">{e(text)}</p>'

    sign = ''.join(f'{e(x)}<br>' for x in (p['signoff'], p['org']) if x)
    sign_html = (f'<p style="{font}margin:24px 0 0 0;font-size:16px;line-height:1.5;color:#1E1726;">{sign}</p>'
                 if sign else '')
    ignore_html = (f'<tr><td style="padding:16px 28px 24px 28px;border-top:1px solid #EFE8F4;{font}font-size:13px;'
                   f'line-height:1.5;color:#625B6B;">{e(p["ignore"])}</td></tr>' if p['ignore'] else '')
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width">'
        f'<title>{e(p["subject"])}</title></head>'
        '<body style="margin:0;padding:0;background:#F4F2F6;">'
        f'<div style="display:none;max-height:0;overflow:hidden;color:#F4F2F6;">{e(p["intro"])}</div>'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F4F2F6;">'
        '<tr><td align="center" style="padding:24px 12px;">'
        '<table role="presentation" width="600" cellpadding="0" cellspacing="0" '
        'style="width:100%;max-width:600px;background:#FFFFFF;">'
        f'<tr><td style="background:#551A73;padding:20px 28px;{font}font-size:20px;font-weight:700;color:#FFFFFF;">'
        f'{e(p["org"])}</td></tr>'
        '<tr><td style="background:#FFB81C;height:4px;font-size:0;line-height:0;">&nbsp;</td></tr>'
        '<tr><td style="padding:28px;">'
        + para('Hello,') + para(p['intro']) + para(middle) + para(p['more']) + sign_html
        + '</td></tr>' + ignore_html + '</table></td></tr></table></body></html>')


def build_confirmation(parts: dict, to_addr: str, from_addr: str, reply_to: str) -> EmailMessage:
    """multipart/alternative with the plain-text part first. No CC or BCC; Reply-To is WRRF's primary contact, or
    absent when `reply_to` is empty (WRRF addresses not live yet)."""
    em = EmailMessage()
    em['Subject'] = parts['subject'] or 'We received your message'
    em['From'] = formataddr((parts['org'] or 'Western Region Robotics Forum', from_addr))
    em['To'] = to_addr
    if reply_to:
        em['Reply-To'] = reply_to
    em['Date'] = formatdate(localtime=False)
    em['Message-ID'] = make_msgid(domain=from_addr.split('@')[-1] if '@' in from_addr else None)
    em['Auto-Submitted'] = 'auto-generated'          # RFC 3834: other systems must not answer it
    em['X-Auto-Response-Suppress'] = 'All'
    em['Precedence'] = 'bulk'
    em.set_content(_text_body(parts))
    em.add_alternative(_html_body(parts), subtype='html')
    return em


def _drop_old_confirmations(db) -> None:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=CONFIRM_KEEP_DAYS)).strftime('%Y-%m-%dT%H:%M:%S')
    db.run('DELETE FROM confirmation_log WHERE created_at < ?', [cutoff])


def prune_confirmations() -> None:
    """before_request: at most once an hour, drop log rows past the keep window. Never stops the page."""
    from flask import current_app
    from . import db
    now = time.monotonic()
    last = current_app.extensions.get('wrrf_confirm_pruned')
    if last is not None and now - last < 3600:
        return
    current_app.extensions['wrrf_confirm_pruned'] = now
    try:
        _drop_old_confirmations(db)
    except Exception as exc:
        log.error('confirmation log clean-up failed: %s', exc.__class__.__name__)


def _log_confirmation(db, form: str, email: str, ip: str, status: str, detail: str = '') -> int:
    """Insert one log row; also drops rows past the keep window. Returns the new row id."""
    from .db import now_iso
    _drop_old_confirmations(db)
    cur = db.run('INSERT INTO confirmation_log (created_at, form, email, ip, status, detail) VALUES (?,?,?,?,?,?)',
                 [now_iso(), form, email, ip or '', status, detail[:200]])
    return cur.lastrowid


def _confirm_worker(app, settings, em: EmailMessage, row_id: int) -> None:
    ok = _send(settings, em, label='confirmation email')
    try:
        with app.app_context():
            from . import db
            db.run('UPDATE confirmation_log SET status = ? WHERE id = ?', ['sent' if ok else 'failed', row_id])
    except Exception as exc:   # the log must never crash the worker
        log.error('confirmation log update failed: %s', exc.__class__.__name__)


def queue_confirmation(app, settings, *, email: str, form: str, ip: str, blocks, lists, wait: bool = False) -> str:
    """Send the sender a confirmation when every condition holds. Returns 'queued' or 'skipped:<reason>'.

    Call it only after the message is stored. Never raises: any problem means no email and a log line.
    """
    from . import db
    from .security import rate_key
    try:
        if str(blocks.get('contact_confirm_email', 'off')).strip().lower() != 'on':
            return 'skipped:off'
        if not settings.mail_enabled:
            return 'skipped:smtp'
        from_addr = settings.smtp_from or settings.smtp_user
        primary = (blocks.get('contact_email', '') or '').strip()
        live = replies_live(blocks)
        if not EMAIL_RE.match(from_addr or '') or (live and not EMAIL_RE.match(primary)):
            log.error('confirmation not sent: SMTP_FROM and the primary contact email must both be valid addresses')
            return 'skipped:sender'
        reply_to = primary if live else ''    # a proposed address that receives no mail is never offered for replies
        form = 'volunteer' if form == 'volunteer' else 'contact'
        address = (email or '').strip().lower()
        parts = confirmation_parts(blocks, lists, form)
        if not parts['subject'] or not parts['intro']:
            return 'skipped:wording'
        reason = confirmation_skip_reason(address, [from_addr, primary, settings.contact_to or ''])
        row_id = 0
        with db.transaction():
            if reason is None:
                since = (datetime.now(timezone.utc) - CONFIRM_WINDOW).strftime('%Y-%m-%dT%H:%M:%S')
                marks = ','.join('?' for _ in COUNTED)

                def used(column: str, value: str) -> int:
                    return db.scalar(f'SELECT COUNT(*) FROM confirmation_log WHERE {column} = ? AND created_at >= ? '
                                     f'AND status IN ({marks})', [value, since, *COUNTED], 0)

                def used_by_ip() -> int:      # full addresses are stored; an IPv6 client counts as its /64
                    rows = db.all(f'SELECT ip FROM confirmation_log WHERE created_at >= ? AND status IN ({marks})',
                                  [since, *COUNTED])
                    return sum(rate_key(r['ip']) == rate_key(ip) for r in rows)

                if used('email', address) >= CONFIRM_PER_ADDRESS:
                    reason = 'address-cap'
                elif ip and used_by_ip() >= CONFIRM_PER_IP:
                    reason = 'ip-cap'
                elif db.scalar(f'SELECT COUNT(*) FROM confirmation_log WHERE created_at >= ? AND status IN ({marks})',
                               [since, *COUNTED], 0) >= CONFIRM_PER_DAY:
                    reason = 'day-cap'
            if reason is not None:
                _log_confirmation(db, form, '' if reason == 'address' else address, ip, 'skipped:' + reason)
                log.info('confirmation skipped (%s) for the %s form', reason, form)
                return 'skipped:' + reason
            row_id = _log_confirmation(db, form, address, ip, 'queued')   # the slot is used before the thread starts
        em = build_confirmation(parts, address, from_addr, reply_to)
        t = threading.Thread(target=_confirm_worker, args=(app, settings, em, row_id),
                             name='wrrf-mail-confirm', daemon=True)
        t.start()
        if wait:
            t.join(TIMEOUT * 4)
        return 'queued'
    except (sqlite3.Error, ValueError) as exc:
        log.error('confirmation not sent: %s', exc.__class__.__name__ + ': ' + str(exc)[:200])
        return 'skipped:error'
