"""Volunteer page, verified research items C1 to C7 and the Workshop Series sign-up link.

C1 working with students in California (AB 506), C2 the safety card that reuses the Safety and Reporting page,
C3 the training step, C4 four more shared FAQ answers, C5 sign-up menu choices, C6 Referee and Judge cards with the
FIRST minimum-age rule, C7 the volunteer path (hidden until the Board adopts the policy).
"""
from __future__ import annotations

import re
from datetime import date

from cms_support import admin_client
from clock_support import freeze_today
from conftest import get_csrf
from page_support import main_html, save_block, set_list, visible_text

WORDS = re.compile(r"[A-Za-z0-9][A-Za-z0-9'&.+,-]*")


def _page(client) -> str:
    r = client.get('/volunteer')
    assert r.status_code == 200
    return r.get_data(as_text=True)


def _body(client) -> str:
    return main_html(_page(client))


def _set(app, key: str, value: str) -> None:
    from app import content_store, db
    with app.app_context():
        db.run('UPDATE content_blocks SET value = ?, updated_at = ? WHERE key = ?', [value, db.now_iso(), key])
        content_store.invalidate()


def _defaults():
    from app import content
    return content.BY_KEY


# ------------------------------------------------------------------------------------------------- C1
def test_c1_working_with_students_in_california(client):
    body = _body(client)
    card = re.search(r'<article class="card vol-trust-card">.*?</article>', body, re.S).group(0)
    text = visible_text(card)
    assert 'Youth Protection and AB 506' in text      # retitled (VC-24): the card is about every volunteer, not students
    assert 'All WRRF volunteers follow AB 506' in text
    assert 'WRRF does not cover expenses or training' in text
    # plain words: no legal advice, no counsel claim, and no "WRRF pays" (the owner decided WRRF does not)
    for banned in ('WRRF pays', 'counsel', 'attorney', 'legal advice', 'Live Scan', 'fingerprint', 'never asked to fund'):
        assert banned not in text, banned
    assert len(WORDS.findall(text)) < 60
    assert '<em>FIRST</em>' in card                                       # FIRST is italic
    link = re.search(r'<a class="link-arrow" href="([^"]+)" rel="noopener">', card)
    assert link and link.group(1) == 'https://www.firstinspires.org/programs/youth-protection-program'
    assert 'id="screening"' in body


def test_c1_is_editable_and_hides_when_emptied(app, client):
    admin = admin_client(app)
    save_block(admin, 'volunteer_screening_title', 'Working with students', 'Volunteer')
    assert 'Working with students' in _body(client)
    _set(app, 'volunteer_screening_text', '')
    body = _body(client)
    assert 'Working with students' not in body and body.count('class="card vol-trust-card"') == 1   # the safety link stays


# ------------------------------------------------------------------------------------------------- C2
def test_c2_safety_link_reuses_the_safety_page_label(client):
    body = _body(client)
    link = re.search(r'<a class="link-arrow" href="/safety" id="safety"><span>(.*?)</span></a>', body, re.S).group(1)
    blocks = {k: v['value'] for k, v in _defaults().items() if v['type'] != 'list'}
    assert link == blocks['safety_link_label']
    assert body.count('href="/safety"') == 1                               # one link only, never repeated beside the form
    # one source: the label and summary are typed nowhere in the volunteer content
    from app.content import volunteer
    typed = ' '.join(str(b[4]) if isinstance(b, tuple) else str(b.get('value')) for b in volunteer.BLOCKS)
    assert blocks['safety_summary'] not in typed and blocks['safety_link_label'] not in typed


def test_c2_follows_edits_to_the_safety_page(app, client):
    _set(app, 'safety_link_label', 'Report a concern')
    assert 'Report a concern' in _body(client)


def test_c2_toggle_and_missing_page_hide_the_link(app, client):
    _set(app, 'volunteer_show_safety', 'off')
    assert 'id="safety"' not in _body(client)
    _set(app, 'volunteer_show_safety', 'on')
    assert 'id="safety"' in _body(client)
    _set(app, 'volunteer_safety_link_url', '/no-such-page')               # never link to a page that does not exist
    assert 'id="safety"' not in _body(client)
    _set(app, 'volunteer_safety_link_url', 'https://example.org/safety')
    assert 'id="safety"' in _body(client)


