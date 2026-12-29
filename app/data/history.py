"""Event history for the CalGames and Conference archives (ported from src/data/history.js).

Facts were checked against the event pages on the legacy WordPress wrrf.org (November 2026).
status: 'held' or 'cancelled' only where the legacy page confirms it. page: a full event page here.

CalGames: the STARTING data is the verified archive dataset in `calgames_archive.json` (19 years, 2008 to 2026,
every owner decision applied; see the CalGames section further down). Staff edit the archive as the list block
`calgames_archive_years` (Website content, CalGames): one row per year with its alliances, awards and links, so a
new year needs no code. Everything that reads CalGames history (archive page, year pages, overview, search,
/calgames/YYYY redirects) calls `calgames_history()`, which returns the staff list, cleaned and sorted newest first.
Staff-only fields (legacy WRRF page, sources, last checked, open questions) never leave the staff editor.

Conference: the same, with the list block `conference_archive_years` (Website content, Conference) and
`conference_history()` (archive page, search, /conference/YYYY redirects).
"""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import date
from functools import lru_cache
from pathlib import Path

from .conference_data import SESSIONS_2025_COUNT

CALGAMES_DATA = Path(__file__).with_name('calgames_archive.json')

CONFERENCE = [
    {'year': 2025, 'status': 'held', 'dates': 'September 7, 2025', 'venue': 'Notre Dame High School, San Jose',
     'page': '/conference/2025',
     'notes': f'Six session blocks with {SESSIONS_2025_COUNT} presentations and workshops, plus a Districts and AB 506 Q&A.'},
    {'year': 2024},
    {'year': 2023},
]

# Paths the legacy conference minisite used, so old links land in the right place.
LEGACY_CONFERENCE_PAGES = {
    'sessions': '/conference/2025#sessions',
    'attend': '/conference#attend',
    'volunteer': '/conference#volunteer',
    'partner': '/conference#partner',
    'about': '/conference#about',
}

FIELDS = ('status', 'dates', 'venue', 'notes', 'page')

for _e in CONFERENCE:  # every key present, so templates never print None
    for _k in FIELDS:
        _e.setdefault(_k, '')
del _e, _k

# The archive list blocks (app/content/calgames.py, app/content/conference.py) use these fields; every
# value is a string.
ARCHIVE_KEY = 'calgames_archive_years'
CONFERENCE_ARCHIVE_KEY = 'conference_archive_years'

# ------------------------------------------------------------------ CalGames archive: one list row per year
_TEAM_HINT = ('One team per line: number | name | role, captain first. Example: 3045 | Gear Gremlins | captain. Name '
              'and role are optional; a second robot is written 100B.')
