"""Link preview pictures (owner item #8, CMS side): three editable image blocks with alt text, a wide card with its
size and alt in the page head, the right card per section, and a safe fallback when a file is missing."""
from __future__ import annotations

import re

from cms_support import file, png_bytes, post, admin_client

ROOT_IMG = 'public/assets/img/og/'


def meta(html: str, prop: str) -> str | None:
    m = re.search(r'<meta (?:property|name)="' + re.escape(prop) + r'" content="([^"]*)">', html)
    return m.group(1) if m else None


def test_blocks_are_declared_with_alt_partners_in_global():
    from app import content
    for key, name in (('og_default_image', 'og-wrrf.png'), ('og_calgames_image', 'og-calgames.png'),
                      ('og_conference_image', 'og-conference.png')):
        b = content.BY_KEY[key]
        assert b['type'] == 'image' and b['page'] == 'Global' and b['value'] == '/assets/img/og/' + name
        assert content.DEFAULTS[key + '_alt'], key
        assert '1200 by 630' in b['hint'] and 'no photos of students' in b['hint']


def test_default_cards_exist_and_are_wide():
    from pathlib import Path
    from PIL import Image
    root = Path(__file__).resolve().parent.parent / ROOT_IMG
    for name in ('og-wrrf.png', 'og-calgames.png', 'og-conference.png'):
        with Image.open(root / name) as im:
            assert im.size == (1200, 630), name


def test_page_head_carries_size_alt_and_the_large_card(client):
    from app import content
    html = client.get('/').get_data(as_text=True)
    assert meta(html, 'og:image').endswith('/assets/img/og/og-wrrf.png')
    assert meta(html, 'og:image:width') == '1200' and meta(html, 'og:image:height') == '630'
    assert meta(html, 'og:image:alt') == content.DEFAULTS['og_default_image_alt']
    assert meta(html, 'twitter:image:alt') == content.DEFAULTS['og_default_image_alt']
    assert meta(html, 'twitter:card') == 'summary_large_image'


def test_each_section_gets_its_own_card(client):
    assert meta(client.get('/calgames').get_data(as_text=True), 'og:image').endswith('/og/og-calgames.png')
    assert meta(client.get('/conference').get_data(as_text=True), 'og:image').endswith('/og/og-conference.png')
    assert meta(client.get('/contact').get_data(as_text=True), 'og:image').endswith('/og/og-wrrf.png')


def test_a_missing_or_cleared_image_falls_back_safely(app):
    from app import cms_store
    with app.app_context():
        cms_store.save_block('og_calgames_image', '/assets/img/og/does-not-exist.png', None)
    html = app.test_client().get('/calgames').get_data(as_text=True)
    assert meta(html, 'og:image').endswith('/og/og-calgames.png') and meta(html, 'og:image:width') == '1200'
    with app.app_context():
        cms_store.save_block('og_default_image', '', None)
    html = app.test_client().get('/').get_data(as_text=True)
    assert meta(html, 'og:image').endswith('/og/og-wrrf.png')


def test_share_image_without_any_card_uses_the_square_avatar(app, monkeypatch):
    from app import views
    monkeypatch.setattr(views, 'SHARE_IMAGES', {None: ('og_default_image', '/assets/img/og/missing.png')})
    with app.test_request_context('/'):
        out = views.share_image({'og_default_image': '/assets/img/og/missing-too.png'}, None)
    assert out['path'] == views.LAST_RESORT_IMAGE and out['card'] == 'summary'


def test_staff_upload_replaces_the_card_with_its_own_alt(app):
    ac = admin_client(app)
    r = post(ac, '/staff/content', {'_group': 'global', '_action': 'save:og_default_image',
                                    'b.og_default_image_alt': 'Teams on the CalGames field'},
             {'b.og_default_image.file': file(png_bytes(1200, 630), 'card.png')}, page='/staff/content?group=global')
    assert r.status_code in (302, 303), r.get_data(as_text=True)[:400]
    html = app.test_client().get('/about').get_data(as_text=True)
    assert '/media/' in meta(html, 'og:image') and meta(html, 'og:image:alt') == 'Teams on the CalGames field'
    assert meta(html, 'og:image:width') == '1200' and meta(html, 'twitter:card') == 'summary_large_image'
    # a square picture is shown as the small card
    post(ac, '/staff/content', {'_group': 'global', '_action': 'save:og_default_image',
                                'b.og_default_image_alt': 'Square'},
         {'b.og_default_image.file': file(png_bytes(600, 600), 'sq.png')}, page='/staff/content?group=global')
    html = app.test_client().get('/about').get_data(as_text=True)
    assert meta(html, 'twitter:card') == 'summary'
