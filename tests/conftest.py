"""Shared pytest fixtures. Every test runs against a throwaway DATA_DIR; the repo's data/ and .env are never read.

Fixtures
    data_dir        empty temporary data folder
    make_app(**env) build an app on a fresh seeded database (env overrides, e.g. WRRF_ENV='production')
    app             a seeded app (WRRF_ENV=test: fast bcrypt, rate limits on, CSRF on)
    client          app.test_client()
    db_ctx          app context for direct db calls
    login(client, email=ADMIN_EMAIL, password=ADMIN_PASSWORD) -> response
    csrf(client, path='/contact') -> a valid CSRF token for that client (renders a page with a form)
    old_db(mode)    copy of the Node-era database: 'migrated' or 'premigration' (skips when unavailable)
"""
from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

import pytest

os.environ['WRRF_NO_DOTENV'] = '1'
for _k in ('ADMIN_EMAIL', 'ADMIN_PASSWORD', 'SESSION_SECRET', 'SMTP_HOST', 'SMTP_USER', 'SMTP_PASS', 'CONTACT_TO',
           'TRUSTED_PROXIES', 'SITE_URL', 'DATA_DIR'):
    os.environ.pop(_k, None)

ADMIN_EMAIL = 'admin@example.test'
ADMIN_PASSWORD = 'Correct-Horse-Battery-9'
# Copies of the Node-era database, outside the repo: set WRRF_OLD_DBS to the folder that holds data/ and data-pre/.
OLD_DB_ROOT = Path(os.environ.get('WRRF_OLD_DBS', 'not-set'))
OLD_DBS = {'migrated': OLD_DB_ROOT / 'data', 'premigration': OLD_DB_ROOT / 'data-pre'}

CSRF_RE = re.compile(r'name="_csrf" value="([^"]+)"')

# Used only when the cms agent's auth templates are not present, so py-core's auth tests stand alone.
FALLBACK_TEMPLATES = {
    'auth/login.html': '''{% extends "layout.html" %}{% block content %}
<form method="post" action="/staff/login">{% if error %}<p class="error">{{ error }}</p>{% endif %}
<input type="hidden" name="_csrf" value="{{ csrf_token() }}"><input type="hidden" name="next" value="{{ next }}">
<input name="email" value="{{ email }}"><input name="password" type="password"><button>Sign in</button></form>{% endblock %}''',
    'auth/account.html': '''{% extends "layout.html" %}{% block content %}
{% for p in problems %}<p class="error">{{ p }}</p>{% endfor %}
<form method="post" action="/staff/account/password"><input type="hidden" name="_csrf" value="{{ csrf_token() }}">
<input name="current_password" type="password"><input name="new_password" type="password">
<input name="confirm_password" type="password"><button>Change</button></form>{% endblock %}''',
}


def add_fallback_templates(app):
    from jinja2 import ChoiceLoader, DictLoader
    app.jinja_env.loader = ChoiceLoader([app.jinja_env.loader, DictLoader(FALLBACK_TEMPLATES)])


def base_env(data_dir: Path, **extra) -> dict:
    env = {'DATA_DIR': str(data_dir), 'WRRF_ENV': 'test', 'SESSION_SECRET': 'test-secret-' + 'x' * 40,
           'ADMIN_EMAIL': ADMIN_EMAIL, 'ADMIN_PASSWORD': ADMIN_PASSWORD, 'SITE_URL': 'http://localhost',
           'SMTP_HOST': '', 'CONTACT_TO': '', 'TRUSTED_PROXIES': '0', 'WRRF_NO_DOTENV': '1'}
    env.update({k: str(v) for k, v in extra.items()})
    return env


@pytest.fixture
def data_dir(tmp_path):
    d = tmp_path / 'data'
    d.mkdir()
    return d


def _seed(app, settings):
    from app.seed import seed
    with app.app_context():
        seed(settings, out=lambda *a, **k: None)


@pytest.fixture
def make_app(data_dir):
    from app import create_app
    from app.config import load_settings
    from app.security import reset_rate_limits

    def factory(seed=True, data=None, **extra):
        env = base_env(data or data_dir, **extra)
        settings = load_settings(env, use_dotenv=False)
        app = create_app(settings=settings)
        app.config['TESTING'] = True
        app.config['BCRYPT_ROUNDS'] = 4
        app.config['WRRF_STRICT_ROUTES'] = True
        add_fallback_templates(app)
        if seed:
            _seed(app, settings)
        reset_rate_limits()
        return app
    return factory


@pytest.fixture
def app(make_app):
    return make_app()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db_ctx(app):
    with app.app_context():
        yield app


def get_csrf(client, path: str = '/contact') -> str:
    html = client.get(path).get_data(as_text=True)
    m = CSRF_RE.search(html)
    assert m, f'no CSRF token on {path}'
    return m.group(1)


@pytest.fixture
def csrf():
    return get_csrf


def do_login(client, email=ADMIN_EMAIL, password=ADMIN_PASSWORD, path='/staff/login'):
    token = get_csrf(client, path)
    return client.post('/staff/login', data={'email': email, 'password': password, '_csrf': token})


@pytest.fixture
def login():
    return do_login


@pytest.fixture
def old_db(tmp_path):
    def copy(mode: str) -> Path:
        src = OLD_DBS[mode]
        if not (src / 'wrrf.db').is_file():
            pytest.skip(f'{mode} database copy not available')
        dest = tmp_path / f'old-{mode}'
        dest.mkdir()
        for f in src.glob('wrrf.db*'):
            shutil.copy2(f, dest / f.name)
        (dest / 'uploads').mkdir(exist_ok=True)
        return dest
    return copy


# The mailing list ships with no join link and no group address, so a new site shows no join button anywhere (owner,
# November 2026: hide the buttons until the real groups are added from the staff side). Tests about the join band,
# card, or button ask for this fixture; tests/test_hide_group_buttons.py covers the hidden default.
MAILING_LIST_URL = 'https://groups.google.com/g/example-list'
MAILING_LIST_ROW = {'label': 'WRRF Community Group', 'description': 'Event dates and registration news from WRRF.',
                    'group_address': '', 'join_url': MAILING_LIST_URL, 'audience': 'Open to everyone',
                    'show_on': 'home, volunteer, footer, calendar, CalGames', 'button': 'Join the community group'}


def add_mailing_list(app, **fields) -> dict:
    """Save one usable list row as a staff member would (so re-running the seed or the migrations keeps it)."""
    from app import cms_store, db
    row = dict(MAILING_LIST_ROW, **fields)
    with app.app_context():
        cms_store.save_list('maillists', [row], db.scalar('SELECT id FROM users ORDER BY id LIMIT 1'))
    return row


@pytest.fixture
def mailing_list(app):
    """The test site with one mailing list set up: the join buttons show on every page that has one."""
    return add_mailing_list(app)