ARCHIVE_SCHEMA = [
    {'name': 'year', 'label': 'Year', 'type': 'text', 'hint': 'Four digits. One row per CalGames.'},
    {'name': 'status', 'label': 'Status', 'type': 'text', 'hint': 'held or canceled'},
    {'name': 'reason', 'label': 'Why it was canceled', 'type': 'text',
     'hint': 'Canceled years only. A few words, for example COVID-19.'},
    {'name': 'dates', 'label': 'Dates', 'type': 'text',
     'hint': 'As visitors read them, for example October 16 to 18, 2026. A canceled year: its planned dates.'},
    {'name': 'start', 'label': 'First day', 'type': 'text', 'hint': 'YYYY-MM-DD, for sorting. Optional.'},
    {'name': 'end', 'label': 'Last day', 'type': 'text', 'hint': 'YYYY-MM-DD. Optional.'},
    {'name': 'venue', 'label': 'Venue', 'type': 'text',
     'hint': 'For example Woodside High School. A canceled year never shows its planned venue.'},
    {'name': 'address', 'label': 'Street address', 'type': 'text', 'hint': 'Optional. Leave empty when sources disagree.'},
    {'name': 'city', 'label': 'City', 'type': 'text'},
    {'name': 'state', 'label': 'State', 'type': 'text', 'hint': 'Two letters, for example CA.'},
    {'name': 'game', 'label': 'Game', 'type': 'text',
     'hint': 'The official game name from the FRC season history. The site shows it in title case.'},
    {'name': 'teams', 'label': 'Teams that competed', 'type': 'text', 'hint': 'Digits only.'},
    # the four result fields are searched year by year (calgames_history rows, search_parts), not as raw lines
    {'name': 'winners', 'label': 'Winning alliance', 'type': 'textarea', 'no_search': True, 'hint': _TEAM_HINT},
    {'name': 'finalists', 'label': 'Finalist alliance', 'type': 'textarea', 'no_search': True, 'hint': _TEAM_HINT},
    {'name': 'semifinalists', 'label': 'Semifinalists', 'type': 'textarea', 'no_search': True,
     'hint': 'Optional. One team per line: number | name | group | role. Example: 6962 | Antares | Alliance 4, '
             'third place.'},
    {'name': 'awards', 'label': 'Team awards', 'type': 'textarea', 'no_search': True,
     'hint': 'One award per line: award | team number | team name. Team awards only, never a person.'},
    {'name': 'format', 'label': 'Playoff format', 'type': 'text', 'hint': 'Optional. One short line.'},
    {'name': 'notes', 'label': 'Notes', 'type': 'textarea', 'hint': 'One or two short sentences shown with the year.'},
    {'name': 'page', 'label': 'Recap page on this site', 'type': 'url', 'hint': 'For example /calgames/2026. Optional.'},
    {'name': 'tba_url', 'label': 'The Blue Alliance event link', 'type': 'url'},
    {'name': 'tba_key', 'label': 'The Blue Alliance event key', 'type': 'text', 'hint': 'For example 2026cacg.'},
    {'name': 'frc_events_url', 'label': 'FRC Events link', 'type': 'url',
     'hint': 'Only when FRC Events lists this CalGames (checked by hand).'},
    {'name': 'wrrf_url', 'label': 'Old WRRF page (staff only)', 'type': 'url', 'staff_only': True,
     'hint': 'The legacy wrrf.org page for this year, kept as a record. Never shown on the site.'},
    {'name': 'sources', 'label': 'Sources (staff only)', 'type': 'textarea', 'staff_only': True,
     'hint': 'Where each fact came from, one field per line: field | links, separated by commas. Never shown on the site.'},
    {'name': 'checked_on', 'label': 'Last checked (staff only)', 'type': 'text', 'staff_only': True,
     'hint': 'YYYY-MM-DD'},
    {'name': 'staff_notes', 'label': 'Open questions (staff only)', 'type': 'textarea', 'staff_only': True,
     'hint': 'Conflicts between sources and questions for the owner. Never shown on the site.'},
]
ARCHIVE_FIELDS = tuple(f['name'] for f in ARCHIVE_SCHEMA)
STAFF_ONLY_FIELDS = tuple(f['name'] for f in ARCHIVE_SCHEMA if f.get('staff_only'))   # search skips them too

# The starting rows before the verified dataset (2026-11-11). A staff-saved list still equal to these moves to the new
# default (content SUPERSEDED), and migration 120 upgrades every field a staff member left at one of these values.
OLD_ARCHIVE_ROWS = [
    {'year': '2026', 'status': 'held', 'dates': 'October 16 to 18, 2026', 'venue': 'Woodside High School, Woodside',
     'notes': '', 'page': '/calgames/2026'},
    {'year': '2025', 'status': 'held', 'dates': 'October 3 to 5, 2025', 'venue': 'Woodside High School, Woodside',
     'notes': '', 'page': '/calgames/2025'},
    {'year': '2024', 'status': 'cancelled', 'dates': 'Planned for October 11 to 13, 2024',
     'venue': 'Pittsburg High School (planned)',
     'notes': 'Cancelled after the host venue withdrew in mid-August and no replacement could be secured. '
              '30 teams had registered.', 'page': ''},
    {'year': '2023', 'status': 'held', 'dates': 'October 6 to 8, 2023', 'venue': 'Woodside High School, Woodside',
     'notes': 'Hosted with Team 100, the Wildhats. 42 teams registered.', 'page': ''},
    {'year': '2022', 'status': '', 'dates': 'October 7 to 9, 2022', 'venue': 'Pittsburg High School, Pittsburg',
     'notes': 'Hosted with Team 5430, Pirate Robolution.', 'page': ''},
    {'year': '2021', 'status': '', 'dates': 'October 1 to 3, 2021', 'venue': 'Lynbrook High School, San Jose',
     'notes': '', 'page': ''},
    {'year': '2020', 'status': 'cancelled', 'dates': '', 'venue': '', 'notes': 'Cancelled because of the COVID-19 pandemic.',
     'page': ''},
    {'year': '2019', 'status': '', 'dates': 'October 4 to 6, 2019', 'venue': '', 'notes': '', 'page': ''},
] + [{'year': str(y), 'status': '', 'dates': '', 'venue': '', 'notes': '', 'page': ''} for y in range(2018, 2007, -1)]

