"""The verified CalGames archive dataset, end to end.

The dataset (19 years, 2008 to 2026, every owner decision applied) ships as app/data/calgames_archive.json. These
tests load it and check, for EVERY year and every public field, that /calgames/archive and the 2025 and 2026 recaps
show exactly what the dataset says, on a fresh database and on databases made before the dataset existed (untouched,
saved unchanged, and edited by staff). They also check the migration rules, the staff save path, and that nothing
staff only (sources, open questions, the legacy WRRF page) or any placeholder reaches a visitor.
"""
from __future__ import annotations

import html as _html
import json
import re
from pathlib import Path

import pytest

from cms_support import admin_client, admin_id, post

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'app' / 'data' / 'calgames_archive.json'
# the verified file the dataset was built from (outside the repo; compared when it is present)
SCRATCH_FINAL = Path(r'C:/Users/ericj/AppData/Local/Temp/claude/5a595571bc7a8bca/b2d1712d-3faa-467e-9488-7c701af6aaba'
                     r'/scratchpad/archive-data/calgames-archive-final.json')
KEY = 'calgames_archive_years'
STAFF_ARCHIVE = '/staff/content?group=calgames&sub=archive'

# Owner decision (2026-11-11): one display style, title case as in FIRST's season history.
GAMES = {2026: 'Rebuilt', 2025: 'Reefscape', 2023: 'Charged Up', 2022: 'Rapid React', 2021: 'Infinite Recharge',
         2019: 'Destination: Deep Space', 2018: 'Power Up', 2017: 'Steamworks', 2016: 'Stronghold',
         2015: 'Recycle Rush', 2014: 'Aerial Assist', 2013: 'Ultimate Ascent', 2012: 'Rebound Rumble',
         2011: 'Logo Motion', 2010: 'Breakaway', 2009: 'Lunacy', 2008: 'FIRST Overdrive'}
FRC_EVENTS = {2025: 'https://frc-events.firstinspires.org/2025/CAWOO'}       # the only verified entry
RECAPS = {2026: '/calgames/2026', 2025: '/calgames/2025'}


def dataset() -> list[dict]:
    return json.loads(DATA.read_text(encoding='utf-8'))


def by_year() -> dict[int, dict]:
    return {y['year']: y for y in dataset()}


def text(fragment: str) -> str:
    fragment = re.sub(r'<span class="visually-hidden">.*?</span>', ' ', fragment, flags=re.S)
    return ' '.join(_html.unescape(re.sub(r'<[^>]+>', ' ', fragment)).split())


def main_of(body: str) -> str:
    m = re.search(r'<main\b.*?</main>', body, re.S)
    assert m, 'no <main>'
    return m.group(0)


def row_of(main: str, year: int) -> str:
    m = re.search(rf'<tr id="y{year}".*?</tr>', main, re.S)
    assert m, f'no table row for {year}'
    return m.group(0)


def cell(row: str, label: str) -> str:
    m = re.search(rf'<t[dh][^>]*data-label="{label}"[^>]*>(.*?)</t[dh]>', row, re.S)
    assert m, f'no {label} cell'
    return m.group(1)


def section(fragment: str, title: str) -> str:
    """The part of a details panel or recap from a heading to the next heading."""
    i = fragment.find(title)
    assert i > -1, title
    rest = fragment[i + len(title):]
    j = re.search(r'<h[23]\b', rest)
    return rest[:j.start()] if j else rest


def nums(fragment: str) -> list[str]:
    """Team numbers shown in a table cell, in order."""
    return re.findall(r'class="calgames-num">([^<]*)<', fragment)


def numbers(entries) -> list[str]:
    return [t['team'] for t in entries or []]


