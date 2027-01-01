"""Conference and Workshops archive data (owner decisions of 2026-11-11, archive dataset of the same day).

Every public field of the starting data renders on a fresh database and on upgraded ones; no individual presenter
name reaches a public page or search; the Winter Pre-Build Workshops are absent; the topic filters are one shared
set derived from the real sessions; 2024 shows date and venue only; staff-only years, sessions and fields stay out.
"""
from __future__ import annotations

import hashlib
import html as _html
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

PUBLIC = ['/conference', '/conference/2025', '/conference/archive', '/', '/calendar', '/about']
ROOT = Path(__file__).resolve().parent.parent


def main_of(client, path):
    r = client.get(path)
    assert r.status_code == 200, path
    return re.search(r'<main\b[^>]*>(.*?)</main>', r.get_data(as_text=True), re.S).group(1)


def text_of(fragment):
    fragment = re.sub(r'<(script|style|svg|template)\b.*?</\1>', ' ', fragment, flags=re.S)
    return ' '.join(_html.unescape(re.sub(r'<[^>]+>', ' ', fragment)).split())


def esc(value):
    from markupsafe import escape
    return str(escape(value))


def shown(fragment):
    """The fragment as a visitor reads it, with the tags taken out and nothing put in their place. A place is marked
    up in two parts (venue, then city and state) so it only breaks between them, and a Workshops name that ends in
    its year keeps that year for screen readers only; the words and their order are what these tests pin."""
    return re.sub(r'<[^>]+>', '', fragment)


def results(client, q):
    """Only the result list of a site search (the no-results state links to the main pages)."""
    m = re.search(r'<ol class="result-list">.*?</ol>', main_of(client, '/search?q=' + q.replace(' ', '+')), re.S)
    return m.group(0) if m else ''


def year_card(html, year):
    m = re.search(r'<li class="card [^"]*conference-year[^"]*" id="y' + str(year) + r'">.*?</li>\s*(?=<li class="card|</ol>)', html, re.S)
    return m.group(0) if m else ''


def workshop_row(html, year):
    m = re.search(r'<li class="conference-workshop" id="y' + str(year) + r'">.*?</li>\s*(?=<li class="conference-workshop|</ol>)', html, re.S)
    return m.group(0) if m else ''


def staff_names():
    """Every person's name the data keeps in its staff-only fields, plus the names the old defaults showed."""
    from app.data import conference_data as cd
    names = set()
    for r in cd.SESSIONS_2025 + cd.ARCHIVE_SESSIONS:
        for part in re.split(r'[\n;]', r.get('presenter_names', '')):
            part = re.sub(r'\(.*?\)|,? Ph\.D\.', '', part).strip()
            if part:
                names.add(part)
    names |= {r['name_staff'] for r in cd.COMMITTEE_2025}
    for old in cd.OLD_SESSIONS_2025:
        if old[2] is None:
            continue
        speaker = re.sub(r'^Moderated by ', '', old[2])
        lead = speaker.split(',')[0]
        if not re.search(r'\b(FRC|FTC|SJSU|Team)\b', lead):
            names |= {n.strip() for n in lead.split(' and ')}
    return sorted(n for n in names if n)


# ------------------------------------------------------------------ fresh database: every field renders
def test_conference_years_render_every_public_field(client):
    from app.data import conference_data as cd
    html = main_of(client, '/conference/archive')
    for y in cd.ARCHIVE_YEARS:
        if y['series'] != 'conference':
            continue
        card = year_card(html, y['year'])
        assert card, y['year']
        for field in ('name', 'dates', 'host', 'organizer', 'format'):
            if y[field]:
                assert esc(y[field]) in card, (y['year'], field)
        place = ', '.join(x for x in (y['venue'], y['city'], y['state']) if x)
        assert esc(place) in shown(card), y['year']
        assert 'Held' in card


def test_2023_facts_follow_the_owner_decisions(client):
    card = year_card(main_of(client, '/conference/archive'), 2023)
    assert 'Notre Dame High School, San Jose, CA' in shown(card)
    assert 'Hosted by FRC Team 1967' in card and 'Organized by WRRF' in card
    assert '19 sessions' in card and 'href="#sessions-2023"' in card


def test_2024_shows_date_and_venue_only(client):
    from app.data import conference_data as cd
    assert not [s for s in cd.ARCHIVE_SESSIONS if s['year'] == '2024']
    card = year_card(main_of(client, '/conference/archive'), 2024)
    assert 'Sunday, November 10, 2024' in card and 'Santa Clara University, Santa Clara, CA' in shown(card)
    assert 'session' not in card.lower() and 'card-link' not in card
    assert 'id="sessions-2024"' not in main_of(client, '/conference/archive')