# Game names in one display style (title case as in FIRST's season history; owner decision 2026-11-11). Keys are the
# name in capitals without a leading "FIRST".
GAME_STYLE = {
    'REBUILT': 'Rebuilt', 'REEFSCAPE': 'Reefscape', 'CRESCENDO': 'Crescendo', 'CHARGED UP': 'Charged Up',
    'RAPID REACT': 'Rapid React', 'INFINITE RECHARGE': 'Infinite Recharge',
    'DESTINATION: DEEP SPACE': 'Destination: Deep Space', 'POWER UP': 'Power Up', 'STEAMWORKS': 'Steamworks',
    'STRONGHOLD': 'Stronghold', 'RECYCLE RUSH': 'Recycle Rush', 'AERIAL ASSIST': 'Aerial Assist',
    'ULTIMATE ASCENT': 'Ultimate Ascent', 'REBOUND RUMBLE': 'Rebound Rumble', 'LOGO MOTION': 'Logo Motion',
    'LOGOMOTION': 'Logo Motion', 'BREAKAWAY': 'Breakaway', 'LUNACY': 'Lunacy', 'OVERDRIVE': 'FIRST Overdrive',
}
# Years with a recap page of their own on this site.
RECAP_PAGES = {2026: '/calgames/2026', 2025: '/calgames/2025'}


def game_name(value: str) -> str:
    """'REEFSCAPE' -> 'Reefscape', 'FIRST POWER UP' -> 'Power Up', 'FIRST Overdrive' stays. Unknown names typed in
    capitals become title case (FIRST stays in capitals); anything else is kept as typed."""
    raw = ' '.join(str(value or '').replace('®', '').replace('™', '').split())
    if not raw:
        return ''
    key = re.sub(r'^FIRST\s+', '', raw.upper()).strip()
    if key in GAME_STYLE:
        return GAME_STYLE[key]
    if raw.upper() == raw:
        return ' '.join(w if w == 'FIRST' else w.capitalize() for w in raw.split())
    return raw


def _clean(value) -> str:
    return '' if value is None else ' '.join(str(value).split())


def _alliance_lines(entries) -> str:
    """Dataset alliance members -> 'number | name | role' lines ('alliance member' is no role)."""
    lines = []
    for t in entries or []:
        role = _clean(t.get('role'))
        role = '' if role.lower() in ('alliance member', 'member') else role
        parts = [_clean(t.get('team')), _clean(t.get('name')), role]
        while parts and not parts[-1]:
            parts.pop()
        lines.append(' | '.join(parts))
    return '\n'.join(lines)


def _semi_group(role: str) -> tuple[str, str]:
    """'semifinalist, alliance 3 captain' -> ('Alliance 3', 'captain'); 'third place, alliance 4' ->
    ('Alliance 4, third place', ''); 'semifinalist, semifinal 1' -> ('Semifinal 1', '')."""
    r = re.sub(r'^semifinalists?,\s*', '', _clean(role), flags=re.I)
    m = re.match(r'(third|fourth) place,\s*alliance (\d+)$', r, re.I)
    if m:
        return f'Alliance {m.group(2)}, {m.group(1).lower()} place', ''
    m = re.match(r'(alliance|semifinal) (\d+)\s*(.*)$', r, re.I)
    if m:
        return f'{m.group(1).capitalize()} {m.group(2)}', m.group(3).strip()
    return (r[:1].upper() + r[1:]) if r else '', ''


