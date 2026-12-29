"""Staff > Sponsors and Partners (recognition only: name, logo, website; Standards 9.4)."""
from __future__ import annotations

from flask import Blueprint, flash, redirect, request, url_for

from .. import cms_store, media
from ..cms_store import SECTIONS, SPONSOR_FIELDS, SPONSOR_KINDS, NotFound, ValidationError
from .admin import form_dict, guard, render_staff, uid

bp = Blueprint('admin_sponsors', __name__, url_prefix='/staff/sponsors')
guard(bp)


def _render(errors=None, values=None, status=200, open_id=None, open_values=None):
    """`values` refills the Add form and `open_values` the open row (`open_id`) after a save that failed, so the
    fields show what was typed next to the errors about it, never the stored values."""
    sponsors = cms_store.list_sponsors_admin()
    groups = [{'kind': k, 'label': label + 's', 'rows': [s for s in sponsors if s['kind'] == k]}
              for k, label in SPONSOR_KINDS.items()]
    html = render_staff('admin/sponsors.html', 'Sponsors and Partners', groups=groups, total=len(sponsors),
                        kinds=SPONSOR_KINDS, sections=SECTIONS, errors=errors or {},
                        values=values or {'active': '1', 'kind': 'sponsor', 'section': 'general'},
                        limits=media.limits_text(), open_id=open_id, open_values=open_values)
    return (html, status) if status != 200 else html


@bp.get('/')
@bp.get('')
def index():
    return _render()


@bp.post('/')
@bp.post('')
def create():
    data = form_dict(*SPONSOR_FIELDS)
    try:
        new_id = cms_store.create_sponsor(data, request.files, uid())
    except ValidationError as exc:   # the page's own error list is focused on load; no toast on top of the form
        return _render({'new.' + k: v for k, v in exc.errors.items()}, data, 400)
    flash(f'Added {data["name"].strip()}.', 'success')
    return redirect(url_for('admin_sponsors.index') + f'#sponsor-{new_id}')


@bp.post('/<int:sponsor_id>')
def update(sponsor_id: int):
    data = form_dict(*SPONSOR_FIELDS, 'remove_logo', '_version')
    try:
        cms_store.update_sponsor(sponsor_id, data, request.files, uid())
    except NotFound as exc:
        flash(str(exc), 'error')
        return redirect(url_for('admin_sponsors.index'))
    except ValidationError as exc:
        if not exc.errors:        # a message tied to no field (somebody else saved it first): say it as a notice
            flash(exc.message, 'error')
        try:
            stored = cms_store.get_sponsor(sponsor_id)
        except NotFound:
            stored = {}
        typed = dict(stored, **{k: data.get(k) or '' for k in SPONSOR_FIELDS if k != 'sort'})   # the logo stays as stored
        return _render({f'{sponsor_id}.{k}': v for k, v in exc.errors.items()}, status=400, open_id=sponsor_id,
                       open_values=typed)
    flash(f'Saved {data["name"].strip()}.', 'success')
    return redirect(url_for('admin_sponsors.index') + f'#sponsor-{sponsor_id}')


@bp.post('/<int:sponsor_id>/move')
def move(sponsor_id: int):
    try:
        cms_store.move_record('sponsors', sponsor_id, request.form.get('dir', 'up'), uid())
    except NotFound as exc:
        flash(str(exc), 'error')
    return redirect(url_for('admin_sponsors.index') + f'#sponsor-{sponsor_id}')


@bp.post('/<int:sponsor_id>/delete')
def delete(sponsor_id: int):
    try:
        sp = cms_store.delete_sponsor(sponsor_id, uid())
    except NotFound as exc:
        flash(str(exc), 'error')
    else:
        flash(f'Removed {sp["name"]}.', 'success')
    return redirect(url_for('admin_sponsors.index'))
