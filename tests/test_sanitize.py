"""Sanitiser and URL validation against XSS payloads."""
from __future__ import annotations

import pytest

from app.sanitize import clean_html, render_markdown, safe_media_path, safe_redirect_target, safe_url
from app.social import frame_origins, https_url, social_accounts

PAYLOADS = [
    '<script>alert(1)</script>',
    '<img src=x onerror=alert(1)>',
    '<svg onload=alert(1)>',
    '<a href="javascript:alert(1)">x</a>',
    '<a href="JaVaScRiPt:alert(1)">x</a>',
    '<a href="java&#x09;script:alert(1)">x</a>',
    '<a href="data:text/html,<script>alert(1)</script>">x</a>',
    '<iframe src="https://evil.example"></iframe>',
    '<style>body{display:none}</style>',
    '<div style="background:url(javascript:alert(1))">x</div>',
    '<math><mi xlink:href="javascript:alert(1)">x</mi></math>',
    '<form action="https://evil.example"><input name=p></form>',
    '<object data="x.swf"></object>',
    '<p onclick="alert(1)">x</p>',
    '<a href="//evil.example">x</a>',
    '<img src="https://evil.example/track.png">',
    '"><script>alert(1)</script>',
    '<meta http-equiv="refresh" content="0;url=https://evil.example">',
    '<base href="https://evil.example/">',
    '<!--<script>alert(1)</script>-->',
]


@pytest.mark.parametrize('payload', PAYLOADS)
def test_payloads_are_neutralised(payload):
    out = clean_html(payload).lower()
    for bad in ('<script', 'onerror', 'onload', 'onclick', 'javascript:', 'data:text', '<iframe', '<style', 'style=',
                '<form', '<object', '<meta', '<base', 'evil.example', '<svg', '<math'):
        assert bad not in out, (payload, out)


def test_allowed_markup_survives():
    html = ('<p class="lead">Hi <em>there</em> <strong>you</strong> <a href="/calgames" target="_blank">link</a> '
            '<a href="mailto:a@b.org">mail</a></p><ul><li>one</li></ul><span class="highlight-purple pill">x</span>'
            '<img src="/media/abc.webp" alt="A">')
    out = clean_html(html)
    assert '<p class="lead">' in out and '<em>there</em>' in out and 'href="/calgames"' in out
    assert 'rel="noopener noreferrer"' in out and 'mailto:a@b.org' in out
    assert 'class="highlight-purple pill"' in out and 'src="/media/abc.webp"' in out


def test_class_values_are_filtered():
    assert 'class="ok"' in clean_html('<span class="ok BAD{x} &quot;">x</span>')


def test_markdown_is_sanitised():
    out = render_markdown('# T\n\n**bold** [x](javascript:alert(1)) <script>bad()</script>')
    assert '<strong>bold</strong>' in out and 'javascript' not in out and '<script' not in out


@pytest.mark.parametrize('value,ok', [
    ('https://wrrf.org/x?y=1', True), ('http://example.org', True), ('/calgames#rules', True), ('#top', True),
    ('mailto:info@wrrf.org', True), ('tel:+14085550100', True), ('tel:+1 408 555 0100', False),
    ('javascript:alert(1)', False), (' javascript:alert(1)', False), ('//evil.example', False), ('/\\evil.example', False),
    ('data:text/html,x', False), ('https://exa mple.org', False), ('https://', False), ('ftp://x.org', False),
    ('mailto:not-an-address', False), ('https://evil.example\n/x', False), ('vbscript:x', False), ('', False), (None, False),
])
def test_safe_url(value, ok):
    assert bool(safe_url(value)) is ok


@pytest.mark.parametrize('value,ok', [
    ('/media/abc123.webp', True), ('/assets/img/logo.svg', True), ('/media/../wrrf.db', False),
    ('https://evil.example/x.png', False), ('/uploads/x.pdf', False), ('/media//x', False), ('javascript:x', False),
])
def test_safe_media_path(value, ok):
    assert bool(safe_media_path(value)) is ok


@pytest.mark.parametrize('value,expected', [
    ('/staff/events', '/staff/events'), ('//evil.example', '/'), ('https://evil.example', '/'), ('/\\evil', '/'),
    ('', '/'), (None, '/'),
])
def test_safe_redirect_target(value, expected):
    assert safe_redirect_target(value) == expected


def test_social_validation_never_breaks():
    blocks = {
        'social_facebook_url': 'facebook.com/WesternRegionRoboticsForum',
        'social_instagram_url': 'https://evil.example/x',
        'social_youtube_url': 'javascript:alert(1)',
        'social_youtube_feed_id': 'UC' + 'a' * 22,
        'social_linkedin_url': 'https://www.linkedin.com/company/wrrf',
        'social_instagram_feed_url': 'https://widget.example.com;script-src *',
        'social_linkedin_feed_url': 'https://widgets.sociablekit.com/linkedin-page-posts/iframe/123',
    }
    accounts = {a['key']: a for a in social_accounts(blocks)}
    assert accounts['facebook']['url'] == 'https://facebook.com/WesternRegionRoboticsForum'
    assert accounts['facebook']['feed'].startswith('https://www.facebook.com/plugins/page.php?')
    assert accounts['instagram']['url'] is None and accounts['youtube']['url'] is None
    origins = frame_origins(blocks)
    assert 'https://widgets.sociablekit.com' in origins
    assert all(';' not in o and ' ' not in o and ',' not in o for o in origins)
    assert https_url('https://a.example,b.example') is None
    assert https_url('https://user:pw@a.example/x') is None


@pytest.mark.parametrize('url,ok', [
    ('https://cdn.lightwidget.com/widgets/abc123.html', True),
    ('https://snapwidget.com/embed/123', True),
    ('https://widgets.sociablekit.com/linkedin-page-posts/iframe/25', True),
    ('https://evil.example/widget', False),                 # not a feed service
    ('https://lightwidget.com.evil.example/w', False),      # look-alike suffix
    ('https://evillightwidget.com/w', False),
    ('https://127.0.0.1/x', False),                          # IP literal
    ('https://snapwidget.com:8443/embed/1', False),          # non-standard port
    ('http://snapwidget.com/embed/1', False),
])
def test_feed_widgets_only_from_known_services(url, ok):
    """A feed widget origin goes into the site-wide CSP frame-src and the home page frames it, so only
    known feed services on https:443 are accepted (SEC-10)."""
    from app.social import feed_widget_url
    assert (feed_widget_url(url) is not None) is ok
    blocks = {'social_instagram_url': 'https://www.instagram.com/wrrf', 'social_instagram_feed_url': url}
    feed = {a['key']: a for a in social_accounts(blocks)}['instagram']['feed']
    assert (feed == url) is ok
    assert (any(o != 'https://www.facebook.com' and o != 'https://www.youtube-nocookie.com'
                for o in frame_origins(blocks))) is ok