def test_c1_is_one_centered_card(client):
    body = _body(client)
    assert body.count('vol-trust-card') == 1
    css = open('public/assets/css/pages/volunteer.css', encoding='utf-8').read()
    # the card is the reading measure: its bound follows the font now (80ch; it was 760px), tile rule R1
    assert '.vol-trust-card' in css and 'max-width: 80ch' in css


# ------------------------------------------------------------------------------------------------- C3
def test_c3_training_step_comes_before_the_shift(client):
    body = _body(client)
    steps = re.findall(r'<h3 class="vol-step-title">(.*?)</h3>', body)
    assert steps == ['Sign up', 'Get matched', 'Train', 'Work a shift']
    train = re.search(r'<h3 class="vol-step-title">Train</h3>\s*<p>(.*?)</p>', body, re.S).group(1)
    assert 'Complete the training for your role' in train
    assert 'short' not in visible_text(re.search(r'<ol class="vol-steps grid">.*?</ol>', body, re.S).group(0)).lower()
    assert 'WRRF pays' not in body and 'paid by WRRF' not in body


# ------------------------------------------------------------------------------------------------- C4
NEW_QUESTIONS = ('Can I volunteer without a team?', 'Where is help needed most?', 'Can my company send a group?',
                 'Can I get a reference?')


def test_c4_four_more_answers_are_in_the_shared_list_tagged_volunteer():
    from app import content
    from app.routes.faq import split_tags
    rows = {r['question']: r for r in content.LISTS['faq_items']}
    for q in NEW_QUESTIONS:
        assert q in rows, q
        row = rows[q]
        assert 'volunteer' in split_tags(row['topics']) and row['show'] == 'on' and row['source']
        text = re.sub(r'<[^>]+>', ' ', row['answer'])
        assert 5 <= len(text.split()) <= 60
        assert '–' not in text and '—' not in text
    # Eight since the owner's hours answer got a question of its own, "Does WRRF log my hours?" (2026-11-13).
    assert sum('volunteer' in split_tags(r['topics']) for r in rows.values()) == 8
    assert 'WRRF pays' not in ' '.join(r['answer'] for r in rows.values())


def test_c4_questions_show_only_when_faq_show_is_on(app, client):
    body = _body(client)
    assert 'faq-band' not in body and not any(q in body for q in NEW_QUESTIONS)
    _set(app, 'faq_show', 'on')
    body = _body(client)
    assert body.count('id="faq"') == 1 and all(q in body for q in NEW_QUESTIONS)
    assert body.count('<details class="accordion"') == 8


def test_c4_page_has_no_private_questions_list():
    from app import content
    assert not [k for k in content.BY_KEY if k.startswith('volunteer_faq') or k == 'volunteer_show_faq']


# ------------------------------------------------------------------------------------------------- C5
def test_c5_menu_choices_and_a_sign_up_with_one(client):
    body = _body(client)
    form = re.search(r'<form[^>]*id="signup-form".*?</form>', body, re.S).group(0)
    options = re.findall(r'<option[^>]*>(.*?)</option>', form)
    assert 'CalGames, judging' in options and 'Helping run WRRF' in options and not any('18' in o for o in options)
    assert not any('Mentoring' in o or 'career talk' in o for o in options)      # only what WRRF can act on now
    token = get_csrf(client, '/volunteer')
    r = client.post('/contact', data={'_csrf': token, 'form': 'volunteer', 'name': 'Ada', 'email': 'ada@example.org',
                                      'topic': 'CalGames, judging', 'message': 'I can judge.', 'subject': ''})
    assert r.status_code == 302


# ------------------------------------------------------------------------------------------------- C6
def test_c6_referee_and_judge_cards_and_the_age_rule(client):
    body = _body(client)
    cards = re.findall(r'<article class="card vol-role">.*?</article>', body, re.S)
    by_title = {re.search(r'card-title">(.*?)<', c).group(1): visible_text(c) for c in cards}
    for title in ('Referee', 'Judge', 'Robot Inspection'):
        assert title in by_title and '+' not in by_title[title], title       # no age chip that FIRST's own rules do not set
    assert len(cards) == 14            # 8 CalGames, the 3 Workshop Series form roles, 3 year-round (VC-08)
    lead = re.search(r'<p class="lead">(FIRST|<em>FIRST</em>)[^<]*.*?</p>', body, re.S) or re.search(r'<p class="lead">.*?Volunteer Coordinator.*?</p>', body, re.S)
    assert lead
    lead_text = visible_text(lead.group(0))
    # the first mention of the program on the page carries the registered mark (Brand Standards); later ones do not
    assert 'FIRST® sets the minimum ages' in lead_text and 'WRRF follows them' in lead_text
    assert body.index('<em>FIRST</em>') == body.index('<em>FIRST</em>®') and body.count('<em>FIRST</em>®') == 1
    assert 'Volunteer Coordinator can grant an exception' in lead_text
    assert '<em>FIRST</em>' in lead.group(0)