def _semi_lines(entries) -> str:
    lines = []
    for t in entries or []:
        group, role = _semi_group(t.get('role') or '')
        parts = [_clean(t.get('team')), _clean(t.get('name')), group, role]
        while parts and not parts[-1]:
            parts.pop()
        lines.append(' | '.join(parts))
    return '\n'.join(lines)


def _iso_range(label: str) -> tuple[str, str]:
    """'October 11 to 13, 2024' -> ('2024-10-11', '2024-10-13'); ('', '') when the text is not a date range."""
    m = _RANGE.search(label or '')
    if not m:
        return '', ''
    m1, d1, m2, d2, yr = m.group(1).lower(), int(m.group(2)), (m.group(3) or m.group(1)).lower(), int(m.group(4)), int(m.group(5))
    if m1 not in _MONTHS or m2 not in _MONTHS:
        return '', ''
    try:
        return date(yr, _MONTHS[m1], d1).isoformat(), date(yr, _MONTHS[m2], d2).isoformat()
    except ValueError:
        return '', ''


# One spelling per award across the archive. The sources print the same two awards several ways from year to year
# (Judges Award, Judge's Award, Judges' Award; Founders Award, Founder's Award); side by side in one archive the
# punctuation variants read as typos, so the starting rows use the spelling FIRST gives each award. The dataset file
# keeps every name as its source printed it. Awards whose WORDS differ between years (Highest Rookie Seed and Highest
# Seeded Rookie, BAE Design Award and BAE Systems Design Award) stay as printed: that is the owner's call.
AWARD_NAMES = {'Judges Award': "Judges' Award", "Judge's Award": "Judges' Award", 'Founders Award': "Founder's Award"}


def award_name(name) -> str:
    """An award name as the site shows it: the dataset's name with the punctuation variants above made one."""
    n = _clean(name)
    return AWARD_NAMES.get(n, n)


def dataset_row(y: dict, first_published: bool = False) -> dict:
    """One verified dataset year as a list-block row (every value a string, schema order).
    first_published=True gives the row as it was first published, before the 2026-11-12 copy fixes (award names as
    each source printed them, "Eight alliance" without its hyphen): the content SUPERSEDED value, never shown."""
    name = _clean if first_published else award_name
    playoff_format = _clean(y.get('playoff_format'))
    if first_published:
        playoff_format = playoff_format.replace('Eight-alliance', 'Eight alliance')
    held = (y.get('status') or '') == 'held'
    dates = re.sub(r'^planned for\s+', '', _clean(y.get('dates_label')), flags=re.I)
    start, end = _clean(y.get('start')), _clean(y.get('end'))
    if not start and dates:
        start, end = _iso_range(dates)
    fields = {k: list(v or []) for k, v in (y.get('field_sources') or {}).items()}
    for a in y.get('awards') or []:      # award sources join the awards line
        if a.get('source') and a['source'] not in fields.setdefault('awards', []):
            fields['awards'].append(a['source'])
    sources = [f"{field} | {', '.join(links)}" for field, links in fields.items() if links]
    row = {
        'year': str(y['year']), 'status': 'held' if held else 'canceled' if str(y.get('status', '')).startswith('cancel') else '',
        'reason': _clean(y.get('cancelled_reason')), 'dates': dates, 'start': start, 'end': end,
        'venue': _clean(y.get('venue')), 'address': _clean(y.get('address')), 'city': _clean(y.get('city')),
        'state': _clean(y.get('state')), 'game': game_name(y.get('game') or ''),
        'teams': str(y['teams']) if y.get('teams') else '',
        'winners': _alliance_lines(y.get('winners')), 'finalists': _alliance_lines(y.get('finalists')),
        'semifinalists': _semi_lines(y.get('semifinalists')),
        'awards': '\n'.join(' | '.join(p for p in (name(a.get('award')), _clean(a.get('team')), _clean(a.get('name'))))
                            for a in y.get('awards') or []),
        'format': playoff_format if held else '', 'notes': _clean(y.get('notes')),
        'page': RECAP_PAGES.get(y['year'], ''), 'tba_url': _clean(y.get('tba_url')), 'tba_key': _clean(y.get('tba_event_key')),
        'frc_events_url': _clean(y.get('frc_events_url')), 'wrrf_url': _clean(y.get('wrrf_url')),
        'sources': '\n'.join(sources), 'checked_on': _clean(y.get('source_checked_on')),
        'staff_notes': '\n'.join(_clean(f) for f in y.get('review_flags') or []),
    }
    return {k: row[k] for k in ARCHIVE_FIELDS}


