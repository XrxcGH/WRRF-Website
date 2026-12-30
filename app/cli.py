"""Command line: python -m app <command>

  run [--port N] [--host H] [--debug]   serve the site (waitress; Flask's reloader with --debug in development)
  seed                                  create tables, content, admin account and starting data (safe to repeat)
  reset-db [--yes]                      delete the database and uploaded files, then seed (refused in production)
  add-admin <email> <password> [--name N]  create an admin, or reset that account's password and reactivate it
  add-user <email> <password> [--role admin|editor] [--name N] [--temporary]  create or update any account
                                           (--temporary: they must choose a new password at first sign-in)
  backup [--dest DIR] [--keep N]        verified online copy of the database, uploads and media, with manifest.json
  verify-backup <folder>                re-check a backup copy (integrity, checksums, row counts, files)
  check                                 configuration and database sanity, and the age of the newest backup
  routes                                list every URL rule
  smoke <base_url> [--staging] [-v]     read-only post-deploy check of a running site (no-cookie promise included)
  mail-test [--send ADDRESS]            show the SMTP settings (password masked), sign in to the server, send a test
  retention [--apply --by NAME]         rows past their retention period (dry run unless --apply)
  check-links [--external]              crawl the public site for broken links, missing #targets, empty sections
  card <section> --headline TEXT [--kicker TEXT]   render a 1200x630 share card (development packages needed)
"""
from __future__ import annotations

import argparse
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

from .config import ConfigError, load_settings, restrict_data_permissions


def _app(settings=None, migrate=True):
    from . import create_app
    return create_app(settings=settings, run_migrations=migrate)


LOOPBACK_HOSTS = ('127.0.0.1', 'localhost', '::1')


def waitress_body_limit(flask_limit: int) -> int:
    """waitress's own body cap, set well above Flask's MAX_CONTENT_LENGTH so an oversized upload or form
    reaches Flask and gets the branded 413 page. At the same number waitress answered first, with a bare
    plain-text page that also printed the internal limit."""
    return max(2 * flask_limit, flask_limit + 64 * 1024 * 1024)


def run_warnings(settings) -> list[str]:
    """Deployment mistakes worth shouting about at start-up and in `check` (they do not stop the site)."""
    out = []
    if not settings.production and settings.host not in LOOPBACK_HOSTS:
        out.append(f'development mode on {settings.host}: no Secure cookie, no HSTS, robots.txt blocks search engines '
                   'and the session secret is generated. Set WRRF_ENV=production (see README, Deploy).')
    if settings.trusted_proxies:
        out.append(f'TRUSTED_PROXIES={settings.trusted_proxies}: X-Forwarded-For is trusted for rate limits and logs. '
                   'The site must be reachable only through that many proxies (HOST=127.0.0.1 or a firewall), '
                   'or anyone can spoof the header and bypass every per-IP limit.')
        if settings.host not in LOOPBACK_HOSTS:
            out.append(f'TRUSTED_PROXIES is set and the site listens on {settings.host}: check that the port cannot '
                       'be reached directly from the internet.')
    return out


def cmd_run(args) -> int:
    settings = load_settings()
    if args.port:
        settings.port = args.port
    if args.host:
        settings.host = args.host
    app = _app(settings)
    url = f'http://{"localhost" if settings.host in ("127.0.0.1", "0.0.0.0") else settings.host}:{settings.port}'
    if args.debug and not settings.production:
        print(f'WRRF site (development, auto-reload) at {url}')
        app.run(host=settings.host, port=settings.port, debug=True, use_reloader=True)
        return 0
    try:
        from waitress import serve
    except ImportError:
        print('waitress is not installed: pip install -r requirements.txt', file=sys.stderr)
        return 1
    print(f'WRRF site ({settings.env}) at {url}')
    for warning in run_warnings(settings):
        print('WARNING: ' + warning, file=sys.stderr)
    from . import search
    search.warm(app)
    try:
        serve(app, host=settings.host, port=settings.port, threads=8, ident='wrrf',
              trusted_proxy=None, clear_untrusted_proxy_headers=False,
              max_request_body_size=waitress_body_limit(app.config['MAX_CONTENT_LENGTH']))
    except OSError as exc:
        if getattr(exc, 'errno', None) in (98, 10048) or 'address' in str(exc).lower():
            print(f'Port {settings.port} is already in use. Another copy of the site is probably still running.\n'
                  'Stop that process, or choose another port with --port or the PORT variable.', file=sys.stderr)
            return 1
        raise
    return 0