def test_2023_sessions_are_listed_by_block_with_titles_as_published(client):
    from app.data import conference_data as cd
    html = main_of(client, '/conference/archive')
    band = re.search(r'<section class="band band--fog" id="sessions-2023".*?</section>', html, re.S).group(0)
    band = band.replace(' ', ' ')   # a spaced hyphen is glued to the word before it so a wrapped line never starts with it
    rows = [s for s in cd.ARCHIVE_SESSIONS if s['year'] == '2023']
    assert len(rows) == 19 and len(re.findall(r'class="card card--compact conference-session"', band)) == 19
    for s in rows:
        assert '>' + esc(s['title']) + '</h4>' in band, s['title']
    heads = re.findall(r'<span class="conference-block-name">([^<]+)</span>\s*(?:<span class="conference-block-time">.*?<span>([^<]+)</span>)?', band, re.S)
    assert heads == [('Session 1', '9:40 to 11:10 a.m.'), ('Session 2', '11:20 a.m. to 12:20 p.m.'),
                     ('Session 3', '1 to 2:30 p.m.'), ('Session 4', '2:40 to 3:40 p.m.'), ('Session 5', '3:50 to 4:50 p.m.')]
    assert '11:20pm' not in html and 'Automatic Coffee Purchasing - Scaling Autonomy' in band   # spaced hyphen kept
    assert 'data-live-filter="#sessions-2023-list"' in band and 'data-filter-attr="topic"' in band


def test_workshops_timeline_2008_to_2014(client):
    from app.data import conference_data as cd
    html = main_of(client, '/conference/archive')
    for y in cd.ARCHIVE_YEARS:
        if y['series'] != 'workshops':
            continue
        row = workshop_row(html, y['year'])
        if y['show'] == 'off':
            assert not row and f'id="y{y["year"]}"' not in html, y['year']
            continue
        assert row and esc(y['name']) in shown(row) and esc(y['dates']) in row, y['year']
        if y['format']:
            assert esc(y['format']) in row
        for s in cd.ARCHIVE_SESSIONS:
            if s['year'] != y['year']:
                continue
            if s['show'] == 'off':
                assert esc(s['title']) not in html
                continue
            assert esc(s['title']) in row, s['title']
            meta = ', '.join(x for x in (s['presenter'], s['duration']) if x)
            if meta:
                assert esc(meta) in row, s['title']
    years = [int(y) for y in re.findall(r'<li class="conference-workshop" id="y(\d{4})"', html)]
    assert years == list(range(2014, 2007, -1))
    assert 'Sessions on Record' in html
    # D2: Workshops are documented from 2008 only; the unsourced "Early 2000s" origin entry is gone
    assert 'Early 2000s' not in html and 'early 2000s' not in html and 'Workshops begin' not in html
    assert 'is-origin' not in html


def test_staff_only_years_and_sessions_stay_off_the_site(client):
    html = main_of(client, '/conference/archive')
    for gone in ('id="y2005"', 'id="y2007"', 'WRRF Workshop 2005', 'WRRF Robotics Workshops 2007', 'EDU/VEX/FRC',
                 'Victor884', 'Throwing Balls', 'A Tutorial Winch Design', 'Confidence', 'team846.github.io'):
        assert gone not in html, gone
    for q in ('Throwing Balls', 'Victor884', 'Winch', 'EDU VEX', 'Confidence', 'team846', 'handout'):
        assert '/conference/archive' not in results(client, q), q


def test_no_rows_for_unconfirmed_years_and_no_claim_that_nothing_happened(client):
    from app.data import conference_data as cd
    assert not {str(y) for y in range(2015, 2023)} & {y['year'] for y in cd.ARCHIVE_YEARS} - {'2005', '2007'}
    assert '2006' not in {y['year'] for y in cd.ARCHIVE_YEARS}
    text = text_of(main_of(client, '/conference/archive')).lower()
    for y in range(2015, 2023):
        assert f'id="y{y}"' not in main_of(client, '/conference/archive')
    for phrase in ('no conference was held', 'not held', 'no event', 'did not run', 'records for some years'):
        assert phrase not in text, phrase


