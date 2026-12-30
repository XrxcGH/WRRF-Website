"""Regression tests for the visual pass on Volunteer, Contact, Search, the printable flyer and the mailing-list button
(findings VC-01 to VC-25 and fv-trust-hidden-11). Rendered checks use the test client; layout rules that only a browser
can measure are pinned as static checks on the stylesheets."""
from __future__ import annotations

import re
from pathlib import Path

from conftest import get_csrf
from page_support import main_html, set_list, visible_text
from clock_support import freeze_today

ROOT = Path(__file__).resolve().parent.parent
CSS = ROOT / 'public' / 'assets' / 'css'
RULE = re.compile(r'(?m)^[ \t]*([^{}@/\s][^{}]*)\{([^{}]*)\}')
COMMUNITY = 'https://groups.google.com/g/wrrf-community'


def _css(name: str) -> str:
    path = CSS / name if name == 'styles.css' else CSS / 'pages' / name
    return path.read_text(encoding='utf-8').replace('\r\n', '\n')


def _rule(css: str, selector: str) -> str:
    """The declarations of the first rule whose selector list contains `selector` exactly."""
    for m in RULE.finditer(css):
        if selector in [s.strip() for s in m.group(1).split(',')]:
            return m.group(2)
    raise AssertionError(f'no rule for {selector}')


def _page(client, path):
    r = client.get(path)
    assert r.status_code == 200, (path, r.status_code)
    return r.get_data(as_text=True)


def _set(app, key, value):
    from app import cms_store
    with app.app_context():
        cms_store.save_block(key, value, None)


# ------------------------------------------------------------------------------------------- VC-01, VC-17, VC-19, VC-25
def test_vc01_quick_link_cards_never_divide_past_three_in_the_capped_state_column(client):
    """Six cards in one row inside the 960px state column were 137px wide at 1920 and broke words mid-syllable."""
    body = main_html(_page(client, '/search'))
    assert 'class="grid grid--min-sm grid--max-3 search-links-grid"' in body
    assert '--tile-max-cols: 3' in _rule(_css('styles.css'), '.grid--max-3')      # the fluid tile engine's ceiling
    css = _css('search.css')
    width = re.search(r'max-width: min\(100%, (\d+)ch\)', _rule(css, '.search-state'))
    assert width and int(width.group(1)) >= 100          # three cards across keep at least 300px each
    # Fluid tiles (November 2026): "two across up to 959px" was a viewport rule through the old --cap. The cards now
    # declare the text column that keeps "Dates, rules, and registration" on one line, and the engine seats as many
    # as fit the box: no breakpoint and no --cap.
    grid = _rule(css, '.search-links-grid')
    assert '--tile-text: 22ch' in grid and '--tile-chrome: calc(2 * var(--pad-card))' in grid
    assert '--cap' not in css and '@media (max-width: 959.98px)' not in css


def test_search_states_second_round_chips_rows_and_field(client):
    """Found on the screenshots after the first fixes: six chips in three rows of two at 2560 (a 26rem cap), 136px
    link cards on phones whose text took three lines, and a placeholder cut to "Search WRF" at 320."""
    css = _css('search.css')
    chips = _rule(css, 'ul.search-suggest-list')
    for declaration in ('display: block', 'text-align: center', 'text-wrap: balance', 'max-width: 100%'):
        assert declaration in chips, declaration
    assert 'rem' not in chips and 'flex' not in chips            # no fixed cap: the browser balances the rows
    chip = _rule(css, 'ul.search-suggest-list > li')
    assert 'display: inline-block' in chip and 'vertical-align: top' in chip
    assert 'margin: calc(var(--space-3) / 2) calc(var(--space-1) / 2)' in chip       # rows sit 12px apart
    # Fluid tiles (November 2026): "one card per row" was a phone breakpoint (max-width: 599.98px, --cap: 1). It is
    # now the state in which two cards no longer fit their box: a container query that repeats the engine's sum.
    phone = re.search(r'@container search-links \(width < calc\(44ch \+ [^\n]*\) \{\n  \.search-links-grid \{ --tile-max-cols: 1;(.*?)\n\}', css, re.S)
    assert phone, 'a box too narrow for two cards: one quick-link card per row'
    assert '.search-links { container: search-links / inline-size; }' in css
    assert 'grid-template-columns: auto minmax(0, 1fr)' in phone.group(1)
    assert '.search-link-card > .icon-tile { grid-row: 1 / span 2; }' in phone.group(1)
    assert 'min-height: 0' in _rule(css, '.search-link-card .card-link')             # the whole card is the link
    narrow = re.search(r'@media \(max-width: 359\.98px\) \{([^\n]*)\}', css).group(1)
    assert 'padding-inline: var(--space-2)' in narrow and 'font-size: var(--fs-base)' in narrow
    body = main_html(_page(client, '/search'))
    assert body.count('<li><a class="chip-filter"') == 6


