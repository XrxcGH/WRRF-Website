"""Volunteer page (/volunteer): structure, editability, form flow, empty states, word budget, accessibility."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from cms_support import admin_client
from conftest import get_csrf
from page_support import (undefined_blocks, check_images, main_html, no_inline_handlers, save_block, set_list, visible_text, visual_count,
                          word_count)


def _page(client, path='/volunteer'):
    r = client.get(path)
    assert r.status_code == 200
    return r.get_data(as_text=True)


def test_page_structure(client):
    html = _page(client)
    body = main_html(html)
    assert '<h1>Volunteer with WRRF</h1>' in body
    assert body.count('role="tab"') == 3 and body.count('role="tabpanel"') == 3     # CalGames, Conference, Year-round
    # Referee and Judge joined the six CalGames roles; the Conference tab holds the three roles on the Workshop Series
    # form (visual pass VC-08: it listed five roles the form does not offer)
    assert body.count('class="card vol-role"') == 8 + 3 + 3
    assert 'vol-chip' not in body                              # a role card is a name and one short line, no time or age chips
    # sign up, match, train, work a shift: a fluid tile row ("grid"), so the band decides the columns
    assert 'class="vol-steps grid"' in body and body.count('class="vol-step"') == 4
    assert body.count('<details class="accordion"') == 0       # the shared questions stay hidden until faq_show is on
    assert 'id="signup"' in body and 'id="roles"' in body
    assert '>Sign up</a>' in body and 'Sign Up' not in body     # the page head button, sentence case like every other button
    assert 'data-tabs' in body


def test_form_posts_to_the_contact_handler_with_the_existing_field_names(client):
    body = main_html(_page(client))
    form = re.search(r'<form[^>]*id="signup-form".*?</form>', body, re.S).group(0)
    # the fragment brings a page that comes back with errors (400) into view at the error box; a send redirects instead
    assert 'action="/contact#form-errors"' in form and 'method="post"' in form and 'data-validate' in form
    for name in ('_csrf', 'form', 'subject', 'name', 'email', 'team', 'topic', 'message', 'leave_blank'):
        assert f'name="{name}"' in form, name
    assert 'value="volunteer"' in form
    assert form.count('<option') == 1 + 8                       # prompt plus the eight sign-up choices
    assert 'data-char-count' in form and 'maxlength="5000"' in form and 'class="hp"' in form
    assert 'Tell us about your availability' in form and 'Anything else we should know' not in form   # a required field is not called optional


def test_stats_are_facts_not_a_minimum_age(client):
    body = main_html(_page(client))
    assert body.count('class="stat stat--card"') == 2 and 'Youngest volunteer age' not in body
    assert '100+' not in body and '1,000+' not in body        # About owns the WRRF-wide numbers
    assert 'Roles to choose from' in body


def test_no_dangling_aria_reference_and_the_honeypot_is_inert(app, client):
    body = main_html(_page(client))
    assert 'v-team-hint' not in body                             # no hint text, so no aria-describedby pointing at nothing
    assert re.search(r'<div class="hp" inert>', body) and 'aria-hidden="true"><label for="v-hp"' not in body
    admin = admin_client(app)
    save_block(admin, 'volunteer_form_team_hint', 'Your robotics team, school or company', 'Volunteer')
    body = main_html(_page(client))
    assert 'aria-describedby="v-team-hint"' in body and 'id="v-team-hint"' in body


def test_word_budget_visuals_alt_text_no_inline_script(client):
    html = _page(client)
    # Everything rendered in <main> counts, every tab panel and every menu choice included (the house target is about 350).
    assert word_count(html) < 400, word_count(html)
    assert visual_count(html) >= 2
    check_images(html)
    no_inline_handlers(html)
    assert 'style=' not in main_html(html)


def test_hero_falls_back_to_brand_artwork_then_uses_an_uploaded_image(app, client):
    html = _page(client)
    assert 'img/art/hero-volunteer.svg' in html
    admin = admin_client(app)
    save_block(admin, 'volunteer_hero_image', '/assets/img/art/card-2.svg', 'Volunteer',
               volunteer_hero_image_alt='Volunteers resetting the field')
    html = _page(client)
    assert 'src="/assets/img/art/card-2.svg"' in html and 'alt="Volunteers resetting the field"' in html


def test_edits_in_the_cms_change_the_page(app, client):
    admin = admin_client(app)
    save_block(admin, 'volunteer_hero_title', 'Help us run CalGames', 'Volunteer')
    save_block(admin, 'volunteer_teams_title', 'Competing teams, read this', 'Volunteer')
    html = _page(client)
    assert '<h1>Help us run CalGames</h1>' in html and 'Competing teams, read this' in html


def test_toggles_hide_optional_sections(app, client):
    admin = admin_client(app)
    for key in ('volunteer_show_stats', 'volunteer_show_steps', 'volunteer_show_teams'):
        save_block(admin, key, 'off', 'Volunteer')
    body = main_html(_page(client))
    assert 'vol-stats' not in body and 'vol-steps' not in body and 'vol-teams' not in body and 'accordion' not in body
    assert 'id="signup"' in body                                 # the form always stays


def test_empty_lists_render_nothing_not_empty_boxes(app, client):
    for key in ('volunteer_roles_calgames', 'volunteer_roles_conference', 'volunteer_roles_year', 'volunteer_stats',
                'volunteer_steps'):
        set_list(app, key, [])
    body = main_html(_page(client))
    assert 'id="roles"' not in body and 'role="tab"' not in body and 'vol-steps' not in body and 'accordion' not in body
    assert 'class="grid grid--min-sm stats' not in body


def test_one_empty_tab_is_left_out_and_the_first_tab_is_selected(app, client):
    set_list(app, 'volunteer_roles_calgames', [])
    body = main_html(_page(client))
    assert body.count('role="tab"') == 2
    assert re.search(r'id="vol-tab-conference"[^>]*aria-selected="true"', body)


def test_sign_up_validation_keeps_values_and_escapes(client):
    token = get_csrf(client, '/volunteer')
    r = client.post('/contact', data={'_csrf': token, 'form': 'volunteer', 'name': '<b>Bob</b>', 'email': 'nope',
                                      'topic': 'Conference, event day', 'message': 'Hi', 'subject': ''})
    body = r.get_data(as_text=True)
    assert r.status_code == 400 and '>Sign up</a>' in body and 'valid email' in body
    assert 'id="form-errors"' in body and 'role="alert"' in body
    assert '&lt;b&gt;Bob&lt;/b&gt;' in body and '<b>Bob</b>' not in body
    assert 'selected>Conference, event day' in body or 'selected>' in body


def test_sign_up_success_shows_the_sent_state_once(client, app):
    token = get_csrf(client, '/volunteer')
    r = client.post('/contact', data={'_csrf': token, 'form': 'volunteer', 'name': 'Ada', 'email': 'ada@example.org',
                                      'topic': 'Year-round, wherever needed', 'message': 'Put me where you need me', 'subject': ''})
    assert r.status_code == 302 and r.headers['Location'].endswith('/volunteer#form-sent')
    html = _page(client)
    assert 'class="form-sent"' in html and 'Sign-up received' in html and 'Sign up someone else' in html
    assert 'we received your sign-up' in html and 'your message has been sent' not in html     # sign-up wording, not "message"
    assert 'class="form-sent"' not in _page(client)             # shown once
    from app import db
    with app.app_context():
        rows = db.all('SELECT * FROM contact_messages')
    assert len(rows) == 1 and rows[0]['subject'] == 'Volunteer interest' and rows[0]['topic'] == 'Year-round, wherever needed'


def test_no_dashes_in_visible_copy(client):
    text = visible_text(main_html(_page(client)))
    assert '\u2013' not in text and '\u2014' not in text


@pytest.mark.parametrize('anchor', ['#signup', '#roles'])
def test_page_head_buttons_point_at_real_anchors(client, anchor):
    html = _page(client)
    assert f'href="{anchor}"' in html and f'id="{anchor[1:]}"' in html


def test_content_defines_every_block_the_template_reads():
    from app import content
    assert undefined_blocks('volunteer.html', '_form_parts.html') == []
    assert not [p for p in content.PROBLEMS if 'volunteer' in p]


def test_sent_state_takes_focus_and_is_not_announced_twice(client):
    token = get_csrf(client, '/volunteer')
    client.post('/contact', data={'_csrf': token, 'form': 'volunteer', 'name': 'Ada', 'email': 'ada@example.org',
                                  'topic': 'Year-round, wherever needed', 'message': 'Hello', 'subject': ''})
    html = _page(client)
    tag = re.search(r'<div class="form-sent"[^>]*>', html).group(0)
    assert 'tabindex="-1"' in tag and 'data-focus-on-load' in tag and 'data-covers-flash' in tag
    assert 'role="group"' in tag and 'aria-labelledby="form-sent-title"' in tag and 'role="status"' not in tag
    js = (Path(__file__).resolve().parent.parent / 'public/assets/js/main.js').read_text(encoding='utf-8')
    assert "feature('focus-on-load'" in js and "data-covers-flash" in js      # the toast copy is skipped, focus moves to the card


def test_failed_validation_does_not_use_up_the_send_allowance(client):
    token = get_csrf(client, '/volunteer')
    good = {'_csrf': token, 'form': 'volunteer', 'name': 'Ada', 'email': 'ada@example.org',
            'topic': 'Year-round, wherever needed', 'message': 'Hello', 'subject': ''}
    for _ in range(9):                                            # far more than the 6 accepted sends allowed
        assert client.post('/contact', data={**good, 'email': 'nope'}).status_code == 400
    assert client.post('/contact', data=good).status_code == 302  # still allowed: only accepted sends count


def test_accepted_sends_are_still_rate_limited(client):
    token = get_csrf(client, '/volunteer')
    codes = [client.post('/contact', data={'_csrf': token, 'form': 'volunteer', 'name': 'Ada', 'email': 'ada@example.org',
                                           'topic': 'Year-round, wherever needed', 'message': f'Hello {i}', 'subject': ''}).status_code
             for i in range(8)]
    assert codes[:6] == [302] * 6 and 429 in codes[6:]


def test_junk_posts_are_limited_too(client):
    token = get_csrf(client, '/volunteer')
    codes = [client.post('/contact', data={'_csrf': token, 'form': 'volunteer', 'email': 'nope'}).status_code for _ in range(45)]
    assert 429 in codes and codes[0] == 400


def test_one_safety_link_and_one_contact_form_button(app, client):
    body = main_html(_page(client))
    assert body.count('How to report a safety concern') == 1 and body.count('href="/safety"') == 1
    assert 'Email the coordinator' not in body and 'mailto:' not in body
    button = re.search(r'<a class="btn btn--outline-purple btn--sm" href="([^"]+)">.*?Ask on the contact form</a>', body, re.S)
    assert button and button.group(1).startswith('/contact?topic=volunteer')        # the label says what the button does
    from app import content
    assert content.BY_KEY['volunteer_aside_button_url']['value'] == '/contact?topic=volunteer#message'


def test_the_page_does_not_repeat_other_pages(client):
    body = main_html(_page(client))
    assert 'Join the Setup Crew' not in body                                      # the Workshop Series text lives on the Conference page
    assert body.count('Each CalGames team fills a volunteer role') == 1           # the one home of the team shift commitment
    assert 'Every WRRF event runs on volunteers' not in body


def test_role_names_are_title_case_and_have_no_ages_unless_first_sets_one(client):
    body = main_html(_page(client))
    roles = re.findall(r'<article class="card vol-role">\s*<div class="vol-role-head">.*?<h3 class="card-title">(.*?)</h3>', body, re.S)
    assert len(roles) == 14
    for t in roles:
        words = t.replace('-', ' ').split()
        assert all(w[0].isupper() or w in ('and', 'of', 'the', 'a', 'or') for w in words), t
    assert not re.search(r'\b\d+\+', visible_text(body)) and '18 and over' not in visible_text(body)