# ------------------------------------------------------------------------------------------------- C7
def test_c7_path_is_hidden_until_the_board_adopts_the_policy(app, client):
    from app import content
    assert content.BY_KEY['volunteer_show_path']['value'] == 'off'
    assert 'vol-path' not in _body(client) and 'Observer' not in _body(client)
    _set(app, 'volunteer_show_path', 'on')
    body = _body(client)
    names = re.findall(r'<span class="vol-path-name">(.*?)</span>', body)
    assert names == ['Observer', 'Trained', 'Certified', 'Lead', 'Trainer']
    assert body.count('class="vol-path-node"') == 5 and 'id="path"' in body
    text = visible_text(re.search(r'<p class="vol-path-text">.*?</p>', body, re.S).group(0))
    assert 'Certified volunteers fill the event schedule' in text and 'Students can reach Trainer' in text
    assert 'Each rung opens' not in text                                  # the unsupported claim was corrected
    # Owner, 2026-11-13: WRRF does not log hours; the Volunteer Coordinator knows each volunteer's days and roles.
    assert 'We log' not in text and 'log your' not in text
    assert text.startswith('The Volunteer Coordinator knows the day or days and the role or roles each volunteer works.')
    assert 'AB 506' not in text                                          # the owner has not said how the ladder relates to it


# ------------------------------------------------------------------------------------------------- Workshop Series
def test_workshop_series_card_uses_the_conference_form_block(app, client, monkeypatch):
    freeze_today(monkeypatch, date(2026, 11, 12))
    body = _body(client)
    card = re.search(r'<article class="card card--accent-gold vol-series">.*?</article>', body, re.S).group(0)
    from app import content
    url = content.BY_KEY['conference_volunteer_form_url']['value']
    assert f'href="{url}"' in card and 'Workshop Series 2026' in card
    assert content.BY_KEY['conference_volunteer_text']['value'] not in visible_text(card)    # that sentence lives on the Conference page
    typed = open('app/content/volunteer.py', encoding='utf-8').read()
    assert 'docs.google.com' not in typed and 'forms/d/e' not in typed       # the URL is typed once, on the Conference page
    assert url not in open('app/templates/pages/volunteer.html', encoding='utf-8').read()
    _set(app, 'conference_volunteer_form_url', 'https://example.org/volunteer-form')
    assert 'href="https://example.org/volunteer-form"' in _body(client)


def test_workshop_series_card_names_the_next_day_still_ahead(app, client, monkeypatch):
    """Quality pass, 2026-11-29: the card names the next Workshop Series day (name, date, place) from the Conference
    page's list of days, so it never points at a day that is over, and nothing is typed twice."""
    def line(day):
        freeze_today(monkeypatch, day)
        card = re.search(r'<article class="card card--accent-gold vol-series">.*?</article>', _body(client), re.S).group(0)
        m = re.search(r'<p class="vol-series-next">(.*?)</p>', card, re.S)
        return visible_text(m.group(1)) if m else ''
    # the date carries its weekday, as on Home, Calendar, and Conference
    assert line(date(2026, 11, 12)) == 'Hardware Day Saturday, November 21, 2026 Maker Nexus, Sunnyvale'
    assert line(date(2026, 11, 22)) == 'Software Day Sunday, November 22, 2026 Maker Nexus, Sunnyvale'   # the day itself still counts
    assert line(date(2026, 11, 29)) == 'Business Day Sunday, December 6, 2026 Prospect High School, Saratoga'
    typed = open('app/content/volunteer.py', encoding='utf-8').read() + open('app/templates/pages/volunteer.html', encoding='utf-8').read()
    for word in ('Business Day', 'Prospect High', 'Maker Nexus', 'December 6'):
        assert word not in typed, word                         # read from the Conference list, never retyped here
    # a row whose date is not YYYY-MM-DD is left out, and the card still renders
    freeze_today(monkeypatch, date(2026, 11, 29))
    set_list(app, 'conference_series_days', [{'anchor': 'x', 'name': 'Odd', 'icon': 'gear', 'date': 'soon', 'venue': 'V',
                                              'city': 'C', 'start_time': '', 'end_time': '', 'topics': '', 'note': '',
                                              'deadline_date': '', 'deadline_time': '', 'source': ''}])
    assert 'vol-series-next' not in _body(client)