def cmd_seed(args) -> int:
    from .seed import SeedError, seed
    settings = load_settings()
    app = _app(settings, migrate=False)
    with app.app_context():
        try:
            seed(settings)
        except SeedError as exc:
            print(f'Seed stopped: {exc}', file=sys.stderr)
            return 2
    return 0


def cmd_reset_db(args) -> int:
    settings = load_settings()
    if settings.production:
        print('reset-db is refused when WRRF_ENV=production.', file=sys.stderr)
        return 2
    if not args.yes:
        print(f'This deletes {settings.db_path} and every uploaded file in {settings.data_dir}.')
        if input('Type RESET to continue: ').strip() != 'RESET':
            print('Cancelled.')
            return 1
    for suffix in ('', '-wal', '-shm'):
        p = Path(str(settings.db_path) + suffix)
        try:
            p.unlink(missing_ok=True)
        except PermissionError:
            print(f'Could not delete {p}: stop the running site first.', file=sys.stderr)
            return 1
    for d in (settings.upload_dir, settings.media_dir):
        shutil.rmtree(d, ignore_errors=True)
    print('- database and uploads removed')
    return cmd_seed(args)


def cmd_add_admin(args) -> int:
    from . import db
    from .db import now_iso
    from .security import bump_session_version, hash_password, password_problems
    settings = load_settings()
    email = args.email.strip().lower()
    if '@' not in email:
        print('That is not an email address.', file=sys.stderr)
        return 2
    problems = password_problems(args.password, email)
    if problems:
        print('Password not accepted: ' + ' '.join(problems), file=sys.stderr)
        return 2
    app = _app(settings)
    with app.app_context():
        row = db.get('SELECT id FROM users WHERE email = ?', [email])
        if row:
            db.run("UPDATE users SET password_hash = ?, role = 'admin', active = 1, must_change_password = 0, "
                   'failed_logins = 0, locked_until = NULL, password_changed_at = ? WHERE id = ?',
                   [hash_password(args.password), now_iso(), row['id']])
            bump_session_version(row['id'])
            db.audit(None, 'cli_admin_reset', email)
            print(f'- updated {email}: admin, active, new password')
        else:
            db.run('INSERT INTO users (email, name, password_hash, role, active, must_change_password, created_at) '
                   "VALUES (?,?,?,'admin',1,0,?)", [email, args.name or 'WRRF Administrator',
                                                    hash_password(args.password), now_iso()])
            db.audit(None, 'cli_admin_created', email)
            print(f'- created admin {email}')
    return 0


def cmd_add_user(args) -> int:
    from . import db
    from .db import now_iso
    from .security import bump_session_version, hash_password, password_problems
    settings = load_settings()
    email = args.email.strip().lower()
    if '@' not in email:
        print('That is not an email address.', file=sys.stderr)
        return 2
    if not args.temporary:
        problems = password_problems(args.password, email)
        if problems:
            print('Password not accepted: ' + ' '.join(problems), file=sys.stderr)
            return 2
    must = 1 if args.temporary else 0
    app = _app(settings)
    with app.app_context():
        row = db.get('SELECT id, name FROM users WHERE email = ?', [email])
        if row:
            db.run('UPDATE users SET password_hash = ?, role = ?, active = 1, must_change_password = ?, '
                   'failed_logins = 0, locked_until = NULL, password_changed_at = ?'
                   + (', name = ?' if args.name else '') + ' WHERE id = ?',
                   [hash_password(args.password), args.role, must, now_iso()]
                   + ([args.name] if args.name else []) + [row['id']])
            bump_session_version(row['id'])
            db.audit(None, 'cli_user_updated', f'{email} ({args.role})')
            print(f'- updated {email}: {args.role}, active, password set' + (' (temporary)' if must else ''))
        else:
            name = args.name or ('WRRF Administrator' if args.role == 'admin' else 'WRRF Staff')
            db.run('INSERT INTO users (email, name, password_hash, role, active, must_change_password, created_at) '
                   'VALUES (?,?,?,?,1,?,?)', [email, name, hash_password(args.password), args.role, must, now_iso()])
            db.audit(None, 'cli_user_created', f'{email} ({args.role})')
            print(f'- created {args.role} {email}' + (' (temporary password)' if must else ''))
    return 0


