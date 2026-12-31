"""Staff > Staff Accounts (administrators only)."""
from __future__ import annotations

from flask import Blueprint, flash, redirect, url_for

from .. import cms_store, db
from ..cms_store import ValidationError
from ..security import (LIMITERS, bump_session_version, current_user, generate_password, hash_password,
                        set_password)
from .admin import form_dict, guard, render_staff, uid

bp = Blueprint('admin_users', __name__, url_prefix='/staff/users')
guard(bp, 'admin')

ROLES = {'editor': 'Editor', 'admin': 'Administrator'}
TEMP_PASSWORD_LENGTH = 14


def _users() -> list[dict]:
    return db.all('SELECT id, email, name, role, active, must_change_password, created_at, last_login_at, '
                  'password_changed_at, locked_until FROM users ORDER BY active DESC, name COLLATE NOCASE ASC')


def _render(errors=None, values=None, status=200, issued=None, edit_id=None, edit_values=None):
    """`values` refills the New Account form and `edit_values` the open row (`edit_id`) after a save that failed, so
    the fields show what was typed next to the errors about it, never the stored values."""
    html = render_staff('admin/users.html', 'Staff Accounts', users=_users(), roles=ROLES, errors=errors or {},
                        values=values or {'role': 'editor'}, issued=issued, me=current_user(), edit_id=edit_id,
                        edit_values=edit_values)
    return (html, status) if status != 200 else html


@bp.get('/')
@bp.get('')
def index():
    return _render()


def _other_admins(user_id: int) -> int:
    """Active administrators besides this account. Call inside the write transaction, so two changes at the same
    moment cannot both see the other administrator and leave none."""
    return db.scalar("SELECT COUNT(*) FROM users WHERE role = 'admin' AND active = 1 AND id <> ?", [user_id], default=0)


LAST_ADMIN = 'This is the last active administrator. Make someone else an administrator first.'


def _clear_sign_in_limits(email: str) -> None:
    """Forget the in-memory failed sign-ins of this one email address, from any connection. The per-connection
    limit and every other address keep their counts."""
    LIMITERS['login_email'].reset(email)
    fails = LIMITERS['login_fail']
    for key in list(fails._hits):          # keys are "email|connection" (security._fail_key)
        if key.startswith(email + '|'):
            fails.reset(key)


def _clean_identity(data: dict, current_id=None) -> tuple[str, str]:
    errors = {}
    name = cms_store.clean_text(data.get('name'), 120)
    if not name:
        errors['name'] = 'Enter the person\'s name.'
    try:
        email = cms_store.clean_email(data.get('email'), 'Email', 'email', required=True)
    except ValidationError as exc:
        errors[exc.field] = exc.message
        email = ''
    if email and db.get('SELECT id FROM users WHERE email = ? AND id IS NOT ?', [email, current_id]):
        errors['email'] = 'Another account already uses that email address.'
    if errors:
        raise ValidationError(next(iter(errors.values())), next(iter(errors)), errors)
    return name, email


@bp.post('/')
@bp.post('')
def create():
    data = form_dict('name', 'email', 'role')
    try:
        name, email = _clean_identity(data)
    except ValidationError as exc:   # the page's own error list is focused on load; no toast on top of the form
        return _render({'new.' + k: v for k, v in exc.errors.items()}, data, 400)
    role = 'admin' if data.get('role') == 'admin' else 'editor'
    temp = generate_password(TEMP_PASSWORD_LENGTH)
    with db.transaction():
        cur = db.run('INSERT INTO users (email, name, password_hash, role, active, must_change_password, created_at, '
                     'session_version, password_changed_at) VALUES (?,?,?,?,1,1,?,0,?)',
                     [email, name, hash_password(temp), role, db.now_iso(), db.now_iso()])
        db.audit(uid(), 'user_created', f'{email} ({role})')
    # Rendered once, not redirected, so the temporary password never sits in the session cookie.
    flash(f'Created an account for {name}.', 'success')
    return _render(issued={'name': name, 'email': email, 'password': temp, 'id': cur.lastrowid, 'kind': 'created'})