def test_no_winter_prebuild_anywhere(client):
    from app import content
    from app.data import conference_data as cd
    data = json.dumps([cd.ARCHIVE_YEARS, cd.ARCHIVE_SESSIONS, cd.SESSIONS_2025, content.LISTS], ensure_ascii=False).lower()
    for phrase in ('pre-build', 'prebuild', 'pre build', 'december 18', 'vaccination'):
        assert phrase not in data, phrase
        for path in ('/conference', '/conference/archive', '/calendar'):
            assert phrase not in main_of(client, path).lower(), (phrase, path)


# ------------------------------------------------------------------ presenter names
def test_no_presenter_or_committee_names_on_public_pages_or_search(client):
    names = staff_names()
    assert len(names) >= 4                        # the check really covers the people the data knows about
    for path in PUBLIC:
        page = text_of(main_of(client, path))
        for name in names:
            assert name not in page, (path, name)
    for name in ('Amirtharajan', 'Heimlich'):
        assert '/conference' not in results(client, name), name


def test_shown_presenter_fields_hold_teams_organizations_or_roles():
    from app.data import conference_data as cd
    names = staff_names()
    for s in cd.SESSIONS_2025 + cd.ARCHIVE_SESSIONS:
        for name in names:
            assert name not in s['presenter'] and name not in s['title'] and name not in s.get('summary', ''), s['title']
    for r in cd.COMMITTEE_2025:
        assert not r['name_staff'] or r['name_staff'] not in r['detail']


def test_thanks_line_no_longer_names_a_person(client):
    assert 'special thanks to' not in main_of(client, '/conference/2025')


# ------------------------------------------------------------------ one shared topic filter set
def test_every_session_has_exactly_one_topic_from_the_shared_set():
    from app.data import conference_data as cd
    labels = [t['label'] for t in cd.TOPICS]
    assert len(labels) == len(set(labels)) == 8
    used = set()
    for s in cd.SESSIONS_2025 + cd.ARCHIVE_SESSIONS:
        assert s['topic'] in labels, (s['title'], s['topic'])
        used.add(s['topic'])
    assert used == set(labels)                      # derived from the real sessions: no empty filter


@pytest.mark.parametrize('path', ['/conference/2025', '/conference/archive'])
def test_filters_on_every_list_come_from_the_same_set(client, path):
    from app.data import conference_data as cd
    keys = [cd.slug(t['label']) for t in cd.TOPICS]
    html = main_of(client, path)
    for group in re.findall(r'<div class="chip-group"[^>]*data-filter-attr="topic">(.*?)</div>', html, re.S):
        values = [v for v in re.findall(r'data-filter-value="([^"]*)"', group) if v]
        assert values == [k for k in keys if k in values]       # shared order, shared labels
    for card in re.findall(r'<article class="card card--compact conference-session"[^>]*>', html):
        topics = re.findall(r'data-topic="([^"]*)"', card)
        assert len(topics) == 1 and topics[0] in keys, card


def test_titles_are_exactly_as_published():
    from app.data import conference_data as cd
    titles = {s['title'] for s in cd.SESSIONS_2025}
    for t in ("Intermediate Onshape: Let's CAD a Drivetrain!", 'Beautiful Brandards (Branding Standards) by the Boba Bots',
              'Avoiding Trainwrecks: Establishing Robust Training for FRC Teams', 'FRC Coding Basics & Intro to Control Systems',
              'Sensors, Electronics, and the CAN bus', "Will You Want a Pneumatic System on Your 2026 FRC 'Bot?",
              'More than a Team: How to Build a FIRST Family'):
        assert t in titles, t


# ------------------------------------------------------------------ no placeholders
def test_a_saved_earlier_default_known_by_its_hash_moves_on(make_app, monkeypatch):
    from app import content, db
    from app.data import conference_data as cd
    app = make_app()
    for key, rows in (('conference_2025_sessions', cd.SESSIONS_2025), ('conference_2025_committee', cd.COMMITTEE_2025)):
        field = 'presenter_names' if 'sessions' in key else 'name_staff'
        old = [dict(r, **{field: f'Test Person {n}'}) for n, r in enumerate(rows)]
        edited = [dict(old[0], **{field: 'Added by staff'}), *old[1:]]
        monkeypatch.setitem(content.SUPERSEDED, key,
                            ['sha256:' + hashlib.sha256(json.dumps(old, ensure_ascii=False).encode()).hexdigest()])
        for saved, by, after in ((old, None, rows), (edited, 1, edited)):
            _set_rows(app, {key: saved}, forget_seeded=False)
            _rerun(app)
            with app.app_context():
                row = db.get('SELECT value, updated_by FROM content_blocks WHERE key = ?', [key])
            assert json.loads(row['value']) == after and row['updated_by'] == by, key