def backup_database(settings, dest: Path | None = None, keep: int | None = None) -> Path:
    """Verified online backup (see app/verify.py). Returns the folder; raises BackupFailed when the copy failed
    its checks."""
    from .verify import make_backup
    result = make_backup(settings, dest, keep=keep)
    if not result['verified']:
        raise BackupFailed(result)
    return result['path']


class BackupFailed(RuntimeError):
    def __init__(self, result):
        super().__init__('; '.join(result['problems']))
        self.result = result


def cmd_backup(args) -> int:
    from .verify import DEFAULT_KEEP, UnsafeDestination, check_destination, make_backup
    settings = load_settings()
    if not settings.db_path.exists():
        print(f'No database at {settings.db_path}.', file=sys.stderr)
        return 1
    dest = args.dest_opt or args.dest
    keep = DEFAULT_KEEP if args.keep is None else args.keep
    if keep < 1:
        print('--keep must be 1 or more.', file=sys.stderr)
        return 2
    if dest:
        try:
            check_destination(settings, Path(dest))
        except UnsafeDestination as exc:
            print(f'Refused: {exc}', file=sys.stderr)
            return 2
    restrict_data_permissions(settings)  # backups hold every password hash and message: owner-only (POSIX)
    result = make_backup(settings, Path(dest) if dest else None, keep=keep)
    restrict_data_permissions(settings)
    width = max([len(t) for t in result['counts']] + [5])
    for table, n in result['counts'].items():
        print(f'  {table.ljust(width)}  {n}')
    for folder in result['removed']:
        print(f'- removed old backup {folder.name} (keeping the newest {keep})')
    if not result['verified']:
        for p in result['problems']:
            print(f'PROBLEM: {p}', file=sys.stderr)
        print(f'- backup FAILED its checks: {result["path"]}', file=sys.stderr)
        return 1
    print(f'- backup written and verified: {result["path"]}')
    return 0


def cmd_verify_backup(args) -> int:
    from .verify import verify_backup
    folder = Path(args.folder)
    if not folder.is_dir():
        print(f'No folder at {folder}.', file=sys.stderr)
        return 2
    result = verify_backup(folder)
    expected = result['expected']
    names = sorted(set(result['counts']) | set(expected))
    if names:
        width = max(len(n) for n in names + ['table'])
        print(f'  {"table".ljust(width)}  {"manifest":>9}  {"copy":>9}')
        for n in names:
            want = expected.get(n, '')
            got = result['counts'].get(n, 'missing')
            mark = '' if not expected or want == got else '  <-- differs'
            print(f'  {n.ljust(width)}  {str(want):>9}  {str(got):>9}{mark}')
    for p in result['problems']:
        print(f'PROBLEM: {p}')
    made = (result['manifest'] or {}).get('created_at', 'unknown date')
    verdict = 'verified OK' if result['verified'] else 'FAILED'
    print(f'Log line: {datetime.now().strftime("%Y-%m-%d")}  backup {folder.name} (made {made})  {verdict}  '
          '(python -m app verify-backup)')
    return 0 if result['verified'] else 1


def cmd_check(args) -> int:
    from . import content, db
    settings = load_settings()
    ok = True
    print(f'environment : {settings.env}')
    print(f'data folder : {settings.data_dir}')
    print(f'database    : {settings.db_path} ({"present" if settings.db_path.exists() else "missing, created at boot"})')
    print(f'email       : {"SMTP " + settings.smtp_host if settings.mail_enabled else "disabled (messages are stored only)"}')
    for p in settings.problems():
        ok = False
        print(f'PROBLEM     : {p}')
    for w in run_warnings(settings):
        print(f'WARNING     : {w}')
    for p in content.PROBLEMS:
        ok = False
        print(f'CONTENT     : {p}')
    try:
        app = _app(settings)
    except ConfigError as exc:
        print(f'PROBLEM     : {exc}')
        return 1
    for e in app.config.get('ROUTE_IMPORT_ERRORS', []):
        ok = False
        print(f'ROUTES      : {e}')
    from .verify import latest_backup_info, verify_database
    with app.app_context():
        result = verify_database(db.get_db().conn, settings.upload_dir)
        print(f'integrity   : {result["integrity"]}')
        counts = result['counts']
        print('rows        : ' + ', '.join(f'{t} {counts[t]}' for t in
                                          ('users', 'content_blocks', 'events', 'people', 'documents', 'contact_messages')
                                          if t in counts))
        for p in result['problems']:
            ok = False
            print(f'PROBLEM     : {p}')
    info = latest_backup_info(settings)
    if info is None:
        print('backup      : none yet (python -m app backup)')
    else:
        state = 'verified' if info['verified'] else 'NOT verified'
        print(f'backup      : newest {info["age_days"]} days old, {state} ({info["path"]})')
        if info['stale']:
            print(f'WARNING     : the newest backup is older than {info["stale_after_days"]} days')
        for p in info['problems']:
            print(f'WARNING     : backup: {p}')
    print('OK' if ok else 'Problems found.')
    return 0 if ok else 1