def test_search_snippets_wrap_greedily_with_no_anti_widow_glue(app, client):
    """Fluid tiles (November 2026, tile rules R3 and R4.3, verifier finding VB-01). A snippet sits inside a result tile,
    so it wraps greedily: a line breaks only when the next word does not fit. This test used to pin no_widow(), which
    glued the last two words of every snippet with a no-break space so a snippet never ended on one word; that pushed
    a word that fitted down to the next line (CalGames 2026 at 1180 and 2560 broke after "Sunday" with room for "the"),
    the same early wrap text-wrap: pretty caused on the Judge card. A one-word last line is acceptable inside tiles, so
    the anti-widow glue is retired. Semantic glue in the source text (Team 254, AB 506, Session 2, , Inc.) is not
    anti-widow and may still reach a snippet."""
    import app.search as search_mod
    assert not hasattr(search_mod, 'no_widow')
    semantic = re.compile(r'(?:\b(?:Team|AB|Sessions?|Blocks?|Day|Part|Step)\u00a0\d|,\u00a0Inc\b|\d\u00a0(?:[AaPp]\.?[Mm]\.?))')
    seen = 0
    with app.test_request_context('/search'):
        for q in ('calgames', 'conference', 'volunteer', 'first', 'robotics', 'documents', 'team', 'school'):
            for r in search_mod.search(q, include_staff_docs=True):
                html = str(r['snippet_html'])
                seen += 1
                assert html.count('\u00a0') == len(semantic.findall(html)), (q, html)
    assert seen > 20
    body = main_html(_page(client, '/search?q=calgames'))
    snippets = re.findall(r'<p class="result-snippet">(.*?)</p>', body, re.S)
    assert snippets
    for snippet in snippets:
        text = re.sub(r'<[^>]*>', '', snippet)
        if len(text.split()) >= 4:                       # the last two words are joined by an ordinary space
            assert re.search(r'\S \S+\s*$', text), snippet
            assert '&nbsp;' not in snippet[-40:] and '&#160;' not in snippet[-40:], snippet
    # the result tile wraps greedily: no pretty or balance on the snippet
    assert 'text-wrap' not in _rule(_css('search.css'), '.result-snippet')


def test_vc17_suggested_search_chips_are_title_case(client):
    from app import content
    labels = [r['label'] for r in content.LISTS['search_suggestions']]
    assert labels and all(w[0].isupper() for label in labels for w in label.split()), labels
    assert content.SUPERSEDED.get('search_suggestions')            # sites on the old mixed-case default follow
    body = main_html(_page(client, '/search'))
    assert 'Volunteer</a>' in body and 'volunteer</a>' not in body


def test_vc19_one_destination_is_listed_once_and_titles_keep_one_color(app):
    from app import search as site_search
    with app.test_request_context('/search?q=calgames'):
        results = site_search.search('calgames')
    seen = {}
    for r in results:
        key = (r['url'], r['title'].strip().lower())
        assert key not in seen, f'{r["title"]} is listed as {seen[key]} and as {r["type_key"]}, both to {r["url"]}'
        seen[key] = r['type_key']
    titles = [r['title'] for r in results]
    assert titles.count('CalGames 2026') <= 1 and titles.count('CalGames 2025') <= 1
    assert '.result-title mark { color: inherit; }' in _css('search.css')      # only the background marks the match


def test_vc25_search_art_steps_out_of_the_text_on_phones_and_inc_stays_with_forum(client):
    css = _css('search.css')
    phone = re.search(r'@media \(max-width: 599\.98px\) \{ \.search-head > \.search-head-art \{([^}]*)\}', css)
    assert phone and 'width: min(46%, 190px)' in phone.group(1) and 'inset-block: var(--space-4) auto' in phone.group(1)
    body = main_html(_page(client, '/contact'))
    address = re.search(r'<address>(.*?)</address>', body, re.S).group(1)
    assert 'Forum, Inc.' in address or 'Forum,&nbsp;Inc.' in address or 'Forum,&#160;Inc.' in address


