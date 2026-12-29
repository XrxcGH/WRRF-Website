"""Final review pass on Contact, Safety and Reporting, Accessibility, the Privacy Policy, Search and the error pages.

Owner, 2026-11-29: "All text should be positive, information relevant and current, not too much text by itself on a
page (include graphics and images), make sure the animations are smooth and make the site feel alive."

What that pass changed on purpose, pinned so it does not drift back:
    Contact        the address card reads as a directory: one line says what a row does (the rows point at it, so
                   nothing is repeated row by row), and the "Proposed" chip with the Global note is its footnote;
                   "Who answers" says what WRRF is; the one-line rows rise into view like the cards above them.
    Privacy        the draft notice names no month (it went stale with it); the note about the addresses leads with
                   what a reader can do; the sections sit beside a picture, laid out by the band's own width.
    Accessibility  the target note keeps the fact (no audit) and turns it into an invitation, with no promise of an
                   audit; what to tell us about a barrier is three chips, not a sentence.
    Safety         911 stays first and blunt; the phone tile rings three times and stops (never with reduced motion).
    Search         results carry the color of their type and the icon of the part of the site they open; a search
                   that finds nothing says so once; the suggested words name no venue of a past event.
    Error pages    the small label above the heading is a block like every other visitor-facing word.
"""
from __future__ import annotations

import re
from pathlib import Path

from app import content
from page_support import main_html, set_list, visible_text

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / 'public' / 'assets' / 'css' / 'pages'
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November',
          'December')


def _css(name: str) -> str:
    return (PAGES / name).read_text(encoding='utf-8').replace('\r\n', '\n')


def _set(app, key, value):
    from app import cms_store
    with app.app_context():
        cms_store.save_block(key, value, None)


def _main(client, path, status=200):
    r = client.get(path)
    assert r.status_code == status, (path, r.status_code)
    return main_html(r.get_data(as_text=True))


# ================================================================================================ Contact
def test_contact_directory_says_what_a_row_does_once_and_keeps_the_proposal_as_a_footnote(client):
    body = _main(client, '/contact')
    card = body[body.index('contact-direct'):body.index('contact-info')]
    lead = content.DEFAULTS['contact_direct_pending_lead']
    assert card.count(lead) == 1 and 'id="contact-direct-lead"' in card
    assert card.count('aria-describedby="contact-direct-lead"') == 6        # every row points at the one line
    assert content.DEFAULTS['emails_form_button'] not in card               # not printed (hidden) in all six rows
    # order: the line, the rows, then the chip and the Global note (the one statement that no address is live)
    note = content.DEFAULTS['emails_pending_note']
    assert card.index('contact-direct-lead') < card.index('contact-methods') < card.index('contact-direct-chip') \
        < card.index(note)
    # the addresses stay proposals: plain text, no link to a mail program, no copy button
    assert 'mailto:' not in card and 'data-copy=' not in card and card.count('class="email-pending') == 6


def test_contact_directory_rows_still_say_where_they_go_when_the_line_is_blank(app, client):
    _set(app, 'contact_direct_pending_lead', '')
    card = _main(client, '/contact')
    card = card[card.index('contact-direct'):card.index('contact-info')]
    assert 'contact-direct-lead' not in card and 'aria-describedby' not in card
    assert card.count(f'<span class="visually-hidden">{content.DEFAULTS["emails_form_button"]}</span>') == 6


def test_contact_directory_line_and_footnote_leave_with_live_addresses(app, client):
    _set(app, 'emails_live', 'on')
    card = _main(client, '/contact')
    card = card[card.index('contact-direct'):card.index('contact-info')]
    assert content.DEFAULTS['contact_direct_pending_lead'] not in card and 'contact-direct-note' not in card
    assert card.count('href="mailto:') == 6 and card.count('data-copy="') == 6


def test_contact_facts_say_what_wrrf_is_and_wear_an_icon(client):
    rows = content.LISTS['contact_facts']
    assert rows[0] == {'term': 'Replies', 'text': 'We aim to answer within three business days.', 'icon': 'clock'}, \
        'the Replies row is also the reply promise in the confirmation email (app/mailer.py)'
    assert all('no paid staff' not in r['text'].lower() for r in rows)
    assert any('Volunteers. WRRF has no paid staff.' in old for old in content.SUPERSEDED['contact_facts'])
    body = _main(client, '/contact')
    facts = re.search(r'<dl class="facts facts--card contact-facts">(.*?)</dl>', body, re.S).group(1)
    assert facts.count('<dt><svg class="icon"') == len(rows)
    assert 'no paid staff' not in visible_text(body).lower()