# 2024 is stated as the WRRF page states it (canceled, original venue unavailable, planned dates): the repo copy no
# longer names the host school or repeats the registration count of the verified source file.
D4_NEUTRAL = {(2024, 'cancelled_reason'): 'The original venue became unavailable.',
              (2024, 'notes'): 'Canceled after the original venue became unavailable and no replacement could be found.',
              # copy rule (owner): a compound modifier is hyphenated; the research file still has "four team"
              (2026, 'playoff_format'): 'Eight four-team alliances, double elimination, then best of three finals',
              # the same copy rule, visual pass 2026-11-12 (FV-CG-16): the research file has "Eight alliance" unhyphenated
              (2025, 'playoff_format'): 'Eight-alliance double elimination, then best of three finals',
              (2023, 'playoff_format'): 'Eight-alliance double elimination, then best of three finals',
              (2022, 'playoff_format'): 'Eight-alliance bracket; quarterfinals, semifinals, and finals',
              (2021, 'playoff_format'): 'Eight-alliance bracket; quarterfinals, semifinals, and finals',
              (2010, 'playoff_format'): 'Eight-alliance elimination bracket',
              # the same copy rule, quality pass 2026-11-29: the research file has "One day event" unhyphenated
              (2009, 'notes'): 'One-day event. Winners swept the finals two games to none.'}


def shown_award(a: dict) -> str:
    """An award name as the site shows it. The dataset keeps each name as its source printed it; the starting rows
    give the Judges' Award and the Founder's Award one spelling across the years (FV-CG-15, history.AWARD_NAMES)."""
    from app.data.history import award_name
    return award_name(a['award'])


# ------------------------------------------------------------------ the dataset itself
def test_repo_dataset_is_the_verified_dataset():
    data = dataset()
    assert [y['year'] for y in data] == list(range(2026, 2007, -1))
    assert sum(y['status'] == 'held' for y in data) == 17
    assert sorted(y['year'] for y in data if y['status'] != 'held') == [2020, 2024]
    raw = DATA.read_text(encoding='utf-8')
    assert 'C:/' not in raw and 'Users/' not in raw, 'no local file paths in the repo copy'
    assert not re.search('[\u2013\u2014]', raw)
    assert {y['year']: y.get('frc_events_url') for y in data if y.get('frc_events_url')} == FRC_EVENTS
    if not SCRATCH_FINAL.is_file():
        pytest.skip('verified source file not on this machine')
    source = {y['year']: y for y in json.loads(SCRATCH_FINAL.read_text(encoding='utf-8'))}
    for y in data:
        s = source[y['year']]
        for k in s:
            if k in ('field_sources', 'awards'):
                continue
            assert y[k] == D4_NEUTRAL.get((y['year'], k), s[k]), (y['year'], k)
        assert [(a['award'], a['team'], a['name']) for a in y['awards']] == \
               [(a['award'], a['team'], a['name']) for a in s['awards']], y['year']


def test_owner_decisions_hold_in_the_data():
    d = by_year()
    assert d[2010]['teams'] == 36 and not d[2010]['awards'] and d[2010]['tba_url'] is None
    assert numbers(d[2010]['winners']) == ['971', '254', '692'] and numbers(d[2010]['finalists']) == ['846', '1280', '256']
    assert d[2020]['status'] == 'cancelled' and 'COVID-19' in d[2020]['notes']
    assert d[2024]['status'] == 'cancelled' and d[2024]['dates_label'] == 'Planned for October 11 to 13, 2024'
    assert d[2009]['venue'] == 'Woodside High School' and d[2009]['city'] == 'Woodside'
    assert d[2011]['venue'] == 'Archbishop Mitty High School' and not d[2011]['address']
    assert d[2016]['venue'] == 'Fremont High School' and not d[2016]['address']
    assert d[2014]['teams'] == 38
    assert any(a['award'] == 'System Design Award' for a in d[2018]['awards'])
    directors = [a for y in (2021, 2026) for a in d[y]['awards'] if a['award'] == "Director's Award"]
    assert len(directors) == 2 and all('High School' in a['name'] and 'Team ' in a['name'] for a in directors)


# ------------------------------------------------------------------ helpers that shape the rows
def test_game_names_follow_the_owner_style():
    from app.data.history import CALGAMES, game_name
    assert {e['year']: e['game'] for e in CALGAMES if e['game']} == GAMES
    assert game_name('FIRST POWER UP') == 'Power Up' and game_name('REEFSCAPE') == 'Reefscape'
    assert game_name('Destination: Deep Space') == 'Destination: Deep Space' and game_name('') == ''


