"""Conference page spacing standard (static checks on public/assets/css/pages/conference.css): text is followed by a
box or chip row with at least space-5, scrolling containers keep padding so rings and lifts are not clipped, and the
head does not fix the term column of the facts card to a share of its width."""
from __future__ import annotations

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / 'public' / 'assets' / 'css' / 'pages' / 'conference.css').read_text(encoding='utf-8')


def rule(selector: str) -> str:
    """The declarations of the first rule whose selector list contains `selector` exactly."""
    for m in re.finditer(r'(?<![\w-])([^{}@]+)\{([^{}]*)\}', CSS):
        if selector in [s.strip() for s in m.group(1).split(',')]:
            return m.group(2)
    raise AssertionError(f'no rule for {selector}')


def test_actions_and_chips_sit_at_least_space_5_under_text():
    assert 'padding-block-start: var(--space-5)' in rule('.conference-way-action')
    assert 'margin-block-start: var(--space-5)' in rule('.conference-year-body > .conference-year-count')
    assert re.search(r'gap:\s*var\(--space-5\)', rule('.conference-day-foot'))
    assert 'margin-block-end: var(--space-3)' in rule('.conference-session-head:has(+ .conference-session-topic)')


def test_time_block_head_keeps_the_full_grid_gap_to_the_cards():
    assert 'calc(-1 *' not in rule('.conference-block-head')


def test_every_scroller_declares_padding_so_rings_are_not_clipped():
    for m in re.finditer(r'([^{}@]+)\{([^{}]*overflow-x:\s*(?:auto|scroll|hidden)[^{}]*)\}', CSS):
        body = m.group(2)
        assert re.search(r'padding(?:-inline|-block)?:', body) and 'scroll-padding-inline' in body, m.group(1).strip()


def test_facts_term_column_sizes_to_its_longest_label():
    assert 'max-content' in CSS and 'subgrid' in CSS


def test_year_title_chip_has_no_inline_margin_when_it_wraps_to_its_own_line():
    assert 'margin-inline-start: 0' in rule('.conference-year-title .chip')
