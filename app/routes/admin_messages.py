"""Staff > Messages: the contact form inbox."""
from __future__ import annotations

from urllib.parse import quote

from flask import Blueprint, abort, flash, redirect, request, url_for

from .. import cms_store
from ..cms_store import NotFound
from .admin import guard, is_admin, reads_safety, render_staff, uid

bp = Blueprint('admin_messages', __name__, url_prefix='/staff/messages')
guard(bp)

VIEWS = {'inbox': 'Inbox', 'unread': 'Unread', 'archived': 'Archived'}


def reply_href(msg: dict) -> str:
    """A mailto link that cannot carry extra headers from what the sender typed."""
    email = (msg.get('email') or '').strip()
    if not cms_store.valid_email(email.lower()):
        return ''
    subject = 'Re: ' + (msg.get('subject') or msg.get('topic') or 'your message to WRRF')
    return 'mailto:' + quote(email, safe='@.+-_') + '?subject=' + quote(subject[:150])


# What app/routes/contact.py stores as the subject when the sender left the subject box empty and picked no topic.
_NO_SUBJECT = {'website message'}


def typed_subject(msg: dict) -> str:
    """The subject the sender typed, or '' when they typed none.

    The contact form stores the topic as the subject when the subject box is left empty, so the stored subject is
    never blank. A subject that only repeats the topic is not a subject: the card would read "Sponsorship" beside
    the chip "Sponsorship". The inbox then says "No subject" and the chip names the topic once."""
    subject = ' '.join(str(msg.get('subject') or '').split())
    topic = ' '.join(str(msg.get('topic') or '').split())
    if not subject or subject.casefold() == topic.casefold() or subject.casefold() in _NO_SUBJECT:
        return ''
    return subject


def _view() -> str:
    v = request.values.get('view', 'inbox')
    return v if v in VIEWS else 'inbox'


def _back(msg_id: int | None = None) -> str:
    view = _view()
    page = request.values.get('page', type=int) or 1
    args = {}
    if view != 'inbox':
        args['view'] = view
    if page > 1:
        args['page'] = page
    return url_for('admin_messages.index', **args) + (f'#msg-{msg_id}' if msg_id else '')


@bp.get('/')
@bp.get('')
def index():
    view = _view()
    page = max(1, request.args.get('page', type=int) or 1)
    rows, total = cms_store.list_messages(view, page, reads_safety())
    pages = max(1, (total + cms_store.MESSAGES_PER_PAGE - 1) // cms_store.MESSAGES_PER_PAGE)
    base = url_for('admin_messages.index', **({'view': view} if view != 'inbox' else {}))
    if page > pages:
        # a page past the end (archiving or deleting the last message on the last page lands here): show the last
        # page that exists, never an "inbox is empty" state while the folder still holds messages
        return redirect(base + (('&' if '?' in base else '?') + f'page={pages}' if pages > 1 else ''))
    for m in rows:
        m['reply'] = reply_href(m)
        m['title'] = typed_subject(m)
    return render_staff('admin/messages.html', 'Messages', messages=rows, view=view, views=VIEWS,
                        counts=cms_store.message_counts(reads_safety()), page=page, pages=pages, total=total,
                        page_url=lambda n: base + ('&' if '?' in base else '?') + f'page={n}', can_delete=is_admin(),
                        safety_hidden=not reads_safety())


def _flags(msg_id: int, **kw):
    try:
        if cms_store.get_message(msg_id)['safety'] and not reads_safety():
            abort(403, description='Only administrators can open safety messages.')
        cms_store.set_message_flags(msg_id, uid(), **kw)
    except NotFound as exc:
        flash(str(exc), 'error')
        return False
    return True


@bp.post('/<int:msg_id>/read')
def mark_read(msg_id: int):
    _flags(msg_id, read=True)
    return redirect(_back(msg_id))


@bp.post('/<int:msg_id>/unread')
def mark_unread(msg_id: int):
    if _flags(msg_id, read=False):
        flash('Marked as unread.', 'success')
    return redirect(_back(msg_id))


@bp.post('/<int:msg_id>/archive')
def archive(msg_id: int):
    if _flags(msg_id, archived=True):
        flash('Message archived. Find it under Archived.', 'success')
    return redirect(_back())


@bp.post('/<int:msg_id>/restore')
def restore(msg_id: int):
    if _flags(msg_id, archived=False):
        flash('Message moved back to the inbox.', 'success')
    return redirect(_back())


@bp.post('/<int:msg_id>/delete')
def delete(msg_id: int):
    if not is_admin():
        abort(403, description='Only administrators can delete messages. Archive it instead.')
    try:
        cms_store.delete_message(msg_id, uid())
    except NotFound as exc:
        flash(str(exc), 'error')
    else:
        flash('Message deleted.', 'success')
    return redirect(_back())