# ------------------------------------------------------------------------------------------- VC-02, VC-07
def test_vc07_proposed_addresses_are_quiet_rows_that_open_the_form(client):
    body = main_html(_page(client, '/contact'))
    card = body[body.index('contact-direct'):body.index('contact-info')]
    assert 'data-copy=' not in card and 'mailto:' not in card                 # nothing to copy or click through to
    assert '<span class="chip chip--soon contact-direct-chip">Proposed</span>' in card
    # Final review pass: what a row does is said ONCE, in a line above the rows that every row points at
    # (aria-describedby), instead of a hidden "Use the contact form" printed in all six rows. The "Proposed" chip and
    # the Global note are the footnote under the rows.
    from app import content
    lead = content.DEFAULTS['contact_direct_pending_lead']
    assert f'<p class="contact-direct-lead" id="contact-direct-lead">{lead}</p>' in card and 'form' in lead
    rows = re.findall(r'<a class="contact-method-link" href="([^"]+)" aria-describedby="contact-direct-lead">(.*?)</a>',
                      card, re.S)
    assert [h for h, _ in rows] == [f'/contact?topic={k}#message' for k in
                                    ('general', 'calgames', 'registration', 'conference', 'volunteer', 'sponsor')]
    for _href, inner in rows:
        assert 'class="email-pending contact-method-email"' in inner and 'Use the contact form' not in inner
    assert card.index('contact-direct-lead') < card.index('contact-methods') < card.index('contact-direct-chip')
    css = _css('contact.css')
    pending = _rule(css, '.contact-methods--pending .contact-method-email')
    assert 'font-weight: 400' in pending and 'color: var(--slate)' in pending  # not the bold purple of a link


def test_vc07_a_row_link_picks_its_topic(client):
    body = main_html(_page(client, '/contact?topic=registration'))
    assert re.search(r'id="topic-registration" value="Team registration" checked', body)


def test_vc02_live_addresses_come_back_with_copy_buttons_and_room_on_narrow_phones(app, client):
    _set(app, 'emails_live', 'on')
    body = main_html(_page(client, '/contact'))
    card = body[body.index('contact-direct'):body.index('contact-info')]
    assert card.count('data-copy="') == 6 and 'href="mailto:registration@wrrf.org"' in card
    assert 'contact-method-link' not in card and 'contact-methods--pending' not in card and 'Proposed' not in card
    assert card.count('contact-method-copy') == 6
    css = _css('contact.css')
    narrow = re.search(r'@container contact-aside \(max-width: 339\.98px\) \{(.*?)\n\}', css, re.S).group(1)
    assert 'grid-template-areas: "icon label copy" "icon mail mail"' in narrow      # the address gets the whole row
    assert 'container: contact-aside / inline-size' in _rule(css, '.contact-aside')


# ------------------------------------------------------------------------------------------- VC-03, VC-04
def _chips(body):
    return re.findall(r'<label class="(contact-topic-chip[^"]*)" for="topic-([^"]+)">(.*?)</label>', body, re.S)


def _rows_on_the_narrowest_phone(chips):
    """Lay the chips out two across, a wide one on its own row; returns the rows as lists of topic keys."""
    rows, row = [], []
    for cls, key, _inner in chips:
        if 'contact-topic-chip--wide' in cls:
            if row:
                rows.append(row)
            rows.append([key])
            row = []
            continue
        row.append(key)
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return rows


def test_vc03_topic_rows_start_at_the_left_edge_and_a_pick_never_changes_a_chip_width(client):
    css = _css('contact.css')
    assert 'justify-content: flex-start' in _rule(css, '.contact-topic-grid')
    chips = _chips(main_html(_page(client, '/contact')))
    assert len(chips) == 11
    for _cls, key, inner in chips:
        # the topic icon and the tick sit in one slot: two icons, the tick last
        slot = re.search(r'<span class="contact-topic-icon">(.*?)</span>', inner, re.S).group(1)
        assert slot.count('<svg') == 2 and 'contact-topic-tick' in slot.split('<svg')[2], key
    assert 'grid-area: 1 / 1' in _rule(css, '.contact-topic-icon > .icon')
    assert 'opacity: 0' in _rule(css, '.contact-topic-tick')
    assert '.contact-topic-chip::after' not in css               # the old tick widened the picked chip


