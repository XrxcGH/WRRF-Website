"""CalGames overview (/calgames): the owner's CalGames facts of 2026-11-11.

1. Free for every in-person spectator (parking is the only possible cost) and free online on YouTube: one band
   (#watch) states it once; the live stream link is an editable block that shows only when set.
2. The 2026 documents: one editable button, hidden until staff add its link (calgames.org forwards to this site).
3. 2027: four-team alliances and streamlined inspection are EXPECTED; Mentor and Human Player Matches are TO BE
   CONFIRMED, never promised, anywhere on the site.
4. Results links live in the archive rows (The Blue Alliance for 2026, FRC Events for 2025 only), never retyped here.
5. Registration facts (no fee, cap, or deadline), the contact form instead of a proposed address, and the hosting band
   hidden until published.
"""
from __future__ import annotations

import html as _html
import json
import re

import pytest

from cms_support import admin_client

OVERVIEW_PREFIXES = ('meta_calgames_title', 'meta_calgames_description', 'calgames_crumb', 'calgames_eyebrow',
                     'calgames_title', 'calgames_summary', 'calgames_head_', 'calgames_hero_', 'calgames_status_',
                     'calgames_announcement', 'calgames_results_', 'calgames_about', 'calgames_show_', 'calgames_glance',
                     'calgames_how_', 'calgames_steps', 'calgames_expect_', 'calgames_registration', 'calgames_rules',
                     'calgames_packet', 'calgames_docs_', 'calgames_watch_', 'calgames_livestream_', 'calgames_volunteer_',
                     'calgames_conduct_', 'calgames_notice_', 'calgames_host_', 'calgames_history_', 'calgames_recap_link',
                     'calgames_sponsors_')


def set_block(app, key: str, value) -> None:
    from app import content_store, db
    if not isinstance(value, str):
        value = json.dumps(value)
    with app.app_context():
        assert db.get('SELECT key FROM content_blocks WHERE key = ?', [key]), key
        db.run('UPDATE content_blocks SET value = ?, updated_at = ? WHERE key = ?', [value, db.now_iso(), key])
        content_store.invalidate()


def main_html(body: str) -> str:
    m = re.search(r'<main\b.*?</main>', body, re.S)
    assert m, 'no <main>'
    return m.group(0)


def plain(fragment: str) -> str:
    return ' '.join(_html.unescape(re.sub(r'<[^>]+>', ' ', fragment)).split())


def section(main: str, sid: str) -> str:
    m = re.search(rf'<(section|article)\b[^>]*\bid="{sid}".*?</\1>', main, re.S)
    assert m, sid
    return m.group(0)


def overview(client) -> str:
    r = client.get('/calgames')
    assert r.status_code == 200
    return main_html(r.get_data(as_text=True))


def overview_blocks():
    from app import content
    return [b for b in content.CONTENT_BLOCKS if b['module'] == 'calgames' and b['key'].startswith(OVERVIEW_PREFIXES)]


# ------------------------------------------------------------------ 1. spectators: free in person and online, once
def test_coming_to_watch_states_the_free_admission_facts_once(client):
    main = overview(client)
    watch = plain(section(main, 'watch'))
    assert 'Free in person' in watch and 'Free online' in watch
    assert 'The only cost may be parking near or at the event, depending on the host site.' in watch
    assert 'Free live stream on YouTube during the event' in watch
    text = plain(main)
    assert 'Free to watch' not in text and 'free to watch' not in text          # the vague chip is gone
    assert text.count('parking') == 1 and text.count('YouTube') == 1             # one block states each fact
    assert 'youtube.com' not in main                                             # no stream link between events
    assert 'href="#watch"' in main                                               # the page head points spectators there


def test_live_stream_link_shows_only_when_set_and_only_once(app, client):
    set_block(app, 'calgames_livestream_url', 'https://www.youtube.com/live/abc123')
    main = overview(client)
    assert main.count('href="https://www.youtube.com/live/abc123"') == 1
    watch = section(main, 'watch')
    assert 'href="https://www.youtube.com/live/abc123"' in watch and 'Live stream on YouTube' in watch
    assert 'Free live stream on YouTube during the event' not in main
    set_block(app, 'calgames_livestream_url', '')
    assert 'abc123' not in overview(client)


def test_no_other_page_restates_spectator_costs(client):
    for path in ('/', '/calendar', '/volunteer', '/conference', '/calgames/2026', '/calgames/2025', '/calgames/archive'):
        text = plain(main_html(client.get(path).get_data(as_text=True)))
        assert 'Free to watch' not in text and 'free to watch' not in text, path
        assert 'parking' not in text.lower(), path