@lru_cache(maxsize=1)
def calgames_dataset() -> tuple:
    """The verified dataset (app/data/calgames_archive.json), newest first; () if the file cannot be read."""
    try:
        data = json.loads(CALGAMES_DATA.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return ()
    return tuple(sorted((y for y in data if isinstance(y, dict) and y.get('year')), key=lambda y: -int(y['year'])))


def archive_rows(first_published: bool = False) -> list[dict]:
    """The CalGames archive as list-block rows (the block's default value). first_published=True: the rows as first
    published (see dataset_row), kept only so a list saved unchanged follows the current default."""
    return [dataset_row(y, first_published) for y in calgames_dataset()]


def _rows(history: list[dict]) -> list[dict]:
    return [{'year': str(e['year']), 'status': e['status'], 'dates': e['dates'], 'venue': e['venue'],
             'notes': e['notes'], 'page': e['page']} for e in history]


def conference_archive_rows() -> list[dict]:
    """CONFERENCE as list-block rows (the block's default value)."""
    return _rows(CONFERENCE)


def _status(value: str) -> str:
    v = (value or '').strip().lower()
    if v.startswith('cancel'):
        return 'cancelled'
    if v in ('held', 'yes', 'done', 'complete', 'completed'):
        return 'held'
    return ''


def normalise(rows) -> list[dict]:
    """Clean staff rows: a 4-digit year is required, one row per year (the first wins), newest first."""
    out: dict[int, dict] = {}
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        m = re.search(r'\b(19|20)\d\d\b', str(row.get('year') or ''))
        if not m:
            continue
        year = int(m.group(0))
        if year in out:
            continue
        out[year] = {'year': year, 'status': _status(str(row.get('status') or '')),
                     **{k: str(row.get(k) or '').strip() for k in ('dates', 'venue', 'notes', 'page')}}
        out[year]['kind'] = row_kind(out[year])
    return [out[y] for y in sorted(out, reverse=True)]


def row_kind(e: dict) -> str:
    """'cancelled'; 'held' (any detail or a recap page); 'tbc' (a year on record with nothing known yet)."""
    if e.get('status') == 'cancelled':
        return 'cancelled'
    return 'held' if any(e.get(k) for k in ('dates', 'venue', 'notes', 'page', 'game', 'teams', 'winners',
                                             'finalists', 'awards', 'tba_url')) else 'tbc'


# ------------------------------------------------------------------ CalGames rows as pages read them
_ISO = re.compile(r'^\d{4}-\d{2}-\d{2}$')
_TEAM_NO = re.compile(r'^\d{1,5}[A-Za-z]?$')
_ROLE_WORDS = ('captain', 'first pick', 'second pick', 'third pick', 'fourth pick', 'backup', 'substitute')


def _split(line: str) -> list[str]:
    return [p.strip() for p in line.split('|')]


def parse_teams(text: str, semis: bool = False) -> list[dict]:
    """'number | name | role' lines (semifinalists: 'number | name | group | role') -> dicts with team, name, role
    (and group). Blank lines are dropped; a line without a pipe is read as 'number name'."""
    out = []
    for line in str(text or '').splitlines():
        if not line.strip():
            continue
        parts = _split(line)
        if len(parts) == 1:
            m = re.match(r'^(\S+)\s+(.*)$', parts[0])
            parts = [m.group(1), m.group(2)] if m and _TEAM_NO.match(m.group(1)) else parts
        parts += [''] * 4
        team = parts[0].upper() if _TEAM_NO.match(parts[0]) else parts[0]
        entry = {'team': team, 'name': parts[1], 'role': parts[3] if semis else parts[2]}
        if semis:
            entry['group'] = parts[2]
        out.append(entry)
    return out


def team_base(team: str) -> str:
    """'100B' -> '100' (a team's second robot counts for the team); other text is returned as is."""
    m = re.match(r'^(\d+)[A-Za-z]$', team or '')
    return m.group(1) if m else (team or '')


def parse_awards(text: str) -> list[dict]:
    """'award | team number | team name' lines -> dicts. `label` is what visitors read after the award: the team
    number and name, or only the name when it already says 'Team <number>' (a Director's Award to a school and a
    team names both)."""
    out = []
    for line in str(text or '').splitlines():
        if not line.strip():
            continue
        parts = _split(line) + ['', '']
        award, team, name = parts[0], parts[1], parts[2]
        if not award:
            continue
        if team and name and re.search(r'\bTeam\s+' + re.escape(team) + r'\b', name):
            label = name
        else:
            label = ' '.join(p for p in (team, name) if p)
        out.append({'award': award, 'team': team, 'name': name, 'label': label})
    return out


def _semi_groups(entries: list[dict]) -> list[dict]:
    groups: list[dict] = []
    for t in entries:
        g = t.get('group') or ''
        if groups and groups[-1]['group'] == g:
            groups[-1]['teams'].append(t)
        else:
            groups.append({'group': g, 'teams': [t]})
    return groups


def slug(value: str) -> str:
    return re.sub(r'[^a-z0-9]+', '-', (value or '').lower()).strip('-')


def normalise_calgames(rows) -> list[dict]:
    """Clean CalGames rows for the pages: one per four-digit year (the first wins), newest first. Tolerant of rows
    saved before a field existed (a missing field reads as empty), of 'cancelled' or 'canceled', and of the older
    'Planned for ...' dates text. Staff-only fields are left out, so templates and search never see them."""
    out: dict[int, dict] = {}
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        m = re.search(r'\b(19|20)\d\d\b', str(row.get('year') or ''))
        if not m:
            continue
        year = int(m.group(0))
        if year in out:
            continue
        v = {k: ' '.join(str(row.get(k) or '').split()) for k in ARCHIVE_FIELDS
             if k not in STAFF_ONLY_FIELDS and k not in ('winners', 'finalists', 'semifinalists', 'awards')}
        e: dict = {**v, 'year': year, 'status': _status(v['status'])}
        cancelled = e['status'] == 'cancelled'
        if cancelled:
            e['dates'] = re.sub(r'^planned( for)?:?\s+', '', e['dates'], flags=re.I)
        for k in ('start', 'end'):
            if not _ISO.match(e[k]):
                e[k] = ''
        if not e['start'] and e['dates']:
            e['start'], e['end'] = _iso_range(e['dates'])
        e['game'] = game_name(e['game'])
        e['teams'] = e['teams'] if e['teams'].isdigit() else ''
        e['winners'] = parse_teams(row.get('winners'))
        e['finalists'] = parse_teams(row.get('finalists'))
        e['semifinalists'] = parse_teams(row.get('semifinalists'), semis=True)
        e['semi_groups'] = _semi_groups(e['semifinalists'])
        e['awards'] = parse_awards(row.get('awards'))
        if not e['tba_url'] and re.fullmatch(r'\d{4}[a-z0-9]+', e['tba_key']):
            e['tba_url'] = f"https://www.thebluealliance.com/event/{e['tba_key']}"
        # what visitors read where a place is shown: never a canceled year's planned venue as a fact
        e['location'] = '' if cancelled else e['venue']
        place = ', '.join(p for p in (e['city'], e['state'])
                          if p and not re.search(r',\s*' + re.escape(p) + r'\b', e['venue']))
        e['place'] = '' if cancelled else place
        e['decade'] = f'{year // 10 * 10}s'
        e['venue_key'] = '' if cancelled else slug(e['venue'])
        e['kind'] = row_kind(e)
        e['has_results'] = bool(e['winners'] or e['finalists'] or e['semifinalists'] or e['awards'])
        # what site search reads for this year besides dates, venue and notes: readable lines, never the raw pipes
        e['search_parts'] = tuple(p for p in (
            e['game'], e['place'],
            *(', '.join(' '.join(x for x in (t['team'], t['name']) if x) for t in e[g]) for g in ('winners', 'finalists', 'semifinalists')),
            *(f"{a['award']}: {a['label']}" if a['label'] else a['award'] for a in e['awards'])) if p)
        out[year] = e
    return [out[y] for y in sorted(out, reverse=True)]


def table_rows(history: list[dict], min_run: int = 2) -> list[dict]:
    """Rows for the archive table, newest first. A run of `min_run` or more consecutive years that have no
    details becomes ONE row {'group': True, 'years': [newest, ..., oldest], 'first', 'last'} so the table does not
    list the same 'details to come' line eleven times. Every other year stays its own row {'group': False, 'row': e}.
    Staff keep one list row per year: add details to a year and it leaves the run on its own."""
    out: list[dict] = []
    run: list[dict] = []

    def flush() -> None:
        if len(run) >= min_run:
            ys = [e['year'] for e in run]
            out.append({'group': True, 'years': ys, 'first': min(ys), 'last': max(ys), 'row': run[0]})
        else:
            out.extend({'group': False, 'row': e} for e in run)
        run.clear()

    for e in history:
        if row_kind(e) == 'tbc':
            run.append(e)
        else:
            flush()
            out.append({'group': False, 'row': e})
    flush()
    return out


def gap_ranges(history: list[dict]) -> list[tuple[int, int]]:
    """(first, last) of every run of consecutive years without details, oldest run first."""
    runs: list[tuple[int, int]] = []
    for e in sorted(history, key=lambda x: x['year']):
        if row_kind(e) != 'tbc':
            continue
        if runs and e['year'] - runs[-1][1] == 1:
            runs[-1] = (runs[-1][0], e['year'])
        else:
            runs.append((e['year'], e['year']))
    return runs


_MONTHS = {m: i for i, m in enumerate(
    ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november',
     'december'], start=1)}
