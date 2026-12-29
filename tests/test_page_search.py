"""Search results page (/search): chips, highlighted matches, and the intro, empty, too-short and error states."""
from __future__ import annotations

import re
from pathlib import Path

from cms_support import admin_client
from page_support import undefined_blocks, check_images, main_html, no_inline_handlers, save_block, set_list, visible_text, word_count


def _page(client, path):
    r = client.get(path)
    assert r.status_code == 200
    return r.get_data(as_text=True)


def test_intro_state_has_suggestions_and_quick_links(client):
    html = _page(client, '/search')
    body = main_html(html)
    assert 'Search events, pages, people, and documents.' in body
    assert body.count('class="chip-filter"') == 6 and 'href="/search?q=CalGames"' in body
    assert body.count('class="card card--accent-') == 6 and 'search-link-card' in body
    assert 'name="q"' in body and 'role="search"' in body and 'autofocus' in body
    assert 'id="search-results"' not in body
    assert word_count(html) < 400
    check_images(html)
    no_inline_handlers(html)


def test_results_have_chips_marks_and_types(client):
    body = main_html(_page(client, '/search?q=first'))       # pages and people
    # "tiles": the results are a row on the fluid tile engine (one, two, or three across by the container)
    assert '<mark>' in body and 'class="result-list search-page-results tiles"' in body
    assert 'data-filter-group="#search-results"' in body and 'data-filter-attr="type"' in body
    assert re.search(r'name="type" value="" class="chip-filter" aria-pressed="true" data-filter-value="">All <span class="search-chip-count">\d+', body)
    assert 'data-type="page"' in body and 'data-type="person"' in body and 'autofocus' not in body
    assert re.search(r'\d+ results? for "first"', body)


def test_type_chips_hidden_when_only_one_type(client):
    # Pages only on a fresh database. (Not "calgames" any more: search keeps one result per URL AND type, so the
    # CalGames events now show beside the CalGames pages they link to instead of being folded into them.)
    body = main_html(_page(client, '/search?q=accessibility'))
    assert 'data-type="page"' in body and 'data-type="person"' not in body and 'data-type="event"' not in body
    assert 'class="chip-filter"' not in body


def test_snippets_come_from_one_field_without_repeats(client):
    body = main_html(_page(client, '/search?q=covid'))
    snippets = [visible_text(s) for s in re.findall(r'<p class="result-snippet">(.*?)</p>', body, re.S)]
    assert snippets and all(s.count('Cancelled') <= 1 for s in snippets), snippets
    body = main_html(_page(client, '/search?q=board'))
    assert 'clipboard' not in body                            # icon names are not searchable text
    body = main_html(_page(client, '/search?q=archive'))
    snippets = [visible_text(s) for s in re.findall(r'<p class="result-snippet">(.*?)</p>', body, re.S)]
    assert all(len(s.split()) >= 6 for s in snippets), snippets  # summaries, not lone labels


def test_first_is_italic_in_results(client):
    body = main_html(_page(client, '/search?q=robotics+competition'))
    assert '<em>FIRST</em>' in body and 'FIRST </em>' not in body


def test_type_filter_hides_other_types_on_the_server_too(client):
    body = main_html(_page(client, '/search?q=calgames&type=event'))
    # without JavaScript the chip buttons submit the form, and the server marks what the filter hides
    assert 'name="type" value="event" class="chip-filter" aria-pressed="true"' in body or 'is-filtered-out' in body
    for item in re.findall(r'<li class="result-item search-result([^"]*)" data-type="([a-z]+)"', body):
        classes, kind = item
        assert ('is-filtered-out' in classes) == (kind != 'event')


def test_no_results_state(client):
    html = _page(client, '/search?q=zzzzqqq')
    body = main_html(html)
    assert 'Nothing found for "zzzzqqq"' in body
    assert 'search-state' in body and 'Try searching for' in body and 'Or go straight to' in body
    assert 'id="search-results"' not in body
    assert word_count(html) < 400


