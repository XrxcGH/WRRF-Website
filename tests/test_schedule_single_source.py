"""The CalGames load-in and load-out days, the volunteer hours and reference-letter answers, and the sign-up form's own
availability sentence (owner decision 2, 2026-11-13).

Owner: "Thursday night and Friday all-day load in (thursday night is unloading PODS, setting up floors with tarps or
mats, etc. and Friday all day is pit gym setup, field gym setup, AV, volunteers, etc. then team load-in and setup in
the afternoon/evening). Sunday night is load-out. Hours can be submitted for employer volunteer grant programs.
Reference letter requests can be submitted to the BOD / Volunteer Coordinator".

Owner, later the same day (this refines two details above): "Friday load-in can just say pits and field setup. WRRF
does not log hours, but the Volunteer Coordinator does know the day(s) and role(s) a volunteer works". So the Friday
row no longer lists the two gyms, AV, and volunteers, and the hours sentence sits in an answer of its own ("Does WRRF
log my hours?") beside the coordinator sentence. tests/test_hours_not_logged.py pins the rest of that decision.

The days are stated ONCE, in the list `volunteer_loadin` (Volunteer page, CalGames tab, anchor #load-in). The
Load-In and Load-Out role card names the same days in short, and everything else links to the anchor. These tests pin
the wording in that one place and tie every reference to it, so a later edit cannot leave two versions on the site.
"""
from __future__ import annotations

import re
from pathlib import Path

from conftest import get_csrf
from page_support import main_html, set_list, visible_text

ROOT = Path(__file__).resolve().parent.parent
WEEKDAYS = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')
LOAD = re.compile(r'(?i)\bload[- ]?(in|out)\b')
ANCHOR = '/volunteer#load-in'


def _page(client, path='/volunteer'):
    r = client.get(path)
    assert r.status_code == 200, (path, r.status_code)
    return r.get_data(as_text=True)


def _set(app, key, value):
    from app import cms_store
    with app.app_context():
        cms_store.save_block(key, value, None)


def _days(text):
    return {d for d in WEEKDAYS if d in text}


def _source_rows():
    from app import content
    return content.LISTS['volunteer_loadin']


def _role_card():
    from app import content
    return next(r for r in content.LISTS['volunteer_roles_calgames'] if r['title'] == 'Load-In and Load-Out')


def _answer(question):
    from app import content
    return next(r for r in content.LISTS['faq_items'] if r['question'] == question)


# ------------------------------------------------------------------------------------------- the one source
def test_the_schedule_list_holds_the_owners_days_and_words():
    rows = _source_rows()
    assert [(r['kind'], r['day']) for r in rows] == [('Load-In', 'Thursday Night'), ('Load-In', 'Friday, All Day'),
                                                     ('Load-Out', 'Sunday Night')]
    thursday, friday, sunday = (r['text'] for r in rows)
    assert 'PODS' in thursday and 'floors' in thursday and 'tarps or mats' in thursday
    # Owner (refined, 2026-11-13): "Friday load-in can just say pits and field setup". The longer list went.
    assert friday == 'Pits and field setup. Teams load in and set up in the afternoon and evening.'
    for words in ('Pit gym setup', 'field gym setup', 'AV', 'volunteers'):
        assert words not in friday, words
    assert 'load out' in sunday.lower()
    for r in rows:                                    # nothing beyond the owner's words: no clock times, no dates
        text = f"{r['day']} {r['text']}"
        assert not re.search(r'\d|a\.m\.|p\.m\.', text), text
        assert r['source'].startswith('Owner decision, 2026-11-13')


def test_the_schedule_list_is_editable_and_its_source_stays_staff_only():
    from app import content
    b = content.BY_KEY['volunteer_loadin']
    assert b['page'] == 'Volunteer' and b['type'] == 'list'
    fields = {f['name']: f for f in b['schema']}
    assert list(fields) == ['kind', 'day', 'text', 'source'] and fields['source'].get('staff_only')
    assert 'one place' in b['hint'].lower()                              # staff are told this is the single source
    assert content.DEFAULTS['volunteer_loadin_show'] == 'on'
    assert content.DEFAULTS['volunteer_loadin_title'] == 'Load-In and Load-Out Days'