def test_vc04_phone_topics_are_two_across_and_no_chip_sits_beside_an_empty_cell(app, client):
    css = _css('contact.css')
    phone = re.search(r'@container contact-form \(max-width: 519\.98px\) \{(.*?)\n\}', css, re.S).group(1)
    assert 'grid-template-columns: repeat(2, minmax(0, 1fr))' in phone and 'gap: var(--space-2)' in phone
    assert re.search(r'@container contact-form \(max-width: 339\.98px\) \{\s*\.contact-topic-chip--wide \{ grid-column: 1 / -1; \}', css)
    # RC2-12 replaced the "last odd chip spans the row" rule that stood here: from 340px the row is a flex row whose
    # chips ask for half and never go under their one-line width, so the browser gives a whole row to a lone last chip
    # AND to any label half a row cannot hold (tests/test_public_polish_rc2.py holds the details)
    wider = re.search(r'@container contact-form \(min-width: 340px\) and \(max-width: 519\.98px\) \{(.*?)\n\}', css, re.S).group(1)
    assert '.contact-topic-grid { display: flex; }' in wider and 'flex: 1 1 calc(50%' in wider
    assert 'nth-of-type(odd)' not in css
    chips = _chips(main_html(_page(client, '/contact')))
    rows = _rows_on_the_narrowest_phone(chips)
    wide = {key for cls, key, _ in chips if 'contact-topic-chip--wide' in cls}
    # the labels half a row cannot hold on one or two lines ("Media or photo removal" took three lines at 320)
    assert {'accessibility', 'photos'} <= wide
    assert all(len(r) == 2 or r[0] in wide for r in rows), rows
    # eleven full-width bars before the pass. Eight since the second round: the photo-removal chip (and the short
    # chip stranded before it) take whole rows at 320, which costs one row and no height (five 44px rows, no 80px one)
    assert len(rows) <= 8
    assert [k for r in rows for k in r] == [key for _, key, _ in chips]     # written order is kept
    # a long label in the middle of an odd run, and an odd number of short ones
    set_list(app, 'contact_form_topics', [
        {'label': 'One', 'key': 'one'}, {'label': 'A very long topic label for the form', 'key': 'long'},
        {'label': 'Two', 'key': 'two'}, {'label': 'Three', 'key': 'three'}, {'label': 'Four', 'key': 'four'}])
    chips = _chips(main_html(_page(client, '/contact')))
    rows = _rows_on_the_narrowest_phone(chips)
    wide = {key for cls, key, _ in chips if 'contact-topic-chip--wide' in cls}
    assert wide == {'one', 'long', 'four'} and rows == [['one'], ['long'], ['two', 'three'], ['four']]


def test_contact_form_fields_pair_up_beside_the_aside_and_pending_rows_stay_compact():
    """At 1024 the form card is 483px inside, 13px short of two shared 240px fields, so four fields stacked and the
    form ran 200px past the aside. On phones each proposed address kept the 44px height of a live mail link."""
    css = _css('contact.css')
    assert re.search(r'@container contact-form \(min-width: 500px\) \{ \.contact-form \.field-row '
                     r'\{ grid-template-columns: repeat\(2, minmax\(0, 1fr\)\); \} \}', css)
    assert 'container: contact-form / inline-size' in _rule(css, '.contact-form-col')
    assert 'min-height: 0' in _rule(css, '.contact-methods--pending .contact-method-email')


# ------------------------------------------------------------------------------------------- VC-05
def test_vc05_sent_panel_hugs_its_content_and_breaks_between_sentences(client):
    css = _css('contact.css')
    sent = _rule(css, '.contact-form-col > .form-sent')
    assert 'flex: none' in sent and 'flex: 1' not in css.split('/* after sending')[1].split('/* Windows')[0]
    # tile rule R3 (tests/test_fluid_tiles.py): the message wraps greedily, so its sentences are plain inline text
    assert '.form-sent-sentence {' not in css
    assert 'text-wrap' not in _rule(css, '.form-sent-text') and '44ch' not in _rule(css, '.form-sent-text')
    for path, form, extra in (('/contact', 'contact', {'topic': 'General question'}),
                              ('/volunteer', 'volunteer', {'topic': 'CalGames, judging'})):
        token = get_csrf(client, path)
        data = {'_csrf': token, 'form': form, 'name': 'Ada Lovelace', 'email': 'ada@example.org',
                'message': f'Hello from the {form} form.'}
        data.update(extra)
        r = client.post('/contact', data=data)
        assert r.status_code == 302, r.status_code
        html = _page(client, path)
        text = re.search(r'<p class="form-sent-text">(.*?)</p>', html, re.S).group(1)
        sentences = re.findall(r'<span class="form-sent-sentence">(.*?)</span>', text)
        assert len(sentences) == 2 and sentences[1] == 'We will be in touch soon.', sentences
        assert all(s.endswith('.') for s in sentences)