def test_rows_parse_back_to_the_dataset():
    from app.data.history import archive_rows, normalise_calgames
    d = by_year()
    for e in normalise_calgames(archive_rows()):
        y = d[e['year']]
        for group in ('winners', 'finalists', 'semifinalists'):
            assert [(t['team'], t['name']) for t in e[group]] == [(t['team'], t.get('name') or '') for t in y[group]], \
                (e['year'], group)
        assert [(a['award'], a['team'], a['name']) for a in e['awards']] == \
               [(shown_award(a), a['team'], a['name']) for a in y['awards']], e['year']
        assert e['teams'] == (str(y['teams']) if y['teams'] else '')
        for k in ('wrrf_url', 'sources', 'staff_notes', 'checked_on'):
            assert k not in e, f'staff-only field {k} must not reach the pages'


def test_winner_counts_are_computed_correctly():
    from app.data.history import CALGAMES, top_winners, winner_counts
    expected: dict[str, list[int]] = {}
    for y in dataset():
        for t in {re.sub(r'[A-Z]$', '', w['team']) for w in y['winners']}:
            expected.setdefault(t, []).append(y['year'])
    counts = {w['team']: sorted(w['years']) for w in winner_counts(CALGAMES)}
    assert counts == {t: sorted(v) for t, v in expected.items()}
    assert [(w['team'], w['wins']) for w in top_winners(CALGAMES)] == [('971', 6), ('254', 4), ('846', 3), ('1868', 3)]


# ------------------------------------------------------------------ what visitors read, year by year
def check_archive(body: str, skip: dict | None = None) -> None:
    """Every year and public field of the dataset on /calgames/archive. `skip` maps year -> fields staff changed."""
    skip = skip or {}
    main = main_of(body)
    for y in dataset():
        year, held = y['year'], y['status'] == 'held'
        sk = skip.get(year, set())
        if sk == 'all':
            continue
        row = row_of(main, year)
        visible = text(row)
        # dates
        if held:
            assert y['dates_label'] in text(cell(row, 'Dates')), year
            assert f'datetime="{y["start"]}"' in row, year
        elif y['dates_label']:
            # a canceled year is ONE cell: the cancellation, then "Planned for October 11 to 13, 2024."
            assert row.count('<td') == 1 and 'colspan="7"' in row, year
            assert y['dates_label'] + '.' in text(cell(row, 'Canceled')).replace(' .', '.'), year
        else:
            assert row.count('<td') == 1 and 'colspan="7"' in row, year
        # location, game, teams
        loc = text(cell(row, 'Location')) if held else ''
        if held:
            if 'venue' not in sk:
                assert loc.startswith(y['venue']), (year, loc)
            assert f"{y['city']}, {y['state']}" in loc, (year, loc)
            assert text(cell(row, 'Game')) == GAMES[year], year
            assert text(cell(row, 'Teams')) == str(y['teams']), year
            if year == 2008:
                assert '<em>FIRST</em> Overdrive' in cell(row, 'Game')
        else:
            assert 'Canceled' in visible and 'Cancelled' not in visible, year
            assert '<details' not in row and y['notes'] in text(cell(row, 'Canceled')).replace(' .', '.'), year
            assert 'Pittsburg' not in visible and 'registered' not in visible, year     # nothing beyond the WRRF page
            continue
        # winners and finalists in the table: numbers, captain first
        assert nums(cell(row, 'Winners')) == numbers(y['winners']), year
        assert nums(cell(row, 'Finalists')) == numbers(y['finalists']), year
        detail = cell(row, '')
        # the details panel: full alliances, semifinalists, awards, facts and links
        for title, group in (('Winning Alliance', 'winners'), ('Finalist Alliance', 'finalists')):
            part = text(section(detail, title))
            for t in y[group]:
                assert t['team'] in part and (t.get('name') or '') in part, (year, group, t)
        if y['semifinalists']:
            part = text(section(detail, 'Semifinalists'))
            for t in y['semifinalists']:
                assert f"{t['team']} {t['name']}" in part, (year, t)
        else:
            assert 'Semifinalists' not in detail, year
        if y['awards']:
            part = text(section(detail, 'Team Awards'))
            for a in y['awards']:
                shown = a['name'] if f"Team {a['team']}" in a['name'] else f"{a['team']} {a['name']}"
                assert f"{shown_award(a)} {shown}" in part, (year, a)
            assert 'Alliances and awards' in text(detail)
        else:
            assert 'Team Awards' not in detail and 'Alliances and awards' not in text(detail), year
        if y['address']:
            assert y['address'] in text(detail), year
        if y['notes'] and 'notes' not in sk:
            assert y['notes'] in text(detail), year
        if y['playoff_format']:
            assert y['playoff_format'] in text(detail), year
        tba = y['tba_url']
        if tba:
            assert f'href="{tba}"' in detail, year
        else:
            assert 'thebluealliance.com' not in detail, year
        frc = FRC_EVENTS.get(year)
        assert (f'href="{frc}"' in detail) if frc else ('frc-events' not in detail), year
        recap = RECAPS.get(year)
        assert (f'href="{recap}"' in row) if recap else ('href="/calgames/20' not in row), year