def test_the_volunteer_page_shows_the_days_once_in_the_calgames_tab(client):
    body = main_html(_page(client))
    assert body.count('id="load-in"') == 1
    panel = body[body.index('id="roles-calgames"'):body.index('id="roles-conference"')]
    card = re.search(r'<section class="card vol-load" id="load-in" aria-labelledby="vol-load-title">(.*?)</section>',
                     panel, re.S)
    assert card, 'the days sit in the CalGames tab, under the role cards'
    assert panel.index('class="grid grid--center"') < panel.index('id="load-in"')
    assert '<h3 class="card-title" id="vol-load-title">Load-In and Load-Out Days</h3>' in card.group(1)
    items = re.findall(r'<li class="timeline-item">\s*<p class="timeline-time">(.*?)</p>\s*'
                       r'<h4 class="timeline-title">(.*?)</h4>\s*(?:<p>(.*?)</p>)?', card.group(1), re.S)
    assert [(k, d) for k, d, _t in items] == [(r['kind'], r['day']) for r in _source_rows()]
    assert [t for _k, _d, t in items] == [r['text'] for r in _source_rows()]
    text = visible_text(body)
    assert text.count('Unload the PODS') == 1 and text.count('Pits and field setup') == 1      # stated once on the page
    assert 'Pit gym setup' not in text and 'AV, and volunteers' not in text
    assert 'Owner decision' not in body                                                  # the source is staff only


def test_staff_edit_the_days_in_one_place_and_can_hide_them(app, client):
    rows = [{'kind': 'Load-In', 'day': 'Wednesday Night', 'text': 'Trailers arrive.', 'source': 'test'},
            {'kind': 'Load-Out', 'day': 'Sunday Night', 'text': '', 'source': 'test'},
            {'kind': 'Draft', 'day': '', 'text': 'A row with no day is left out.', 'source': 'test'}]
    set_list(app, 'volunteer_loadin', rows)
    body = main_html(_page(client))
    card = re.search(r'<section class="card vol-load".*?</section>', body, re.S).group(0)
    assert card.count('<li class="timeline-item">') == 2 and 'Wednesday Night' in card and 'Trailers arrive.' in card
    assert 'Thursday Night' not in card and 'left out' not in card
    assert re.search(r'<h4 class="timeline-title">Sunday Night</h4>\s*</li>', card)     # no empty paragraph
    _set(app, 'volunteer_loadin_show', 'off')
    assert 'id="load-in"' not in main_html(_page(client))
    _set(app, 'volunteer_loadin_show', 'on')
    set_list(app, 'volunteer_loadin', [])
    body = main_html(_page(client))
    assert 'id="load-in"' not in body and 'vol-load' not in body          # an empty list prints no empty card


# ------------------------------------------------------------------------------------------- the references to it
def test_the_role_card_names_exactly_the_days_in_the_list():
    card = _role_card()['text']
    assert card == 'Set up Thursday night and Friday. Pack up Sunday night.'
    rows = _source_rows()
    load_in = set().union(*(_days(r['day']) for r in rows if r['kind'] == 'Load-In'))
    load_out = set().union(*(_days(r['day']) for r in rows if r['kind'] == 'Load-Out'))
    set_up, pack_up = card.split('. ')
    assert _days(set_up) == load_in == {'Thursday', 'Friday'}
    assert _days(pack_up) == load_out == {'Sunday'}
    for r in rows:                                    # "Night" in the list is "night" on the card
        if 'Night' in r['day']:
            assert f"{r['day'].split()[0]} night" in card, r['day']