@bp.post('/<int:user_id>')
def update(user_id: int):
    u = db.get('SELECT * FROM users WHERE id = ?', [user_id])
    if not u:
        flash('That account no longer exists.', 'error')
        return redirect(url_for('admin_users.index'))
    data = form_dict('name', 'email', 'role', 'active', '_version')
    typed = {'name': data.get('name') or '', 'email': data.get('email') or '',
             'role': 'admin' if data.get('role') == 'admin' else 'editor',
             'active': cms_store.clean_bool(data.get('active'))}
    try:
        cms_store.check_version('users', u['id'], data)
        name, email = _clean_identity(data, u['id'])
    except ValidationError as exc:
        if not exc.errors:        # somebody else saved first: tied to no field, so it is a notice
            flash(exc.message, 'error')
        return _render({f'{user_id}.{k}': v for k, v in exc.errors.items()}, status=400, edit_id=user_id,
                       edit_values=typed)
    role = 'admin' if data.get('role') == 'admin' else 'editor'
    active = cms_store.clean_bool(data.get('active'))
    me = current_user()
    if u['id'] == me['id'] and (role != 'admin' or not active):
        flash('You cannot remove your own administrator access or deactivate yourself. Ask another administrator.', 'error')
        return redirect(url_for('admin_users.index') + f'#user-{user_id}')
    with db.transaction():
        u = db.get('SELECT * FROM users WHERE id = ?', [user_id])
        if not u:
            flash('That account no longer exists.', 'error')
            return redirect(url_for('admin_users.index'))
        try:
            cms_store.check_version('users', u['id'], data)
        except ValidationError as exc:
            flash(exc.message, 'error')
            return _render(status=400, edit_id=user_id, edit_values=typed)
        if u['role'] == 'admin' and u['active'] and (role != 'admin' or not active) and not _other_admins(u['id']):
            flash(LAST_ADMIN, 'error')
            return redirect(url_for('admin_users.index') + f'#user-{user_id}')
        db.run('UPDATE users SET name = ?, email = ?, role = ?, active = ? WHERE id = ?', [name, email, role, active, u['id']])
        changes = []
        if role != u['role']:
            changes.append(f'role {u["role"]} to {role}')
        if bool(active) != bool(u['active']):
            changes.append('activated' if active else 'deactivated')
        if email != u['email']:
            changes.append('email changed')
        db.audit(uid(), 'user_updated', f'{u["email"]}: ' + (', '.join(changes) or 'details'))
        if not active and u['active']:
            bump_session_version(u['id'])  # sign them out everywhere
        elif role != u['role']:
            bump_session_version(u['id'])  # new permissions take effect on next sign-in
    flash(f'Saved {name}.' + (' They were signed out everywhere.' if (not active and u['active']) else ''), 'success')
    return redirect(url_for('admin_users.index') + f'#user-{user_id}')


@bp.post('/<int:user_id>/reset')
def reset(user_id: int):
    u = db.get('SELECT * FROM users WHERE id = ?', [user_id])
    if not u:
        flash('That account no longer exists.', 'error')
        return redirect(url_for('admin_users.index'))
    if u['id'] == current_user()['id']:
        flash('Change your own password under My Account.', 'info')
        return redirect(url_for('auth.account'))
    temp = generate_password(TEMP_PASSWORD_LENGTH)
    with db.transaction():
        set_password(u['id'], temp, must_change=True)  # also signs the account out everywhere
        db.run('UPDATE users SET failed_logins = 0, locked_until = NULL WHERE id = ?', [u['id']])
        db.audit(uid(), 'user_password_reset', u['email'])
    _clear_sign_in_limits(u['email'])
    flash(f'Issued a temporary password for {u["name"]}. Their other sessions were signed out.', 'success')
    return _render(issued={'name': u['name'], 'email': u['email'], 'password': temp, 'id': u['id'], 'kind': 'reset'})


@bp.post('/<int:user_id>/unlock')
def unlock(user_id: int):
    u = db.get('SELECT * FROM users WHERE id = ?', [user_id])
    if u:
        db.run('UPDATE users SET failed_logins = 0, locked_until = NULL WHERE id = ?', [u['id']])
        db.audit(uid(), 'user_updated', f'{u["email"]}: sign-in unlocked')
        _clear_sign_in_limits(u['email'])
        flash(f'{u["name"]} can sign in again.', 'success')
    return redirect(url_for('admin_users.index') + f'#user-{user_id}')


@bp.post('/<int:user_id>/delete')
def delete(user_id: int):
    """Remove an account for good. Not yourself, and never the last active administrator."""
    u = db.get('SELECT * FROM users WHERE id = ?', [user_id])
    if not u:
        flash('That account no longer exists.', 'error')
        return redirect(url_for('admin_users.index'))
    if u['id'] == current_user()['id']:
        flash('You cannot delete your own account. Ask another administrator.', 'error')
        return redirect(url_for('admin_users.index') + f'#user-{user_id}')
    with db.transaction():
        u = db.get('SELECT * FROM users WHERE id = ?', [user_id]) or u
        if u['role'] == 'admin' and u['active'] and not _other_admins(u['id']):
            flash(LAST_ADMIN, 'error')
            return redirect(url_for('admin_users.index') + f'#user-{user_id}')
        db.run('DELETE FROM users WHERE id = ?', [u['id']])
        db.audit(uid(), 'user_deleted', f'{u["email"]} ({u["role"]})')
    flash(f'Deleted the account for {u["name"]}.', 'success')
    return redirect(url_for('admin_users.index'))
