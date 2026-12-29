"""Staff > Photos: the "From the Field" gallery (cms_store.get_gallery() feeds public pages)."""
from __future__ import annotations

from flask import Blueprint, flash, redirect, request, url_for

from .. import cms_store, media
from ..cms_store import GALLERY_FIELDS, SECTIONS, NotFound, ValidationError
from .admin import form_dict, guard, render_staff, uid

bp = Blueprint('admin_gallery', __name__, url_prefix='/staff/photos')
guard(bp)


def _render(errors=None, values=None, status=200, open_id=None, open_values=None):
    photos = cms_store.list_gallery_admin()
    groups = [{'section': s, 'label': label, 'photos': [p for p in photos if p['section'] == s]} for s, label in SECTIONS.items()]
    html = render_staff('admin/gallery.html', 'Photos', groups=groups, total=len(photos), sections=SECTIONS,
                        errors=errors or {}, values=values or {'active': '1', 'section': 'general'},
                        limits=media.limits_text(), open_id=open_id, open_values=open_values, messages=cms_store.PHOTO_MESSAGES)
    return (html, status) if status != 200 else html


@bp.get('/')
@bp.get('')
def index():
    return _render()


@bp.post('/')
@bp.post('')
def create():
    data = form_dict(*GALLERY_FIELDS, 'release_confirmed')
    try:
        new_id = cms_store.create_photo(data, request.files, uid())
    except ValidationError as exc:
        if not exc.errors:        # a message tied to no field has no place in the summary: say it as a notice
            flash(exc.message, 'error')
        return _render({'new.' + k: v for k, v in exc.errors.items()}, data, 400)
    flash('Photo added.' + ('' if cms_store.clean_bool(data.get('active')) else ' It is hidden until you show it.'),
          'success')
    return redirect(url_for('admin_gallery.index') + f'#photo-{new_id}')


@bp.post('/<int:photo_id>')
def update(photo_id: int):
    data = form_dict(*GALLERY_FIELDS, 'release_confirmed', '_version')
    try:
        cms_store.update_photo(photo_id, data, request.files, uid())
    except NotFound as exc:
        flash(str(exc), 'error')
        return redirect(url_for('admin_gallery.index'))
    except ValidationError as exc:
        if not exc.errors:        # a message tied to no field has no place in the summary: say it as a notice
            flash(exc.message, 'error')
        return _render({f'{photo_id}.{k}': v for k, v in exc.errors.items()}, status=400, open_id=photo_id,
                       open_values=data)
    flash('Photo saved.', 'success')
    return redirect(url_for('admin_gallery.index') + f'#photo-{photo_id}')


@bp.post('/<int:photo_id>/move')
def move(photo_id: int):
    try:
        cms_store.move_record('gallery_photos', photo_id, request.form.get('dir', 'up'), uid())
    except NotFound as exc:
        flash(str(exc), 'error')
    return redirect(url_for('admin_gallery.index') + f'#photo-{photo_id}')


@bp.post('/<int:photo_id>/delete')
def delete(photo_id: int):
    try:
        cms_store.delete_photo(photo_id, uid())
    except NotFound as exc:
        flash(str(exc), 'error')
    else:
        flash('Photo deleted.', 'success')
    return redirect(url_for('admin_gallery.index'))