def test_the_quick_answer_links_to_the_days_instead_of_repeating_them(app, client):
    row = _answer('Where is help needed most?')
    assert f'href="{ANCHOR}"' in row['answer'] and 'Load-In and Load-Out Days</a>' in row['answer']
    assert not _days(row['answer']) and 'evening' not in row['answer']
    _set(app, 'faq_show', 'on')
    body = main_html(_page(client))
    faq = body[body.index('id="faq"'):]
    assert f'href="{ANCHOR}"' in faq and 'id="load-in"' in body           # the link lands on a real anchor
    assert not _days(visible_text(faq))                                   # no Quick Answer restates a day


def test_every_other_mention_agrees_with_the_list_and_none_restates_it():
    """Any default, list row or seeded event that names a load-in or load-out day uses only days in the list, and
    the detail (PODS, tarps, pits and field setup) is typed in the list alone."""
    from app import content
    from app.seed import EVENTS
    rows = _source_rows()
    allowed = set().union(*(_days(r['day']) for r in rows))
    assert allowed == {'Thursday', 'Friday', 'Sunday'}
    texts = [(key, value) for key, value in content.DEFAULTS.items()]
    for key, items in content.LISTS.items():
        staff_only = {f['name'] for f in content.SCHEMAS.get(key, []) if f.get('staff_only')}
        for i, item in enumerate(items):
            texts.append((f'{key}[{i}]', ' '.join(str(v) for k, v in item.items() if k not in staff_only)))
    texts += [(f'seed event {e[0]}', str(e[5])) for e in EVENTS]
    checked = 0
    for where, text in texts:
        for clause in re.split(r'[.,;:]\s', text):      # "Friday was load-in and inspection, Saturday practice ..."
            if LOAD.search(clause) and _days(clause):
                assert _days(clause) <= allowed, (where, clause)
                checked += 1
        assert 'Sunday evening load' not in text and 'after-school' not in text, (where, text)
    assert checked >= 2                                 # the home page step and the CalGames 2026 recap name Friday
    detail = [w for w, t in texts if re.search(r'PODS|tarps|[Pp]it gym|field gym|[Pp]its and field setup', t)]
    assert sorted(detail) == ['volunteer_loadin[0]', 'volunteer_loadin[1]'], detail
    host = ' '.join(r['text'] for r in content.LISTS['calgames_host_provides'])
    assert 'Access from Thursday night through Sunday night' in host


def test_templates_do_not_type_the_days():
    """The days come from the list: no public template spells out a load-in or load-out day (the style guide's demo
    rows are sample content, not statements about CalGames)."""
    for path in sorted((ROOT / 'app' / 'templates').rglob('*.html')):
        if path.name == 'styleguide.html':
            continue
        for line in path.read_text(encoding='utf-8').splitlines():
            assert not (LOAD.search(line) and _days(line)), (path.name, line.strip()[:120])


# ------------------------------------------------------------------------------------------- hours and references
def test_hours_can_be_submitted_and_reference_requests_go_to_the_board_or_the_coordinator(app, client):
    # The hours sentence moved from the company answer to "Does WRRF log my hours?" (owner, refined 2026-11-13: WRRF
    # does not log hours, and the Volunteer Coordinator knows each volunteer's days and roles), so it is typed once.
    company = _answer('Can my company send a group?')['answer']
    hours = _answer('Does WRRF log my hours?')['answer']
    assert 'Hours can be submitted for employer volunteer grant programs.' in hours
    assert 'WRRF does not log hours' in hours and 'Volunteer Coordinator' in hours
    assert 'we can provide hours' not in company + hours and 'provide' not in company + hours
    assert 'hours' not in company.lower()
    ref = _answer('Can I get a reference?')['answer']
    assert 'Board of Directors or the Volunteer Coordinator' in ref and 'reference letter request' in ref
    assert 'BOD' not in ref and 'logged shifts' not in ref and 'we write' not in ref
    assert 'href="/contact?topic=volunteer#message"' in ref and 'mailto:' not in ref
    for answer in (company, hours, ref):
        words = re.sub(r'<[^>]+>', ' ', answer).split()
        assert len(words) <= 40, len(words)                               # one or two short sentences, like the rest
    _set(app, 'faq_show', 'on')
    faq = visible_text(main_html(_page(client)).split('id="faq"', 1)[1])
    assert faq.count('Hours can be submitted for employer volunteer grant programs.') == 1
    assert 'Board of Directors or the Volunteer Coordinator' in faq and 'logged shifts' not in faq
    assert client.get('/contact?topic=volunteer').status_code == 200