# ------------------------------------------------------------------ 2. the 2026 documents: no button until it has a link
def test_rules_show_no_documents_button_until_staff_add_its_link(app, client):
    rules = section(overview(client), 'rules')
    t = plain(rules)
    for doc in ('Rule Changes', 'Event Schedule', 'Team Information Packet', 'Awards Slate'):
        assert doc in t, doc
    assert 'calgames.org' not in rules and 'CalGames documents' not in t
    assert '/documents' not in rules and 'Coming soon' not in rules and 'download' not in rules.lower()
    assert 'plan' not in t.lower()                                               # never "the 2026 plan"
    set_block(app, 'calgames_docs_url', 'https://example.org/calgames-2026')
    rules = section(overview(client), 'rules')
    assert 'href="https://example.org/calgames-2026"' in rules and 'CalGames documents' in plain(rules)


def test_the_published_2026_rules_and_schedule_open_and_the_internal_documents_do_not(client):
    rules = section(overview(client), 'rules')
    assert re.findall(r'doc-note">([^<]*)<', rules) == ['2026', '2026, PDF'] and rules.count('calgames-doc is-posted') == 2
    assert 'https://docs.google.com/document/d/1eiEJKbv4XZfz9gXICezaE24NKSZMgcTmf4UwkMkACRU/' in rules
    assert 'href="/assets/docs/calgames-2026-schedule.pdf"' in rules
    r = client.get('/assets/docs/calgames-2026-schedule.pdf')
    assert r.status_code == 200 and r.mimetype == 'application/pdf' and r.get_data()[:5] == b'%PDF-'


def test_rules_say_documents_will_be_posted_until_every_one_has_a_link(app, client):
    from app import content
    note = 'Documents for the next CalGames will be posted here.'
    rules = section(overview(client), 'rules')
    assert note in plain(rules) and 'Ask us for a copy' not in plain(rules)
    set_block(app, 'calgames_docs_url', 'https://example.org/calgames-2026')
    assert note not in plain(section(overview(client), 'rules'))
    set_block(app, 'calgames_docs_url', '')
    rows = content.default_list('calgames_packet')
    for row in rows:
        row['url'] = row['url'] or 'https://example.org/document'
    set_block(app, 'calgames_packet', json.dumps(rows))
    assert note not in plain(section(overview(client), 'rules'))


# ------------------------------------------------------------------ 3. 2027: expected or to be confirmed, never promised
def test_what_to_expect_marks_each_format(client):
    expect = section(overview(client), 'expect')
    cards = re.findall(r'<article class="card icon-card calgames-expect-card.*?</article>', expect, re.S)
    assert len(cards) == 4
    status = {plain(re.search(r'<h3 class="card-title">(.*?)</h3>', c, re.S).group(1)): plain(c) for c in cards}
    assert 'Expected' in status['Four-Team Alliances'] and 'Expected' in status['Streamlined Inspection']
    assert 'To be confirmed' in status['Mentor Matches'] and 'To be confirmed' in status['Human Player Matches']
    assert '2027 CalGames Planning Committee' in plain(expect)


def test_exhibition_matches_are_never_promised_anywhere():
    """Every default that names Mentor or Human Player Matches says they are to be confirmed."""
    from app import content
    for b in content.CONTENT_BLOCKS:
        if b['type'] == 'list':
            for row in b['value']:
                blob = json.dumps(row)
                if 'Mentor Match' in blob or 'Human Player Match' in blob:
                    if b['key'] == 'calgames_expect_items':
                        assert row['status'] == 'tbc', row
                    else:
                        assert 'confirm' in blob, (b['key'], row)
        elif isinstance(b['value'], str) and ('Mentor Match' in b['value'] or 'Human Player Match' in b['value']):
            assert 'confirm' in b['value'], b['key']


def test_status_is_read_from_the_list(app, client):
    from app import content
    rows = content.default_list('calgames_expect_items')
    rows[2]['status'] = 'expected'
    set_block(app, 'calgames_expect_items', rows)
    status = plain(re.findall(r'<article class="card icon-card calgames-expect-card.*?</article>',
                              section(overview(client), 'expect'), re.S)[2])
    assert 'Expected' in status and 'To be confirmed' not in status
    set_block(app, 'calgames_show_expect', 'off')
    assert 'id="expect"' not in overview(client)


# ------------------------------------------------------------------ 4. results: archive rows only
def test_results_links_come_from_the_archive_rows_only(client):
    from app import content
    for b in overview_blocks():
        assert 'thebluealliance.com/event' not in json.dumps(b['value']), b['key']
        assert 'frc-events' not in json.dumps(b['value']), b['key']
    assert content.DEFAULTS['calgames_results_url'] == ''
    rows = {r['year']: r for r in content.default_list('calgames_archive_years')}
    assert rows['2026']['tba_url'] == 'https://www.thebluealliance.com/event/2026cacg' and not rows['2026']['frc_events_url']
    assert 'frc-events.firstinspires.org/2025' in rows['2025']['frc_events_url']
    main = overview(client)
    assert 'thebluealliance.com' not in main and 'frc-events' not in main
    assert 'href="/calgames/2026"' in main and 'href="/calgames/2025"' in main   # the recaps carry the results