_RANGE = re.compile(r'([A-Za-z]+)\s+(\d{1,2})(?:,\s*\d{4})?\s+to\s+(?:([A-Za-z]+)\s+)?(\d{1,2}),\s*(\d{4})')


def event_days(e: dict) -> int | None:
    """Length in days of a held year, read from its dates text ("October 16 to 18, 2026"); None when the text is not
    a confirmed range (cancelled, planned, a single day, free text)."""
    if not e or e.get('status') == 'cancelled':
        return None
    m = _RANGE.search(e.get('dates') or '')
    if not m or (e.get('dates') or '').lower().startswith('planned'):
        return None
    m1, d1, m2, d2, yr = m.group(1).lower(), int(m.group(2)), (m.group(3) or m.group(1)).lower(), int(m.group(4)), int(m.group(5))
    if m1 not in _MONTHS or m2 not in _MONTHS:
        return None
    try:
        span = (date(yr, _MONTHS[m2], d2) - date(yr, _MONTHS[m1], d1)).days + 1
    except ValueError:
        return None
    return span if 1 < span <= 7 else None


def recap_figures(history: list[dict], year: int) -> dict:
    """Figures a year recap can show without any typing: days (from the dates text) and how many CalGames were held
    up to and including this year (every archive year not cancelled, the same rule as the archive's Events held)."""
    e = find(history, year)
    return {'days': event_days(e) if e else None,
            'edition': sum(1 for x in history if x['year'] <= year and x['status'] != 'cancelled') if e else None}