def check_clean(body: str) -> None:
    """No placeholders, no dashes, nothing staff only, no source commentary."""
    main = main_of(body)
    words = text(main)
    for bad in ('None', 'null', 'undefined', 'unknown', 'Unknown', 'Not stated', 'TBD', 'Cancelled', '{{', '{%'):
        assert not re.search(rf'(?<![\w-]){re.escape(bad)}(?![\w-])', words), bad
    assert not re.search('[\u2013\u2014]|&mdash;|&ndash;', main), 'em or en dash'
    lower = main.lower()
    for y in dataset():
        for flag in y.get('review_flags') or []:
            assert flag[:40].lower() not in lower, ('staff note leaked', flag)
        if y.get('wrrf_url'):
            assert y['wrrf_url'].lower() not in lower, 'legacy WRRF page is staff only'
        for links in (y.get('field_sources') or {}).values():
            for link in links:
                if link not in (y.get('tba_url'), y.get('frc_events_url')):
                    assert link.lower() not in lower, ('source leaked', link)
    for phrase in ('owner decision', 'chief delphi post', 'source:', 'unofficial', 'review flag'):
        assert phrase not in lower, phrase


def check_recap(body: str, year: int) -> None:
    y = by_year()[year]
    main = main_of(body)
    words = text(main)
    assert y['dates_label'] in words and y['venue'] in words and f"{y['city']}, {y['state']}" in words
    assert GAMES[year] in words
    facts = text(re.search(r'<dl class="facts calgames-recap-facts">.*?</dl>', main, re.S).group(0))
    assert f"Teams {y['teams']}" in facts
    for title, group in (('Winning Alliance', 'winners'), ('Finalist Alliance', 'finalists')):
        part = text(section(main, title))
        for t in y[group]:
            assert f"{t['team']} {t['name']}" in part, (year, group, t)
    part = text(section(main, 'Team Awards'))
    for a in y['awards']:
        shown = a['name'] if f"Team {a['team']}" in a['name'] else f"{a['team']} {a['name']}"
        assert f"{shown_award(a)} {shown}" in part, (year, a)
    assert f'href="{y["tba_url"]}"' in main
    frc = FRC_EVENTS.get(year)
    assert (f'href="{frc}"' in main) if frc else 'frc-events' not in main
    check_clean(body)


@pytest.mark.parametrize('path', ['/calgames/archive', '/calgames/2026', '/calgames/2025'])
def test_fresh_database_pages_match_the_dataset(client, path):
    body = client.get(path).get_data(as_text=True)
    if path.endswith('archive'):
        check_archive(body)
        check_clean(body)
    else:
        check_recap(body, int(path[-4:]))