# ------------------------------------------------------------------------------------------- VC-06
FORMS = (('/contact', 'contact', 'contact-form', {'name': 'c-name', 'email': 'c-email', 'message': 'c-message'}),
         ('/volunteer', 'volunteer', 'signup-form', {'name': 'v-name', 'email': 'v-email', 'topic': 'v-topic',
                                                     'message': 'v-message'}))
SENTENCES = {'name': 'Enter your name.', 'email': 'Enter a valid email address, like name@example.org.',
             'topic': 'Choose a topic from the list.', 'message': 'Write a message.'}
# The sign-up form's menu is not a list of topics and its message box asks about availability, so both have their
# own sentences (review item RC1-12: "Tell us about your availability: Write a message." read as two requests).
OWN_SENTENCES = {'volunteer': {'topic': 'Choose one from the list.', 'message': 'Add your dates or a short note.'}}


def _sentence(which, field):
    return OWN_SENTENCES.get(which, {}).get(field, SENTENCES[field])


def test_vc06_the_browser_check_uses_the_editable_sentences_and_the_form_title(client):
    for path, which, form_id, ids in FORMS:
        html = _page(client, path)
        form = re.search(rf'<form[^>]*id="{form_id}".*?</form>', html, re.S).group(0)
        assert 'data-error-title="Please check the form"' in form[:400]
        for field, fid in ids.items():
            tag = re.search(rf'<(?:input|select|textarea) id="{fid}"[^>]*>', form).group(0)
            assert f'data-error-required="{_sentence(which, field)}"' in tag, (path, field, tag)
            assert ('data-error-format=' in tag) == (field == 'email'), tag
            assert 'aria-invalid' not in tag
    js = (ROOT / 'public' / 'assets' / 'js' / 'main.js').read_text(encoding='utf-8')
    assert "getAttribute('data-error-required')" in js and "getAttribute('data-error-title')" in js


def test_vc06_the_server_check_prints_the_same_sentences_linked_to_the_fields(client):
    for path, which, form_id, ids in FORMS:
        token = get_csrf(client, path)
        r = client.post('/contact', data={'_csrf': token, 'form': which, 'name': '', 'email': 'abc', 'message': ''})
        assert r.status_code == 400
        html = r.get_data(as_text=True)
        box = re.search(r'<div class="error-summary form-errors"[^>]*>.*?</div>', html, re.S).group(0)
        assert 'data-focus-on-load' in box and 'tabindex="-1"' in box and 'id="form-errors"' in box
        assert 'Please check the form' in box
        label = {'name': 'Name', 'email': 'Email'}
        for field in ('name', 'email'):
            assert f'<a href="#{ids[field]}">{label[field]}: {SENTENCES[field]}</a>' in box, box
        assert f'<a href="#{ids["message"]}">' in box and f'{_sentence(which, "message")}</a>' in box
        assert ('Write a message.' in box) == (which == 'contact')
        form = re.search(rf'<form[^>]*id="{form_id}".*?</form>', html, re.S).group(0)
        assert 'action="/contact#form-errors"' in form[:300]            # the page comes back with the box in view
        for field in ('name', 'email', 'message'):
            tag = re.search(rf'<(?:input|textarea) id="{ids[field]}"[^>]*>', form).group(0)
            assert 'aria-invalid="true"' in tag, tag
        assert form.count('<p class="field-error">') >= 3
        assert f'<p class="field-error">{SENTENCES["name"]}</p>' in form
    js = (ROOT / 'public' / 'assets' / 'js' / 'main.js').read_text(encoding='utf-8')
    # the focus (and the scroll that comes with it) waits until tabs and the other features have settled the layout
    assert re.search(r"feature\('focus-on-load', function \(\) \{\s*var node = \$\('\[data-focus-on-load\]'\);\s*"
                     r"if \(node\) win\.setTimeout\(function \(\) \{ node\.focus\(\); \}, 0\);", js)


def test_vc06_staff_edit_one_sentence_for_both_checks(app, client):
    _set(app, 'contact_error_name', 'Tell us your name.')
    html = _page(client, '/volunteer')
    assert 'data-error-required="Tell us your name."' in html
    token = get_csrf(client)
    r = client.post('/contact', data={'_csrf': token, 'form': 'contact', 'name': '', 'email': 'ada@example.org',
                                      'topic': 'General question', 'message': 'Hi'})
    assert r.status_code == 400
    html = r.get_data(as_text=True)
    assert '<a href="#c-name">Name: Tell us your name.</a>' in html and 'Enter your name.' not in html
    assert 'data-error-required="Tell us your name."' in html