def _staff_history(key: str, fallback: list[dict], clean=None) -> list[dict]:
    try:
        from ..content_store import get_lists
        rows = get_lists().get(key)
    except Exception:
        rows = None
    return (clean or normalise)(fallback if rows is None else rows)


def calgames_history() -> list[dict]:
    """The CalGames archive as staff keep it (newest first). Outside an app context: the starting data."""
    return _staff_history(ARCHIVE_KEY, archive_rows(), normalise_calgames)


def winner_counts(history: list[dict]) -> list[dict]:
    """Teams by the number of years they were on the winning alliance, most first (ties by team number). A second
    robot (100B) counts for its team, once per year. Each entry: team, name (the latest name on record), wins, years."""
    wins: Counter = Counter()
    years: dict[str, list[int]] = {}
    names: dict[str, str] = {}
    for e in sorted(history, key=lambda x: x['year']):       # oldest first, so the latest name wins
        for group in ('winners', 'finalists', 'semifinalists'):
            for t in e.get(group) or []:
                base = team_base(t['team'])
                if t.get('name') and t['team'] == base:
                    names[base] = t['name']
        if e.get('status') == 'cancelled':
            continue
        for base in dict.fromkeys(team_base(t['team']) for t in e.get('winners') or [] if t.get('team')):
            wins[base] += 1
            years.setdefault(base, []).append(e['year'])
    ranked = sorted(wins.items(), key=lambda kv: (-kv[1], int(kv[0]) if kv[0].isdigit() else 10 ** 6, kv[0]))
    return [{'team': t, 'name': names.get(t, ''), 'wins': n, 'years': years[t]} for t, n in ranked]