# ------------------------------------------------------------------ 5. registration, addresses, the draft figure, hosting
def test_registration_facts_without_fees_or_proposed_addresses(client):
    reg = section(overview(client), 'registration')
    t = plain(reg)
    for term in ('Order', 'Waitlist', 'Consent'):
        assert f'{term} ' in t
    assert '2027 to be confirmed' in t
    assert '$' not in t and 'fee' not in t.lower() and 'deadline' not in t.lower()
    assert 'href="/contact?topic=registration"' in reg
    assert 'mailto:' not in overview(client)                                     # every role address is still a proposal


def test_no_figure_from_a_draft_plan_and_sub_brand_anchors_work(client):
    main = overview(client)
    assert 'Matches per team' not in main and 'data-count-to="9"' not in main
    for anchor in ('registration', 'rules', 'volunteering'):
        assert f'id="{anchor}"' in main, anchor
    assert 'id="how"' not in main                                                # off: the CalGames bar has these links


def test_host_band_is_hidden_until_published(app, client):
    assert 'id="host"' not in overview(client)
    ac = admin_client(app)
    staff = main_html(ac.get('/calgames').get_data(as_text=True))
    host = section(staff, 'host')
    assert 'staff-hint' in host and 'Host CalGames at your school' in host and 'href="/contact?topic=calgames"' in host
    set_block(app, 'calgames_host_show', 'on')
    host = section(overview(app.test_client()), 'host')
    assert 'staff-hint' not in host and 'Two gyms: field and pits' in host


def test_host_toggle_is_a_publish_toggle_that_defaults_off():
    from app import content
    b = content.BY_KEY['calgames_host_show']
    assert b['type'] == 'toggle' and b['value'] == 'off' and b['label'].startswith('Publish')


# ------------------------------------------------------------------ copy rules on everything this package wrote
def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for row in value:
            yield from (str(v) for v in row.values())


def test_overview_copy_follows_the_house_rules():
    bad = []
    for b in overview_blocks():
        for s in [*_strings(b['value']), b.get('hint') or '', b['label']]:
            if re.search('[–—]|&mdash;|&ndash;', s):
                bad.append((b['key'], 'dash', s))
            if re.search(r'\b(colour|organisation|centre|cancelled|programme|licence|favourite|catalogue)\b', s, re.I):
                bad.append((b['key'], 'spelling', s))
            if re.search(r'(?<![<>/\w])FIRST(?!</em>)', s):
                bad.append((b['key'], 'FIRST not italic', s))
            # a list of three or more without the serial comma: "a, b and c"
            if re.search(r'\b\w+, [\w-]+(?: [\w-]+)? (?:and|or) \w+', s) and not re.search(r', (?:and|or) ', s):
                bad.append((b['key'], 'serial comma', s))
            if '!' in s:
                bad.append((b['key'], 'exclamation', s))
    assert not bad, bad


def test_word_budget_and_visuals(client):
    main = overview(client)
    body = re.sub(r'<(script|style)\b.*?</\1>', ' ', main, flags=re.S)
    body = re.sub(r'<span class="visually-hidden">.*?</span>', ' ', body, flags=re.S)
    words = [w for w in plain(body).split() if re.search(r'\w', w)]
    assert len(words) <= 370, len(words)
    assert main.count('icon-tile') >= 6 and 'media--art' in main


@pytest.mark.parametrize('key', ['calgames_watch_text', 'calgames_livestream_url', 'calgames_docs_url',
                                 'calgames_expect_items', 'calgames_registration_facts', 'calgames_host_show'])
def test_every_new_fact_is_editable_in_staff(key):
    from app import content
    b = content.BY_KEY[key]
    assert b['page'] == 'CalGames' and b['label']


def test_the_volunteer_shift_rule_is_stated_on_the_volunteer_page_only(client):
    """The shift requirement lives once, on Volunteer: CalGames and About keep a one-line pointer and a link."""
    main = overview(client)
    band = section(main, 'volunteering')
    assert 'Volunteer at CalGames' in band and 'href="/volunteer"' in band
    assert 'skip' not in plain(band) and 'lose a place' not in plain(main)
    about = client.get('/about').get_data(as_text=True)
    assert 'Each CalGames team fills a volunteer role' not in about and 'Shifts are mandatory' not in about
    # the About pointer: since the visual pass of 2026-11-12 (finding about-27) only the words "Volunteer page" carry
    # the link, not the whole sentence; either way the sentence stays one line that links to /volunteer
    assert re.search(r'See the <a href="/volunteer">Volunteer page</a>\.', about)


def test_the_2026_recap_says_four_team_alliances(client):
    """Owner copy rule: a compound modifier is hyphenated ("four-team alliances"), here and in the archive data."""
    html = client.get('/calgames/2026').get_data(as_text=True)
    assert 'Eight four-team alliances' in html and 'four team alliances' not in html
    data = (__import__('pathlib').Path(__file__).resolve().parent.parent / 'app' / 'data' / 'calgames_archive.json').read_text(encoding='utf-8')
    assert 'four team alliances' not in data