def test_the_answers_stay_behind_the_faq_toggle(client):
    from app import content
    assert content.DEFAULTS['faq_show'] == 'off'
    body = main_html(_page(client))
    assert 'faq-band' not in body and 'employer volunteer grant' not in body and 'reference letter' not in body


# ------------------------------------------------------------------------------------------- old databases follow
def test_retired_defaults_are_superseded_so_existing_sites_follow(make_app):
    from app import content, db
    from app.migrations import run_all
    old_roles = [v for v in content.SUPERSEDED['volunteer_roles_calgames'] if 'Set up Friday, pack up Sunday.' in v]
    old_host = [v for v in content.SUPERSEDED['calgames_host_provides'] if 'Sunday evening load-out' in v]
    old_faq = [v for v in content.SUPERSEDED['faq_items']
               if 'the Friday load-in and the Sunday evening load-out' in v and 'we can provide hours' in v
               and 'we write it from your logged shifts' in v]
    assert len(old_roles) == 1 and len(old_host) == 1 and len(old_faq) == 1
    for key in ('volunteer_roles_calgames', 'calgames_host_provides', 'faq_items'):
        assert content.stored_default(key) not in content.SUPERSEDED[key], key
    app = make_app()
    with app.app_context():
        get = lambda k: db.scalar('SELECT value FROM content_blocks WHERE key = ?', [k])
        # a staff save that left the old words untouched still counts as "not edited" ...
        for key, old in (('volunteer_roles_calgames', old_roles[0]), ('calgames_host_provides', old_host[0]),
                         ('faq_items', old_faq[0])):
            db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?', [old, key])
        # ... and wording staff really wrote is kept
        db.run("UPDATE content_blocks SET value = 'Friday at noon', updated_by = 1 WHERE key = 'volunteer_loadin_title'")
        run_all(db.get_db())
        for key in ('volunteer_roles_calgames', 'calgames_host_provides', 'faq_items'):
            assert get(key) == content.stored_default(key), key
        assert 'Set up Thursday night and Friday. Pack up Sunday night.' in get('volunteer_roles_calgames')
        assert get('volunteer_loadin_title') == 'Friday at noon'


# ------------------------------------------------------------------------------------------- RC1-12: the availability box
OWN = 'Add your dates or a short note.'
OWN_MENU = 'Choose one from the list.'          # the menu is not a list of topics ("Choose a topic" is Contact wording)


def test_the_availability_box_has_its_own_sentence_in_both_checks(client):
    from app import content
    assert content.DEFAULTS['volunteer_error_message'] == OWN
    html = _page(client)
    tag = re.search(r'<textarea id="v-message"[^>]*>', html).group(0)
    assert f'data-error-required="{OWN}"' in tag and 'Write a message.' not in tag          # the browser check
    assert content.DEFAULTS['volunteer_error_topic'] == OWN_MENU
    menu = re.search(r'<select id="v-topic"[^>]*>', html).group(0)
    assert f'data-error-required="{OWN_MENU}"' in menu and 'Choose a topic' not in menu
    for fid in ('v-name', 'v-email'):                                                        # these two stay shared
        other = re.search(rf'<input id="{fid}"[^>]*>', html).group(0)
        assert f'data-error-required="{content.DEFAULTS["contact_error_" + fid[2:]]}"' in other, other
    token = get_csrf(client, '/volunteer')
    r = client.post('/contact', data={'_csrf': token, 'form': 'volunteer', 'name': 'Ada Lovelace',
                                      'email': 'ada@example.org', 'topic': '', 'message': '   '})
    assert r.status_code == 400
    html = r.get_data(as_text=True)                                                          # the server check
    assert f'<a href="#v-message">Tell us about your availability: {OWN}</a>' in html
    assert f'<p class="field-error">{OWN}</p>' in html and 'Write a message.' not in html
    assert re.search(r'<textarea id="v-message"[^>]*aria-invalid="true"', html)
    assert f'<a href="#v-topic">I would like to help with: {OWN_MENU}</a>' in html
    assert f'<p class="field-error">{OWN_MENU}</p>' in html and 'Choose a topic from the list.' not in html