def test_vc06_field_errors_know_their_field():
    from app.routes.contact import ERROR_DEFAULTS, FieldError
    e = FieldError('Enter your name.', 'name')
    assert e == 'Enter your name.' and e.field == 'name' and isinstance(e, str)
    from app import content
    for name, text in ERROR_DEFAULTS.items():
        assert content.DEFAULTS[f'contact_error_{name}'] == text


# ------------------------------------------------------------------------------------------- VC-08, VC-10, VC-24
def test_vc08_conference_tab_lists_the_roles_on_the_workshop_series_form(client, monkeypatch):
    freeze_today(monkeypatch)       # before the Workshop Series: its sign-up cards are on the page
    from app import content
    roles = [r['title'] for r in content.LISTS['volunteer_roles_conference']]
    assert roles == ['Workshop Instructor', 'Setup Crew Member', 'Welcome Staff Member']       # owner, 2026-11-11
    old = content.SUPERSEDED['volunteer_roles_conference']
    assert any('Room Host' in v and 'Food and Logistics' in v for v in old)                     # old sites follow
    body = main_html(_page(client, '/volunteer'))
    panel = body[body.index('id="roles-conference"'):body.index('id="roles-year"')]
    assert panel.count('class="card vol-role"') == 3 and 'Photography' not in panel
    assert panel.index('vol-series') < panel.index('Workshop Instructor')
    stats = re.findall(r'<span class="stat-number"[^>]*>(.*?)</span>', body)
    assert '14' in stats                                                                        # counted, not typed


def test_vc10_faq_and_role_card_name_the_same_days():
    # Owner, 2026-11-13: load-in is Thursday night and Friday, load-out is Sunday night. The days now live in ONE list
    # (volunteer_loadin); the role card names them in short and the answer links to the list instead of repeating
    # them (it used to say "Friday" and "Sunday", and before that "Thursday field build"). Pinned in full by
    # tests/test_schedule_single_source.py.
    from app import content
    answer = next(r['answer'] for r in content.LISTS['faq_items'] if r['question'] == 'Where is help needed most?')
    card = next(r['text'] for r in content.LISTS['volunteer_roles_calgames'] if r['title'] == 'Load-In and Load-Out')
    assert 'Thursday night' in card and 'Friday' in card and 'Sunday night' in card
    assert 'href="/volunteer#load-in"' in answer
    assert not any(day in answer for day in ('Thursday', 'Friday', 'Sunday'))
    old = content.SUPERSEDED['faq_items']
    assert any('Thursday field build' in v for v in old) and any('the Friday load-in and the Sunday evening' in v for v in old)


def test_vc24_card_title_calendar_link_and_outbound_cues(app, client, monkeypatch):
    freeze_today(monkeypatch)       # before the Workshop Series: its sign-up cards are on the page
    from app import cms_store, content
    assert content.DEFAULTS['volunteer_screening_title'].replace(' ', ' ') == 'Youth Protection and AB 506'
    assert content.DEFAULTS['volunteer_aside_calendar_text'] == ''
    for key, old in (('volunteer_screening_title', 'Students and AB 506'), ('volunteer_aside_calendar_text', 'Calendar')):
        assert old in content.SUPERSEDED[key]
    with app.app_context():
        cms_store.save_list('maillists', [{'label': 'WRRF Community Group', 'description': 'News.', 'group_address': '',
                                           'join_url': COMMUNITY, 'audience': '', 'show_on': 'home, volunteer, footer',
                                           'button': 'Join the community group'}], None)
    body = main_html(_page(client, '/volunteer'))
    aside = body[body.index('class="vol-aside"'):]
    email_card = aside[aside.index('vol-email'):aside.index('join-lists')]
    assert 'href="/calendar"' not in email_card                    # a calendar link did not answer "Have a question?"
    # outbound buttons: the external icon and a spoken note; the form button keeps no sliding arrow
    series = re.search(r'<article class="card card--accent-gold vol-series">.*?</article>', body, re.S).group(0)
    button = re.search(r'<a class="([^"]*)" href="https://docs\.google\.com/forms/[^"]*"[^>]*>(.*?)</a>', series, re.S)
    assert button and 'btn--arrow' not in button.group(1)
    assert '<span class="visually-hidden"> (opens Google Forms)</span>' in button.group(2) and '<svg' in button.group(2)
    join = re.search(rf'<a class="[^"]*" href="{re.escape(COMMUNITY)}"[^>]*>(.*?)</a>', aside, re.S).group(1)
    assert '<span class="visually-hidden"> (opens Google Groups)</span>' in join and join.count('<svg') == 1
    # Changed with the owner's "Join the mailing list" (one label for every join button): the row saved above still
    # carries button words of its own, and they are no longer read.
    assert join.strip().startswith(content.DEFAULTS['layout_footer_join'])    # the mail icon is for buttons that stay on the site
    assert 'Join the community group' not in body
    # the link comes back when staff type its words
    _set(app, 'volunteer_aside_calendar_text', 'See the calendar')
    assert '<a class="btn btn--ghost btn--sm btn--arrow" href="/calendar">See the calendar</a>' in _page(client, '/volunteer')