def test_c1_card_has_a_picture_beside_it_and_says_who_does_what(app, client):
    """Quality pass, 2026-11-29: the AB 506 card is paired with artwork (text never stands alone), and its three
    sentences say who does what. The owner's fact keeps a sentence of its own."""
    body = _body(client)
    row = body[body.index('class="vol-trust-row"'):body.index('</section>', body.index('class="vol-trust-row"'))]
    assert '/assets/img/art/card-12.svg' in row and 'alt="" aria-hidden="true"' in row      # decorative brand artwork
    text = visible_text(row)
    assert 'Adults with youth contact must meet its training and screening rules.' in text
    assert 'takes care of their own requirements' not in text      # a clause the owner did not write
    assert text.count('WRRF does not cover expenses or training.') == 1
    for wrong in ('WRRF covers', 'WRRF pays', 'WRRF provides', 'we cover', 'we pay'):
        assert wrong not in text, wrong
    # the picture is an editable image block with its alt text partner
    from app import content
    assert content.BY_KEY['volunteer_screening_image']['type'] == 'image' and 'volunteer_screening_image_alt' in content.BY_KEY
    save_block(admin_client(app), 'volunteer_screening_image', '/assets/img/art/card-9.svg', 'Volunteer',
               volunteer_screening_image_alt='A schedule')
    assert 'src="/assets/img/art/card-9.svg" alt="A schedule"' in _body(client)
    # the retired wordings upgrade at boot
    assert any('so WRRF does not cover expenses or training' in v for v in content.SUPERSEDED['volunteer_screening_text'])
    assert content.DEFAULTS['volunteer_teams_title'] == 'Team Shifts at CalGames'
    assert 'Team shifts are required' in content.SUPERSEDED['volunteer_teams_title']


def test_workshop_series_card_goes_away_after_the_series(app, client, monkeypatch):
    freeze_today(monkeypatch, date(2026, 12, 20))
    assert 'vol-series' not in _body(client)


def test_workshop_series_card_toggle(app, client, monkeypatch):
    freeze_today(monkeypatch, date(2026, 11, 12))
    _set(app, 'volunteer_workshop_show', 'off')
    assert 'vol-series' not in _body(client)


# ------------------------------------------------------------------------------------------------- numbers
def test_numbers_are_volunteer_specific_and_the_role_count_is_not_typed(app, client):
    body = _body(client)
    stats = re.findall(r'<span class="stat-number"[^>]*>(.*?)</span>\s*<span class="stat-label">(.*?)</span>', body)
    assert stats == [('60 to 80', 'Volunteers at each CalGames'), ('14', 'Roles to choose from')]
    assert '100+' not in body and '1,000+' not in body                    # the About page owns these
    set_list(app, 'volunteer_roles_year', [{'title': 'Planning committee', 'text': 'Plan.', 'icon': 'team', 'time': '', 'ages': ''}])
    assert ('12', 'Roles to choose from') in re.findall(
        r'<span class="stat-number"[^>]*>(.*?)</span>\s*<span class="stat-label">(.*?)</span>', _body(client))


# ------------------------------------------------------------------------------------------------- copy rules
def test_copy_rules_on_the_new_visitor_text(app, client):
    body = _body(client)
    text = visible_text(body)
    assert '–' not in text and '—' not in text
    assert not re.search(r'(?i)\b(tbd|lorem|placeholder|coming soon|todo)\b', text)
    for word in ('organisation', 'colour', 'programme', 'centre', 'behaviour', 'licence', 'catalogue', 'analyse'):
        assert word not in text.lower(), word
    # Oxford comma: a list of three or more has a comma before and / or
    assert not re.search(r'\b\w+, \w+ (?:and|or) \w+\b', re.sub(r'\d+, \w+', '', text)), re.findall(r'\b\w+, \w+ (?:and|or) \w+\b', text)
    # FIRST is always italic
    assert len(re.findall(r'\bFIRST\b', body)) == body.count('<em>FIRST</em>') > 0


def test_every_block_the_template_reads_is_defined():
    from app import content
    from page_support import undefined_blocks
    assert undefined_blocks('volunteer.html') == []
    assert not [p for p in content.PROBLEMS if 'volunteer' in p]