def test_the_contact_form_keeps_its_message_sentence(client):
    html = _page(client, '/contact')
    tag = re.search(r'<textarea id="c-message"[^>]*>', html).group(0)
    assert 'data-error-required="Write a message."' in tag and OWN not in html and OWN_MENU not in html
    token = get_csrf(client, '/contact')
    r = client.post('/contact', data={'_csrf': token, 'form': 'contact', 'name': 'Ada Lovelace',
                                      'email': 'ada@example.org', 'topic': 'No such topic', 'message': ''})
    assert r.status_code == 400
    html = r.get_data(as_text=True)
    assert 'Write a message.</a>' in html and 'Choose a topic from the list.' in html
    assert OWN not in html and OWN_MENU not in html


def test_staff_can_reword_the_sentence_or_blank_it_to_share_the_contact_one(app, client):
    _set(app, 'volunteer_error_message', 'Tell us which days work.')
    token = get_csrf(client, '/volunteer')
    data = {'_csrf': token, 'form': 'volunteer', 'name': 'Ada Lovelace', 'email': 'ada@example.org',
            'topic': 'CalGames, judging', 'message': ''}
    html = client.post('/contact', data=data).get_data(as_text=True)
    assert 'Tell us about your availability: Tell us which days work.</a>' in html
    assert 'data-error-required="Tell us which days work."' in html
    _set(app, 'volunteer_error_message', '')
    html = client.post('/contact', data=data).get_data(as_text=True)
    assert 'Tell us about your availability: Write a message.</a>' in html                    # the shared fallback
    assert re.search(r'<textarea id="v-message"[^>]*data-error-required="Write a message\."', html)


def test_error_text_falls_back_per_form(app):
    from app.routes.contact import ERROR_DEFAULTS, error_text
    with app.test_request_context('/'):
        assert error_text('message') == 'Write a message.' and error_text('message', 'contact') == 'Write a message.'
        own = error_text('message', 'volunteer')
        assert own == OWN and own.field == 'message'
        assert error_text('topic', 'volunteer') == OWN_MENU and error_text('topic') == ERROR_DEFAULTS['topic']
        assert error_text('name', 'volunteer') == ERROR_DEFAULTS['name']         # no own sentence: the shared one


# ------------------------------------------------------------------------------------------- copy and layout pins
def test_every_new_string_passes_the_copy_checker():
    from app import content
    from app.copycheck import check_text

    def errors(text, kind='text', label=None):
        return [i for i in check_text(text, kind=kind, label=label) if i.severity == 'error']

    for key in ('volunteer_error_message', 'volunteer_error_topic', 'volunteer_loadin_title'):
        assert not errors(content.DEFAULTS[key]), key
    for r in _source_rows():
        assert not errors(r['kind'], label='title') and not errors(r['day'], label='heading') and not errors(r['text']), r
    assert not errors(_role_card()['text'])
    for q in ('Where is help needed most?', 'Can my company send a group?', 'Does WRRF log my hours?',
              'Can I get a reference?'):
        assert not errors(_answer(q)['answer'], kind='html'), q
        assert not errors(q, label='heading'), q
    for r in content.LISTS['calgames_host_provides']:
        assert not errors(r['text']), r
    everything = ' '.join([content.DEFAULTS['volunteer_error_message'], _role_card()['text']]
                          + [f"{r['kind']} {r['day']} {r['text']}" for r in _source_rows()]
                          + [_answer(q)['answer'] for q in ('Where is help needed most?', 'Can my company send a group?',
                                                            'Does WRRF log my hours?', 'Can I get a reference?')])
    assert '–' not in everything and '—' not in everything and ' - ' not in everything


