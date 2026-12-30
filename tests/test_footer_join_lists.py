"""The footer join button follows the mailing lists block (visual pass, finding RC1-05).

Staff > Mailing Lists tells staff that the join buttons on Home, Volunteer, and the footer come from the list
"Mailing lists (Google Groups)" and shows "Footer" under "Shows On". The footer used to ignore that list and read
its own stored copy of the group link (the first "group" row of "Footer: community links"), so emptying the list or
taking "footer" out of "Show on" left a join link in the footer of every page.

Now the one list decides: the footer button is the first row whose "Show on" includes footer, it follows the
automated mode like the other join buttons, and "Footer: community links" no longer ships its own copy of a
group link. Every test here saves the list row it needs, so the tests hold whichever row the list ships with
(app/content/lists.py decides that; this file is about the footer following it).

Template: app/templates/partials/footer.html. Content: app/content/layout.py and app/content/lists.py.
"""
from __future__ import annotations

import json
import re

GROUP = 'https://groups.google.com/g/example-list'      # any group page: the tests save their own row
OLD_GROUP = 'https://groups.google.com/g/wrrf-community'  # the copy the footer community links used to ship
OLD_COMMUNITY_DEFAULT = [
    {'label': 'WRRF community group', 'url': OLD_GROUP, 'icon': 'group'},
    {'label': 'CalGames on Chief Delphi', 'url': 'https://www.chiefdelphi.com/tag/calgames', 'icon': 'forum'},
]
JOIN = re.compile(r'<li class="footer-join"><a class="btn btn--gold btn--sm" href="([^"]+)"([^>]*)>(.*?)</a></li>', re.S)


def _row(**kw):
    row = {'label': 'WRRF Community Group', 'description': 'News.', 'group_address': '', 'join_url': GROUP,
           'audience': '', 'show_on': 'home, volunteer, footer', 'button': 'Join the community group'}
    row.update(kw)
    return row


def _save_lists(app, rows):
    from app import cms_store
    with app.app_context():
        cms_store.save_list('maillists', rows, None)


def _footer(app, path='/calendar') -> str:
    resp = app.test_client().get(path)
    assert resp.status_code == 200, (path, resp.status_code)
    found = re.findall(r'<footer class="site-footer">.*?</footer>', resp.get_data(as_text=True), flags=re.S)
    assert len(found) == 1
    return found[0]


# --------------------------------------------------------------------------------------- one source of truth
def test_footer_button_opens_the_mailing_list_row(app):
    from app import content
    _save_lists(app, [_row()])
    join = JOIN.search(_footer(app))
    assert join and join.group(1) == GROUP
    assert 'rel="noopener"' in join.group(2), 'the button leaves this website'
    assert f'<span>{content.DEFAULTS["layout_footer_join"]}</span>' in join.group(3)
    note = content.DEFAULTS['maillists_external_note']
    assert f'<span class="visually-hidden"> ({note})</span>' in join.group(3), 'same words as the Home and Volunteer buttons'


def test_footer_button_follows_show_on(app):
    _save_lists(app, [_row(show_on='home, volunteer')])
    footer = _footer(app)
    assert 'footer-join' not in footer and 'groups.google.com' not in footer
    _save_lists(app, [_row(label='Home Only', join_url='https://groups.google.com/g/home-only', show_on='home'),
                      _row(label='Footer List', join_url='https://groups.google.com/g/footer-list', show_on='footer')])
    join = JOIN.search(_footer(app))
    assert join and join.group(1) == 'https://groups.google.com/g/footer-list', 'the first row shown on the footer'


def test_shipped_footer_agrees_with_the_shipped_list(app):
    """Whatever row the list ships with, the footer shows a join button exactly when that row is usable there."""
    from app import content
    usable = [r for r in content.LISTS['maillists']
              if r.get('label') and (r.get('join_url') or r.get('group_address')) and 'footer' in (r.get('show_on') or '')]
    footer = _footer(app)
    join = JOIN.search(footer)
    assert bool(join) == bool(usable)
    if usable and usable[0].get('join_url'):
        assert join.group(1) == usable[0]['join_url']
    if not usable:
        assert 'groups.google.com' not in footer, 'no stored copy of a group link is left in the footer'


