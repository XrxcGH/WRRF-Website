"""Staff > Documents: the document library (files in DATA_DIR/uploads, served by the download route)."""
from __future__ import annotations

from flask import Blueprint, abort, current_app, flash, redirect, request, url_for

from .. import cms_store, media
from ..cms_store import NotFound, ValidationError
from .admin import form_dict, guard, is_admin, render_staff, uid

bp = Blueprint('admin_documents', __name__, url_prefix='/staff/documents')
guard(bp)

DOC_FIELDS = ('title', 'description', 'category_id', 'visibility', 'original_name', 'status', 'adopted_on')
DOWNLOAD_ENDPOINTS = ('resources.download', 'resources.document_download', 'resources.file_download', 'resources.files')


def day_label(value) -> str:
    """'June 1, 2026' for a YYYY-MM-DD date (a calendar day: no time zone shift), '' otherwise."""
    from datetime import date
    try:
        d = date.fromisoformat(str(value or '')[:10])
    except ValueError:
        return ''
    return f'{d.strftime("%B")} {d.day}, {d.year}'


def download_url(doc_id: int) -> str:
    for ep in DOWNLOAD_ENDPOINTS:
        if ep in current_app.view_functions:
            try:
                return url_for(ep, doc_id=doc_id)
            except Exception:
                try:
                    return url_for(ep, id=doc_id)
                except Exception:
                    continue
    return f'/files/{doc_id}'


def _render(errors: dict | None = None, values: dict | None = None, status: int = 200, open_id: int | None = None,
            open_values: dict | None = None):
    """`open_values`: what was typed in the open row (`open_id`), so a save that failed never shows stored values."""
    folder = request.args.get('folder', type=int)
    categories = cms_store.list_categories()
    documents = cms_store.list_documents()
    for d in documents:
        d['download'] = download_url(d['id'])
        d['ext'] = (d['original_name'].rsplit('.', 1)[-1].lower() if '.' in (d['original_name'] or '') else 'file')[:5]
        d['adopted_label'] = day_label(d.get('adopted_on'))
    html = render_staff('admin/documents.html', 'Documents', categories=categories, documents=documents,
                        folder=folder, errors=errors or {}, values=values or {}, limits=media.limits_text(),
                        accept=','.join(media.DOC_EXTENSIONS), open_id=open_id, open_values=open_values, statuses=cms_store.DOC_STATUSES,
                        unfiled=sum(1 for d in documents if not d['category_id']))
    return (html, status) if status != 200 else html


@bp.get('/')
@bp.get('')
def index():
    return _render()


@bp.post('/')
@bp.post('')
def upload():
    data = form_dict(*DOC_FIELDS)
    try:
        new_id = cms_store.create_document(data, request.files, uid())
    except ValidationError as exc:
        if not exc.errors:        # a message tied to no field has no place in the summary: say it as a notice
            flash(exc.message, 'error')
        return _render({('new.' + k): v for k, v in exc.errors.items()}, data, 400)
    vis = 'public on the Document Library page' if data.get('visibility') == 'public' else 'visible to staff only'
    note = {'draft': ', marked as a draft for Board adoption', 'superseded': ', marked superseded',
            'filed': ', marked as filed'}.get(data.get('status'))
    if note:
        vis += note
    flash(f'Uploaded "{cms_store.get_document(new_id)["title"]}". It is {vis}.', 'success')
    return redirect(url_for('admin_documents.index') + f'#doc-{new_id}')


@bp.post('/<int:doc_id>')
def update(doc_id: int):
    data = form_dict(*DOC_FIELDS, '_version')
    try:
        cms_store.update_document(doc_id, data, request.files, uid())
    except NotFound as exc:
        flash(str(exc), 'error')
        return redirect(url_for('admin_documents.index'))
    except ValidationError as exc:
        if not exc.errors:        # a message tied to no field has no place in the summary: say it as a notice
            flash(exc.message, 'error')
        return _render({f'{doc_id}.{k}': v for k, v in exc.errors.items()}, status=400, open_id=doc_id,
                       open_values=data)
    flash('Document saved.', 'success')
    return redirect(url_for('admin_documents.index') + f'#doc-{doc_id}')


@bp.post('/<int:doc_id>/delete')
def delete(doc_id: int):
    try:
        doc = cms_store.delete_document(doc_id, uid())
    except NotFound as exc:
        flash(str(exc), 'error')
    else:
        flash(f'Deleted "{doc["title"]}".', 'success')
    return redirect(url_for('admin_documents.index'))


# ------------------------------------------------------------------------- folders (admins)
def _admin_only():
    if not is_admin():
        abort(403, description='Only administrators can add, rename, or remove folders. The folder list is a board decision.')


@bp.post('/folders')
def folder_create():
    _admin_only()
    try:
        cms_store.create_category(form_dict('name', 'description'), uid())
    except ValidationError as exc:
        flash(exc.message, 'error')
    else:
        flash('Folder added.', 'success')
    return redirect(url_for('admin_documents.index') + '#folders')


@bp.post('/folders/<int:cat_id>')
def folder_update(cat_id: int):
    _admin_only()
    try:
        cms_store.update_category(cat_id, form_dict('name', 'description', '_version'), uid())
    except (ValidationError, NotFound) as exc:
        flash(getattr(exc, 'message', str(exc)), 'error')
    else:
        flash('Folder saved.', 'success')
    return redirect(url_for('admin_documents.index') + '#folders')


@bp.post('/folders/<int:cat_id>/move')
def folder_move(cat_id: int):
    _admin_only()
    try:
        cms_store.move_record('doc_categories', cat_id, request.form.get('dir', 'up'), uid())
    except NotFound as exc:
        flash(str(exc), 'error')
    return redirect(url_for('admin_documents.index') + '#folders')


@bp.post('/folders/<int:cat_id>/delete')
def folder_delete(cat_id: int):
    _admin_only()
    try:
        cat = cms_store.delete_category(cat_id, uid())
    except (ValidationError, NotFound) as exc:
        flash(getattr(exc, 'message', str(exc)), 'error')
    else:
        flash(f'Folder "{cat["name"]}" removed.', 'success')
    return redirect(url_for('admin_documents.index') + '#folders')