def cmd_smoke(args) -> int:
    from .smoke import smoke
    return smoke(args.base_url, staging=True if args.staging else None, verbose=args.verbose)


# ------------------------------------------------------------------------------------------ mail-test
def mask_secret(value: str) -> str:
    """Never print a secret: only whether it is set and how long it is."""
    return f'set ({len(value)} characters, hidden)' if value else 'not set'


def smtp_failure_class(exc: BaseException) -> str:
    """One word for what went wrong talking to the mail server."""
    import smtplib
    import socket
    import ssl
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return 'auth'
    if isinstance(exc, (ssl.SSLError, ssl.CertificateError)) or (
            isinstance(exc, smtplib.SMTPNotSupportedError) and 'STARTTLS' in str(exc).upper()):
        return 'tls'
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return 'timeout'
    if isinstance(exc, ConnectionRefusedError):
        return 'refused'
    if isinstance(exc, socket.gaierror):
        return 'dns'
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return 'recipient'
    if isinstance(exc, smtplib.SMTPSenderRefused):
        return 'sender'
    if isinstance(exc, smtplib.SMTPException):
        return 'protocol'
    if isinstance(exc, OSError):
        return 'network'
    return 'unknown'


FAILURE_HELP = {
    'auth': 'the server refused SMTP_USER and SMTP_PASS. For Google Workspace use an app password of the sending '
            'account (2-Step Verification on); it stops working when that account changes its password.',
    'tls': 'the secure connection failed. Port 587 uses SMTP_SECURITY=starttls, port 465 uses SMTP_SECURITY=ssl.',
    'timeout': 'no answer in time. Check SMTP_HOST and SMTP_PORT, and that the host allows outgoing mail on that port.',
    'refused': 'the server refused the connection. Check SMTP_HOST and SMTP_PORT.',
    'dns': 'SMTP_HOST is not a name that resolves. Check the spelling.',
    'recipient': 'the server refused the recipient address.',
    'sender': 'the server refused the sender. SMTP_FROM must be an address the account may send as.',
    'protocol': 'the server answered with an error (shown above).',
    'network': 'a network error (shown above).',
    'unknown': 'see the error above.',
}


def _smtp_session(settings):
    import smtplib
    import ssl
    from .mailer import TIMEOUT
    context = ssl.create_default_context()
    if settings.smtp_security == 'ssl':
        server = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=TIMEOUT, context=context)
    else:
        server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=TIMEOUT)
    try:
        if settings.smtp_security != 'ssl':
            server.ehlo()
            if settings.smtp_security != 'none':
                server.starttls(context=context)
                server.ehlo()
        if settings.smtp_user:
            server.login(settings.smtp_user, settings.smtp_pass)
    except BaseException:
        try:
            server.close()
        except Exception:
            pass
        raise
    return server


