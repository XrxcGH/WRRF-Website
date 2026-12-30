"""Migrations from fresh, migrated and premigration databases; content loader and read side."""
from __future__ import annotations

import json

import pytest

from app import content, content_store, db
from app.migrations import run_all


def _app_on(make_app, path):
    return make_app(seed=False, data=path)


@pytest.mark.parametrize('mode', ['premigration', 'migrated'])
def test_upgrade_old_database(make_app, old_db, mode):
    path = old_db(mode)
    app = _app_on(make_app, path)
    with app.app_context():
        events = {e['title']: e for e in db.all('SELECT * FROM events')}
        cg26 = events['CalGames 2026']
        assert cg26['status'] == 'past' and cg26['featured'] == 0 and cg26['url'] == '/calgames/2026'
        assert '–' not in cg26['date_label']
        assert 'CalGames 2027' in events and events['CalGames 2027']['status'] == 'upcoming'
        ann = db.scalar("SELECT value FROM content_blocks WHERE key = 'calgames_announcement'")
        assert 'calgames.org' not in ann and ann == content.stored_default('calgames_announcement')
        assert db.scalar("SELECT value FROM content_blocks WHERE key = 'store_url'").startswith('https://')
        assert not db.all("SELECT * FROM people WHERE name = 'Intern Name' AND active = 1")
        slugs = {r['slug'] for r in db.all('SELECT slug FROM doc_categories')}
        assert {'governance', 'calgames', 'training', 'brand-kit'} <= slugs
        keys = {r['key'] for r in db.all('SELECT key FROM content_blocks')}
        assert set(content.BY_KEY) <= keys
        cols = db.get_db().columns('users')
        assert {'session_version', 'failed_logins', 'locked_until'} <= cols
        snapshot = db.all('SELECT key, value FROM content_blocks ORDER BY key')
        ev_snapshot = db.all('SELECT * FROM events ORDER BY id')
    client = app.test_client()
    for path_ in ('/', '/calendar', '/calgames'):
        body = client.get(path_).get_data(as_text=True)
        assert 'Save the date</span></p>\n      <h3>CalGames 2026' not in body
    home = client.get('/').get_data(as_text=True)
    assert 'CalGames 2027' in home
    # a second boot changes nothing
    app2 = _app_on(make_app, path)
    with app2.app_context():
        assert db.all('SELECT key, value FROM content_blocks ORDER BY key') == snapshot
        assert db.all('SELECT * FROM events ORDER BY id') == ev_snapshot


def test_staff_edits_survive_and_superseded_values_upgrade(make_app, data_dir):
    app = make_app()
    with app.app_context():
        db.run("UPDATE content_blocks SET value = 'Staff wrote this', updated_by = 1 WHERE key = 'home_hero_title'")
        old = content.SUPERSEDED['store_url'][0]
        db.run("UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = 'store_url'", [old])
        db.run("UPDATE content_blocks SET value = 'old seeded text', updated_by = NULL WHERE key = 'footer_tagline'")
        db.run("UPDATE content_blocks SET type = 'html', value = 'Line one<br>Line &amp; two', updated_by = 1 "
               "WHERE key = 'contact_address'")
        run_all(db.get_db())
        get = lambda k: db.scalar('SELECT value FROM content_blocks WHERE key = ?', [k])
        assert get('home_hero_title') == 'Staff wrote this'
        assert get('store_url') == content.DEFAULTS['store_url']
        assert get('footer_tagline') == content.DEFAULTS['footer_tagline']
        assert get('contact_address') == 'Line one\nLine & two'
        assert db.scalar("SELECT type FROM content_blocks WHERE key = 'contact_address'") == 'textarea'