def top_winners(history: list[dict], places: int = 4) -> list[dict]:
    """The leaders of winner_counts(): the top `places` teams plus anyone tied with the last of them; only teams with
    more than one win (a single win is not a record worth a list)."""
    ranked = [w for w in winner_counts(history) if w['wins'] > 1]
    if len(ranked) <= places:
        return ranked
    cut = ranked[places - 1]['wins']
    return [w for w in ranked if w['wins'] >= cut]


def archive_stats(history: list[dict]) -> dict:
    """The archive's figures, all worked out from the rows: summary() plus the number of host venues (years held)."""
    s = summary(history)
    s['venues'] = len({e['venue'].lower() for e in history if e.get('status') != 'cancelled' and e.get('venue')})
    s['held_years'] = sorted(e['year'] for e in history if e.get('status') != 'cancelled')
    return s


def venue_options(history: list[dict]) -> list[dict]:
    """Venues of the years held, most years first: key (data-venue value), label, count."""
    count: Counter = Counter()
    label: dict[str, str] = {}
    for e in history:
        if e.get('venue_key'):
            count[e['venue_key']] += 1
            label.setdefault(e['venue_key'], e['venue'])
    return [{'key': k, 'label': label[k], 'count': n} for k, n in sorted(count.items(), key=lambda kv: (-kv[1], label[kv[0]]))]


def decades(history: list[dict]) -> list[str]:
    return sorted({e['decade'] for e in history if e.get('decade')})


def conference_history() -> list[dict]:
    """The Conference archive as staff keep it (newest first). Outside an app context: the starting data."""
    return _staff_history(CONFERENCE_ARCHIVE_KEY, conference_archive_rows())


def summary(history: list[dict]) -> dict:
    """Figures for the stat tiles: first year, events held (every year on record that was not cancelled),
    cancelled years, and the latest year held."""
    years = [e['year'] for e in history]
    cancelled = sorted(e['year'] for e in history if e['status'] == 'cancelled')
    held = [e['year'] for e in history if e['status'] != 'cancelled']
    return {'first': min(years) if years else None, 'latest': max(held) if held else None,
            'held': len(held), 'cancelled': len(cancelled), 'cancelled_years': cancelled, 'total': len(years)}


def team_counts(history: list[dict] | None = None) -> dict:
    """Team numbers worked out from the archive rows (the one source for every "how many teams" statement on the
    site): `typical` is the median of the years held, `low` and `high` the smallest and largest field, `first` the
    first year with a count. Empty values when no row has a count. Defaults to the starting data."""
    rows = CALGAMES if history is None else history
    counts = sorted((int(e['teams']), e['year']) for e in rows if e.get('status') != 'cancelled' and str(e.get('teams') or '').isdigit())
    if not counts:
        return {'typical': '', 'low': '', 'high': '', 'first': ''}
    nums = [n for n, _ in counts]
    mid = len(nums) // 2
    typical = nums[mid] if len(nums) % 2 else round((nums[mid - 1] + nums[mid]) / 2)
    return {'typical': typical, 'low': nums[0], 'high': nums[-1], 'first': min(y for _, y in counts)}


def find(history: list[dict], year: int) -> dict | None:
    return next((e for e in history if e['year'] == year), None)


# The starting CalGames years as the pages read them (year, status, dates, venue, notes, page and the rest).
CALGAMES = normalise_calgames(archive_rows())
