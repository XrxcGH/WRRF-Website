"""WRRF website (Flask + Jinja2 + sqlite3).

    from app import create_app
    app = create_app()                       # settings from the environment / .env
    app = create_app({'DATA_DIR': '/tmp/x'}) # overrides (env-var names), used by tests and the CLI

Route modules: every app/routes/*.py that defines `bp` (a Blueprint) is registered automatically.
"""
from __future__ import annotations

import importlib
import logging
import pkgutil
from datetime import timedelta
from pathlib import Path

from flask import Flask, jsonify
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import REPO_ROOT, ConfigError, Settings, load_settings, restrict_data_permissions

__all__ = ['create_app']
log = logging.getLogger('wrrf')


def _register_routes(app: Flask) -> None:
    from . import routes as routes_pkg
    errors = []
    names = sorted(m.name for m in pkgutil.iter_modules(routes_pkg.__path__) if not m.name.startswith('_'))
    for name in names:
        try:
            module = importlib.import_module(f'{routes_pkg.__name__}.{name}')
        except Exception as exc:
            if app.config.get('WRRF_STRICT_ROUTES'):
                raise
            errors.append(f'{name}: {exc!r}')
            log.exception('route module app/routes/%s.py failed to import; its pages are unavailable', name)
            continue
        bp = getattr(module, 'bp', None)
        if bp is not None and bp.name not in app.blueprints:
            app.register_blueprint(bp)
    app.config['ROUTE_IMPORT_ERRORS'] = errors


def create_app(overrides: dict | None = None, settings: Settings | None = None, run_migrations: bool = True) -> Flask:
    settings = settings or load_settings(overrides)
    problems = settings.problems()
    if settings.production and any('SESSION_SECRET' in p for p in problems):
        raise ConfigError('Refusing to start in production: ' + ' '.join(problems))

    restrict_data_permissions(settings)   # umask 077 + private DATA_DIR before anything is written (POSIX)
    for d in (settings.data_dir, settings.upload_dir, settings.media_dir, settings.log_dir):
        d.mkdir(parents=True, exist_ok=True)
    restrict_data_permissions(settings)   # again, for folders that did not exist a moment ago

    app = Flask(__name__, static_folder=str(REPO_ROOT / 'public' / 'assets'), static_url_path='/assets',
                template_folder='templates')
    app.config.update(
        SECRET_KEY=settings.session_secret,
        WRRF_SETTINGS=settings,
        WRRF_PRODUCTION=settings.production,
        WRRF_ENV=settings.env,
        DATA_DIR=str(settings.data_dir),
        DB_PATH=str(settings.db_path),
        UPLOAD_DIR=str(settings.upload_dir),
        MEDIA_DIR=str(settings.media_dir),
        SITE_URL=settings.site_url,
        TRUSTED_PROXIES=settings.trusted_proxies,
        SESSION_COOKIE_NAME='wrrf_session',
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
        SESSION_COOKIE_SECURE=settings.production,
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
        SESSION_REFRESH_EACH_REQUEST=False,
        MAX_CONTENT_LENGTH=(settings.max_upload_mb + 1) * 1024 * 1024,
        MAX_FORM_MEMORY_SIZE=1024 * 1024,
        MAX_FORM_PARTS=200,
        SEND_FILE_MAX_AGE_DEFAULT=None,  # Cache-Control for assets is set in _static_cache below
        TEMPLATES_AUTO_RELOAD=not settings.production,
        JSON_SORT_KEYS=False,
    )
    if settings.env == 'test':
        app.config['BCRYPT_ROUNDS'] = 4
        app.config['WRRF_STRICT_ROUTES'] = True
    if overrides:
        for k, v in overrides.items():
            if k.isupper() and k not in ('DATA_DIR',) and k in ('CSRF_DISABLED', 'RATELIMIT_DISABLED', 'WRRF_STRICT_ROUTES',
                                                                  'BCRYPT_ROUNDS', 'TESTING'):
                app.config[k] = v
    if settings.trusted_proxies:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=0, x_proto=settings.trusted_proxies, x_host=0, x_port=0, x_prefix=0)

    from . import compress, db, errors, logs, security, views
    compress.init_app(app)  # first, so its after_request runs last
    logs.init_app(app, settings)
    db.init_app(app)
    security.init_app(app)
    views.init_app(app)
    errors.init_app(app)

    from .redirects import bp as redirects_bp, host_redirect
    app.before_request(host_redirect)
    from .mailer import prune_confirmations
    app.before_request(prune_confirmations)
    app.register_blueprint(redirects_bp)
    try:  # /media/<name> (cms): lives in app/media.py rather than app/routes/
        from .media import bp as media_bp
        app.register_blueprint(media_bp)
    except ImportError:
        pass
    except Exception:
        if app.config.get('WRRF_STRICT_ROUTES'):
            raise
        log.exception('app/media.py failed to import; /media is unavailable')
    _register_routes(app)
    try:  # cms read helpers as template globals (get_gallery, get_sponsors, get_people, get_published_pages)
        from . import cms_store
        if callable(getattr(cms_store, 'init_app', None)):
            cms_store.init_app(app)
    except ImportError:
        pass
    except Exception:
        if app.config.get('WRRF_STRICT_ROUTES'):
            raise
        log.exception('app/cms_store.py failed to initialise')

    @app.after_request
    def _static_cache(response):
        """Assets: versioned URLs (asset() adds ?v=<mtime>) cache for a year in production, unversioned ones
        for an hour; development never caches. Flask adds ETag/Last-Modified for conditional requests."""
        from flask import request
        if request.endpoint == 'static' and response.status_code in (200, 304):
            if not settings.production:
                response.headers['Cache-Control'] = 'no-cache'
            elif request.args.get('v'):
                response.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
            else:
                response.headers['Cache-Control'] = 'public, max-age=3600'
        return response

    @app.get('/healthz')
    def healthz():
        """For the host's health check and an uptime monitor (DEPLOYMENT.md). 200 {"status": "ok"} when the
        database answers and the upload folder is writable, else 503 {"status": "error"}. The body never names
        the version, host or cause; it is never cached and never indexed."""
        import os
        from . import db as _db
        try:
            _db.scalar('SELECT 1')
            healthy = os.access(settings.upload_dir, os.W_OK) and settings.upload_dir.is_dir()
        except Exception:
            healthy = False
        resp = jsonify(status='ok' if healthy else 'error')
        resp.status_code = 200 if healthy else 503
        resp.headers['Cache-Control'] = 'no-store'
        resp.headers['X-Robots-Tag'] = 'noindex'
        return resp

    if run_migrations:
        from .migrations import run_all
        with app.app_context():
            run_all(db.get_db())

    for p in problems:
        log.warning('config: %s', p)
    if settings.trusted_proxies:
        log.warning('config: TRUSTED_PROXIES=%s, so X-Forwarded-For decides the client IP for rate limits. The site must '
                    'be reachable only through that many proxies. Rate limits are per process: several worker '
                    'processes multiply every limit.', settings.trusted_proxies)
    return app