def test_contact_fact_without_an_icon_still_renders(app, client):
    set_list(app, 'contact_facts', [{'term': 'Replies', 'text': 'We aim to answer within three business days.'}])
    facts = re.search(r'<dl class="facts facts--card contact-facts">(.*?)</dl>', _main(client, '/contact'), re.S).group(1)
    assert '<dt>Replies</dt>' in facts


def test_contact_one_line_rows_rise_into_view_and_answer_the_pointer(client):
    body = _main(client, '/contact')
    assert '<div class="contact-press contact-sponsor-line" data-reveal-on-scroll>' in body
    assert '<div class="contact-press" data-reveal-on-scroll>' in body
    assert re.search(r'@media \(prefers-reduced-motion: no-preference\) \{\s*\.contact-press:hover > \.icon-tile, '
                     r'\.contact-press:focus-within > \.icon-tile \{ transform:', _css('contact.css'))


# ================================================================================================ Privacy
def test_privacy_draft_notice_names_no_month_or_year():
    text = content.DEFAULTS['privacy_draft_text']
    assert not any(m in text for m in MONTHS) and not re.search(r'\b20\d\d\b', text), text
    assert any('November 2026' in old for old in content.SUPERSEDED['privacy_draft_text'])
    assert 'Board' in text and 'adopt' in text                      # still honest: a draft until the Board adopts it


def test_privacy_address_note_leads_with_what_a_reader_can_do(client):
    note = content.DEFAULTS['privacy_emails_note']
    assert note.lower().index('contact form') < note.lower().index('not active')
    assert 'The addresses in this policy are not active yet.' in content.SUPERSEDED['privacy_emails_note']
    assert note in visible_text(_main(client, '/privacy'))


def test_privacy_sections_sit_beside_a_picture_laid_out_by_the_band(app, client):
    body = _main(client, '/privacy')
    policy = body[body.index('id="policy"'):]
    aside = policy[policy.index('<aside class="privacy-aside"'):policy.index('</aside>')]
    img = re.search(r'<img\b[^>]*>', aside).group(0)
    assert 'art/card-4.svg' in img and 'alt=""' in img and 'aria-hidden="true"' in img    # brand artwork, decorative
    assert policy.index('privacy-aside') < policy.index('privacy-email-note') < policy.index('privacy-sections')
    assert '<div class="accordion-group privacy-sections" data-stagger>' in policy
    # the block that holds the picture is the one staff already had (it was defined and never drawn)
    assert content.BY_KEY['privacy_hero_image']['type'] == 'image' and 'privacy_hero_image_alt' in content.BY_KEY
    css = _css('privacy.css')
    assert '.privacy-policy > .container { container: privacy-policy / inline-size; }' in css
    wide = re.search(r'@container privacy-policy \(min-width: [\d.]+rem\) \{(.*?)\n\}', css, re.S).group(1)
    assert '.privacy-layout { grid-template-columns: minmax(0, 1fr) calc(76ch + 2 * var(--space-5));' in wide
    assert 'position: sticky' in wide
    assert not re.search(r'@media[^{]*-width[^{]*\{[^}]*\.privacy-(?:layout|aside)', css), 'no viewport breakpoint'
    # with live addresses the note leaves and the picture stays
    _set(app, 'emails_live', 'on')
    policy = _main(client, '/privacy')
    policy = policy[policy.index('id="policy"'):]
    assert 'privacy-email-note' not in policy and 'art/card-4.svg' in policy


# ================================================================================================ Accessibility
def test_accessibility_target_note_is_honest_inviting_and_promises_no_audit(client):
    note = content.DEFAULTS['accessibility_target_note']
    assert 'has not been audited' in note and 'report' in note
    low = note.lower()
    for word in ('certif', 'conform', 'complian', 'will be audited', 'planned', 'scheduled', 'upcoming audit', 'soon'):
        assert word not in low, word
    assert 'A target, not a certificate. This site has not been audited.' in content.SUPERSEDED['accessibility_target_note']
    assert note in visible_text(_main(client, '/accessibility'))


def test_accessibility_report_band_lists_what_to_tell_us_as_chips(app, client):
    points = content.LISTS['accessibility_report_points']
    assert [p['title'] for p in points] == ['The page', 'What you were trying to do', 'What got in the way']
    body = _main(client, '/accessibility')
    report = body[body.index('id="report"'):]
    chips = re.search(r'<ol class="trust-rule-list trust-tell-list">(.*?)</ol>', report, re.S).group(1)
    assert chips.count('<li>') == 3 and all(p['title'] in chips for p in points)
    assert content.DEFAULTS['accessibility_report_text'] in visible_text(report)
    assert '<div class="trust-conduct" data-stagger>' in report and 'href="/contact?topic=accessibility#message"' in report
    set_list(app, 'accessibility_report_points', [])
    assert 'trust-tell-list' not in _main(client, '/accessibility')