def test_saved_2025_texts_are_set_aside_once_and_never_deleted(make_app):
    from app import db
    from app.data import conference_data as cd
    app = make_app()
    line = 'Thanks to Test Person, our helper.'
    lists = {'conference_2025_sessions': [dict(cd.SESSIONS_2025[0], title='Staff Title', presenter_names='Test Person')],
             'conference_2025_committee': [dict(cd.COMMITTEE_2025[0], detail='Staff detail', name_staff='Test Person')]}

    def save_and_restart(thanks):
        with app.app_context():
            db.run("UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = 'conference_2025_thanks'", [thanks])
        _set_rows(app, lists, forget_seeded=False)
        _rerun(app)
        with app.app_context():
            return {r['key']: r['value'] for r in db.all("SELECT key, value FROM content_blocks WHERE key LIKE 'conference_2025_%'")}

    with app.app_context():
        db.run("DELETE FROM wrrf_meta WHERE key = 'once:conference-2025-set-aside'")      # a database from before
    after = save_and_restart(line)
    assert after['conference_2025_thanks'] == '' and 'Test Person' not in ''.join(after.values())
    assert 'Staff Title' in after['conference_2025_sessions'] and 'Staff detail' in after['conference_2025_committee']
    with app.app_context():
        kept = db.all("SELECT value FROM wrrf_meta WHERE key LIKE 'set-aside:%'")
        assert len(kept) == 3 and all('Test Person' in r['value'] and 'Check for names' in r['value'] for r in kept)
        assert line in ''.join(r['value'] for r in kept)
        assert not db.get("SELECT 1 AS x FROM audit_log WHERE detail LIKE '%Test Person%'")
    client = app.test_client()
    for path in PUBLIC:
        assert 'Test Person' not in client.get(path).get_data(as_text=True), path
    again = save_and_restart('Thanks to every volunteer.')                  # saved afterwards: kept
    assert again['conference_2025_thanks'] == 'Thanks to every volunteer.' and 'Test Person' in again['conference_2025_sessions']


@pytest.mark.parametrize('path', ['/conference', '/conference/2025', '/conference/archive'])
def test_no_none_or_unknown_on_public_pages(client, path):
    text = text_of(main_of(client, path))
    for word in ('None', 'unknown', 'Unknown', 'TBD', 'not stated', 'null'):
        assert not re.search(r'\b' + word + r'\b', text), (path, word)


# ------------------------------------------------------------------ upgraded databases
def _set_rows(app, values: dict, edited=True, forget_seeded=True):
    from app import content_store, db
    with app.app_context():
        for key, value in values.items():
            db.run('UPDATE content_blocks SET value = ?, updated_by = ? WHERE key = ?',
                   [json.dumps(value, ensure_ascii=False), 1 if edited else None, key])
        db.run("DELETE FROM wrrf_meta WHERE key = 'once:conference-archive-load-v1'")
        if forget_seeded:     # a database from before the migration knew nothing about the years it would add
            db.run("DELETE FROM wrrf_meta WHERE key = 'seeded:conference_archive_years'")
            db.run("DELETE FROM wrrf_meta WHERE key = 'once:conference-2025-set-aside'")
        content_store.invalidate()


def _rerun(app):
    from app import content_store, db
    from app.migrations import run_all
    with app.app_context():
        run_all(db.get_db())
        content_store.invalidate()


def _old_stored(rows, html_fields=('title', 'summary')):
    from app.content import normalise_html
    return [{k: (normalise_html(v) if k in html_fields else v) for k, v in r.items()} for r in rows]


def test_old_defaults_saved_unchanged_move_to_the_new_data(make_app, monkeypatch):
    from app.data import conference_data as cd
    sessions, committee = _old_stored(cd.OLD_SESSIONS_2025_ROWS), [dict(r) for r in cd.OLD_COMMITTEE_ROWS]
    for rows, column in ((sessions, 'speaker'), (committee, 'name')):
        for n, row in enumerate(rows):
            row[column] = row[column] or f'Test Person {n}'      # made-up people for the values the data leaves out
        digest = hashlib.sha256('\n'.join(r[column] for r in rows).encode()).hexdigest()
        monkeypatch.setitem(cd.OLD_COLUMN_SHA256, column, digest)
    app = make_app()
    _set_rows(app, {'conference_2025_sessions': sessions, 'conference_2025_committee': committee,
                    'conference_archive_years': cd.OLD_ARCHIVE_YEARS})
    _rerun(app)
    client = app.test_client()
    archive = main_of(client, '/conference/archive')
    assert year_card(archive, 2023) and workshop_row(archive, 2014)
    page = text_of(main_of(client, '/conference/2025'))
    for name in staff_names():
        assert name not in page, name
    from app import db
    with app.app_context():
        for key in ('conference_2025_sessions', 'conference_2025_committee'):
            assert db.scalar('SELECT updated_by FROM content_blocks WHERE key = ?', [key]) is None, key