def test_archive_figures_timeline_and_filters(client):
    main = main_of(client.get('/calgames/archive').get_data(as_text=True))
    assert 'data-count-to="2008"' in main and 'data-count-to="17"' in main and 'data-count-to="6"' in main
    # the canceled years are named in the note under the events held, and the largest field is a figure of its own
    assert 'Every year but 2020 and 2024' in main and 'data-count-to="2"' not in main
    assert 'data-count-to="41"' in main and 'In 2023' in main
    nav = re.search(r'<ol class="calgames-seasons".*?</ol>', main, re.S).group(0)
    tiles = re.findall(r'<li class="calgames-season[^"]*">.*?</li>', nav, re.S)
    assert len(tiles) == 19
    for tile, y in zip(tiles, sorted(dataset(), key=lambda x: x['year'])):
        assert f'href="#y{y["year"]}"' in tile
        want = f"{y['year']} {GAMES[y['year']]}" if y['status'] == 'held' else f"{y['year']} Canceled"
        assert text(tile) == want
    # filters: venue select (every venue of a year held), decades, live search over teams and awards
    venues = re.findall(r'<option value="([a-z-]+)">([^<]+)</option>', main)
    assert len(venues) == 6 and ('woodside-high-school', 'Woodside High School') in venues
    assert all(f'data-filter-value="{d}"' in main for d in ('2000s', '2010s', '2020s'))
    r2026 = re.search(r'<tr id="y2026"[^>]*>', main).group(0)
    assert 'data-venue="woodside-high-school"' in r2026 and 'data-decade="2020s"' in r2026
    assert 'Bot-Provoking' in r2026 and 'Founder&#39;s Award' in r2026          # search text holds teams and awards
    assert 'data-venue=""' in re.search(r'<tr id="y2024"[^>]*>', main).group(0)  # never a canceled year's planned venue
    assert 'data-sort-table' in main and 'data-stack' in main and 'data-live-filter="#cg-years"' in main
    # most wins, worked out from the data
    leaders = text(re.search(r'<ol class="calgames-leader-list".*?</ol>', main, re.S).group(0))
    assert leaders.startswith('971 Spartan Robotics 6 wins 2008, 2010, 2011, 2012, 2014, 2019')
    assert '254 The Cheesy Poofs 4 wins' in leaders and '846 The Funky Monkeys 3 wins' in leaders


def test_every_cell_is_labelled_for_phones_and_empty_cells_say_nothing(client):
    main = main_of(client.get('/calgames/archive').get_data(as_text=True))
    table = re.search(r'<table.*?</table>', main, re.S).group(0)
    assert all('data-label=' in td for td in re.findall(r'<td\b[^>]*>', table))
    # 2020 has nothing on record but its note: ONE cell beside the year (no row of empty columns, no dashes)
    row = row_of(main, 2020)
    assert row.count('<td') == 1 and 'colspan="7"' in row
    assert text(cell(row, 'Canceled')).replace(' .', '.') == 'Canceled due to COVID-19, like the rest of the 2020 FIRST season.'


# ------------------------------------------------------------------ older databases
def _write_archive(app, rows, staff: bool) -> None:
    from app import content_store, db
    with app.app_context():
        db.run('UPDATE content_blocks SET value = ?, updated_by = ? WHERE key = ?',
               [json.dumps(rows, ensure_ascii=False), admin_id(app) if staff else None, KEY])
        db.run("DELETE FROM wrrf_meta WHERE key = 'once:calgames-archive-dataset-2026-11-11'")
        content_store.invalidate()


def _stored(app):
    from app import db
    with app.app_context():
        row = db.get('SELECT value, updated_by FROM content_blocks WHERE key = ?', [KEY])
    return json.loads(row['value']), row['updated_by']


@pytest.mark.parametrize('staff', [False, True])
def test_old_starting_rows_upgrade_to_the_dataset(make_app, data_dir, staff):
    """Untouched old rows (updated_by NULL), and old rows a staff save left unchanged, become the new default."""
    from app.data.history import OLD_ARCHIVE_ROWS, archive_rows
    app = make_app()
    _write_archive(app, OLD_ARCHIVE_ROWS, staff)
    app2 = make_app(seed=False, data=data_dir)           # boot runs the migrations
    rows, by = _stored(app2)
    assert rows == archive_rows() and by is None
    c = app2.test_client()
    body = c.get('/calgames/archive').get_data(as_text=True)
    check_archive(body)
    check_clean(body)
    check_recap(c.get('/calgames/2026').get_data(as_text=True), 2026)
    check_recap(c.get('/calgames/2025').get_data(as_text=True), 2025)