# ================================================================================================ Safety
def test_safety_keeps_911_first_and_the_ring_is_finite_and_optional(client):
    body = _main(client, '/safety')
    head = body[:body.index('id="report"')]
    assert re.search(r'<p class="trust-emergency-number"><a href="tel:911">911</a></p>', head)
    assert content.DEFAULTS['safety_emergency_text'] == 'Call first. Then find the event Safety Lead.'
    steps = content.LISTS['safety_report_steps']
    assert '911' in steps[0]['title'] and 'outside WRRF' in steps[1]['title'] and steps[2]['title'] == 'Tell WRRF'
    css = _css('trust.css')
    ring = css[css.index('.trust-emergency:not(.trust-target) > .icon-tile { position: relative; }'):css.index('/* the head cards answer')]
    motion = ring[ring.index('@media (prefers-reduced-motion: no-preference)'):]
    assert ring.count('animation:') == 4 and all(' 3;' in line for line in motion.splitlines() if 'animation:' in line), \
        'three turns, then still: nothing keeps moving beside the text'
    assert 'animation' not in ring[:ring.index('@media')], 'no ring outside the no-preference query'
    assert 'infinite' not in css
    for frames in re.findall(r'@keyframes trust-ring(?:-again)? \{(.*?)\}\s*\n', ring, re.S):
        assert 'transform' in frames and 'opacity' in frames and not re.search(r'\b(?:width|height|top|left|inset|margin)\b', frames)


def test_safety_sections_under_the_steps_rise_into_view(client):
    body = _main(client, '/safety')
    assert re.search(r'<div class="trust-tell trust-address[^"]*" id="tell-wrrf" data-reveal-on-scroll>', body)
    assert '<div class="trust-conduct" data-stagger>' in body


# ================================================================================================ Search
def test_search_results_carry_type_color_and_section_icon(client):
    body = _main(client, '/search?q=calgames')
    items = re.findall(r'<li class="result-item search-result[^"]*" data-type="(\w+)">\s*<span class="icon-tile icon-tile--([a-z-]+)"', body)
    assert items and {t for t, _ in items} >= {'page', 'event'}
    colors = {'page': 'purple', 'event': 'gold', 'person': 'green', 'document': 'green-tint'}
    assert all(kind == colors[t] for t, kind in items), items
    # a page result wears the icon of its section: the CalGames page shows the trophy, not a document
    first = re.search(r'<li class="result-item search-result[^"]*" data-type="page">(.*?)</li>', body, re.S).group(1)
    assert 'href="/calgames' in first
    trophy = re.search(r'<path d="M8 4h8v6a4 4 0 0 1-8 0z', first)
    assert trophy, 'the trophy icon of the CalGames section'
    css = _css('search.css')
    assert '.search-result:focus-within { box-shadow: var(--shadow-2); border-color: var(--line-strong); }' in css


def test_search_that_finds_nothing_says_so_once(client):
    html = client.get('/search?q=zzzqqqxyz').get_data(as_text=True)
    body = main_html(html)
    text = visible_text(body)
    assert content.DEFAULTS['search_empty_title'] in text and text.count('zzzqqqxyz') == 1
    assert '0 results' not in text and content.DEFAULTS['search_intro'] in text
    assert 'value="zzzqqqxyz"' in body                                 # the words stay in the box to be edited


def test_suggested_searches_are_evergreen_and_each_finds_something(client):
    labels = [r['label'] for r in content.LISTS['search_suggestions']]
    assert 'Woodside' not in labels and 'Workshops' in labels
    assert any('Woodside' in old and '"Volunteer"' in old for old in content.SUPERSEDED['search_suggestions'])
    for label in labels:
        body = _main(client, '/search?q=' + label)
        assert 'class="result-item search-result' in body, f'"{label}" finds nothing'


# ================================================================================================ Error pages
def test_error_page_label_is_a_block(app, client):
    assert content.BY_KEY['error_eyebrow']['page'] == 'Search and errors' and content.DEFAULTS['error_eyebrow'] == 'Error'
    body = _main(client, '/no-such-page-here', status=404)
    assert '<p class="eyebrow">Error 404</p>' in body
    _set(app, 'error_eyebrow', 'Detour')
    assert '<p class="eyebrow">Detour 404</p>' in _main(client, '/no-such-page-here', status=404)
