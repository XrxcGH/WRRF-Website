"""Staff > Custom Pages: pages staff build themselves, published at /p/<slug>."""
from __future__ import annotations

import re

from flask import Blueprint, flash, redirect, request, url_for

from .. import cms_store, media
from ..cms_store import PAGE_FIELDS, NotFound, ValidationError
from .admin import form_dict, guard, render_staff, uid

bp = Blueprint('admin_pages', __name__, url_prefix='/staff/pages')
guard(bp)


@bp.get('/')
@bp.get('')
def index():
    return render_staff('admin/pages.html', 'Custom Pages', pages=cms_store.list_pages_admin())


_BLOCK = r'(?:p|h[2-5]|li|dt|dd|th|td|caption|figcaption|ul|ol|dl|table|thead|tbody|tr|blockquote|div|figure)'
_CONTAINER = r'(?:ul|ol|dl|table|thead|tbody|tr|blockquote|div|figure)'
_LEAF = r'(?:p|h[2-5]|li|dt|dd|th|td|caption|figcaption|hr)'
_NESTED = re.compile(r'^<(?:li|dt|dd|tr|th|td|thead|tbody|caption)\b')
_HEADING = re.compile(r'^<h[2-5]\b')


def pretty_html(body) -> str:
    """The stored page text laid out for the editor: one paragraph, heading, list or list item per line, list items
    indented, an empty line before each heading. The sanitiser stores markup as one unbroken run, which nobody can
    edit safely in a text box. Only whitespace between block tags changes (never inside a paragraph), text inside
    <pre> is left exactly as it is, and the result is stable (formatting it again changes nothing)."""
    text = str(body or '').strip()
    if not text or '<pre' in text.lower():
        return text
    # the sanitiser adds rel="noopener noreferrer" to every link on each save: the editor does not need to show it
    text = text.replace(' rel="noopener noreferrer"', '')
    text = re.sub(rf'\s*(</{_BLOCK}>)\s*', '\\1\n', text, flags=re.I)
    text = re.sub(rf'\s*(<{_CONTAINER}\b[^>]*>)\s*', '\n\\1\n', text, flags=re.I)
    text = re.sub(rf'\s*(<{_LEAF}\b[^>]*>)', '\n\\1', text, flags=re.I)
    out = []
    for line in (ln.strip() for ln in text.split('\n')):
        if not line:
            continue
        low = line.lower()
        if out and _HEADING.match(low):
            out.append('')
        out.append(('  ' + line) if _NESTED.match(low) else line)
    return '\n'.join(out)


def _form(page: dict, is_new: bool, errors=None, status=200):
    page = {**page, 'body': pretty_html(page.get('body'))}
    html = render_staff('admin/page-form.html', 'New Page' if is_new else 'Edit Page',
                        page=page, is_new=is_new, errors=errors or {}, limits=media.limits_text())
    return (html, status) if status != 200 else html


@bp.get('/new')
def new():
    return _form({'published': 0, 'show_in_footer': 0, 'sort': 0}, True)


@bp.post('/')
@bp.post('')
def create():
    data = form_dict(*PAGE_FIELDS)
    try:
        new_id = cms_store.create_page(data, request.files, uid())
    except ValidationError as exc:
        if not exc.errors:        # a message tied to no field has no place in the summary: say it as a notice
            flash(exc.message, 'error')
        return _form(data, True, exc.errors, 400)
    page = cms_store.get_page_by_id(new_id)
    flash(f'Created "{page["title"]}" at /p/{page["slug"]}.' + ('' if page['published'] else
                                                              ' It is a draft until you tick "Published".'), 'success')
    return redirect(url_for('admin_pages.edit', page_id=new_id))


@bp.get('/<int:page_id>')
def edit(page_id: int):
    try:
        page = cms_store.get_page_by_id(page_id)
    except NotFound as exc:
        flash(str(exc), 'error')
        return redirect(url_for('admin_pages.index'))
    return _form(page, False)


@bp.post('/<int:page_id>')
def update(page_id: int):
    data = form_dict(*PAGE_FIELDS, 'remove_hero', '_version')
    try:
        cms_store.update_page(page_id, data, request.files, uid())
    except NotFound as exc:
        flash(str(exc), 'error')
        return redirect(url_for('admin_pages.index'))
    except ValidationError as exc:
        if not exc.errors:        # a message tied to no field has no place in the summary: say it as a notice
            flash(exc.message, 'error')
        try:
            current = cms_store.get_page_by_id(page_id)
        except NotFound:
            current = {}
        return _form({**current, **data, 'id': page_id}, False, exc.errors, 400)
    page = cms_store.get_page_by_id(page_id)
    flash(f'Saved "{page["title"]}".' + (' It is live.' if page['published'] else ' It is still a draft.'), 'success')
    return redirect(url_for('admin_pages.edit', page_id=page_id))


@bp.post('/<int:page_id>/move')
def move(page_id: int):
    try:
        cms_store.move_record('pages', page_id, request.form.get('dir', 'up'), uid())
    except NotFound as exc:
        flash(str(exc), 'error')
    return redirect(url_for('admin_pages.index') + f'#page-{page_id}')


@bp.post('/<int:page_id>/delete')
def delete(page_id: int):
    try:
        page = cms_store.delete_page(page_id, uid())
    except NotFound as exc:
        flash(str(exc), 'error')
    else:
        flash(f'Deleted "{page["title"]}". Its address /p/{page["slug"]} now shows "page not found".', 'success')
    return redirect(url_for('admin_pages.index'))