def test_staff_edited_rows_keep_every_edit_and_gain_the_new_fields(make_app, data_dir):
    from app.data.history import OLD_ARCHIVE_ROWS, archive_rows
    old = [dict(r) for r in OLD_ARCHIVE_ROWS]
    for r in old:
        if r['year'] == '2023':
            r['notes'] = 'Zyx staff note kept.'
        if r['year'] == '2022':
            r['venue'] = 'Pittsburg High School gym'
    old.insert(0, {'year': '2027', 'status': '', 'dates': 'October 15 to 17, 2027', 'venue': 'Woodside High School',
                   'notes': '', 'page': ''})
    old = [r for r in old if r['year'] != '2010']                    # a year staff removed
    app = make_app()
    _write_archive(app, old, staff=True)
    app2 = make_app(seed=False, data=data_dir)
    rows, by = _stored(app2)
    assert by is not None, 'still marked as edited by staff'
    got = {r['year']: r for r in rows}
    new = {r['year']: r for r in archive_rows()}
    assert [r['year'] for r in rows] == ['2027'] + [y for y in new if y != '2010']   # staff order kept, 2010 not re-added
    assert got['2027'] == old[0]                                                      # a year the dataset lacks: untouched
    assert got['2023']['notes'] == 'Zyx staff note kept.' and got['2023']['game'] == 'Charged Up'
    assert got['2023']['winners'] == new['2023']['winners'] and got['2023']['awards'] == new['2023']['awards']
    assert got['2022']['venue'] == 'Pittsburg High School gym' and got['2022']['city'] == 'Pittsburg'
    assert got['2026']['venue'] == 'Woodside High School'                             # old default value upgraded
    assert got['2024']['status'] == 'canceled' and got['2024']['dates'] == 'October 11 to 13, 2024'
    assert got['2020']['notes'] == new['2020']['notes']
    for y in new:
        if y not in ('2010', '2022', '2023'):
            assert got[y] == new[y], y
    body = app2.test_client().get('/calgames/archive').get_data(as_text=True)
    check_archive(body, skip={2010: 'all', 2023: {'notes'}, 2022: {'venue'}})
    check_clean(body)
    main = main_of(body)
    assert 'Zyx staff note kept.' in main and 'Pittsburg High School gym' in main and 'id="y2027"' in main
    assert 'id="y2010"' not in main
    # the migration runs once: a later staff edit is never fought
    app3 = make_app(seed=False, data=data_dir)
    assert _stored(app3)[0] == rows


def test_merge_is_tolerant_of_odd_rows():
    from app.data.history import archive_rows
    from importlib import import_module
    merge = import_module('app.migrations.120_calgames_archive').merge
    new = archive_rows()
    out = merge(['junk', {'year': ' 2025 ', 'status': 'held', 'extra': 'kept'}, {'year': 'x'}], new)
    assert len(out) == 2 and out[0]['game'] == 'Reefscape' and out[0]['extra'] == 'kept' and out[1] == {'year': 'x'}


@pytest.mark.parametrize('mode', ['migrated', 'premigration'])
def test_node_era_databases_get_the_archive(old_db, make_app, mode):
    app = make_app(seed=False, data=old_db(mode))
    c = app.test_client()
    body = c.get('/calgames/archive').get_data(as_text=True)
    check_archive(body)
    check_clean(body)
    check_recap(c.get('/calgames/2025').get_data(as_text=True), 2025)


