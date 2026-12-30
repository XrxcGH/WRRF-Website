"""Helpers shared by tests/test_page_*.py for the Volunteer, Calendar, Contact and Search pages (not a test module)."""
from __future__ import annotations

import re


def main_html(html: str) -> str:
    m = re.search(r'<main\b[^>]*>(.*?)</main>', html, re.S)
    assert m, 'no <main> element'
    return m.group(1)


def visible_text(fragment: str) -> str:
    """Text a visitor can see: no scripts, templates, menu choices, the honeypot or screen-reader-only spans."""
    fragment = re.sub(r'<(script|style|template|select).*?</>', ' ', fragment, flags=re.S)
    fragment = re.sub(r'<!--.*?-->', ' ', fragment, flags=re.S)
    fragment = re.sub(r'<div class="hp"[^>]*>.*?</div>', ' ', fragment, flags=re.S)
    fragment = re.sub(r'<span class="visually-hidden">.*?</span>', ' ', fragment, flags=re.S)
    fragment = re.sub(r'<(?:br|/p|/li|/h[1-6]|/div|/dd|/dt|/summary|/a|/button|/span|/strong)\s*/?>', ' ', fragment)
    fragment = re.sub(r'<[^>]+>', '', fragment)
    import html as _h
    return ' '.join(_h.unescape(fragment).split())


def word_count(html: str) -> int:
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'&.+,-]*", visible_text(main_html(html))))


def visual_count(html: str) -> int:
    """Non-text visual moments in <main>: images and artwork, icon tiles, stat tiles, countdowns, timelines, steps."""
    body = main_html(html)
    return sum(len(re.findall(p, body)) for p in (r'<img\b', r'class="icon-tile', r'class="stat\b', r'data-countdown',
                                                 r'class="timeline', r'class="vol-steps'))


def check_images(html: str) -> None:
    """Every <img> has an alt attribute; artwork is decorative (alt empty and aria-hidden)."""
    for tag in re.findall(r'<img\b[^>]*>', html):
        assert re.search(r'\balt="', tag), f'image without alt: {tag[:120]}'
        if 'media--art' in tag:
            assert 'alt=""' in tag and 'aria-hidden="true"' in tag, tag[:160]


def no_inline_handlers(html: str) -> None:
    assert not re.search(r'\son[a-z]+\s*=\s*["\']', html), 'inline event handler'
    assert not re.search(r'<script\b(?![^>]*\bsrc=)', html), 'inline script'
    assert 'javascript:' not in html.lower()


def save_block(admin, key: str, value: str, group: str = '', page: str = '/staff/content', **more) -> None:
    """Save one block (and any extra `key=value` blocks, such as an image's alt text) through the staff save path."""
    from cms_support import post
    data = {'_group': group.lower().replace(' ', '-'), '_action': 'save', f'b.{key}': value}
    data.update({f'b.{k}': v for k, v in more.items()})
    r = post(admin, '/staff/content', data, page=page)
    assert r.status_code == 302, (r.status_code, r.get_data(as_text=True)[-1500:])


def set_list(app, key: str, rows: list) -> None:
    """Write a list block straight into the database (the cache refreshes itself)."""
    import json
    from app import content_store, db
    with app.app_context():
        db.run('UPDATE content_blocks SET value = ?, updated_at = ? WHERE key = ?', [json.dumps(rows), db.now_iso(), key])
        content_store.invalidate()


def undefined_blocks(*templates: str) -> list[str]:
    """Block and list keys the given page templates read that no content module defines."""
    from pathlib import Path
    from app import content
    root = Path(__file__).resolve().parent.parent / 'app' / 'templates' / 'pages'
    text = ''.join((root / name).read_text(encoding='utf-8') for name in templates)
    keys = set(re.findall(r'(?:blocks|lists)\.([a-z0-9_]+)', text))
    return sorted(k for k in keys if k not in content.BY_KEY)
