"""WRRF does not log volunteer hours, and the Friday load-in row says pits and field setup (owner, 2026-11-13).

Owner: "Friday load-in can just say pits and field setup. WRRF does not log hours, but the Volunteer Coordinator does
know the day(s) and role(s) a volunteer works". This refines the same day's earlier decision (the load-in and load-out
days, "Hours can be submitted for employer volunteer grant programs", and reference letter requests to the Board of
Directors or the Volunteer Coordinator), which tests/test_schedule_single_source.py pins.

What this file pins:
* the Friday row, word for word, and that the longer list ("Pit gym setup, field gym setup, AV, and volunteers") is gone;
* the hours answer: WRRF does not log hours, the Volunteer Coordinator knows the day or days and the role or roles each
  volunteer works, and hours can be submitted for employer volunteer grant programs, typed once;
* that no default, staff hint, template, email text, rendered page, staff preview, printable sheet, or search entry
  says or implies that WRRF logs, tracks, records, verifies, or certifies volunteer hours, shifts, or training;
* that a database still holding the retired defaults follows the new ones, and that staff wording is kept.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from conftest import do_login
from page_support import main_html, visible_text

ROOT = Path(__file__).resolve().parent.parent
FRIDAY = 'Pits and field setup. Teams load in and set up in the afternoon and evening.'
HOURS_Q = 'Does WRRF log my hours?'
COORDINATOR = 'the Volunteer Coordinator knows the day or days and the role or roles each volunteer works'
GRANTS = 'Hours can be submitted for employer volunteer grant programs.'
RETIRED = {     # key -> words only the retired default holds
    'volunteer_loadin': 'Pit gym setup, field gym setup, AV, and volunteers.',
    'volunteer_path_text': 'We log your shifts, training, and hours.',
    'faq_items': 'Adult volunteer roles are for ages 18 and over. Hours can be submitted',
    'sponsor_ways': 'plus volunteer-grant hours',
    'privacy_sections': 'Volunteer rosters and shift records',
}

# Wording that says or implies WRRF keeps a log of what volunteers did. "WRRF does not log hours" is the owner's own
# sentence and matches none of these.
_WHAT = r'(?:shifts?|hours|attendance|training)'
CLAIMS = [re.compile(p, re.I) for p in (
    r'\b(?:we|wrrf)\s+(?:log|track|record|verif(?:y|ies)|certif(?:y|ies)|tall(?:y|ies)|count)s?\s+'
    r"(?:(?:your|their|our|all|every|each|volunteer|volunteers'|volunteer's)\s+)*" + _WHAT + r'\b',
    r'\b(?:logged|tracked|recorded|verified|certified)\s+' + _WHAT + r'\b',
    r'\b' + _WHAT + r'\s+(?:(?:is|are|get|gets)\s+)?(?:logged|tracked|recorded|verified|certified)\b',
    r'\b(?:shift|hours?|attendance|training)\s+(?:records?|logs?|tracking|sheets?)\b',
    r'\bvolunteer[- ]grant hours\b',
    r'\bprovide (?:volunteer |service )?hours\b',
    r'\b(?:time ?sheets?|sign-in sheets?|service hours|hours? (?:certificate|verification|letter)s?)\b',
    r'\bwe write it from\b',
)]
OLD_FRIDAY = ('Pit gym setup', 'pit gym', 'field gym', 'AV, and volunteers')


def claims(text: str) -> list[str]:
    text = ' '.join(str(text).split())
    return [m.group(0) for rx in CLAIMS for m in rx.finditer(text)]


def _answer(question):
    from app import content
    return next(r for r in content.LISTS['faq_items'] if r['question'] == question)


def _set(app, key, value):
    from app import cms_store
    with app.app_context():
        cms_store.save_block(key, value, None)


def _get(client, path):
    r = client.get(path)
    assert r.status_code == 200, (path, r.status_code)
    return r.get_data(as_text=True)


# ------------------------------------------------------------------------------------------- the checker itself
def test_the_claim_patterns_catch_the_retired_wording_and_pass_the_owners():
    for bad in ('We log your shifts, training, and hours.', 'Ask for a reference letter, and we write it from your '
                'logged shifts.', 'Volunteer rosters and shift records', 'Release time for your team, plus '
                'volunteer-grant hours.', 'we can provide hours for employer volunteer grant programs',
                'WRRF tracks volunteer hours.', 'Your hours are logged at check-in.', 'WRRF certifies your training.',
                'Fill in a timesheet.', 'We verify hours for schools.'):
        assert claims(bad), bad
    for good in ('WRRF does not log hours, but ' + COORDINATOR + '.', GRANTS, FRIDAY,
                 'Release time. Hours can be submitted for volunteer grants.',
                 'Volunteer rosters (the days and roles each volunteer works)', 'Complete the training for your role.',
                 'Team shifts are required', 'Staff who sign in get the same cookie for up to 12 hours.',
                 'Event registration records', 'kept in server logs', 'Certified volunteers fill the event schedule.',
                 'WRRF does not log volunteer hours, so do not say it does.'):
        assert not claims(good), (good, claims(good))


# ------------------------------------------------------------------------------------------- Friday
def test_the_friday_row_says_pits_and_field_setup():
    from app import content
    rows = content.LISTS['volunteer_loadin']
    assert [r['day'] for r in rows] == ['Thursday Night', 'Friday, All Day', 'Sunday Night']
    thursday, friday, sunday = (r['text'] for r in rows)
    assert friday == FRIDAY and friday.lower().startswith('pits and field setup.')
    for old in OLD_FRIDAY + ('AV',):
        assert old not in friday, old
    assert thursday == 'Unload the PODS and set up floors with tarps or mats.'      # the other rows did not change
    assert sunday == 'Pack up and load out.'
    assert not re.search(r'\d|a\.m\.|p\.m\.', friday)                                # no times the owner did not give


def test_no_default_or_template_keeps_the_old_friday_list():
    from app import content
    texts = list(content.DEFAULTS.items())
    texts += [(f'{k}[{i}]', ' '.join(map(str, row.values()))) for k, rows in content.LISTS.items()
              for i, row in enumerate(rows)]
    texts += [(f'{b["key"]} hint', b.get('hint') or '') for b in content.CONTENT_BLOCKS]
    texts += [(p.name, p.read_text(encoding='utf-8')) for p in sorted((ROOT / 'app' / 'templates').rglob('*.html'))]
    for where, text in texts:
        for old in OLD_FRIDAY:
            assert old not in text, (where, old)
    said = [w for w, t in texts if 'pits and field setup' in t.lower()]
    assert said == ['volunteer_loadin[1]'], said                                     # typed in one editable place


def test_the_volunteer_page_shows_the_new_friday_row(client):
    body = main_html(_get(client, '/volunteer'))
    card = re.search(r'<section class="card vol-load" id="load-in".*?</section>', body, re.S).group(0)
    days = re.findall(r'<h4 class="timeline-title">(.*?)</h4>\s*<p>(.*?)</p>', card, re.S)
    assert days == [('Thursday Night', 'Unload the PODS and set up floors with tarps or mats.'),
                    ('Friday, All Day', FRIDAY), ('Sunday Night', 'Pack up and load out.')]
    text = visible_text(body)
    for old in OLD_FRIDAY:
        assert old not in text, old
    # The role card and the home page keep their own shorter wording, which agrees with the row.
    assert 'Set up Thursday night and Friday.' in text
    assert 'Load-in and practice matches' in visible_text(main_html(_get(client, '/')))


# ------------------------------------------------------------------------------------------- the hours answer
def test_the_hours_answer_says_wrrf_does_not_log_hours_and_names_the_coordinator():
    from app import content
    from app.routes.faq import split_tags
    row = _answer(HOURS_Q)
    answer = visible_text(row['answer'])
    assert answer == f'No. WRRF does not log hours, but {COORDINATOR}. {GRANTS}'
    assert 'volunteer' in split_tags(row['topics']) and row['show'] == 'on'
    assert row['source'].startswith('Owner decision, 2026-11-13')
    assert len(answer.split()) <= 40                                               # short, like every other answer
    # No invented process: no form, deadline, signature, or hour count, and no address.
    assert not re.search(r'\d|form\b|deadline|sign(?:ed|ature)|certificate|@|mailto:', row['answer'])
    # Each fact is typed once in the list.
    answers = ' '.join(r['answer'] for r in content.LISTS['faq_items'])
    assert answers.count(GRANTS) == 1 and answers.count('does not log hours') == 1
    assert answers.count('day or days and the role or roles') == 1
    questions = [r['question'] for r in content.LISTS['faq_items']]
    assert questions.index('Can my company send a group?') + 1 == questions.index(HOURS_Q)
    assert questions.index(HOURS_Q) + 1 == questions.index('Can I get a reference?')
    # The reference answer is unchanged: requests go to the Board of Directors or the Volunteer Coordinator.
    ref = _answer('Can I get a reference?')['answer']
    assert 'Board of Directors or the Volunteer Coordinator' in ref and 'href="/contact?topic=volunteer#message"' in ref


def test_staff_preview_the_hours_answer_while_visitors_see_none(app, client):
    from app import content
    assert content.DEFAULTS['faq_show'] == 'off'
    body = _get(client, '/volunteer')
    assert HOURS_Q not in body and 'does not log hours' not in body and 'faq-band' not in body
    staff = app.test_client()
    assert do_login(staff).status_code == 302
    preview = main_html(_get(staff, '/volunteer'))
    faq = visible_text(preview.split('id="faq"', 1)[1])
    assert HOURS_Q in faq and f'WRRF does not log hours, but {COORDINATOR}.' in faq and GRANTS in faq
    assert 'Preview, not published.' in faq
    assert not claims(faq), claims(faq)
    assert 'logged shifts' not in faq and 'provide hours' not in faq


def test_the_hidden_path_text_no_longer_says_wrrf_logs_anything(app, client):
    from app import content
    assert content.DEFAULTS['volunteer_show_path'] == 'off'                          # still hidden
    text = content.DEFAULTS['volunteer_path_text']
    assert text.startswith(f'T{COORDINATOR[1:]}.')
    assert not claims(text) and 'We log' not in text and 'log your' not in text
    assert 'AB 506' not in text                                                      # the owner has not said how the ladder relates to it
    assert not re.search(r'(?i)WRRF (?:pays|covers|provides)|paid by WRRF|background check', text)
    hint = content.BY_KEY['volunteer_path_text']['hint']
    assert 'does not log volunteer hours' in hint
    assert 'vol-path' not in _get(client, '/volunteer')
    _set(app, 'volunteer_show_path', 'on')
    shown = visible_text(re.search(r'<p class="vol-path-text">.*?</p>', _get(client, '/volunteer'), re.S).group(0))
    assert shown == text


def test_the_sponsor_card_and_the_privacy_table_match_the_owners_words(client):
    from app import content
    card = next(r for r in content.LISTS['sponsor_ways'] if r['title'] == 'Employee Volunteers')
    assert card['text'] == 'Release time. Hours can be submitted for volunteer grants.'
    assert card['text'] in visible_text(main_html(_get(client, '/contact/sponsor')))
    keep = next(r for r in content.LISTS['privacy_sections'] if r['slug'] == 'how-long-we-keep-it')['body']
    assert '<tr><td>Volunteer rosters (the days and roles each volunteer works)</td><td>3 years</td></tr>' in keep
    assert 'shift records' not in keep
    privacy = visible_text(main_html(_get(client, '/privacy')))
    assert 'Volunteer rosters (the days and roles each volunteer works)' in privacy and 'shift records' not in privacy


# ------------------------------------------------------------------------------------------- nothing says it anywhere
def test_no_default_hint_template_or_email_text_says_wrrf_logs_hours_shifts_or_training():
    from app import content
    found = []
    for b in content.CONTENT_BLOCKS:
        key = b['key']
        values = [b['value']] if b['type'] != 'list' else [' '.join(map(str, row.values())) for row in b['value']]
        for i, value in enumerate(values):
            found += [(f'{key}[{i}]', c) for c in claims(visible_text(value))]
        found += [(f'{key} label or hint', c) for c in claims(f"{b['label']}. {b.get('hint') or ''}")]
        for f in b.get('schema') or []:
            found += [(f'{key}.{f["name"]} label or hint', c) for c in claims(f"{f.get('label')}. {f.get('hint') or ''}")]
    for path in sorted((ROOT / 'app' / 'templates').rglob('*.html')):       # pages, flyers, staff screens, errors
        found += [(path.name, c) for c in claims(path.read_text(encoding='utf-8'))]
    found += [('mailer.py', c) for c in claims((ROOT / 'app' / 'mailer.py').read_text(encoding='utf-8'))]
    assert not found, found
    mail = [k for k in content.DEFAULTS if k.startswith('mail_')]
    assert mail, 'the confirmation email blocks are part of the defaults checked above'


def test_no_rendered_page_preview_sheet_or_search_entry_says_wrrf_logs_hours(app):
    """Visitor pages, then the same pages as signed-in staff (who preview the hidden Quick Answers and the printable
    sheets), then the pages with every volunteer switch on."""
    from app import content, search
    from app.routes.resources import PUBLIC_PATHS
    visitor = app.test_client()
    pages = {f'visitor {p}': _get(visitor, p) for p in PUBLIC_PATHS}
    staff = app.test_client()
    assert do_login(staff).status_code == 302
    for path in list(PUBLIC_PATHS) + ['/volunteer/flyer', '/volunteer/flyer?layout=half', '/sponsor/one-pager', '/staff',
                                      '/staff/content?group=volunteer', '/staff/content?group=global',
                                      '/staff/content?group=contact', '/staff/content?group=privacy']:
        pages[f'staff {path}'] = _get(staff, path)
    assert HOURS_Q in pages['staff /volunteer'] and HOURS_Q not in pages['visitor /volunteer']
    assert 'Hours can be submitted for volunteer grants.' in pages['staff /sponsor/one-pager']
    with app.test_request_context('/'):
        items = search._page_index() + search._record_index(False)
        index_text = json.dumps([[it.get('title'), it.get('url'), it.get('text'), it.get('fields')] for it in items])
        assert len(items) > 10
        hits = [h['url'] for q in ('log hours', 'volunteer hours', 'Volunteer Coordinator knows') for h in search.search(q)]
    # Hidden text stays out of search: the Quick Answers and the volunteer path are both off.
    assert 'does not log hours' not in index_text and 'day or days' not in index_text, hits
    assert 'Pits and field setup' in index_text and 'Pit gym' not in index_text
    pages['search index'] = index_text
    for key in ('faq_show', 'volunteer_show_path', 'flyer_open'):
        assert content.DEFAULTS[key] == 'off', key
        _set(app, key, 'on')
    for path in ('/volunteer', '/calgames', '/conference', '/volunteer/flyer', '/sponsor/one-pager'):
        pages[f'all on {path}'] = _get(visitor, path)
    assert f'WRRF does not log hours, but {COORDINATOR}.' in visible_text(pages['all on /volunteer'])
    found = [(where, c) for where, html in pages.items()
             for c in claims(html if where == 'search index' else visible_text(html))]
    assert not found, found
    for where, html in pages.items():
        for old in OLD_FRIDAY:
            assert old not in html, (where, old)


# ------------------------------------------------------------------------------------------- old databases follow
# Two of the five had older retired defaults that hold the same words; for those, the default just before this change
# is today's default with one phrase put back: key -> (today's words, the words they replaced).
SWAPPED = {
    'sponsor_ways': ('Release time. Hours can be submitted for volunteer grants.',
                     'Release time for your team, plus volunteer-grant hours.'),
    'privacy_sections': ('Volunteer rosters (the days and roles each volunteer works)',
                         'Volunteer rosters and shift records'),
}


def _old(key):
    """The default this change retired, exactly as a database row holds it."""
    from app import content
    olds = [v for v in content.SUPERSEDED[key] if RETIRED[key] in v]
    if key not in SWAPPED:
        assert len(olds) == 1, (key, len(olds))
        return olds[0]
    today, before = SWAPPED[key]
    current = content.stored_default(key)
    assert current.count(today) == 1, key
    previous = current.replace(today, before)
    if key == 'privacy_sections':          # the accuracy pass and the confirmation email text came after this change
        from app.content.privacy import _ACCURACY_PASS, _CONFIRM_PASS
        for new, old in _ACCURACY_PASS + _CONFIRM_PASS:
            assert previous.count(new) == 1, new
            previous = previous.replace(new, old)
    assert previous in olds, key
    return previous


def test_each_retired_default_is_superseded_once_and_the_new_default_is_not():
    from app import content
    for key, words in RETIRED.items():
        old = _old(key)
        new = content.stored_default(key)
        assert new not in content.SUPERSEDED[key], key
        assert words not in new, key
        if content.BY_KEY[key]['type'] == 'list':
            assert isinstance(json.loads(old), list), key                           # stored as the table stores a list
    assert json.loads(_old('volunteer_loadin'))[1]['text'] == (
        'Pit gym setup, field gym setup, AV, and volunteers. Teams load in and set up in the afternoon and evening.')
    # The v1.0 privacy text is itself an old default (it is how the oldest databases are recognized), so it keeps
    # the words it was published with.
    v1 = (ROOT / 'app' / 'data' / 'privacy_sections_v1.json').read_text(encoding='utf-8')
    assert 'Volunteer rosters and shift records' in v1


def test_a_database_holding_the_old_text_follows_the_new_defaults(make_app, data_dir):
    from app import content, content_store, db
    app = make_app()
    with app.app_context():
        for n, key in enumerate(RETIRED):
            # Half as a staff save that left the old words untouched, half as rows nobody ever saved.
            db.run('UPDATE content_blocks SET value = ?, updated_by = ? WHERE key = ?',
                   [_old(key), 1 if n % 2 == 0 else None, key])
        held = {k: db.scalar('SELECT value FROM content_blocks WHERE key = ?', [k]) for k in RETIRED}
        assert all(RETIRED[k] in v for k, v in held.items())
    content_store.invalidate()
    app = make_app(seed=False)                        # the next start of the site runs the migrations
    with app.app_context():
        for key, words in RETIRED.items():
            row = db.get('SELECT value, updated_by FROM content_blocks WHERE key = ?', [key])
            assert row['value'] == content.stored_default(key), key
            assert words not in row['value'] and row['updated_by'] is None, key
    client = app.test_client()
    volunteer = visible_text(main_html(_get(client, '/volunteer')))
    assert FRIDAY in volunteer and 'Pit gym setup' not in volunteer and 'AV, and volunteers' not in volunteer
    assert 'volunteer-grant hours' not in visible_text(_get(client, '/contact/sponsor'))
    assert 'shift records' not in visible_text(_get(client, '/privacy'))
    staff = app.test_client()
    assert do_login(staff).status_code == 302
    editor = _get(staff, '/staff/content?group=volunteer')
    assert 'Pits and field setup.' in editor
    for words in ('Pit gym setup', 'AV, and volunteers', 'We log your shifts'):
        assert words not in editor, words
    faq = visible_text(main_html(_get(staff, '/volunteer')).split('id="faq"', 1)[1])
    assert 'does not log hours' in faq and not claims(faq)


def test_wording_staff_wrote_is_left_alone(make_app):
    from app import content, content_store, db
    app = make_app()
    own_days = json.dumps([{'kind': 'Load-In', 'day': 'Friday, All Day', 'text': 'Pit gym setup first, then the field.',
                            'source': 'Staff'}], ensure_ascii=False)
    own_faq = json.loads(content.stored_default('faq_items'))
    own_faq[0]['answer'] = '<p>No experience needed. Staff wording.</p>'
    own = {'volunteer_loadin': own_days, 'volunteer_path_text': 'We keep our own words here.',
           'faq_items': json.dumps(own_faq, ensure_ascii=False)}
    with app.app_context():
        for key, value in own.items():
            db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?', [value, key])
    content_store.invalidate()
    app = make_app(seed=False)
    with app.app_context():
        for key, value in own.items():
            row = db.get('SELECT value, updated_by FROM content_blocks WHERE key = ?', [key])
            assert row['value'] == value and row['updated_by'] == 1, key
    assert 'Pit gym setup first, then the field.' in visible_text(_get(app.test_client(), '/volunteer'))