def test_emptying_the_list_removes_the_group_link_from_every_footer(app):
    """Owner decision: a list stays hidden until it is set. One edit in Mailing lists must be enough for the footer."""
    _save_lists(app, [_row()])
    assert JOIN.search(_footer(app))
    _save_lists(app, [_row(join_url='')])
    for path in ('/', '/calendar', '/volunteer', '/contact', '/privacy'):
        footer = _footer(app, path)
        assert 'footer-join' not in footer, path
        assert 'groups.google.com' not in footer, path
        assert 'chiefdelphi.com' in footer, 'the other community links stay'
    _save_lists(app, [])
    assert 'footer-join' not in _footer(app) and 'groups.google.com' not in _footer(app)


def test_blank_footer_button_text_hides_the_button_only(app):
    from app import cms_store
    _save_lists(app, [_row()])
    with app.app_context():
        cms_store.save_block('layout_footer_join', '', None)
    footer = _footer(app)
    assert 'footer-join' not in footer and '<nav class="footer-connect"' in footer


def test_footer_button_follows_the_automated_mode(make_app):
    from app import cms_store
    from app.groups import FakeProvider
    from app.routes.lists import list_id
    app = make_app(SMTP_HOST='smtp.example.test', SMTP_FROM='web@example.org')
    app.config['GROUPS_PROVIDER'] = FakeProvider()
    with app.app_context():
        cms_store.save_list('maillists', [_row(group_address='news@example.org')], None)
        cms_store.save_block('maillists_api_enabled', 'on', None)
    join = JOIN.search(_footer(app))
    assert join and join.group(1) == f'/lists/join?list={list_id("news@example.org")}#signup'
    assert 'rel=' not in join.group(2) and 'visually-hidden' not in join.group(3), 'the button stays on this website'


def test_footer_shows_the_button_when_it_is_the_only_connect_item(app):
    from app import cms_store
    _save_lists(app, [_row()])
    with app.app_context():
        cms_store.save_list('layout_footer_community', [], None)
        for key in ('social_facebook_url', 'social_instagram_url', 'social_youtube_url', 'social_linkedin_url'):
            cms_store.save_block(key, '', None)
    footer = _footer(app)
    assert 'class="social-icon"' not in footer, 'no account and no community link is left'
    assert '<nav class="footer-connect"' in footer and JOIN.search(footer), 'the button alone keeps the connect row'


# ----------------------------------------------------------------------------- the old stored copy of the link
def test_community_links_no_longer_ship_a_copy_of_the_group_link():
    from app import content
    rows = content.LISTS['layout_footer_community']
    assert all('groups.google.com' not in r['url'] for r in rows), 'the group link lives in Mailing lists only'
    assert [r['label'] for r in rows] == ['CalGames on Chief Delphi']
    for key in ('layout_footer_community', 'layout_footer_join'):
        hint = content.BY_KEY[key].get('hint') or ''
        assert 'icon "group" is the join button' not in hint and 'first community link' not in hint, key
        assert 'Mailing lists' in hint, f'{key}: the hint names where the button comes from'


def test_a_saved_copy_of_the_old_community_default_follows(make_app):
    """A database whose "Footer: community links" was saved unchanged moves to the new default at boot."""
    from app import content, db
    from app.migrations import run_all
    assert json.dumps(OLD_COMMUNITY_DEFAULT) in content.SUPERSEDED['layout_footer_community']
    app = make_app()
    with app.app_context():
        db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?',
               [json.dumps(OLD_COMMUNITY_DEFAULT), 'layout_footer_community'])
        run_all(db.get_db())
        stored = json.loads(db.get("SELECT value FROM content_blocks WHERE key = 'layout_footer_community'")['value'])
    assert stored == content.LISTS['layout_footer_community']


def test_an_edited_community_list_never_repeats_the_button(app):
    """Staff who kept the old "group" row see it once: as the button, not as an icon beside it as well."""
    from app import cms_store
    _save_lists(app, [_row(join_url=OLD_GROUP)])
    with app.app_context():
        cms_store.save_list('layout_footer_community', OLD_COMMUNITY_DEFAULT + [
            {'label': 'Team Chat', 'url': 'https://example.org/chat', 'icon': 'group'}], None)
    footer = _footer(app)
    assert footer.count(OLD_GROUP) == 1 and JOIN.search(footer).group(1) == OLD_GROUP
    assert 'title="Team Chat"' in footer and 'title="CalGames on Chief Delphi"' in footer
    assert 'title="WRRF community group"' not in footer