def test_edited_lists_keep_staff_values_and_lose_public_names(make_app):
    from app.data import conference_data as cd
    app = make_app()
    sessions = _old_stored(cd.OLD_SESSIONS_2025_ROWS)
    sessions[1].update(summary='Edited by staff.', speaker='Test Person, FRC 1967 mentor')
    committee = [dict(r, name=f'Test Person {n}') for n, r in enumerate(cd.OLD_COMMITTEE_ROWS[:3])]
    years = [dict(r) for r in cd.OLD_ARCHIVE_YEARS]
    years[1]['venue'] = 'Staff venue'
    _set_rows(app, {'conference_2025_sessions': sessions, 'conference_2025_committee': committee,
                    'conference_archive_years': years})
    _rerun(app)
    client = app.test_client()
    page = main_of(client, '/conference/2025')
    assert 'Edited by staff.' in page                           # staff words kept
    assert 'FRC 1967 mentor' in page and 'data-topic="design-and-cad"' in page   # filled from the defaults by title
    for name in staff_names() + ['Test Person']:
        assert name not in text_of(page), name
    archive = main_of(client, '/conference/archive')
    assert 'Staff venue' in year_card(archive, 2024)           # never overwritten
    assert 'Hosted by FRC Team 1967' in year_card(archive, 2023)    # empty fields filled in
    assert workshop_row(archive, 2010)                          # missing years added
    from app import db
    with app.app_context():
        stored = json.loads(db.scalar("SELECT value FROM content_blocks WHERE key = 'conference_2025_sessions'"))
        assert stored[1]['presenter_names'] == '' and 'speaker' not in stored[1]
        kept = db.scalar("SELECT value FROM wrrf_meta WHERE key = 'set-aside:conference_2025_sessions'")
        assert 'Test Person, FRC 1967 mentor' in kept and 'Check for names' in kept
        assert db.scalar("SELECT updated_by FROM content_blocks WHERE key = 'conference_2025_sessions'") == 1


@pytest.mark.parametrize('mode', ['migrated', 'premigration'])
def test_old_databases_render_the_archive(make_app, old_db, mode):
    app = make_app(seed=False, data=old_db(mode))
    client = app.test_client()
    archive = main_of(client, '/conference/archive')
    for year in (2025, 2024, 2023):
        assert year_card(archive, year), (mode, year)
    for year in range(2008, 2015):
        assert workshop_row(archive, year), (mode, year)
    assert 'id="y2005"' not in archive and 'id="y2007"' not in archive
    for path in ('/conference', '/conference/2025', '/conference/archive'):
        page = text_of(main_of(client, path))
        for name in staff_names():
            assert name not in page, (mode, path, name)
        assert not re.search(r'\bNone\b|\bunknown\b', page), (mode, path)


# ------------------------------------------------------------------ D14: a year staff deleted stays deleted
def _years_without(*gone):
    from app import content
    return [dict(r) for r in content.LISTS['conference_archive_years']
            if not any(g in str(r.get('year')) for g in gone)]


def test_merge_years_does_not_add_back_a_year_the_migration_already_seeded():
    import importlib
    mig = importlib.import_module('app.migrations.121_workshop_series')
    from app.data import conference_data as cd
    rows = [dict(r) for r in cd.ARCHIVE_YEARS if r['year'] not in ('2010', '2023')]
    merged = mig._merge_years(rows, seeded={'2010', '2023'})
    assert not [r for r in merged if r['year'] in ('2010', '2023')]
    assert len(merged) == len(rows)
    # a year nobody has seeded yet is still added, and the other years are untouched
    merged = mig._merge_years(rows, seeded={'2023'})
    assert [r['year'] for r in merged if r['year'] == '2010'] == ['2010']
    assert not [r for r in merged if r['year'] == '2023']