def cmd_mail_test(args) -> int:
    """Level 1: settings (secrets masked). Level 2: connect, secure, sign in, quit. Level 3 (--send): a real
    message, sent synchronously so errors show. Exit 0 ok, 1 server failure, 2 not configured or bad input."""
    from .mailer import EMAIL_RE, build_contact_message
    settings = load_settings()
    print(f'SMTP_HOST     : {settings.smtp_host or "not set"}')
    print(f'SMTP_PORT     : {settings.smtp_port}')
    print(f'SMTP_SECURITY : {settings.smtp_security}')
    print(f'SMTP_USER     : {settings.smtp_user or "not set"}')
    print(f'SMTP_PASS     : {mask_secret(settings.smtp_pass)}')
    print(f'SMTP_FROM     : {settings.smtp_from or "not set (SMTP_USER is used)"}')
    print(f'CONTACT_TO    : {settings.contact_to or "not set (the Primary contact email block is used)"}')
    if not settings.mail_enabled:
        print('Mail is disabled: SMTP_HOST is not set. Messages are stored under Staff > Messages only.')
        return 2
    if settings.smtp_security not in ('starttls', 'ssl', 'none'):
        print('SMTP_SECURITY must be starttls, ssl or none.')
        return 2
    sender = settings.smtp_from or settings.smtp_user
    if args.send and not EMAIL_RE.match(args.send):
        print(f'{args.send!r} is not an email address.')
        return 2
    if args.send and not EMAIL_RE.match(sender or ''):
        print('SMTP_FROM (or SMTP_USER) is not a valid sender address.')
        return 2
    try:
        server = _smtp_session(settings)
    except Exception as exc:
        kind = smtp_failure_class(exc)
        print(f'FAILED ({kind}) connecting to {settings.smtp_host}:{settings.smtp_port}: '
              f'{exc.__class__.__name__}: {str(exc)[:200]}')
        print('Hint: ' + FAILURE_HELP[kind])
        return 1
    print(f'- connected to {settings.smtp_host}:{settings.smtp_port} ({settings.smtp_security})'
          + (' and signed in' if settings.smtp_user else ', no sign-in configured'))
    try:
        if args.send:
            msg = build_contact_message(
                {'name': 'WRRF website', 'email': '', 'topic': 'Mail test',
                 'subject': 'Test message from python -m app mail-test',
                 'message': 'This is a test of the website outgoing email. No action is needed.'},
                args.send, sender)
            server.send_message(msg)
            print(f'- test message sent to {args.send}. Check that inbox (and its spam folder).')
    except Exception as exc:
        kind = smtp_failure_class(exc)
        print(f'FAILED ({kind}) sending: {exc.__class__.__name__}: {str(exc)[:200]}')
        print('Hint: ' + FAILURE_HELP[kind])
        return 1
    finally:
        try:
            server.quit()
        except Exception:
            pass
    print('OK')
    return 0


# ------------------------------------------------------------------------------------------ retention
def cmd_retention(args) -> int:
    from . import db
    from .retention import DRAFT_NOTE, LEGAL_HOLD, NOT_COVERED, apply, plan
    if args.apply and not (args.by or '').strip():
        print('--apply needs --by "Your Name": the audit log records who ran the deletion.', file=sys.stderr)
        return 2
    settings = load_settings()
    app = _app(settings)
    with app.app_context():
        dbo = db.get_db()
        rows = apply(dbo, args.by.strip()) if args.apply else plan(dbo)
    verb = 'deleted' if args.apply else 'past the period'
    for r in rows:
        oldest = f", oldest {r['oldest'][:10]}" if r.get('oldest') and not args.apply else ''
        print(f"{r['label']}: keep {r['years']} years; {r['count']} row(s) {verb} (before {r['cutoff']}){oldest}")
    if not args.apply:
        print('Dry run: nothing was deleted. Run with --apply --by "Your Name" to delete these rows.')
    else:
        print('- deletions committed and recorded in the audit log.')
    print(DRAFT_NOTE)
    print(LEGAL_HOLD)
    print(NOT_COVERED)
    return 0


# ------------------------------------------------------------------------------------------ check-links
def cmd_check_links(args) -> int:
    from .linkcheck import check_external, crawl, report
    settings = load_settings()
    app = _app(settings, migrate=False)
    result = crawl(app)
    if args.external and result.external:
        print(f'Checking {len(result.external)} outbound link(s); this takes a while.')
        for url, (verdict, why) in check_external(result.external).items():
            if verdict == 'broken':
                result.external_broken.append((url, why))
            elif verdict == 'unsure':
                result.external_unsure.append((url, why))
    elif result.external:
        print(f'{len(result.external)} outbound link(s) not checked (add --external, by hand, before a season).')
    report(result)
    return 0 if result.ok else 1


# ------------------------------------------------------------------------------------------ card
def cmd_card(args) -> int:
    from .cards import SECTIONS, CardError, write_card
    if args.section not in SECTIONS:
        print(f'Unknown section {args.section!r}: choose one of {", ".join(SECTIONS)}.', file=sys.stderr)
        return 2
    try:
        out = write_card(args.section, args.headline, args.kicker or '', Path(args.out) if args.out else None)
    except CardError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(f'- card written: {out}')
    return 0


