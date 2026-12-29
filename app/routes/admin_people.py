"""Staff > People: board members, event and program leads, interns."""
from __future__ import annotations

from flask import Blueprint, flash, redirect, request, url_for

from .. import cms_store, media
from ..cms_store import PEOPLE_KINDS, PERSON_FIELDS, NotFound, ValidationError
from .admin import form_dict, guard, render_staff, uid

bp = Blueprint('admin_people', __name__, url_prefix='/staff/people')
guard(bp)

PUBLIC_PAGES = {'board': '/board', 'lead': '/about', 'intern': '/interns'}


@bp.get('/')
@bp.get('')
def index():
    groups = []
    for kind, label in PEOPLE_KINDS.items():
        groups.append({'kind': kind, 'label': label, 'people': cms_store.list_people(kind),
                       'url': PUBLIC_PAGES.get(kind)})
    return render_staff('admin/people.html', 'People', groups=groups, kinds=PEOPLE_KINDS)


def _form(person: dict, is_new: bool, errors: dict | None = None, status: int = 200):
    html = render_staff('admin/person-form.html', 'Add a Person' if is_new else 'Edit Person',
                        person=person, is_new=is_new, errors=errors or {}, kinds=PEOPLE_KINDS,
                        limits=media.limits_text())
    return (html, status) if status != 200 else html


@bp.get('/new')
def new():
    kind = request.args.get('kind') if request.args.get('kind') in PEOPLE_KINDS else 'board'
    # Interns start hidden so a half-finished card never appears publicly.
    return _form({'kind': kind, 'active': 0 if kind == 'intern' else 1, 'sort': 0}, True)


@bp.post('/')
@bp.post('')
def create():
    data = form_dict(*PERSON_FIELDS)
    try:
        new_id = cms_store.create_person(data, request.files, uid())
    except ValidationError as exc:
        if not exc.errors:        # a message tied to no field has no place in the summary: say it as a notice
            flash(exc.message, 'error')
        return _form(data, True, exc.errors, 400)
    flash(f'Added {data["name"].strip()}.' + ('' if cms_store.clean_bool(data.get('active')) else
                                               ' They are hidden until you tick "Show on the public page".'), 'success')
    return redirect(url_for('admin_people.index') + f'#person-{new_id}')


@bp.get('/<int:person_id>')
def edit(person_id: int):
    try:
        person = cms_store.get_person(person_id)
    except NotFound as exc:
        flash(str(exc), 'error')
        return redirect(url_for('admin_people.index'))
    return _form(person, False)


@bp.post('/<int:person_id>')
def update(person_id: int):
    data = form_dict(*PERSON_FIELDS, 'remove_photo', '_version')
    try:
        cms_store.update_person(person_id, data, request.files, uid())
    except NotFound as exc:
        flash(str(exc), 'error')
        return redirect(url_for('admin_people.index'))
    except ValidationError as exc:
        if not exc.errors:        # a message tied to no field has no place in the summary: say it as a notice
            flash(exc.message, 'error')
        try:
            current = cms_store.get_person(person_id)
        except NotFound:
            current = {}
        return _form({**current, **data, 'id': person_id}, False, exc.errors, 400)
    flash(f'Saved {data["name"].strip()}.', 'success')
    return redirect(url_for('admin_people.index') + f'#person-{person_id}')


@bp.post('/<int:person_id>/move')
def move(person_id: int):
    direction = request.form.get('dir', '')
    try:
        cms_store.move_record('people', person_id, direction if direction in ('up', 'down') else 'up', uid())
    except NotFound as exc:
        flash(str(exc), 'error')
    return redirect(url_for('admin_people.index') + f'#person-{person_id}')


@bp.post('/<int:person_id>/delete')
def delete(person_id: int):
    try:
        person = cms_store.delete_person(person_id, uid())
    except NotFound as exc:
        flash(str(exc), 'error')
    else:
        flash(f'Removed {person["name"]}.', 'success')
    return redirect(url_for('admin_people.index'))
