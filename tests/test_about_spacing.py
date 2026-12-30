"""About, Board and Interns: spacing rules that a stylesheet check can hold (final visual pass)."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / 'public/assets/css/pages/about.css').read_text(encoding='utf-8')


def _rules(css: str):
    """Every flat rule as (selector, body); media blocks are descended into."""
    return re.findall(r'([^{}@]+)\{([^{}]*)\}', css)


def test_every_scroller_in_the_about_sheet_pads_its_contents():
    # a container that scrolls or clips sideways must leave room for rings, outlines and hover lifts
    for sel, body in _rules(CSS):
        if re.search(r'overflow(-x|-y)?:\s*(auto|scroll)', body):
            assert re.search(r'(^|[\s;])padding(-inline)?:', body), sel
            assert 'scroll-padding-inline' in body, sel


def test_subnav_scroller_keeps_the_first_pill_ring_inside_the_clip():
    m = re.search(r'\.about-subnav ul \{([^}]*overflow-x: auto[^}]*)\}', CSS)
    assert m
    body = m.group(1)
    assert 'scroll-padding-inline: var(--space-2)' in body
    assert 'margin-inline-start: calc(-1 * var(--space-2))' in body
    assert re.search(r'padding: var\(--space-2\) var\(--space-6\) var\(--space-2\) var\(--space-2\)', body)


def test_interns_perks_grid_is_two_columns_so_four_cards_never_make_three_plus_one():
    # was: --cap: 2 inside a 600px media query (the old viewport grid). The fluid tile engine reads a ceiling of two
    # and a 38ch text column (one perk sentence on one line): four perks sit 2 x 2 where the text column beside the
    # picture has room for that, one per row where it does not, and never three and one.
    assert '.about-perks .about-icon-cards { --tile-text: 38ch; --tile-max-cols: 2; }' in CSS
    assert '--cap' not in CSS and '--cols' not in CSS


def test_open_bio_runs_under_the_avatar_on_phones():
    assert '.about-person .about-bio .person-bio { margin-inline-start: calc(-72px - var(--space-4)); }' in CSS


def test_migration_177_marks_the_first_first_in_a_bare_bio_once(make_app):
    from app import db
    from app.migrations import run_all
    app = make_app()
    with app.app_context():
        conn = db.get_db()
        conn.run("DELETE FROM wrrf_meta WHERE key = 'once:person-bio-marks-v1'")
        a = conn.run("INSERT INTO people (kind, name, role, bio) VALUES ('board', 'A Person', 'Director', ?)",
                     ['A longtime FIRST mentor and a FIRST team lead.']).lastrowid
        b = conn.run("INSERT INTO people (kind, name, role, bio) VALUES ('board', 'B Person', 'Director', ?)",
                     ['Mentors a FIRST® team and a FIRST team.']).lastrowid
        run_all(conn)
        run_all(conn)                                                   # idempotent
        bio_a = conn.scalar('SELECT bio FROM people WHERE id = ?', [a])
        bio_b = conn.scalar('SELECT bio FROM people WHERE id = ?', [b])
    assert bio_a == 'A longtime FIRST® mentor and a FIRST team lead.'
    assert bio_b == 'Mentors a FIRST® team and a FIRST team.'