def cmd_routes(args) -> int:
    app = _app(load_settings(), migrate=False)
    rows = sorted((r.rule, ','.join(sorted(m for m in r.methods if m not in ('HEAD', 'OPTIONS'))), r.endpoint)
                  for r in app.url_map.iter_rules())
    width = max(len(r[0]) for r in rows)
    for rule, methods, endpoint in rows:
        print(f'{rule.ljust(width)}  {methods.ljust(16)}  {endpoint}')
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog='python -m app', description='WRRF website')
    sub = parser.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('run', help='serve the site')
    p.add_argument('--port', type=int)
    p.add_argument('--host')
    p.add_argument('--debug', action='store_true', help='development only: Flask server with auto-reload')
    p.set_defaults(fn=cmd_run)
    sub.add_parser('seed', help='create tables, content and starting data').set_defaults(fn=cmd_seed)
    p = sub.add_parser('reset-db', help='delete the database and uploads, then seed')
    p.add_argument('--yes', action='store_true', help='do not ask for confirmation')
    p.set_defaults(fn=cmd_reset_db)
    p = sub.add_parser('add-admin', help='create an admin or reset one')
    p.add_argument('email')
    p.add_argument('password')
    p.add_argument('--name')
    p.set_defaults(fn=cmd_add_admin)
    p = sub.add_parser('add-user', help='create or update a staff account')
    p.add_argument('email')
    p.add_argument('password')
    p.add_argument('--role', choices=['admin', 'editor'], default='editor')
    p.add_argument('--name')
    p.add_argument('--temporary', action='store_true', help='force a password change at first sign-in')
    p.set_defaults(fn=cmd_add_user)
    p = sub.add_parser('backup', help='verified copy of the database and files')
    p.add_argument('dest', nargs='?', help='folder to write (default DATA_DIR/backups/wrrf-<date>)')
    p.add_argument('--dest', dest='dest_opt', metavar='DIR', help='same as the positional folder')
    p.add_argument('--keep', type=int, metavar='N', help='keep the newest N verified backups in DATA_DIR/backups '
                                                         '(default 12)')
    p.set_defaults(fn=cmd_backup)
    p = sub.add_parser('verify-backup', help='re-check a backup folder')
    p.add_argument('folder')
    p.set_defaults(fn=cmd_verify_backup)
    sub.add_parser('check', help='configuration and database sanity').set_defaults(fn=cmd_check)
    sub.add_parser('routes', help='list URL rules').set_defaults(fn=cmd_routes)
    p = sub.add_parser('smoke', help='read-only check of a running site after a deploy')
    p.add_argument('base_url', help='for example https://wrrf.org or http://localhost:3000')
    p.add_argument('--staging', action='store_true', help='a staging copy: robots.txt may block everything')
    p.add_argument('--verbose', '-v', action='store_true', help='list every check that passed too')
    p.set_defaults(fn=cmd_smoke)
    p = sub.add_parser('mail-test', help='check the outgoing email settings')
    p.add_argument('--send', metavar='ADDRESS', help='also send one test message to this address')
    p.set_defaults(fn=cmd_mail_test)
    p = sub.add_parser('retention', help='rows past their retention period (dry run unless --apply)')
    p.add_argument('--apply', action='store_true', help='delete them (quarterly, by a named admin)')
    p.add_argument('--by', metavar='NAME', default='', help='who is running --apply (recorded in the audit log)')
    p.set_defaults(fn=cmd_retention)
    p = sub.add_parser('check-links', help='crawl the public site for broken links')
    p.add_argument('--external', action='store_true', help='also check outbound links (slow; by hand only)')
    p.set_defaults(fn=cmd_check_links)
    p = sub.add_parser('card', help='render a 1200x630 share card (development packages needed)')
    p.add_argument('section', help='wrrf, calgames or conference')
    p.add_argument('--headline', required=True)
    p.add_argument('--kicker', default='')
    p.add_argument('--out', help='output file (default public/assets/img/og/og-<section>.png)')
    p.set_defaults(fn=cmd_card)
    args = parser.parse_args(argv)
    try:
        return int(args.fn(args) or 0)
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        return 2
