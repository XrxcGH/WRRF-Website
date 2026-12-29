"""The "Not published yet" control panel (app/hidden_features.py): the registry, the dashboard card with every gated
feature, the banner on each Website content group that still holds a switch that is off, and the dashboard's
"Last backup" and "Data retention" cards."""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone

from cms_support import admin_client

# 'awards_show' is not here on purpose: CalGames awards are live from the archive data, with no switch (it was a
# phantom row that the dashboard listed as "Not Built Yet").
EXPECTED = ['donate_open', 'financials_open', 'presskit_open', 'flyer_open', 'faq_show',
            'contact_confirm_email', 'maillists_api_enabled', 'safety_address_live', 'safety_show_standards',
            'safety_policy_adopted', 'emails_live']


def test_registry_lists_every_gated_feature_by_its_exact_key():
    from app import hidden_features
    assert set(EXPECTED) <= set(hidden_features.KEYS) and len(set(hidden_features.KEYS)) == len(hidden_features.KEYS)
    for f in hidden_features.FEATURES:
        assert set(f) >= {'key', 'label', 'preview_url', 'group'}
        assert f['preview_url'] is None or f['preview_url'].startswith('/')


def test_awards_are_not_listed_as_a_hidden_feature(app):
    """Awards on the CalGames pages are live (archive data); the dashboard must not call them "Not Built Yet"."""
    from app import hidden_features
    assert 'awards_show' not in hidden_features.hidden_keys()
    html = admin_client(app).get('/staff').get_data(as_text=True)
    panel = html.split('id="not-published"', 1)[1].split('</section>', 1)[0]
    assert 'hidden-awards_show' not in panel and 'Awards on CalGames' not in panel


def test_status_is_safe_for_undeclared_and_declared_keys(app):
    from app import content, hidden_features
    with app.test_request_context('/'):
        s = hidden_features.status('emails_live')
        assert s['declared'] and not s['on'] and s['group'] == 'Global'
        assert s['toggle_url'] == '/staff/content?group=global#block-emails_live'
        assert s['preview_url'] == '/contact'
        missing = hidden_features.status('no_such_toggle_key')
        assert not missing['declared'] and missing['toggle_url'] is None and missing['preview_url'] is None
        rows = hidden_features.all_status()
        assert {r['key'] for r in rows} >= set(EXPECTED)
        for r in rows:   # a declared key follows its block's own group
            if r['declared']:
                assert r['group'] == content.BY_KEY[r['key']]['page']
        assert 'Global' in hidden_features.off_counts()


def test_publish_toggles_count_even_before_they_are_registered(app, monkeypatch):
    from app import content, hidden_features
    fake = {'key': 'zz_publish_test', 'page': 'Home', 'label': 'Publish the test band', 'type': 'toggle', 'value': 'off'}
    monkeypatch.setattr(content, 'CONTENT_BLOCKS', content.CONTENT_BLOCKS + [fake])
    monkeypatch.setitem(content.BY_KEY, 'zz_publish_test', fake)
    assert 'zz_publish_test' in hidden_features.hidden_keys()


def test_dashboard_lists_every_feature_with_status_preview_and_switch(app):
    from app import cms_store
    ac = admin_client(app)
    html = ac.get('/staff').get_data(as_text=True)
    panel = html.split('id="not-published"', 1)[1].split('</section>', 1)[0]
    assert 'Not Published Yet' in html
    for key in EXPECTED:
        assert f'id="hidden-{key}"' in panel, key
    item = panel.split('id="hidden-emails_live"', 1)[1].split('</li>', 1)[0]
    assert 'Off' in item and 'href="/staff/content?group=global#block-emails_live"' in item and 'href="/contact"' in item
    with app.app_context():
        cms_store.save_block('emails_live', 'on', None)
    panel = ac.get('/staff').get_data(as_text=True).split('id="not-published"', 1)[1].split('</section>', 1)[0]
    assert 'Published' in panel.split('id="hidden-emails_live"', 1)[1].split('</li>', 1)[0]


def test_website_content_flags_groups_with_a_switch_still_off(app):
    from app import cms_store
    ac = admin_client(app)
    html = ac.get('/staff/content?group=global').get_data(as_text=True)
    banner = html.split('admin-hidden-banner', 1)[1].split('</div>', 1)[0]
    assert 'Not published yet' in banner and 'href="/staff/content?group=global#block-emails_live"' in banner
    assert re.search(r'Global <span class="admin-badge">\d+</span> <span class="chip chip--soon"[^>]*>\d+ off', html)
    with app.app_context():
        for key in EXPECTED:
            try:
                cms_store.save_block(key, 'on', None)
            except Exception:
                pass
    html = ac.get('/staff/content?group=global').get_data(as_text=True)
    assert 'admin-hidden-banner' not in html


