"""python -m app check-links: the whole public site has no broken internal link, missing #target, empty section or
placeholder text; the checker itself finds each of those. Outbound checks are tested with a fake opener only:
pytest never makes a network request."""
from __future__ import annotations

import pytest


def _set(app, key, value):
    from app import cms_store
    with app.app_context():
        cms_store.save_block(key, value, None)


def test_seeded_site_has_no_link_problems(app):
    from app.linkcheck import crawl
    result = crawl(app)
    assert result.pages >= 15
    assert not result.broken, result.broken
    assert not result.fragments, result.fragments
    assert not result.empty, result.empty
    assert not result.placeholders, result.placeholders


def test_seeds_include_custom_pages_and_redirect_targets(app):
    from app.linkcheck import seed_paths
    seeds = seed_paths(app)
    assert '/' in seeds and '/merch' in seeds and '/calgames/archive' in seeds
    assert any('#' in s for s in seeds)   # calgames.org map targets carry anchors


def test_staff_typed_broken_link_and_fragment_are_found(app):
    from app.linkcheck import crawl
    _set(app, 'home_calgames_text', '<p>See <a href="/no-such-page">this</a> and '
                                    '<a href="/calgames#no-such-section">that</a>.</p>')
    result = crawl(app, start=['/'])
    assert ('/', '/no-such-page', 'status 404') in result.broken
    assert ('/', '/calgames#no-such-section') in result.fragments
    assert not result.ok


def test_empty_sections_and_placeholders_are_detected():
    from app.linkcheck import PLACEHOLDER_RE, _Page
    doc = _Page()
    doc.feed('<main><section id="a"><h2>Title only</h2></section>'
             '<section id="b"><h2>Has text</h2><p>Words</p></section>'
             '<section id="c"><h2>Has picture</h2><img src="/x.png" alt=""></section>'
             '<section id="d" hidden><h2>Hidden</h2></section>'
             '<section id="e"></section>'
             '<p>Lorem ipsum dolor</p><script>var x = "{{ y }}"</script><input placeholder="Your name"></main>')
    assert doc.empty_sections == ['a', 'e']
    text = ' '.join(doc.text)
    assert PLACEHOLDER_RE.search(text) and '{{' not in text and 'Your name' not in text
    assert 'a' in doc.ids and 'b' in doc.ids


@pytest.mark.parametrize('status, error, verdict', [
    (200, '', 'ok'), (301, '', 'ok'), (404, '', 'broken'), (410, '', 'broken'), (403, '', 'unsure'),
    (429, '', 'unsure'), (503, '', 'unsure'), (None, 'timed out', 'unsure'), (None, 'dns: getaddrinfo failed', 'broken'),
])
def test_classify(status, error, verdict):
    from app.linkcheck import classify
    assert classify(status, error) == verdict


def test_check_external_heads_then_gets_without_network():
    from app.linkcheck import check_external
    calls = []

    def opener(url, method, timeout):
        calls.append((url, method))
        assert timeout == 20
        if 'gone' in url:
            return 404, ''
        if 'nohead' in url:
            return (405, '') if method == 'HEAD' else (200, '')
        if 'slow' in url:
            return None, 'timed out'
        return 200, ''
    out = check_external(['https://a.example/ok', 'https://a.example/gone', 'https://b.example/nohead',
                          'https://c.example/slow'], opener=opener, gap=0)
    assert out['https://a.example/ok'][0] == 'ok'
    assert out['https://a.example/gone'] == ('broken', 'status 404')
    assert out['https://b.example/nohead'][0] == 'ok' and ('https://b.example/nohead', 'GET') in calls
    assert out['https://c.example/slow'][0] == 'unsure'


def test_cli_reports_and_does_not_go_online(data_dir, monkeypatch, capsys):
    from app import linkcheck
    from app.cli import main
    from conftest import base_env
    for k, v in base_env(data_dir).items():
        monkeypatch.setenv(k, v)
    assert main(['seed']) == 0
    monkeypatch.setattr(linkcheck, 'check_external', lambda *a, **k: pytest.fail('went online'))
    assert main(['check-links']) == 0
    out = capsys.readouterr().out
    assert 'pages checked' in out and 'No problems found.' in out and 'not checked' in out