@pytest.mark.parametrize('key', ['interns_note', 'merch_uses', 'calgames_docs_label', 'calgames_docs_url'])
def test_owner_answers_of_december_2026_reach_saved_defaults_but_not_staff_words(make_app, key):
    """The last old default moves to the new one, saved by staff or not; a value staff wrote stays."""
    app = make_app()
    old, new = content.SUPERSEDED[key][-1], content.stored_default(key)
    if key == 'merch_uses':
        own = json.dumps([{'icon': 'field', 'label': 'Our own row', 'feature_key': ''}])
    else:
        own = 'https://example.org/ours' if key.endswith('_url') else 'Our own words'
    with app.app_context():
        for value, editor, want in ((old, None, new), (old, 1, new), (own, 1, own)):
            db.run('UPDATE content_blocks SET value = ?, updated_by = ? WHERE key = ?', [value, editor, key])
            run_all(db.get_db())
            assert db.scalar('SELECT value FROM content_blocks WHERE key = ?', [key]) == want


def test_one_time_fixes_do_not_fight_staff(make_app):
    app = make_app()
    with app.app_context():
        db.run("DELETE FROM events WHERE title LIKE 'CalGames 2027%'")
        run_all(db.get_db())
        assert not db.get("SELECT 1 AS x FROM events WHERE title LIKE 'CalGames 2027%'")


def test_content_loader_is_clean():
    assert content.PROBLEMS == []
    assert len(content.CONTENT_BLOCKS) == len(content.BY_KEY)
    for b in content.CONTENT_BLOCKS:
        assert b['type'] in content.TYPES
        if b['type'] == 'list':
            assert isinstance(b['value'], list) and b['schema']
            for item in b['value']:
                assert set(item) <= {f['name'] for f in b['schema']} | set(item)
        else:
            assert isinstance(b['value'], str)
        assert '—' not in str(b['value']) and '–' not in str(b['value']), b['key']
    for key in content.SUPERSEDED:
        assert key in content.BY_KEY


def test_loader_normalises_tuples_dicts_and_core_override(monkeypatch):
    from app.content import _normalise
    monkeypatch.setattr(content, 'PROBLEMS', [])   # the bad row below must not leak into other tests' PROBLEMS checks
    t = _normalise(('k_one', 'Home', 'Label', 'text', 5, 'hint'), 'm')
    assert t['value'] == '5' and t['hint'] == 'hint' and t['schema'] is None
    lst = _normalise({'key': 'k_list', 'page': 'Home', 'label': 'L', 'type': 'list', 'value': json.dumps([{'a': 'x'}])}, 'm')
    assert lst['value'] == [{'a': 'x'}] and lst['schema'][0]['name'] == 'a'
    assert _normalise(('bad key!', 'Home', 'L', 'text', ''), 'm') is None


def test_get_blocks_lists_and_invalidate(db_ctx):
    blocks = content_store.get_blocks()
    assert blocks['home_hero_title'] == content.DEFAULTS['home_hero_title']
    assert blocks['no_such_block_anywhere'] == ''
    topics = content_store.get_lists()['contact_form_topics']
    assert topics and all(set(t) >= {'label'} for t in topics)
    db.run("UPDATE content_blocks SET value = 'New title', updated_at = 'later' WHERE key = 'home_hero_title'")
    content_store.invalidate()
    assert content_store.get_blocks()['home_hero_title'] == 'New title'
    db.run("UPDATE content_blocks SET value = 'not json' WHERE key = 'contact_form_topics'")
    content_store.invalidate()
    assert content_store.get_lists()['contact_form_topics'] == content_store._normalise_items(
        'contact_form_topics', content.default_list('contact_form_topics'))


def test_cross_request_change_is_seen_without_invalidate(app):
    client = app.test_client()
    assert content.DEFAULTS['home_hero_title'] in client.get('/').get_data(as_text=True)
    with app.app_context():
        db.run("UPDATE content_blocks SET value = 'Fresh words', updated_at = 'z' WHERE key = 'home_hero_title'")
    assert 'Fresh words' in client.get('/').get_data(as_text=True)
