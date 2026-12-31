"""Staff sign-in, sign-out and own-password change.

Templates (cms owns the markup): auth/login.html  context: email, next, error
                                  auth/account.html context: problems (list of str), user (current_user)
"""
from __future__ import annotations

from flask import Blueprint, flash, g, redirect, request, url_for

from .. import db
from ..sanitize import safe_redirect_target
from ..security import (RateLimited, authenticate, bump_session_version, check_rate, client_ip, current_user,
                        login_email_check, login_required, login_user, logout_user, password_problems, set_password,
                        verify_password)
from ..views import render_page, valid_email

bp = Blueprint('auth', __name__, url_prefix='/staff')

GENERIC_FAILURE = ('Incorrect email or password. After several failed attempts, sign-in pauses for a few minutes.')


def _form(name: str, limit: int = 500) -> str:
    """First value of a form field as a string (repeated or missing fields never raise)."""
    values = request.form.getlist(name)
    value = values[0] if values else ''
    return value[:limit] if isinstance(value, str) else ''


def _next_target(default: str = '/staff') -> str:
    target = safe_redirect_target(request.values.get('next', ''), default)
    if target.startswith(('/staff/login', '/staff/logout')):
        return default
    return target if target.startswith(('/staff', '/documents', '/files/')) else default


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user():
        return redirect(_next_target())
    next_target = _next_target()
    ctx = dict(email='', next=next_target, error=None, chrome='bare', noindex=True, section='staff')
    if request.method == 'GET':
        return render_page('auth/login.html', title_key='staff_login', fallback_title='Staff sign in', **ctx)

    email = _form('email', 254).strip().lower()
    password = _form('password', 1000)
    ctx['email'] = email
    try:
        check_rate('login', description='Too many sign-in attempts. Please wait a few minutes and try again.')
        login_email_check(email, description='Too many sign-in attempts. Please wait a few minutes and try again.')
    except RateLimited as exc:  # the pause is shown on the sign-in page itself, still with Retry-After
        ctx['error'] = exc.description
        html = render_page('auth/login.html', title_key='staff_login', fallback_title='Staff sign in', **ctx)
        return html, 429, {'Retry-After': str(exc.retry_after), 'Cache-Control': 'no-store'}
    user, reason = authenticate(email, password)
    if not user:
        row = db.get('SELECT id FROM users WHERE email = ?', [email]) if email else None
        # anything can be typed in the box, a password too: only an email address is written to the log
        typed = email[:120] if valid_email(email) else 'not an email address'
        db.audit(row['id'] if row else None, 'login_failed', f'{typed} ({reason}) from {client_ip()}')
        ctx['error'] = GENERIC_FAILURE
        return render_page('auth/login.html', title_key='staff_login', fallback_title='Staff sign in', **ctx), 401

    login_user(user)
    db.audit(user['id'], 'login', client_ip())
    if user.get('must_change_password'):
        # no notice here: the page they land on is headed "Choose your own password to continue", and on a phone
        # a notice saying the same thing covered the form's fields for its first seconds. The notice is still
        # shown when they try to open another staff page first (security.enforce_password_change).
        return redirect(url_for('auth.account'))
    return redirect(next_target)


@bp.post('/logout')
def logout():
    user = g.get('user')  # also someone still on a temporary password
    if user:
        # Sessions are signed cookies, so clearing this browser's copy is not enough: a copy taken earlier
        # would keep working. Bumping the version revokes every cookie issued to this account so far
        # (this also signs the person out on their other devices).
        bump_session_version(user['id'])
    logout_user()
    if user:
        db.audit(user['id'], 'logout', 'all sessions signed out')
    flash('You are signed out.', 'success')
    return redirect(url_for('home.index'))


@bp.get('/account')
@login_required
def account():
    return _account_page(current_user(), [])


def _account_page(user: dict, problems: list[str]):
    """My account; on a temporary password, the one-screen "choose your password" page in the sign-in design."""
    if user.get('must_change_password'):
        return render_page('auth/choose-password.html', title_key='staff_account', fallback_title='My Account',
                           problems=problems, user=user, section='staff', noindex=True, chrome='bare')
    return render_page('auth/account.html', title_key='staff_account', fallback_title='My Account',
                       problems=problems, user=user, section='staff', noindex=True)


@bp.post('/account/password')
@login_required
def change_password():
    user = current_user()
    row = db.get('SELECT * FROM users WHERE id = ?', [user['id']])
    current = _form('current_password', 1000)
    new = _form('new_password', 1000)
    confirm = _form('confirm_password', 1000)
    problems = []
    check_rate('login', description='Too many attempts. Please wait a few minutes and try again.')
    if not verify_password(current, row['password_hash']):
        problems.append('Your current password is incorrect.')
    else:
        problems += password_problems(new, row['email'], row['name'])
        if not problems and new != confirm:
            problems.append('The new password and its confirmation do not match.')
        if not problems and verify_password(new, row['password_hash']):
            problems.append('Choose a password different from your current one.')
    if problems:
        return _account_page(user, problems), 400
    set_password(user['id'], new, keep_current_session=True)
    g.user = {**user, 'must_change_password': False}
    db.audit(user['id'], 'password_changed', 'other sessions signed out')
    flash('Your password has been changed. Any other signed-in sessions were signed out.', 'success')
    return redirect('/staff')