# ------------------------------------------------------------------------------------------- VC-11, VC-21
def test_vc11_the_two_aside_cards_share_one_card_variant(app, client):
    from app import cms_store
    with app.app_context():
        cms_store.save_list('maillists', [{'label': 'WRRF Community Group', 'description': 'News.', 'group_address': '',
                                           'join_url': COMMUNITY, 'audience': '', 'show_on': 'volunteer', 'button': ''}], None)
    body = main_html(_page(client, '/volunteer'))
    aside = body[body.index('class="vol-aside"'):]
    assert 'class="card card--accent-green card--compact vol-email"' in aside
    email_head = re.search(r'<div class="vol-email-head">(.*?)</div>', aside, re.S).group(1)
    join_head = re.search(r'<div class="join-card-head">(.*?)</div>', aside, re.S).group(1)
    assert 'icon-tile--sm' in email_head and 'icon-tile--sm' in join_head
    email = _rule(_css('volunteer.css'), '.vol-email')
    join = _rule(_css('collateral.css'), '.join-card--compact')
    for declaration in ('gap: var(--space-3)', 'padding: var(--space-4)'):
        assert declaration in email and declaration in join
    assert 'padding-block-start: 0' in _rule(_css('collateral.css'), '.join-card--compact .card-actions')


def test_tablet_aside_cards_share_a_row():
    """At 768 the aside sits under the form: two 706px cards, each around one small button, stacked. The cards share
    a row whenever the aside itself can give each a 36ch column (tile rule R2: the aside's width decides, where a
    640 to 900px viewport rule used to), and stack in the narrow column beside the form."""
    css = _css('volunteer.css')
    aside = _rule(css, '.vol-aside')
    assert 'grid-template-columns: repeat(auto-fit, minmax(min(100%, 36ch), 1fr))' in aside
    assert not re.search(r'@media[^{]*\{\s*\.vol-aside \{ grid-template-columns', css)
    # the callout, and a question card with no mailing-list card beside it, keep the whole row
    assert '.vol-aside > .vol-teams, .vol-aside > .vol-email:last-child { grid-column: 1 / -1; }' in css


def test_vc21_role_cards_keep_one_width_and_a_short_last_row_is_centered(client):
    body = main_html(_page(client, '/volunteer'))
    assert body.count('<div class="grid grid--center">') == 3                   # one per tab
    styles = _css('styles.css')
    assert 'flex-grow: 0' in _rule(styles, '.grid--center > *')
    # the columns follow the tab panel (fluid tile engine): a 32ch text column per card, four at most; the viewport
    # ceilings (--cap: 3 from 960px, 4 from 1600px) that squeezed "Interview teams and choose awards." are gone
    css = _css('volunteer.css')
    roles = _rule(css, '.vol-panel > .grid')
    assert '--tile-text: 32ch' in roles and '--tile-max-cols: 4' in roles
    assert '--cap' not in css and '--cols' not in css


# ------------------------------------------------------------------------------------------- VC-12, VC-13, VC-14, VC-22
def test_vc12_same_level_headings_on_contact_share_one_look(app, client):
    body = main_html(_page(client, '/contact'))
    assert '<h2 id="language-title" class="text-center language-help-title">' in body     # no italic "h3" look
    assert 'font-size: var(--fs-h3)' in _rule(_css('contact.css'), '.language-help-title')
    kit = _rule(_css('trust.css'), '.trust-kit .trust-kit-title')
    for declaration in ('font-size: var(--fs-h4)', 'font-style: normal', 'color: var(--purple)'):
        assert declaration in kit


def test_press_kit_titles_keep_one_gap_above_their_text():
    css = _css('trust.css')
    assert 'margin: 0' in _rule(css, '.trust-kit .trust-boilerplate > .trust-kit-title')    # 12px, not 12px + 12px
    assert 'gap: var(--space-3)' in _rule(css, '.trust-boilerplate')
    assert 'margin: 0 0 var(--space-3)' in _rule(css, '.trust-kit .trust-kit-title')


