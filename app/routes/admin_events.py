"""Staff > Events: the calendar, home page and sub-brand pages read these rows."""
from __future__ import annotations

from flask import Blueprint, flash, redirect, request, url_for

from .. import cms_store
from ..cms_store import EVENT_FIELDS, EVENT_KINDS, NotFound, ValidationError
from ..data.conference_data import pacific_today
from ..views import event_is_past
from .admin import form_dict, guard, render_staff, uid

bp = Blueprint('admin_events', __name__, url_prefix='/staff/events')
guard(bp)


@bp.get('/')
@bp.get('')
def index():
    events = cms_store.list_events()
    today = pacific_today()
    for ev in events:
        ev['ended'] = ev['status'] != 'past' and event_is_past({**ev, 'status': 'upcoming'}, today)
    # an event whose last day has passed is listed with the past ones, as the Dashboard and the public pages count it
    upcoming = [e for e in events if e['status'] != 'past' and not e['ended']]
    past = [e for e in reversed(events) if e['ended']] + [e for e in events if e['status'] == 'past']
    return render_staff('admin/events.html', 'Events', upcoming=upcoming, past=past, kinds=EVENT_KINDS)


def _form(event: dict, is_new: bool, errors: dict | None = None, status: int = 200):
    # one title pattern for the three edit pages (Edit Event, Edit Person, Edit Page): the record's own name is in
    # the breadcrumb and in its first field
    html = render_staff('admin/event-form.html', 'New Event' if is_new else 'Edit Event',
                        event=event, is_new=is_new, errors=errors or {}, kinds=EVENT_KINDS)
    return (html, status) if status != 200 else html


@bp.get('/new')
def new():
    kind = request.args.get('kind') if request.args.get('kind') in EVENT_KINDS else 'other'
    return _form({'status': 'upcoming', 'kind': kind, 'sort': 0}, True)


@bp.post('/')
@bp.post('')
def create():
    data = form_dict(*EVENT_FIELDS)
    try:
        new_id = cms_store.create_event(data, uid())
    except ValidationError as exc:
        if not exc.errors:        # a message tied to no field has no place in the summary: say it as a notice
            flash(exc.message, 'error')
        return _form(data, True, exc.errors, 400)
    flash(f'Added "{data["title"].strip()}". It shows on the calendar now.', 'success')
    return redirect(url_for('admin_events.index') + f'#event-{new_id}')


@bp.get('/<int:event_id>')
def edit(event_id: int):
    try:
        ev = cms_store.get_event(event_id)
    except NotFound as exc:
        flash(str(exc), 'error')
        return redirect(url_for('admin_events.index'))
    return _form(ev, False)


@bp.post('/<int:event_id>')
def update(event_id: int):
    data = form_dict(*EVENT_FIELDS, '_version')
    try:
        cms_store.update_event(event_id, data, uid())
    except NotFound as exc:
        flash(str(exc), 'error')
        return redirect(url_for('admin_events.index'))
    except ValidationError as exc:
        if not exc.errors:        # a message tied to no field has no place in the summary: say it as a notice
            flash(exc.message, 'error')
        return _form({**data, 'id': event_id}, False, exc.errors, 400)
    flash(f'Saved "{data["title"].strip()}".', 'success')
    return redirect(url_for('admin_events.index') + f'#event-{event_id}')


@bp.post('/<int:event_id>/delete')
def delete(event_id: int):
    try:
        ev = cms_store.delete_event(event_id, uid())
    except NotFound as exc:
        flash(str(exc), 'error')
    else:
        flash(f'Deleted "{ev["title"]}".', 'success')
    return redirect(url_for('admin_events.index'))


@bp.post('/<int:event_id>/past')
def mark_past(event_id: int):
    """One-click 'mark as past' for an event whose dates are over."""
    try:
        ev = cms_store.get_event(event_id)
        data = {k: ('' if ev.get(k) is None else str(ev.get(k))) for k in EVENT_FIELDS}
        data['status'] = 'past'
        data['featured'] = ''
        cms_store.update_event(event_id, data, uid())
    except (NotFound, ValidationError) as exc:
        flash(getattr(exc, 'message', str(exc)), 'error')
    else:
        flash(f'"{ev["title"]}" is now listed under past events.', 'success')
    return redirect(url_for('admin_events.index') + f'#event-{event_id}')