def test_too_short_state(client):
    body = main_html(_page(client, '/search?q=x'))
    assert 'Type at least two letters.' in body and 'Try searching for' in body and 'result-list' not in body


def test_error_state_when_the_index_fails(app, client, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError('index is broken')
    monkeypatch.setattr('app.routes.resources.run_search', boom)
    r = client.get('/search?q=calgames')
    body = main_html(r.get_data(as_text=True))
    from app import content
    assert content.DEFAULTS['search_error_title'] == 'Search needs a moment'       # what to expect, not what is broken
    assert 'Search is not working right now' in content.SUPERSEDED['search_error_title']
    assert r.status_code == 200 and content.DEFAULTS['search_error_title'] in body and 'search-state--error' in body
    assert 'Or go straight to' in body and 'result-list' not in body


def test_query_is_escaped_everywhere(client):
    html = _page(client, '/search?q=%3Cscript%3Ealert(1)%3C/script%3E')
    assert '<script>alert(1)</script>' not in html
    assert '&lt;script&gt;' in html


def test_loading_state_markup_is_present_and_hidden_by_default_css(client):
    body = main_html(_page(client, '/search?q=calgames'))
    assert 'class="search-loading"' in body and 'role="status"' in body and body.count('search-skeleton"') >= 3
    css = open('public/assets/css/pages/search.css', encoding='utf-8').read()
    assert re.search(r'\.search-loading \{ display: none;', css)
    # shown while a form is being sent: main.js sets html.is-submitting (a :has() test on <body> restyled the whole page)
    assert '.is-submitting .search-loading { display: block; }' in css and 'body:has(' not in css
    assert "root.classList.add('is-submitting')" in open('public/assets/js/main.js', encoding='utf-8').read()


def test_cms_edits_and_empty_lists(app, client):
    admin = admin_client(app)
    save_block(admin, 'search_empty_title', 'Found zero of', 'Search and errors')
    set_list(app, 'search_suggestions', [])
    set_list(app, 'search_links', [])
    body = main_html(_page(client, '/search?q=zzzzqqq'))
    assert 'Found zero of "zzzzqqq"' in body
    assert 'Try searching for' not in body and 'Or go straight to' not in body     # empty lists render nothing


def test_the_pages_own_words_never_appear_as_results(client):
    body = main_html(_page(client, '/search?q=Looking+through+the+site'))      # the loading message is a search_ block
    assert 'result-item' not in body and 'Nothing found for' in body


def test_no_dashes_in_visible_copy(client):
    text = visible_text(main_html(_page(client, '/search?q=calgames')))
    assert '–' not in text and '—' not in text


def test_content_defines_every_block_the_template_reads():
    from app import content
    assert undefined_blocks('search.html') == []
    assert not [p for p in content.PROBLEMS if 'search' in p]


def test_result_list_is_not_trapped_in_the_overlay_scroll_box(client):
    """styles.css gives the class `search-results` max-height and overflow to the header overlay's dropdown; the page list
    must not carry it, or 19 results sit in a 500px scroll box inside the scrolling page."""
    body = main_html(_page(client, '/search?q=calgames'))
    assert re.search(r'<ol class="result-list search-page-results tiles" id="search-results">', body)
    assert not re.search(r'class="[^"]*\bsearch-results\b', body)
    css = (Path(__file__).resolve().parent.parent / 'public/assets/css/pages/search.css').read_text(encoding='utf-8')
    assert 'search-page-results' not in css or 'max-height' not in css.split('search-page-results')[1].split('}')[0]


def test_search_button_focus_ring_is_visible_on_the_white_field():
    """vol-r1-02: the gold button sits on a white surface, so the focus ring there must be purple (3:1 non-text contrast)."""
    css = (Path(__file__).resolve().parent.parent / 'public/assets/css/pages/search.css').read_text(encoding='utf-8')
    assert re.search(r'\.search-page-form \{ --ring: var\(--purple\); \}', css)