def test_vc13_vc14_safety_callout_rhythm_and_wide_screen_rows():
    css = _css('contact.css')
    copy = _rule(css, '.contact-safety-copy')
    assert 'display: grid' in copy and 'gap: var(--space-2)' in copy          # 8px plus the title's 4px: 12px
    assert 'margin-bottom: var(--space-1)' in _rule(css, '.contact-safety-copy .callout-title')
    # the callout is the measure (tile rule R3): no cap on its text, and the shared row width is in font units at every
    # width (it follows the type and the room the row has, not a 1600px breakpoint)
    assert 'max-width' not in copy and 'flex: 1 1 32ch' in copy
    assert '@media (min-width: 1600px)' not in css
    assert '--contact-row: calc(64ch + 26rem)' in _rule(css, '.contact-main')
    row = re.search(r'\.contact-safety, \.contact-press \{([^}]*)\}', css).group(1)    # the shared row width of both rows
    assert 'max-width: clamp(var(--contact-row),' in row and 'margin-inline: auto' in row


def test_vc22_logo_previews_have_one_size_and_cards_one_width():
    css = _css('trust.css')
    img = _rule(css, '.trust-logo-preview img')
    assert 'max-width: 220px' in img and 'height: 96px' in img and 'object-fit: contain' in img
    kit = (ROOT / 'app' / 'templates' / 'pages' / '_presskit.html').read_text(encoding='utf-8')
    assert '<ul class="grid grid--center trust-logos">' in kit


# ------------------------------------------------------------------------------------------- VC-16
def test_vc16_hyphenated_words_never_break_after_the_hyphen(client):
    vol = main_html(_page(client, '/volunteer'))
    assert 'We send a <span class="nowrap">one-page</span> role card.' in vol
    contact = main_html(_page(client, '/contact'))
    assert '<span class="nowrap">built-in</span> translation.' in contact
    assert 'white-space: nowrap' in _rule(_css('styles.css'), '.nowrap')


# ------------------------------------------------------------------------------------------- VC-23, fv-trust-hidden-11
def test_vc23_flyer_lede_uses_the_sheet_text_width():
    css = _css('collateral.css')
    lead = _rule(css, '.sheet-lead')
    assert 'margin-inline: 0 calc(-1 * var(--sheet-corner))' in lead and 'max-width' not in lead
    assert 'padding-inline-end: var(--sheet-corner)' in _rule(css, '.sheet-head')
    assert '.sheet { --sheet-corner: clamp(40px, 10vw, 96px); }' in css


def test_half_page_flyers_share_the_paper_equally_so_the_cut_line_is_centered():
    css = _css('collateral.css')
    paper = css[css.index('- paper */'):]
    assert paper.count('@media print {') == 1
    page = _rule(paper, '.sheet-page--half')
    assert 'grid-template-rows: minmax(0, 1fr) auto minmax(0, 1fr)' in page and 'height: calc(100vh - 1px)' in page
    assert 'min-height: 0' in _rule(paper, '.sheet--half') and '118mm' not in paper
    assert _rule(paper, '.sheet-cut').strip() == 'margin: 0;'


def test_link_check_reads_the_ids_of_a_page_on_its_first_fetch(app):
    """The proposed-address rows link to /contact?topic=...#message. When another page linked to the same address
    without the fragment first, the checker cached the page with no ids and reported the anchor as missing."""
    from app.linkcheck import crawl
    _set(app, 'home_calgames_text', '<p><a href="/contact?topic=registration">first, no fragment</a> '
                                    '<a href="/contact?topic=registration#message">then the real anchor</a> '
                                    '<a href="/contact?topic=registration#no-such-anchor">and a missing one</a></p>')
    result = crawl(app, start=['/'], max_pages=1)
    assert ('/', '/contact?topic=registration#message') not in result.fragments, result.fragments
    assert ('/', '/contact?topic=registration#no-such-anchor') in result.fragments
    assert not [b for b in result.broken if 'topic=registration' in b[1]], result.broken


def test_every_new_string_passes_the_copy_checker():
    from app import content
    from app.copycheck import check_text
    keys = ('contact_error_name', 'contact_error_email', 'contact_error_topic', 'contact_error_message',
            'contact_direct_pending_chip', 'maillists_external_note')
    for key in keys:
        issues = [i for i in check_text(content.DEFAULTS[key]) if i.severity == 'error']
        assert not issues, (key, issues)
    for row in content.LISTS['volunteer_roles_conference']:
        for value in (row['title'], row['text']):
            assert not [i for i in check_text(value) if i.severity == 'error'], value
    assert visible_text('<p>x</p>') == 'x'