def test_migration_does_not_re_add_a_conference_year_staff_deleted(make_app):
    """Staff delete 2010 and 2023; the migration runs again (as it would on a restored or re-marked database)."""
    app = make_app()
    from app import db
    from app.data import conference_data as cd
    with app.app_context():
        # a fresh database has recorded every dataset year as seeded
        recorded = json.loads(db.scalar("SELECT value FROM wrrf_meta WHERE key = 'seeded:conference_archive_years'"))
        assert set(recorded) >= {y['year'] for y in cd.ARCHIVE_YEARS}
    _set_rows(app, {'conference_archive_years': _years_without('2010', '2023')}, forget_seeded=False)
    _rerun(app)
    archive = main_of(app.test_client(), '/conference/archive')
    assert not workshop_row(archive, 2010) and 'id="y2010"' not in archive      # the Workshops year stays deleted
    assert not year_card(archive, 2023) and 'id="y2023"' not in archive         # so does the Conference year
    assert year_card(archive, 2025) and workshop_row(archive, 2011)             # everything else is there
    with app.app_context():
        stored = json.loads(db.scalar("SELECT value FROM content_blocks WHERE key = 'conference_archive_years'"))
        assert not [r for r in stored if str(r['year']) in ('2010', '2023')]


def test_old_database_that_lost_a_starting_year_does_not_get_it_back(make_app):
    """Before the migration only 2025, 2024 and 2023 had ever been in the list: a list without 2023 means staff
    removed it. The years the migration brings (2008 to 2014) are still added once."""
    from app.data import conference_data as cd
    app = make_app()
    years = [dict(r) for r in cd.OLD_ARCHIVE_YEARS if r['year'] != '2023']
    _set_rows(app, {'conference_archive_years': years})                      # forgets the seeded record
    _rerun(app)
    archive = main_of(app.test_client(), '/conference/archive')
    assert not year_card(archive, 2023) and 'id="y2023"' not in archive
    assert year_card(archive, 2025) and workshop_row(archive, 2010)


# ------------------------------------------------------------------ migration 150: copy-standards leftovers
def test_copy_leftovers_migration_fixes_only_the_exact_old_text(make_app):
    """Co-chairs -> Co-Chairs (a name: Title Case) and the three curly apostrophes -> straight, in saved lists; a
    value staff wrote differently is kept."""
    from app import db
    from app.data import conference_data as cd
    from app.migrations import run_all
    app = make_app()
    committee = [dict(r, group='Co-chairs') if r['group'] == 'Co-Chairs' else dict(r) for r in cd.COMMITTEE_2025]
    committee[-1]['group'] = 'Co-chairs (staff)'                      # not the exact old text: kept
    sessions = [dict(r) for r in cd.SESSIONS_2025]
    curly = [n for n, r in enumerate(sessions) if "'" in r['summary']]
    assert len(curly) == 3
    sessions[curly[0]]['summary'] = sessions[curly[0]]['summary'].replace("'", '&rsquo;')    # as typed
    sessions[curly[1]]['summary'] = sessions[curly[1]]['summary'].replace("'", '’')     # as a save stored it
    sessions[curly[2]]['summary'] = 'Staff wrote each year’s summary.'                    # staff text: kept
    _set_rows(app, {'conference_2025_committee': committee, 'conference_2025_sessions': sessions})
    with app.app_context():
        db.run("DELETE FROM wrrf_meta WHERE key = 'once:copy-leftovers-v1'")
        run_all(db.get_db())
        run_all(db.get_db())                                            # idempotent
        get = lambda k: json.loads(db.scalar('SELECT value FROM content_blocks WHERE key = ?', [k]))
        groups = [r['group'] for r in get('conference_2025_committee')]
        stored = get('conference_2025_sessions')
    assert groups.count('Co-Chairs') == 4 and 'Co-chairs' not in groups and groups[-1] == 'Co-chairs (staff)'
    assert stored[curly[0]]['summary'] == cd.SESSIONS_2025[curly[0]]['summary']
    assert stored[curly[1]]['summary'] == cd.SESSIONS_2025[curly[1]]['summary']
    assert stored[curly[2]]['summary'] == 'Staff wrote each year’s summary.'


def test_2025_summaries_use_the_straight_apostrophe():
    from app.data import conference_data as cd
    for r in cd.SESSIONS_2025:
        assert '&rsquo;' not in r['summary'] and '’' not in r['summary'], r['title']
    assert {r['group'] for r in cd.COMMITTEE_2025} == {'Co-Chairs', 'Advisor', 'Members'}