def test_loader_reads_rows_saved_before_the_new_fields(app):
    """A list saved with only the old six fields still renders (missing fields read as empty)."""
    from page_support import set_list
    set_list(app, KEY, [{'year': '2024', 'status': 'cancelled', 'dates': 'Planned for October 11 to 13, 2024',
                         'venue': 'Pittsburg High School (planned)', 'notes': 'Old note.', 'page': ''},
                        {'year': '2023', 'status': 'held', 'dates': 'October 6 to 8, 2023',
                         'venue': 'Woodside High School, Woodside', 'notes': '', 'page': ''}])
    main = main_of(app.test_client().get('/calgames/archive').get_data(as_text=True))
    r24 = row_of(main, 2024)
    assert text(cell(r24, 'Canceled')).replace(' .', '.') == 'Canceled. Old note. Planned for October 11 to 13, 2024.' and r24.count('<td') == 1
    assert 'Pittsburg High School (planned)' not in main
    assert text(cell(row_of(main, 2023), 'Location')) == 'Woodside High School, Woodside'
    assert '<details' not in row_of(main, 2023)        # nothing to open: no results, no notes, no links


# ------------------------------------------------------------------ staff save path
def _list_form(rows: list[dict]) -> dict:
    from app.data.history import ARCHIVE_FIELDS
    data = {f'l.{KEY}.present': '1', **{f'l.{KEY}._row.{i}': '1' for i in range(len(rows))}}
    for f in ARCHIVE_FIELDS:
        data[f'l.{KEY}.{f}'] = [r.get(f, '') for r in rows]
    return data


def test_staff_edit_a_year_add_a_year_and_keep_sources_private(app):
    from app.content_store import get_lists
    ac = admin_client(app)
    editor = ac.get(STAFF_ARCHIVE).get_data(as_text=True)
    for label in ('Winning alliance', 'Team awards', 'Sources (staff only)', 'Open questions (staff only)',
                  'The Blue Alliance event link', 'FRC Events link', 'One team per line: number | name | role'):
        assert _html.escape(label, quote=False) in editor or label in editor, label
    with app.test_request_context('/'):
        rows = [dict(r) for r in get_lists()[KEY]]
    for r in rows:
        if r['year'] == '2025':
            r['winners'] = '1072 | Harker Robotics | captain\n841 | The BioMechs | first pick\n2643 | Zyx Edited | second pick'
            r['awards'] += '\nZyxlong Award | 9999 | Zyx Team'
            r['sources'] = 'venue | https://example.test/private-source'
            r['staff_notes'] = 'Zyxprivate question'
    rows.insert(0, {'year': '2027', 'status': 'held', 'dates': 'October 15 to 17, 2027', 'venue': 'Lynbrook High School',
                    'city': 'San Jose', 'state': 'CA', 'game': 'REBUILT', 'teams': '40',
                    'winners': '254 | The Cheesy Poofs\n971', 'finalists': '846 | The Funky Monkeys',
                    'awards': 'Imagery Award | 253 | Boba Bots', 'tba_key': '2027cacg'})
    r = post(ac, '/staff/content', {'_action': 'save', **_list_form(rows)}, page='/staff/content?group=calgames')
    assert r.status_code == 302
    c = app.test_client()
    main = main_of(c.get('/calgames/archive').get_data(as_text=True))
    r27 = row_of(main, 2027)
    assert text(cell(r27, 'Game')) == 'Rebuilt' and nums(cell(r27, 'Winners')) == ['254', '971']
    assert 'href="https://www.thebluealliance.com/event/2027cacg"' in r27       # link built from the event key
    assert 'Imagery Award 253 Boba Bots' in text(r27)
    assert 'data-count-to="18"' in main
    r25 = row_of(main, 2025)
    assert '2643 Zyx Edited' in text(r25) and 'Zyxlong Award 9999 Zyx Team' in text(r25)
    recap = main_of(c.get('/calgames/2025').get_data(as_text=True))
    assert '2643 Zyx Edited' in text(recap) and 'Zyxlong Award' in recap
    for page in ('/calgames/archive', '/calgames/2025', '/search?q=zyxprivate'):
        body = c.get(page).get_data(as_text=True)
        assert 'private-source' not in body and 'Zyxprivate' not in body, page
    assert 'Zyxprivate question' in ac.get(STAFF_ARCHIVE).get_data(as_text=True)