def test_the_days_card_keeps_the_spacing_standard_and_uses_the_row():
    css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'volunteer.css').read_text(encoding='utf-8')
    card = re.search(r'(?m)^\.vol-load \{([^}]*)\}', css).group(1)
    assert 'margin-top: var(--space-5)' in card                           # 24 px under the role cards
    assert 'gap: var(--space-4)' in card                                  # title row to the rail
    # Tile rules R2 and R3 (owner: "flexible number of columns, flexible sentence length without early wrapping"): the
    # shift text fills its line (no balance, no 44ch cap), and the timeline lies on its side only once the CARD (a
    # size container) can give every shift a 34ch column: 107ch for the three shifts. It used to switch at a 720 px
    # viewport, where each column had 22ch.
    text = re.search(r'\.vol-load-days \.timeline-item > p:not\(\.timeline-time\) \{([^}]*)\}', css).group(1)
    assert 'text-wrap' not in text and 'max-width' not in text
    assert 'container: vol-load / inline-size' in card
    assert '--tile-text: 34ch' in re.search(r'(?m)^\.vol-load-days \{([^}]*)\}', css).group(1)
    three = '.timeline.vol-load-days:has(> :nth-child(3)):not(:has(> :nth-child(4))) { grid-auto-flow: column'
    assert css[:css.index(three)].rstrip().endswith('@container vol-load (min-width: 107ch) {')
    assert 'grid-auto-columns: minmax(0, 1fr)' in css[css.index(three):].split('}')[0]      # one column per shift
    assert '@media (min-width: 720px)' not in css[css.index('.vol-load {'):css.index('how to join')]
    assert not re.search(r'#[0-9a-fA-F]{3,6}\b', css[css.index('.vol-load {'):css.index('how to join')])   # tokens only


def test_a_role_line_is_plain_text_that_fills_its_card(client):
    """Tile rule R3 (owner: "Why do some tiles wrap their text early?"): a role description is plain text, so a line
    breaks only at the edge of its card. Each sentence used to be an inline block, which moved "Pack up Sunday night."
    to a second line while "Pack" still fitted on the first."""
    body = main_html(_page(client))
    card = re.search(r'<h3 class="card-title">Load-In and Load-Out</h3>\s*</div>\s*<p>(.*?)</p>', body, re.S).group(1)
    assert card == 'Set up Thursday night and Friday. Pack up Sunday night.'
    one = re.search(r'<h3 class="card-title">Judge</h3>\s*</div>\s*<p>(.*?)</p>', body, re.S).group(1)
    assert one == 'Interview teams and choose awards.'
    assert visible_text(card) == 'Set up Thursday night and Friday. Pack up Sunday night.'
    css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'volunteer.css').read_text(encoding='utf-8')
    assert 'vol-role-sentence' not in css and 'vol-role-sentence' not in body


def test_the_sign_up_aside_follows_the_form_on_a_desktop():
    """The aside (two short cards while no mailing list is set) is about 300 px tall beside a 610 px form: sticky, it
    travels with the form instead of leaving the column empty beside the lower half."""
    css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'volunteer.css').read_text(encoding='utf-8')
    assert re.search(r'@media \(min-width: 900px\) \{ \.vol-aside \{ position: sticky; '
                     r'top: calc\(var\(--chrome-vis\) \+ var\(--space-5\)\); \} \}', css)