def test_editors_see_the_panels_too(app):
    from cms_support import editor_client
    c = editor_client(app)
    html = c.get('/staff').get_data(as_text=True)
    assert 'id="not-published"' in html and 'id="last-backup"' in html and 'id="data-retention"' in html


# ------------------------------------------------------------------ backup card
def _backup(app, days_old: float, verified=True, problems=()):
    settings = app.config['WRRF_SETTINGS']
    from pathlib import Path
    when = datetime.now(timezone.utc) - timedelta(days=days_old)
    folder = Path(settings.backup_dir) / ('wrrf-' + when.strftime('%Y-%m-%d_%H%M%S'))
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'manifest.json').write_text(json.dumps({'created_at': when.strftime('%Y-%m-%dT%H:%M:%SZ'),
                                                      'verified': verified, 'problems': list(problems)}),
                                          encoding='utf-8')


def _card(html, cid):
    return html.split(f'id="{cid}"', 1)[1].split('</section>', 1)[0]


def test_backup_card_is_amber_when_missing_stale_or_unverified(app):
    ac = admin_client(app)
    head = ac.get('/staff').get_data(as_text=True)
    card = head.split('admin-dash-backup', 1)[1].split('</section>', 1)[0]
    assert 'is-warning' in card and 'None Found' in card
    _backup(app, 2)
    html = ac.get('/staff').get_data(as_text=True)
    card = html.split('admin-dash-backup', 1)[1].split('</section>', 1)[0]
    assert 'is-warning' not in card and 'Verified' in card and '2 days ago' in card
    _backup(app, 0.5, verified=False, problems=['integrity check failed'])
    card = ac.get('/staff').get_data(as_text=True).split('admin-dash-backup', 1)[1].split('</section>', 1)[0]
    assert 'is-warning' in card and 'Not Verified' in card and 'integrity check failed' in card


def test_backup_card_flags_a_backup_older_than_35_days(app):
    from app.routes.admin import backup_card
    _backup(app, 40)
    with app.app_context():
        card = backup_card()
    assert card['state'] == 'warn' and card['found'] and card['stale'] and '35 days' in card['note']


def test_backup_card_survives_a_broken_verify_module(app, monkeypatch):
    from app import verify
    from app.routes.admin import backup_card

    def boom(*a, **k):
        raise RuntimeError('broken')
    monkeypatch.setattr(verify, 'latest_backup_info', boom)
    with app.app_context():
        card = backup_card()
    assert card['state'] == 'warn' and not card['found']


# ------------------------------------------------------------------ retention card
def test_retention_card_counts_rows_past_their_period(app):
    from app import db
    old = (datetime.now(timezone.utc) - timedelta(days=4 * 366)).strftime('%Y-%m-%dT%H:%M:%SZ')
    with app.app_context():
        db.run("INSERT INTO contact_messages (name, email, message, subject, created_at) VALUES ('A','a@x.test','m','Hi',?)", [old])
        db.run("INSERT INTO contact_messages (name, email, message, subject, created_at) VALUES ('B','b@x.test','m','Hi',?)",
               [db.now_iso()])
    ac = admin_client(app)
    card = _card(ac.get('/staff').get_data(as_text=True), 'data-retention')
    assert 'Data Retention' in card and 'Past Due' in card
    assert re.search(r'<strong>1</strong> <span>Contact form messages</span>', card)
    assert 'Older than 3 years' in card and 'nothing is deleted from here' in card
    with app.app_context():
        assert db.scalar('SELECT COUNT(*) FROM contact_messages') == 2   # a dry run only


def test_retention_card_survives_a_broken_module(app, monkeypatch):
    from app import retention
    from app.routes.admin import retention_card

    def boom(*a, **k):
        raise RuntimeError('broken')
    monkeypatch.setattr(retention, 'plan', boom)
    with app.app_context():
        assert retention_card() == {'available': False, 'rows': [], 'total': 0}


def test_users_page_reminds_that_first_sign_in_forces_a_password_change(app):
    html = admin_client(app).get('/staff/users').get_data(as_text=True)
    assert 'id="first-sign-in"' in html and 'forces a password change' in html