def test_staff_text_is_cleaned_on_save(app):
    """The list editor's rules apply to the archive: links are checked, dashes in text become words."""
    from app.content_store import get_lists
    ac = admin_client(app)
    with app.test_request_context('/'):
        rows = [dict(r) for r in get_lists()[KEY]]
    rows[0]['notes'] = 'Alliance 1 won \u2013 two games to none.'
    r = post(ac, '/staff/content', {'_action': 'save', **_list_form(rows)}, page='/staff/content?group=calgames')
    assert r.status_code == 302
    main = main_of(app.test_client().get('/calgames/archive').get_data(as_text=True))
    assert '\u2013' not in main
    rows[0]['tba_url'] = 'javascript:alert(1)'
    r = post(ac, '/staff/content', {'_action': 'save', **_list_form(rows)}, page='/staff/content?group=calgames')
    assert 'javascript:' not in main_of(app.test_client().get('/calgames/archive').get_data(as_text=True))


def test_site_search_finds_teams_and_awards_year_by_year(client):
    body = client.get('/search?q=spartan+robotics').get_data(as_text=True)
    results = re.findall(r'<li class="result-item.*?</li>', body, re.S)
    found = [text(r) for r in results]
    assert any('CalGames 2019' in r and '971 Spartan Robotics' in r for r in found), found[:3]
    assert 'href="/calgames/archive#y2019"' in body
    assert not any(' | ' in r for r in found), 'search snippets never show the raw list lines'
    body = client.get('/search?q=mecha+lions').get_data(as_text=True)
    assert 'href="/calgames/2026"' in body                      # a year with a recap page leads to it
    # staff-only sources and open questions are never searchable
    for q in ('archived-games', 'owner+decision+7'):
        body = client.get(f'/search?q={q}').get_data(as_text=True)
        assert not re.findall(r'<li class="result-item.*?</li>', body, re.S), q


# ------------------------------------------------------------------ visual pass 2026-11-12: one spelling per award
def test_award_names_have_one_spelling_across_the_years_and_the_dataset_keeps_its_sources(client):
    """FV-CG-15: the sources print the Judges' Award three ways and the Founder's Award two ways. The dataset file
    keeps every name as printed; the starting rows (and so the archive and the recaps) show one spelling."""
    from app.data.history import AWARD_NAMES, archive_rows, award_name
    printed = {a['award'] for y in dataset() for a in y['awards']}
    assert {'Judges Award', "Judge's Award", "Judges' Award", 'Founders Award', "Founder's Award"} <= printed
    assert award_name('Judges Award') == award_name("Judge's Award") == "Judges' Award"
    assert award_name('Founders Award') == "Founder's Award" and award_name('Imagery Award') == 'Imagery Award'
    shown = {line.split(' | ')[0] for r in archive_rows() for line in r['awards'].splitlines() if line}
    assert not shown & set(AWARD_NAMES), shown & set(AWARD_NAMES)
    main = _html.unescape(client.get('/calgames/archive').get_data(as_text=True))
    for variant in AWARD_NAMES:
        assert f'<dt>{variant}</dt>' not in main, variant
    assert main.count("<dt>Judges' Award</dt>") == 8 and main.count("<dt>Founder's Award</dt>") == 5


def test_a_list_saved_unchanged_before_the_copy_fixes_follows_the_new_rows():
    """The rows as first published are a SUPERSEDED value, so a database whose archive list a staff member saved
    without changing anything still moves to the one-spelling, hyphenated rows (migration 000 upgrades it)."""
    from app import content
    from app.data.history import archive_rows
    first = json.dumps(archive_rows(first_published=True), ensure_ascii=False)
    assert first in content.SUPERSEDED[KEY] and first != content.stored_default(KEY)
    assert 'Judges Award | ' in first and "Judge's Award | " in first and 'Founders Award | ' in first
    assert 'Eight alliance double elimination' in first and 'Eight-alliance' not in first
    now = content.stored_default(KEY)
    assert 'Eight-alliance double elimination' in now and 'Eight alliance ' not in now
